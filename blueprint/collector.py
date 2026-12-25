"""Pass one: read a single file into scopes, bindings, symbols and unresolved sites.

Nothing here looks at another file. The linker resolves the sites once every file is read.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass, field

from .model import EdgeKind, Symbol, SymbolKind, split_lines

FunctionNode = ast.FunctionDef | ast.AsyncFunctionDef


@dataclass(slots=True, eq=False)
class Binding:
    """One statement that gives a name a meaning inside a scope."""

    kind: str  # def | class | import | from | assign | param | self | cls | unknown
    line: int
    scope: Scope  # where the binding's own expressions are evaluated
    symbol: str | None = None
    module: str = ""
    name: str = ""
    level: int = 0
    value: ast.expr | None = None
    annotation: ast.expr | None = None


@dataclass(slots=True, eq=False)
class Scope:
    kind: str  # module | class | function | inner (comprehension or lambda)
    parent: Scope | None
    owner: str  # the symbol that code in this scope belongs to
    path: str
    bindings: dict[str, list[Binding]] = field(default_factory=dict)
    globals: set[str] = field(default_factory=set)


@dataclass(slots=True, eq=False)
class Site:
    """An expression that uses something, waiting to be resolved."""

    kind: EdgeKind
    node: ast.expr
    scope: Scope
    owner: str
    context: str


@dataclass(slots=True, eq=False)
class ImportSite:
    node: ast.Import | ast.ImportFrom
    owner: str
    context: str


@dataclass(slots=True, eq=False)
class ClassFacts:
    symbol: str
    scope: Scope
    bases: list[ast.expr] = field(default_factory=list)
    attributes: dict[str, list[Binding]] = field(default_factory=dict)


@dataclass(slots=True, eq=False)
class FunctionFacts:
    symbol: str
    scope: Scope  # the function's own scope
    outer: Scope
    node: FunctionNode
    parent_class: str | None
    returns: list[ast.expr] = field(default_factory=list)
    yields: list[ast.expr] = field(default_factory=list)


@dataclass(slots=True, eq=False)
class ModuleFacts:
    path: str
    lines: list[str]
    scope: Scope
    symbols: list[Symbol] = field(default_factory=list)
    classes: dict[str, ClassFacts] = field(default_factory=dict)
    functions: dict[str, FunctionFacts] = field(default_factory=dict)
    sites: list[Site] = field(default_factory=list)
    imports: list[ImportSite] = field(default_factory=list)
    stars: list[tuple[str, int]] = field(default_factory=list)


def dotted(node: ast.expr) -> str:
    """`a.b.c` as text, or an empty string for anything that is not a plain chain."""
    parts: list[str] = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if not isinstance(node, ast.Name):
        return ""
    parts.append(node.id)
    return ".".join(reversed(parts))


class Collector(ast.NodeVisitor):
    def __init__(self, path: str, text: str, tree: ast.Module):
        self.path = path
        lines = split_lines(text)
        self.scope = Scope("module", None, path, path)
        self.owner = path
        self.context = "load"
        self.facts = ModuleFacts(path, lines, self.scope)
        self._ids: set[str] = {path}
        self._class: ClassFacts | None = None
        self._function: FunctionFacts | None = None
        self._statement_end = 0  # so a variable's range covers its whole multi-line value
        self.module = Symbol(
            id=path, kind=SymbolKind.MODULE, name=path.rsplit("/", 1)[-1], qualname=path, file=path,
            line=1, start_line=1, end_line=max(1, len(lines)), doc=ast.get_docstring(tree) or "",
        )
        self.facts.symbols.append(self.module)
        self._block(tree.body)

    # --- helpers -----------------------------------------------------------------------------

    def _block(self, nodes: list[ast.stmt]) -> None:
        for node in nodes:
            self.visit(node)

    def _bind(self, bound: str, kind: str, node: ast.AST, scope: Scope | None = None, **extra) -> Binding:
        binding = Binding(kind, getattr(node, "lineno", 1), extra.pop("evaluate_in", self.scope), **extra)
        target = scope or self.scope
        if scope is None:
            # Walrus targets inside comprehensions belong to the function around them.
            while target.kind == "inner" and target.parent and kind == "assign":
                target = target.parent
            if bound in target.globals:
                while target.parent:
                    target = target.parent
        target.bindings.setdefault(bound, []).append(binding)
        return binding

    def _site(self, kind: EdgeKind, node: ast.expr) -> None:
        self.facts.sites.append(Site(kind, node, self.scope, self.owner, self.context))

    def _new_symbol(self, node: ast.stmt, name: str, kind: SymbolKind) -> Symbol:
        parent = self.owner
        prefix = parent.split("::", 1)[1] + "." if "::" in parent else ""
        qualname = f"{prefix}{name}"
        symbol_id = f"{self.path}::{qualname}"
        if symbol_id in self._ids:
            symbol_id = f"{symbol_id}@{node.lineno}"  # redefinition, overload or property setter
        self._ids.add(symbol_id)
        decorators = getattr(node, "decorator_list", [])
        symbol = Symbol(
            id=symbol_id, kind=kind, name=name, qualname=qualname, file=self.path, line=node.lineno,
            start_line=min([d.lineno for d in decorators] + [node.lineno]),
            end_line=max(node.end_lineno or node.lineno, self._statement_end if kind is SymbolKind.VARIABLE else 0),
            parent=parent, doc="" if kind is SymbolKind.VARIABLE else ast.get_docstring(node) or "",  # type: ignore[arg-type]
        )
        self.facts.symbols.append(symbol)
        return symbol

    # --- definitions -------------------------------------------------------------------------

    def _decorators(self, node: FunctionNode | ast.ClassDef, symbol: Symbol) -> None:
        for decorator in node.decorator_list:
            target = decorator.func if isinstance(decorator, ast.Call) else decorator
            name = dotted(target)
            if name:
                symbol.tags.append(f"@{name}")
            self._use(EdgeKind.DECORATED_BY, target)
            if isinstance(decorator, ast.Call):
                self._arguments(decorator)

    def _function_def(self, node: FunctionNode) -> None:
        if any(dotted(d).split(".")[-1] == "overload" for d in node.decorator_list):
            return  # only describes types; the real function follows
        in_class = self.scope.kind == "class"
        symbol = self._new_symbol(node, node.name, SymbolKind.METHOD if in_class else SymbolKind.FUNCTION)
        self._bind(node.name, "def", node, symbol=symbol.id)

        outer_owner, outer_scope, outer_context = self.owner, self.scope, self.context
        outer_function = self._function
        self.owner = symbol.id
        self._decorators(node, symbol)
        arguments = node.args
        for default in [*arguments.defaults, *[d for d in arguments.kw_defaults if d]]:
            self.visit(default)
        parameters = [*arguments.posonlyargs, *arguments.args, *arguments.kwonlyargs]
        for parameter in [*parameters, arguments.vararg, arguments.kwarg]:
            if parameter and parameter.annotation:
                self._annotation(parameter.annotation)
        if node.returns:
            self._annotation(node.returns)

        self.scope = Scope("function", outer_scope, symbol.id, self.path)
        facts = FunctionFacts(
            symbol.id, self.scope, outer_scope, node, self._class.symbol if in_class and self._class else None
        )
        self.facts.functions[symbol.id] = facts
        self._function = facts
        static = "@staticmethod" in symbol.tags
        for i, parameter in enumerate(parameters):
            if i == 0 and in_class and self._class and not static:
                is_cls = "@classmethod" in symbol.tags or node.name in {"__new__", "__init_subclass__"}
                self._bind(parameter.arg, "cls" if is_cls else "self", parameter, symbol=self._class.symbol)
            else:
                self._bind(
                    parameter.arg, "param", parameter, annotation=parameter.annotation, evaluate_in=outer_scope
                )
        for parameter in (arguments.vararg, arguments.kwarg):
            if parameter:
                self._bind(parameter.arg, "unknown", parameter)
        if self.context == "load":
            self.context = "deferred"
        self._block(node.body)
        self.owner, self.scope, self.context = outer_owner, outer_scope, outer_context
        self._function = outer_function

    visit_FunctionDef = _function_def
    visit_AsyncFunctionDef = _function_def

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        symbol = self._new_symbol(node, node.name, SymbolKind.CLASS)
        self._bind(node.name, "class", node, symbol=symbol.id)
        outer = (self.owner, self.scope, self._class, self._function)
        self.owner = symbol.id
        self._decorators(node, symbol)
        facts = ClassFacts(symbol.id, Scope("class", self.scope, symbol.id, self.path))
        for base in node.bases:
            target = base.value if isinstance(base, ast.Subscript) else base
            facts.bases.append(target)
            self._use(EdgeKind.INHERITS, target)
            if isinstance(base, ast.Subscript):
                self._annotation(base.slice)
        for keyword in node.keywords:
            self.visit(keyword.value)
        self.facts.classes[symbol.id] = facts
        self.scope, self._class, self._function = facts.scope, facts, None
        self._block(node.body)
        self.owner, self.scope, self._class, self._function = outer

    def _lambda(self, node: ast.Lambda) -> None:
        for default in [*node.args.defaults, *[d for d in node.args.kw_defaults if d]]:
            self.visit(default)
        outer = self.scope
        self.scope = Scope("inner", outer, self.owner, self.path)
        arguments = node.args
        for parameter in [
            *arguments.posonlyargs, *arguments.args, *arguments.kwonlyargs, arguments.vararg, arguments.kwarg
        ]:
            if parameter:
                self._bind(parameter.arg, "unknown", parameter, scope=self.scope)
        self.visit(node.body)
        self.scope = outer

    visit_Lambda = _lambda

    def _comprehension(self, node: ast.ListComp | ast.SetComp | ast.GeneratorExp | ast.DictComp) -> None:
        outer = self.scope
        self.visit(node.generators[0].iter)
        self.scope = Scope("inner", outer, self.owner, self.path)
        for i, generator in enumerate(node.generators):
            self._target(generator.target, None, inner=True)
            if i:
                self.visit(generator.iter)
            for condition in generator.ifs:
                self.visit(condition)
        if isinstance(node, ast.DictComp):
            self.visit(node.key)
            if node.value:
                self.visit(node.value)
        else:
            self.visit(node.elt)
        self.scope = outer

    visit_ListComp = visit_SetComp = visit_GeneratorExp = visit_DictComp = _comprehension

    # --- bindings ----------------------------------------------------------------------------

    def _target(
        self, target: ast.expr, value: ast.expr | None, annotation: ast.expr | None = None, inner: bool = False
    ) -> None:
        """Bind an assignment target. `value` is None when the assigned type is not visible."""
        if isinstance(target, ast.Name):
            kind = "assign" if value is not None or annotation is not None else "unknown"
            symbol = None
            if self.scope.kind == "module" and not target.id.startswith("__"):
                existing = self.scope.bindings.get(target.id, [])
                symbol = next((b.symbol for b in existing if b.symbol and b.kind in {"assign", "unknown"}), None)
                if symbol is None and not existing:
                    symbol = self._new_symbol(target, target.id, SymbolKind.VARIABLE).id  # type: ignore[arg-type]
            self._bind(
                target.id, kind, target, scope=self.scope if inner else None, symbol=symbol, value=value,
                annotation=annotation,
            )
        elif isinstance(target, (ast.Tuple, ast.List)):
            values: list[ast.expr | None] = [None] * len(target.elts)
            if isinstance(value, (ast.Tuple, ast.List)) and len(value.elts) == len(target.elts):
                values = list(value.elts)
            for element, element_value in zip(target.elts, values, strict=True):
                self._target(element, element_value, inner=inner)
        elif isinstance(target, ast.Starred):
            self._target(target.value, None, inner=inner)
        elif isinstance(target, ast.Attribute):
            facts = self._class
            if facts and isinstance(target.value, ast.Name) and self._is_self(target.value.id):
                facts.attributes.setdefault(target.attr, []).append(
                    Binding("assign", target.lineno, self.scope, value=value, annotation=annotation)
                )
            else:
                self.visit(target.value)
        elif isinstance(target, ast.Subscript):
            self.visit(target)

    def _is_self(self, name: str) -> bool:
        scope: Scope | None = self.scope
        while scope:
            if name in scope.bindings:
                return any(b.kind in {"self", "cls"} for b in scope.bindings[name])
            scope = scope.parent
        return False

    def visit_Assign(self, node: ast.Assign) -> None:
        self.visit(node.value)
        self._statement_end = node.end_lineno or 0
        for target in node.targets:
            self._target(target, node.value)

    def visit_AnnAssign(self, node: ast.AnnAssign) -> None:
        self._annotation(node.annotation)
        if node.value:
            self.visit(node.value)
        self._statement_end = node.end_lineno or 0
        self._target(node.target, node.value, node.annotation)

    def visit_AugAssign(self, node: ast.AugAssign) -> None:
        self.visit(node.value)
        self.visit(node.target)

    def visit_NamedExpr(self, node: ast.NamedExpr) -> None:
        self.visit(node.value)
        self._target(node.target, node.value)

    def visit_TypeAlias(self, node: ast.TypeAlias) -> None:
        self._annotation(node.value)
        self._target(node.name, node.value)

    def _for(self, node: ast.For | ast.AsyncFor) -> None:
        self.visit(node.iter)
        self._statement_end = 0
        self._target(node.target, None)
        self._block(node.body)
        self._block(node.orelse)

    visit_For = visit_AsyncFor = _for

    def _with(self, node: ast.With | ast.AsyncWith) -> None:
        for item in node.items:
            self.visit(item.context_expr)
            if item.optional_vars:
                self._target(item.optional_vars, item.context_expr)
        self._block(node.body)

    visit_With = visit_AsyncWith = _with

    def visit_ExceptHandler(self, node: ast.ExceptHandler) -> None:
        if node.type:
            self.visit(node.type)
        if node.name:
            # `except Foo as e` binds an instance of Foo, which is what an annotation says too.
            self._bind(node.name, "param", node, annotation=node.type)
        self._block(node.body)

    def visit_MatchAs(self, node: ast.MatchAs) -> None:
        if node.pattern:
            self.visit(node.pattern)
        if node.name:
            self._bind(node.name, "unknown", node)

    def visit_MatchStar(self, node: ast.MatchStar) -> None:
        if node.name:
            self._bind(node.name, "unknown", node)

    def visit_Global(self, node: ast.Global) -> None:
        self.scope.globals.update(node.names)

    # --- imports -----------------------------------------------------------------------------

    def visit_Import(self, node: ast.Import) -> None:
        self.facts.imports.append(ImportSite(node, self.owner, self.context))
        for alias in node.names:
            if alias.asname:
                self._bind(alias.asname, "import", node, module=alias.name)
            else:
                self._bind(alias.name.split(".")[0], "import", node, module=alias.name.split(".")[0])

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        self.facts.imports.append(ImportSite(node, self.owner, self.context))
        for alias in node.names:
            if alias.name == "*":
                self.facts.stars.append((node.module or "", node.level))
            else:
                self._bind(
                    alias.asname or alias.name, "from", node, module=node.module or "", name=alias.name,
                    level=node.level,
                )

    def visit_If(self, node: ast.If) -> None:
        self.visit(node.test)
        outer = self.context
        if dotted(node.test).split(".")[-1] == "TYPE_CHECKING":
            self.context = "type_checking"
        self._block(node.body)
        self.context = outer
        self._block(node.orelse)

    # --- uses --------------------------------------------------------------------------------

    def _use(self, kind: EdgeKind, node: ast.expr) -> None:
        """Record a use of a name chain, then visit whatever the chain hangs off."""
        self._site(kind, node)
        root: ast.expr = node
        while isinstance(root, ast.Attribute):
            root = root.value
        if not isinstance(root, ast.Name):
            self.visit(root)

    def _arguments(self, node: ast.Call) -> None:
        for argument in node.args:
            self.visit(argument)
        for keyword in node.keywords:
            self.visit(keyword.value)

    def visit_Call(self, node: ast.Call) -> None:
        if isinstance(node.func, (ast.Name, ast.Attribute)):
            self._use(EdgeKind.CALLS, node.func)
        else:
            self._site(EdgeKind.CALLS, node.func)
            self.visit(node.func)
        self._arguments(node)

    def visit_Name(self, node: ast.Name) -> None:
        self._site(EdgeKind.REFERENCES, node)

    def visit_Attribute(self, node: ast.Attribute) -> None:
        self._use(EdgeKind.REFERENCES, node)

    def _annotation(self, node: ast.expr) -> None:
        """Visit a type expression, reading quoted types as the code they contain."""
        if isinstance(node, ast.Constant):
            parsed = parse_annotation(node)
            if parsed is not None:
                self._annotation(parsed)
        elif isinstance(node, ast.Subscript):
            self.visit(node.value)
            if dotted(node.value).split(".")[-1] != "Literal":
                self._annotation(node.slice)
        elif isinstance(node, (ast.Tuple, ast.List)):
            for element in node.elts:
                self._annotation(element)
        elif isinstance(node, ast.BinOp):
            self._annotation(node.left)
            self._annotation(node.right)
        else:
            self.visit(node)

    def visit_Return(self, node: ast.Return) -> None:
        if node.value:
            self.visit(node.value)
            if self._function:
                self._function.returns.append(node.value)

    def visit_Yield(self, node: ast.Yield) -> None:
        if node.value:
            self.visit(node.value)
            if self._function:
                self._function.yields.append(node.value)


def parse_annotation(node: ast.Constant) -> ast.expr | None:
    if not isinstance(node.value, str) or len(node.value) > 400:
        return None
    try:
        parsed = ast.parse(node.value.strip(), mode="eval").body
    except (SyntaxError, ValueError):
        return None
    for child in ast.walk(parsed):  # keep evidence pointing at the real line
        if hasattr(child, "lineno"):
            child.lineno, child.end_lineno = node.lineno, node.end_lineno  # type: ignore[attr-defined]
    return parsed
