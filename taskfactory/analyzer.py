"""Static analysis of the starting repository.

* builds an inventory of extension points (classes, public methods, __init__
  keyword arguments) with Python's ``ast`` module;
* checks that a blueprint's feature does not already exist upstream
  (``must_not_exist`` markers);
* extracts which symbols a reference patch actually touches, which feeds the
  variation analysis.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

from .profiles import RepoProfile


def inventory(worktree: Path, profile: RepoProfile) -> dict[str, dict[str, list[str]]]:
    out: dict[str, dict[str, list[str]]] = {}
    for src in profile.source_dirs:
        for path in sorted((worktree / src).rglob("*.py")):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            mod = path.relative_to(worktree / src).with_suffix("").as_posix()
            for node in tree.body:
                if not isinstance(node, ast.ClassDef) or node.name.startswith("_"):
                    continue
                methods = []
                init_kwargs: list[str] = []
                for item in node.body:
                    if isinstance(item, ast.FunctionDef):
                        if not item.name.startswith("_"):
                            methods.append(item.name)
                        if item.name == "__init__":
                            a = item.args
                            init_kwargs = [x.arg for x in a.args[1:] + a.kwonlyargs]
                methods = list(dict.fromkeys(methods))
                out[f"{mod}.{node.name}"] = {
                    "bases": [ast.unparse(b) for b in node.bases],
                    "methods": methods,
                    "init_kwargs": init_kwargs,
                }
    return out


def feature_absent(worktree: Path, profile: RepoProfile, markers: list[str]) -> list[str]:
    """Return the markers that ARE present upstream (empty list == novel feature)."""
    found = []
    for marker in markers:
        pattern = re.compile(r"\b" + re.escape(marker) + r"\b") if marker.isidentifier() \
            else re.compile(re.escape(marker))
        for src in profile.source_dirs:
            if any(pattern.search(p.read_text(encoding="utf-8"))
                   for p in (worktree / src).rglob("*.py")):
                found.append(marker)
                break
    return found


_HUNK = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@(.*)$")


def added_lines(patch_text: str) -> dict[str, set[int]]:
    """File -> line numbers (in the patched file) of lines added by a patch."""
    changed: dict[str, set[int]] = {}
    current = None
    new_line = 0
    for line in patch_text.splitlines():
        if line.startswith("+++ b/"):
            current = line[6:]
            changed.setdefault(current, set())
        elif line.startswith("@@"):
            m = _HUNK.match(line)
            new_line = int(m.group(3)) if m else 0
        elif current is None:
            continue
        elif line.startswith("+") and not line.startswith("+++"):
            changed[current].add(new_line)
            new_line += 1
        elif line.startswith("-"):
            continue
        else:
            new_line += 1

    return changed


def touched_symbols(patch_text: str, worktree_after: Path) -> list[str]:
    """Map changed lines of a patch onto the enclosing class/function names in
    the patched tree."""
    changed = added_lines(patch_text)
    symbols: set[str] = set()
    for rel, lines in changed.items():
        path = worktree_after / rel
        if not rel.endswith(".py") or not path.exists() or not lines:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        mod = rel.replace("/", ".").removesuffix(".py").removeprefix("src.")

        def visit(node: ast.AST, prefix: str) -> None:
            for child in ast.iter_child_nodes(node):
                if isinstance(child, (ast.ClassDef, ast.FunctionDef)):
                    name = f"{prefix}.{child.name}"
                    end = getattr(child, "end_lineno", child.lineno)
                    if any(child.lineno <= ln <= end for ln in lines):
                        inner_before = len(symbols)
                        visit(child, name)
                        if len(symbols) == inner_before:
                            symbols.add(name)

        visit(tree, mod)
        if not symbols:
            symbols.add(mod)
    return sorted(symbols)
