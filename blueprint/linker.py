"""Pass two: resolve every collected site against the whole repository.

The linker follows names through scopes, imports, class hierarchies and simple assignments. Each
result carries the confidence of the weakest step taken to reach it, and a sentence saying which
step that was. When nothing resolves, no edge is drawn.
"""

from __future__ import annotations

import ast
import builtins
from dataclasses import dataclass, replace
from posixpath import basename, dirname, join

from .model import (
    Confidence, Edge, EdgeKind, Evidence, Symbol, SymbolKind, weakest,
)
from .collector import Binding, ClassFacts, FunctionFacts, ModuleFacts, Scope, Site, dotted, parse_annotation
from .imports import ImportResolver, Target

SURE, LIKELY, MAYBE = Confidence.CONFIRMED, Confidence.INFERRED, Confidence.POSSIBLE

_BUILTINS = set(dir(builtins))
_LITERALS = (
    ast.Constant, ast.JoinedStr, ast.List, ast.Dict, ast.Set, ast.Tuple, ast.ListComp, ast.SetComp,
    ast.DictComp, ast.GeneratorExp, ast.Compare, ast.BinOp, ast.UnaryOp,
)
# Attribute names too common on built-in objects to suggest a target by name alone.
_COMMON_METHODS = {
    name for t in (str, bytes, list, dict, set, tuple, int, float, frozenset) for name in dir(t)
} | {"read", "write", "close", "open", "seek", "flush", "readline", "readlines", "send", "run", "start"}
_MAX_NAME_MATCHES = 3
_MAX_DEPTH = 14


@dataclass(frozen=True, slots=True)
class Value:
    """What an expression may evaluate to.

    kind: symbol (a class or function object) | instance (of class `ref`) | super (of class `ref`)
          | module (file `ref`) | namespace (directory `ref`) | external | builtin | unknown
    origin: the module-level variable this value was read from, if any
    """

    kind: str
    ref: str
    confidence: Confidence = SURE
    rule: str = ""
    origin: str | None = None

    def but(self, confidence: Confidence, rule: str) -> Value:
        """The same value reached through a weaker step."""
        if confidence.rank < self.confidence.rank or not self.rule:
            return Value(self.kind, self.ref, weakest(confidence, self.confidence), rule, self.origin)
        return self


class Linker:
    def __init__(self, modules: dict[str, ModuleFacts], resolver: ImportResolver):
        self.modules = modules
        self.resolver = resolver
        self.symbols: dict[str, Symbol] = {}
        self.classes: dict[str, ClassFacts] = {}
        self.functions: dict[str, FunctionFacts] = {}
        self.methods_by_name: dict[str, list[str]] = {}
        for module in modules.values():
            self.classes |= module.classes
            self.functions |= module.functions
            for symbol in module.symbols:
                self.symbols[symbol.id] = symbol
                if symbol.kind is SymbolKind.METHOD and "@typing.overload" not in symbol.tags:
                    self.methods_by_name.setdefault(symbol.name, []).append(symbol.id)
        self.edges: dict[tuple[str, str, EdgeKind], Edge] = {}
        self.externals: dict[str, Symbol] = {}
        self._memo: dict[int, list[Value]] = {}
        self._linearized: dict[str, tuple[list[str], bool]] = {}
        self._overridden: set[str] = set()

    # --- entry points ------------------------------------------------------------------------

    def link_hierarchy(self) -> None:
        """Overrides must be known before calls, because they decide how certain `self.x()` is."""
        for class_id, facts in self.classes.items():
            ancestors, _ = self.linearize(class_id)
            for name, bindings in facts.scope.bindings.items():
                method = next((b.symbol for b in bindings if b.kind == "def"), None)
                if not method or (name.startswith("__") and name.endswith("__")):
                    continue
                for ancestor in ancestors[1:]:
                    base = self._own_method(ancestor, name)
                    if base:
                        self._overridden.add(base)
                        symbol = self.symbols[method]
                        self._add(
                            method, base, EdgeKind.OVERRIDES, symbol.file, symbol.line, symbol.line, SURE,
                            f"Same method name as in base class `{self.symbols[ancestor].name}`",
                        )
                        break

    def link_module(self, module: ModuleFacts) -> None:
        self._link_imports(module)
        self._link_fixtures(module)
        for site in module.sites:
            self._link_site(module, site)

    # --- edges -------------------------------------------------------------------------------

    def _add(
        self, src: str, dst: str, kind: EdgeKind, file: str, line: int, end_line: int,
        confidence: Confidence, rule: str, context: str = "load",
    ) -> None:
        if src == dst:
            return
        lines = self.modules[file].lines
        text = lines[line - 1].strip()[:240] if 0 < line <= len(lines) else ""
        edge = self.edges.setdefault((src, dst, kind), Edge(src, dst, kind))
        if not any(e.line == line and e.context == context for e in edge.evidence):
            edge.evidence.append(Evidence(file, line, end_line, text, confidence, rule, context))

    def _link_imports(self, module: ModuleFacts) -> None:
        for site in module.imports:
            node = site.node
            line, end = node.lineno, node.end_lineno or node.lineno
            if isinstance(node, ast.Import):
                for alias in node.names:
                    target = self.resolver.resolve(module.path, alias.name, 0)
                    self._import_edge(module, target, line, end, site.context)
                continue
            target = self.resolver.resolve(module.path, node.module or "", node.level)
            if target.kind in {"external", "missing"}:
                self._import_edge(module, target, line, end, site.context)
                continue
            for alias in node.names:
                found = None
                if alias.name != "*" and not self._defines(target, alias.name):
                    found = self.resolver.submodule(target.path, alias.name)
                if found and found.kind == "file":
                    found = replace(found, confidence=target.confidence, rule=target.rule)
                    self._import_edge(module, found, line, end, site.context)
                elif target.kind == "file":
                    self._import_edge(module, target, line, end, site.context)

    def _import_edge(
        self, module: ModuleFacts, target: Target, line: int, end: int, context: str
    ) -> None:
        if target.kind == "file":
            self._add(
                module.path, target.path, EdgeKind.IMPORTS, module.path, line, end, target.confidence,
                target.rule, context,
            )
        elif target.kind == "external":
            symbol_id = f"external:{target.path}"
            if symbol_id not in self.externals:
                self.externals[symbol_id] = Symbol(
                    symbol_id, SymbolKind.EXTERNAL, target.path, target.path, "", 0, 0, 0,
                )
            rule = "Import statement names a package outside this repository"
            self._add(module.path, symbol_id, EdgeKind.IMPORTS, module.path, line, end, SURE, rule, context)

    def _defines(self, target: Target, name: str) -> bool:
        return target.kind == "file" and target.path in self.modules and name in self.modules[target.path].scope.bindings

    def _link_fixtures(self, module: ModuleFacts) -> None:
        """pytest passes fixtures by parameter name, so the name is the dependency."""
        if not self.symbols[module.path].file or not _is_pytest_file(module.path):
            return
        for facts in module.functions.values():
            symbol = self.symbols[facts.symbol]
            if not (symbol.name.startswith("test") or _is_fixture(symbol)):
                continue
            arguments = facts.node.args
            for parameter in [*arguments.posonlyargs, *arguments.args, *arguments.kwonlyargs]:
                fixture = self._fixture(module.path, parameter.arg, facts.symbol)
                if fixture:
                    self._add(
                        facts.symbol, fixture, EdgeKind.REFERENCES, module.path, parameter.lineno,
                        parameter.lineno, LIKELY, "pytest injects the fixture named by this parameter",
                    )

    def _fixture(self, path: str, name: str, user: str) -> str | None:
        candidates = [path]
        directory = dirname(path)
        while True:
            candidates.append(join(directory, "conftest.py"))
            if not directory:
                break
            directory = dirname(directory)
        for candidate in candidates:
            module = self.modules.get(candidate)
            for binding in module.scope.bindings.get(name, []) if module else []:
                if binding.symbol and binding.symbol != user and _is_fixture(self.symbols[binding.symbol]):
                    return binding.symbol
        return None

    def _link_site(self, module: ModuleFacts, site: Site) -> None:
        node = site.node
        line, end = node.lineno, node.end_lineno or node.lineno
        if isinstance(node, ast.Attribute):
            line = node.end_lineno or line  # in a multi-line chain, point at the attribute itself
        values = self.infer(node, site.scope)
        targets = [v for v in values if v.kind == "symbol"]
        whole = node.value if isinstance(node, ast.Attribute) and not targets else None
        while whole is not None:  # `User.query.first()` depends on `User`, even when nothing is known about `query`
            found = [v for v in self.infer(whole, site.scope) if v.kind == "symbol" and self.symbols[v.ref].kind is SymbolKind.CLASS]
            for value in found:
                self._add(site.owner, value.ref, EdgeKind.REFERENCES, module.path, line, end, value.confidence, value.rule or "Name resolves to this definition")
            whole = whole.value if isinstance(whole, ast.Attribute) and not found else None

        if site.kind is EdgeKind.CALLS:
            for value in values:
                if value.kind == "instance":
                    call = self._method(value.ref, "__call__")
                    if call:
                        targets.append(Value("symbol", call, LIKELY, "Calls an instance that defines `__call__`"))
            if not targets and not any(v.kind in {"external", "builtin"} for v in values):
                matches = self._name_matches(node)
                which = "The only method" if len(matches) == 1 else f"One of {len(matches)} methods"
                rule = f"{which} with this name here; the receiver's type is unknown"
                targets = [Value("symbol", m, MAYBE, rule) for m in matches]

        for value in targets:
            symbol = self.symbols[value.ref]
            kind = site.kind
            if kind is EdgeKind.CALLS and symbol.kind is SymbolKind.CLASS:
                kind = EdgeKind.INSTANTIATES
            if kind is EdgeKind.INHERITS and symbol.kind is not SymbolKind.CLASS:
                kind = EdgeKind.REFERENCES
            self._add(site.owner, value.ref, kind, module.path, line, end, value.confidence,
                      value.rule or "Name resolves to this definition")

        # `settings.debug` and `db.query()` also depend on the module-level variable they start from.
        prefix: ast.expr | None = node
        while prefix is not None:
            origins = [v for v in self.infer(prefix, site.scope) if v.origin]
            for value in origins:
                if value.origin != site.owner:
                    self._add(
                        site.owner, value.origin, EdgeKind.REFERENCES, module.path, prefix.lineno,
                        prefix.end_lineno or prefix.lineno, SURE, "Name resolves to this module-level variable",
                    )
            if origins:
                break
            prefix = prefix.value if isinstance(prefix, ast.Attribute) else None

    def _name_matches(self, node: ast.expr) -> list[str]:
        if not isinstance(node, ast.Attribute) or node.attr in _COMMON_METHODS or node.attr.startswith("__"):
            return []
        matches = self.methods_by_name.get(node.attr, [])
        return matches if len(matches) <= _MAX_NAME_MATCHES else []

    # --- inference ---------------------------------------------------------------------------

    def infer(self, node: ast.expr, scope: Scope, depth: int = 0) -> list[Value]:
        key = id(node)
        if key in self._memo:
            return self._memo[key]
        if depth > _MAX_DEPTH:
            return []
        self._memo[key] = []  # breaks cycles such as `x = x.next()`
        result = _dedupe(self._infer(node, scope, depth + 1))
        self._memo[key] = result
        return result

    def _infer(self, node: ast.expr, scope: Scope, depth: int) -> list[Value]:
        if isinstance(node, ast.Name):
            return self._name(node.id, scope, depth)
        if isinstance(node, ast.Attribute):
            return [
                found for base in self.infer(node.value, scope, depth) for found in self._member(base, node.attr, depth)
            ]
        if isinstance(node, ast.Call):
            return self._call_result(node, scope, depth)
        if isinstance(node, ast.Await):
            return self.infer(node.value, scope, depth)
        if isinstance(node, ast.NamedExpr):
            return self.infer(node.value, scope, depth)
        if isinstance(node, ast.IfExp):
            return self.infer(node.body, scope, depth) + self.infer(node.orelse, scope, depth)
        if isinstance(node, ast.BoolOp):
            return [value for option in node.values for value in self.infer(option, scope, depth)]
        if isinstance(node, ast.Subscript):
            # `Repository[User]` is still the class; indexing an instance gives something unknown.
            return [v for v in self.infer(node.value, scope, depth) if v.kind in {"symbol", "external"}]
        if isinstance(node, _LITERALS):
            return [Value("builtin", type(node).__name__)]
        return []

    def _name(self, name: str, scope: Scope, depth: int) -> list[Value]:
        current: Scope | None = scope
        while current:
            # Class scopes are visible only to code written directly in the class body.
            if (current.kind != "class" or current is scope) and name in current.bindings:
                return self._bindings(current.bindings[name], name, current, depth)
            current = current.parent
        module = self.modules[scope.path]
        for star, level in module.stars:
            target = self.resolver.resolve(scope.path, star, level)
            if target.kind == "file" and target.path != scope.path:
                found = self._in_module(target.path, name, depth + 1)
                if found:
                    return [v.but(target.confidence, target.rule) for v in found]
        if name in _BUILTINS:
            return [Value("builtin", name)]
        if any(self.resolver.resolve(scope.path, s, lv).kind == "external" for s, lv in module.stars):
            return [Value("external", name)]
        return []

    def _bindings(self, bindings: list[Binding], name: str, scope: Scope, depth: int) -> list[Value]:
        values: list[Value] = []
        for binding in bindings[:6]:
            for value in self._binding(binding, name, scope, depth):
                if len(bindings) > 1 and value.kind != "unknown":
                    value = value.but(LIKELY, f"`{name}` is bound in {len(bindings)} places; this is one of them")
                values.append(value)
        return values

    def _binding(self, binding: Binding, name: str, scope: Scope, depth: int) -> list[Value]:
        if depth > _MAX_DEPTH:
            return []
        path = binding.scope.path
        if binding.kind in {"def", "class"}:
            return [Value("symbol", binding.symbol or "", rule="Name is defined in this file")]
        if binding.kind == "self":
            return [Value("instance", binding.symbol or "", rule="self")]
        if binding.kind == "cls":
            return [Value("symbol", binding.symbol or "", rule="self")]
        if binding.kind == "import":
            return self._module_value(self.resolver.resolve(path, binding.module, 0), binding.module)
        if binding.kind == "from":
            target = self.resolver.resolve(path, binding.module, binding.level)
            if target.kind == "external":
                return [Value("external", f"{binding.module}.{binding.name}")]
            if target.kind == "missing":
                return []
            found = self._in_module(target.path, binding.name, depth + 1) if target.kind == "file" else []
            if not found:
                sub = self.resolver.submodule(target.path, binding.name)
                found = self._module_value(sub, binding.name) if sub else []
            if target.confidence is not SURE:
                return [v.but(target.confidence, target.rule) for v in found]
            return [replace(v, rule=f"Imported by name from `{target.path}`") if v.confidence is SURE else v
                    for v in found]
        if binding.kind == "param":
            if binding.annotation is None:
                return self._fixture_value(name, scope, depth)
            values = self._annotated(binding.annotation, binding.scope, depth)
            return [v.but(LIKELY, f"`{name}` is annotated as `{ast.unparse(binding.annotation)}`") for v in values]
        if binding.kind == "assign":
            values = []
            if binding.annotation is not None:
                values = [
                    v.but(LIKELY, f"`{name}` is annotated as `{ast.unparse(binding.annotation)}`")
                    for v in self._annotated(binding.annotation, binding.scope, depth)
                ]
            if not values and binding.value is not None:
                values = self.infer(binding.value, binding.scope, depth)
                shown = ast.unparse(binding.value)
                shown = shown if len(shown) <= 60 else shown[:57] + "..."
                values = [
                    v if v.kind == "builtin" else v.but(LIKELY, f"`{name}` was assigned `{shown}`") for v in values
                ]
            if binding.symbol:
                values = [replace(v, origin=binding.symbol) for v in values or [Value("unknown", name)]]
            return values
        return [Value("unknown", name, origin=binding.symbol)] if binding.symbol else []

    def _fixture_value(self, name: str, scope: Scope, depth: int) -> list[Value]:
        """An unannotated test parameter has the type its pytest fixture produces."""
        symbol = self.symbols.get(scope.owner)
        if symbol is None or not _is_pytest_file(scope.path):
            return []
        if not (symbol.name.startswith("test") or _is_fixture(symbol)):
            return []
        fixture = self._fixture(scope.path, name, scope.owner)
        if not fixture:
            return []
        return [v.but(LIKELY, f"`{name}` is a pytest fixture") for v in self._returned(fixture, None, depth)]

    @staticmethod
    def _module_value(target: Target, name: str) -> list[Value]:
        if target.kind == "file":
            return [Value("module", target.path, target.confidence, target.rule)]
        if target.kind == "namespace":
            return [Value("namespace", target.path)]
        return [Value("external", name)] if target.kind == "external" else []

    def _in_module(self, path: str, name: str, depth: int) -> list[Value]:
        """What `name` means as an attribute of a module, following re-exports."""
        module = self.modules.get(path)
        if module is None or depth > _MAX_DEPTH:
            return []
        if name in module.scope.bindings:
            return self._bindings(module.scope.bindings[name], name, module.scope, depth)
        for star, level in module.stars:
            target = self.resolver.resolve(path, star, level)
            if target.kind == "file" and target.path != path and not name.startswith("_"):
                found = self._in_module(target.path, name, depth + 1)
                if found:
                    return found
        return []

    def _member(self, base: Value, attr: str, depth: int) -> list[Value]:
        if base.kind in {"external", "builtin"}:
            return [replace(base, ref=f"{base.ref}.{attr}", origin=None)]
        if base.kind == "module":
            found = self._in_module(base.ref, attr, depth)
            if not found:
                sub = self.resolver.submodule(base.ref, attr)
                found = self._module_value(sub, attr) if sub else []
            return [v.but(base.confidence, base.rule) for v in found]
        if base.kind == "namespace":
            sub = self.resolver.submodule(base.ref, attr)
            return self._module_value(sub, attr) if sub else []
        if base.kind in {"symbol", "instance", "super"}:
            return self._class_member(base, attr, depth) if base.ref in self.classes else []
        return []

    def _class_member(self, base: Value, attr: str, depth: int) -> list[Value]:
        ancestors, complete = self.linearize(base.ref)
        for ancestor in ancestors[1:] if base.kind == "super" else ancestors:
            facts = self.classes[ancestor]
            bindings = facts.scope.bindings.get(attr) or facts.attributes.get(attr)
            if not bindings:
                continue
            values: list[Value] = []
            for value in self._bindings(bindings, attr, facts.scope, depth):
                value = replace(value, origin=None)
                symbol = self.symbols.get(value.ref) if value.kind == "symbol" else None
                if symbol is None or symbol.parent != ancestor:
                    values.append(value.but(LIKELY, f"Type of attribute `{attr}` on `{self.symbols[ancestor].name}`"))
                elif base.kind == "instance" and _is_property(symbol):
                    # Reading a property calls it. Keep the edge and carry on with what it returns.
                    values.append(self._via(base, value, symbol))
                    values += self._returned(symbol.id, base.ref, depth)
                else:
                    values.append(self._via(base, value, symbol))
            return values
        if not complete:
            return [Value("external", attr)]  # presumably inherited from a class outside the repository
        return []

    def _via(self, base: Value, value: Value, symbol: Symbol) -> Value:
        """Certainty of finding `symbol` through a receiver, given what may override it."""
        owner = self.symbols[symbol.parent or ""].name
        if base.kind == "super":
            return value.but(LIKELY, f"`super()` lookup finds it on `{owner}`")
        if base.rule == "self":
            if value.ref in self._overridden:
                return value.but(LIKELY, f"Found on `{owner}`, but a subclass overrides it")
            return replace(value, rule=f"Looked up on `self`; defined by `{owner}` and never overridden here")
        if base.kind == "instance":
            return value.but(LIKELY, base.rule or f"Receiver is an instance of `{owner}`")
        return value.but(base.confidence, base.rule) if base.confidence is not SURE else replace(
            value, rule=f"Accessed on the class `{owner}`"
        )

    def _call_result(self, node: ast.Call, scope: Scope, depth: int) -> list[Value]:
        if isinstance(node.func, ast.Name) and node.func.id == "super":
            current: Scope | None = scope
            while current and current.kind != "class":
                current = current.parent
            return [Value("super", current.owner, rule="super")] if current else []
        values: list[Value] = []
        for callee in self.infer(node.func, scope, depth):
            if callee.kind == "symbol" and callee.ref in self.classes:
                name = self.symbols[callee.ref].name
                values.append(Value("instance", callee.ref, LIKELY, f"Receiver was constructed by calling `{name}`"))
            elif callee.kind == "symbol" and callee.ref in self.functions:
                receiver = self.functions[callee.ref].parent_class
                values += self._returned(callee.ref, receiver, depth)
            elif callee.kind == "external":
                values.append(Value("external", callee.ref + "()"))
            elif callee.kind == "builtin":
                values.append(Value("builtin", callee.ref + "()"))
        return values

    def _returned(self, function: str, receiver: str | None, depth: int) -> list[Value]:
        facts = self.functions.get(function)
        if facts is None or depth > _MAX_DEPTH:
            return []
        symbol = self.symbols[function]
        generator = _is_fixture(symbol) or any(t.endswith("contextmanager") for t in symbol.tags)
        annotation = facts.node.returns
        if annotation is not None:
            if receiver and dotted(annotation).split(".")[-1] == "Self":
                return [Value("instance", receiver, LIKELY, f"`{symbol.name}` returns `Self`")]
            if generator and isinstance(annotation, ast.Subscript):
                first = annotation.slice.elts[0] if isinstance(annotation.slice, ast.Tuple) else annotation.slice
                annotation = first
            values = self._annotated(annotation, facts.outer, depth)
            return [v.but(LIKELY, f"`{symbol.name}` is annotated to return this type") for v in values]
        expressions = facts.yields if generator and facts.yields else facts.returns
        values = [v for e in expressions[:6] for v in self.infer(e, facts.scope, depth)]
        return [
            v.but(LIKELY, f"`{symbol.name}` returns this type")
            for v in values
            if v.kind in {"instance", "external", "symbol", "builtin"}
        ]

    def _annotated(self, node: ast.expr, scope: Scope, depth: int) -> list[Value]:
        """Instances described by a type annotation."""
        if isinstance(node, ast.Constant):
            parsed = parse_annotation(node)
            return self._annotated(parsed, scope, depth) if parsed is not None else []
        if isinstance(node, ast.BinOp):
            return self._annotated(node.left, scope, depth) + self._annotated(node.right, scope, depth)
        if isinstance(node, ast.Tuple):
            return [v for e in node.elts for v in self._annotated(e, scope, depth)]
        if isinstance(node, ast.Subscript):
            wrapper = dotted(node.value).split(".")[-1]
            inner = node.slice.elts[0] if isinstance(node.slice, ast.Tuple) and node.slice.elts else node.slice
            if wrapper in {"Optional", "Annotated", "Final", "ClassVar", "Awaitable", "Required", "NotRequired"}:
                return self._annotated(inner, scope, depth)
            if wrapper == "Union":
                return self._annotated(node.slice, scope, depth)
            if wrapper in {"type", "Type"}:
                return [replace(v, kind="symbol") for v in self._annotated(inner, scope, depth) if v.kind == "instance"]
            node = node.value
        values: list[Value] = []
        for value in self.infer(node, scope, depth):
            if value.kind == "symbol" and value.ref in self.classes:
                values.append(Value("instance", value.ref, value.confidence))
            elif value.kind in {"external", "builtin"}:
                values.append(replace(value, origin=None))
        return values

    # --- classes -----------------------------------------------------------------------------

    def linearize(self, class_id: str) -> tuple[list[str], bool]:
        """The class and its ancestors, nearest first, and whether all of them are in the repository."""
        if class_id in self._linearized:
            return self._linearized[class_id]
        self._linearized[class_id] = ([class_id], False)  # breaks inheritance cycles
        order, complete = [class_id], True
        facts = self.classes[class_id]
        for base in facts.bases:
            values = self.infer(base, facts.scope.parent or facts.scope)
            parents = [v.ref for v in values if v.kind == "symbol" and v.ref in self.classes]
            if not parents and dotted(base).split(".")[-1] not in {"object", "Protocol", "Generic", "ABC"}:
                complete = False
            for parent in parents:
                above, parent_complete = self.linearize(parent)
                order += [a for a in above if a not in order]
                complete = complete and parent_complete
        self._linearized[class_id] = (order, complete)
        return order, complete

    def _own_method(self, class_id: str, name: str) -> str | None:
        bindings = self.classes[class_id].scope.bindings.get(name, [])
        return next((b.symbol for b in bindings if b.kind == "def"), None)

    def _method(self, class_id: str, name: str) -> str | None:
        if class_id not in self.classes:
            return None
        return next((m for c in self.linearize(class_id)[0] if (m := self._own_method(c, name))), None)


def _dedupe(values: list[Value]) -> list[Value]:
    best: dict[tuple[str, str, str | None], Value] = {}
    for value in values:
        key = (value.kind, value.ref, value.origin)
        if key not in best or value.confidence.rank > best[key].confidence.rank:
            best[key] = value
    return list(best.values())


def _is_fixture(symbol: Symbol) -> bool:
    return any(tag.endswith("fixture") for tag in symbol.tags)


def _is_property(symbol: Symbol) -> bool:
    return any(tag == "@property" or tag.endswith("cached_property") for tag in symbol.tags)


def _is_pytest_file(path: str) -> bool:
    name = basename(path)
    return name == "conftest.py" or name.startswith("test_") or name.endswith("_test.py")
