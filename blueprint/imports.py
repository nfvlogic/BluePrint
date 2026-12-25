"""Import resolver: maps `import a.b.c` to a file, following Python's lookup order.

The real sys.path is unknown because the code is never run, so the resolver tries the
directories Python would most plausibly search and says when it had to assume one.
"""

from __future__ import annotations

import sys
from collections.abc import Iterable
from dataclasses import dataclass
from functools import lru_cache
from posixpath import dirname, join

from .model import Confidence


@dataclass(frozen=True, slots=True)
class Target:
    kind: str  # file | namespace | external | missing
    path: str  # file path, directory, or top-level package name
    confidence: Confidence = Confidence.CONFIRMED
    rule: str = ""


def _parents(directory: str) -> Iterable[str]:
    while directory:
        yield directory
        directory = dirname(directory)
    yield ""


class ImportResolver:
    def __init__(self, files: Iterable[str], project_dirs: Iterable[str] = ()):
        self.files = set(files)
        self.dirs = {d for f in self.files for d in _parents(dirname(f))}
        # Places a package is likely to be installed from: next to a package or a project file.
        packages = {dirname(f) for f in self.files if f.endswith("__init__.py")}
        self.roots = {self.strict_root(p + "/_") for p in packages if p} | set(project_dirs)
        self.roots |= {d for d in self.dirs if d.rsplit("/", 1)[-1] == "src"}
        self.resolve = lru_cache(maxsize=None)(self._resolve)

    def strict_root(self, path: str) -> str:
        """The first directory above `path` that is not itself a package."""
        directory = dirname(path)
        while directory and join(directory, "__init__.py") in self.files:
            directory = dirname(directory)
        return directory

    def _locate(self, root: str, name: str) -> tuple[str, str] | None:
        base = join(root, name.replace(".", "/")) if name else root
        for candidate in (join(base, "__init__.py"), f"{base}.py"):
            if candidate in self.files:
                return "file", candidate
        return ("namespace", base) if base in self.dirs else None

    def submodule(self, package: str, name: str) -> Target | None:
        """`name` inside a package given as its __init__.py or, for a namespace package, its directory."""
        if package.endswith(".py"):
            if not package.endswith("__init__.py"):
                return None
            package = dirname(package)
        found = self._locate(package, name)
        return Target(found[0], found[1], rule="Import statement names this file") if found else None

    def _resolve(self, importer: str, module: str, level: int) -> Target:
        if level:
            base = dirname(importer)
            for _ in range(level - 1):
                base = dirname(base)
            found = self._locate(base, module)
            if found:
                return Target(found[0], found[1], rule="Relative import names this file")
            return Target("missing", "." * level + module)

        top = module.split(".")[0]
        own_root = self.strict_root(importer)
        if top in sys.stdlib_module_names:
            # A sibling script can shadow the standard library, but only when run as a script.
            shadow = self._locate(own_root, module)
            if shadow and shadow[0] == "file" and own_root == dirname(importer) and shadow[1] != importer:
                rule = "Sibling file shadows a standard library module when run as a script"
                return Target("file", shadow[1], Confidence.INFERRED, rule)
            return Target("external", top)

        near = [own_root]
        for parent in _parents(dirname(importer)):
            near += [parent, join(parent, "src")]
        hits = [hit for hit in dict.fromkeys(self._locate(root, module) for root in near) if hit]
        files = [hit for hit in hits if hit[0] == "file"]
        if files:
            if len(files) == 1:
                return Target("file", files[0][1], rule="Import statement names this file")
            rule = f"{len(files)} files match this import; chose the one nearest the importer"
            return Target("file", files[0][1], Confidence.INFERRED, rule)

        elsewhere = {self._locate(root, module): root for root in sorted(self.roots - set(near))}
        far = [(hit, root) for hit, root in elsewhere.items() if hit and hit[0] == "file"]
        if far:
            (_, path), root = far[0]
            return Target(
                "file", path, Confidence.INFERRED, f"Assumes `{root or '.'}/` is on the import path"
            )
        if hits:
            return Target("namespace", hits[0][1], rule="Import statement names this directory")

        for root in near:
            located = self._locate(root, top)
            if located and located[0] == "file":
                return Target("missing", module)  # first-party package, but no such module in it
        return Target("external", top)
