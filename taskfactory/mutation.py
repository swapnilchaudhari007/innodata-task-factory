"""Mutation testing of generated tasks.

Proves the hidden feature tests actually detect broken implementations: we
take the reference solution, inject small deliberate bugs into the lines the
solution added (operator flips, boolean flips, negation removal, statement
deletion, early return), and check that the fail_to_pass tests catch each one.

Mutants that do not compile are discarded (not counted as killed).
"""

from __future__ import annotations

import json
import re
import shutil
import tempfile
from pathlib import Path

from . import analyzer, repo
from .util import TEMPLATES, log, run

# (name, regex, replacement) applied once per matching occurrence
OPERATORS: list[tuple[str, str, str]] = [
    ("eq->ne", r"(?<![=!<>])==(?!=)", "!="),
    ("ne->eq", r"!=", "=="),
    ("lt->le", r"(?<![<-])<(?![=<])", "<="),
    ("le->lt", r"<=", "<"),
    ("gt->ge", r"(?<![->])>(?![=>])", ">="),
    ("ge->gt", r">=", ">"),
    ("and->or", r"\band\b", "or"),
    ("or->and", r"\bor\b", "and"),
    ("drop-not", r"\bnot\s+(?!in\b)", ""),
    ("is-not->is", r"\bis not\b", "is"),
    ("is->is-not", r"\bis\b(?! not)", "is not"),
    ("in->not-in", r"(?<!not )\bin\b(?=\s)", "not in"),
    ("true->false", r"\bTrue\b", "False"),
    ("false->true", r"\bFalse\b", "True"),
    ("continue->pass", r"\bcontinue\b", "pass"),
    ("plus->minus", r"(?<=\s)\+(?=\s)", "-"),
    ("minus-one", r"(?<![\w.])1(?![\w.])", "0"),
    ("slice-off-by-one", r"\[(\w+) \+ 1\s*:", r"[\1:"),
]

SKIP_LINE = re.compile(r"^\s*(#|\"\"\"|'''|$|@|def |class |import |from |\)|\]|\}|else:|try:|finally:)")
COMPOUND = re.compile(r":\s*(#.*)?$")


def generate_mutants(patched: Path, patch_text: str, limit: int) -> list[dict]:
    mutants: list[dict] = []
    for rel, lines in sorted(analyzer.added_lines(patch_text).items()):
        if not rel.endswith(".py") or "/tests/" in f"/{rel}":
            continue
        src = (patched / rel).read_text(encoding="utf-8").splitlines()
        in_doc = False
        for ln in sorted(lines):
            text = src[ln - 1]
            stripped = text.strip()
            if stripped.count('"""') == 1 or stripped.count("'''") == 1:
                in_doc = not in_doc
                continue
            if in_doc or SKIP_LINE.match(text) or stripped.startswith(("#:", "f\"", "\"")):
                continue
            for name, pat, repl in OPERATORS:
                for m in re.finditer(pat, text):
                    new = text[: m.start()] + m.expand(repl) + text[m.end():]
                    if new != text:
                        mutants.append({"op": name, "file": rel, "line": ln,
                                        "original": text, "mutated": new})
            # statement deletion (mutants that no longer compile are discarded)
            if not COMPOUND.search(text) and not stripped.startswith(("raise ", "elif", "else")):
                indent = text[: len(text) - len(text.lstrip())]
                mutants.append({"op": "delete-stmt", "file": rel, "line": ln,
                                "original": text, "mutated": indent + "pass"})
            if stripped.startswith("raise ") and stripped.endswith(")") and "(" in stripped:
                indent = text[: len(text) - len(text.lstrip())]
                mutants.append({"op": "drop-raise", "file": rel, "line": ln,
                                "original": text, "mutated": indent + "pass"})
    # de-duplicate and sample deterministically (evenly spaced) down to limit
    uniq = {(m["file"], m["line"], m["mutated"]): m for m in mutants}
    ordered = [uniq[k] for k in sorted(uniq)]
    if len(ordered) > limit:
        step = len(ordered) / limit
        ordered = [ordered[int(i * step)] for i in range(limit)]
    for i, m in enumerate(ordered):
        m["id"] = f"m{i:03d}"
    return ordered


DRIVER = r'''
import json, subprocess, sys, py_compile
mutants = json.load(open("/stage/mutants.json"))
tests = json.load(open("/stage/feature_files.json"))
results = []
for m in mutants:
    path = "/app/" + m["file"]
    lines = open(path, encoding="utf-8").read().split("\n")
    original = list(lines)
    assert lines[m["line"] - 1] == m["original"], m
    lines[m["line"] - 1] = m["mutated"]
    open(path, "w", encoding="utf-8").write("\n".join(lines))
    try:
        py_compile.compile(path, doraise=True)
        compiled = True
    except py_compile.PyCompileError:
        compiled = False
    if compiled:
        try:
            p = subprocess.run([sys.executable, "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider", *tests],
                               cwd="/app", capture_output=True, text=True, timeout=300)
            status = "killed" if p.returncode != 0 else "survived"
        except subprocess.TimeoutExpired:
            status = "killed"  # infinite loop detected by timeout
    else:
        status = "invalid"
    open(path, "w", encoding="utf-8").write("\n".join(original))
    results.append({**m, "status": status})
json.dump(results, open("/stage/mutation_results.json", "w"), indent=1)
'''


def mutate_task(task_dir: Path, clone: Path, sha: str, image: str, limit: int = 40) -> dict:
    patch_text = (task_dir / "solution" / "solution.patch").read_text()
    with tempfile.TemporaryDirectory() as tmp:
        wt = repo.fresh_worktree(clone, sha, Path(tmp) / "wt")
        run(["git", "apply", str(task_dir / "solution" / "solution.patch")], cwd=wt)
        mutants = generate_mutants(wt, patch_text, limit)

        stage = Path(tmp) / "stage"
        (stage / "feature").mkdir(parents=True)
        feature = sorted((task_dir / "tests" / "feature").glob("*.py"))
        for f in feature:
            shutil.copy(f, stage / "feature" / f.name)
        shutil.copy(task_dir / "solution" / "solution.patch", stage / "solution.patch")
        (stage / "mutants.json").write_text(json.dumps(mutants))
        (stage / "feature_files.json").write_text(
            json.dumps([f"tests/{f.name}" for f in feature])
        )
        (stage / "driver.py").write_text(DRIVER)
        log(f"[{task_dir.name}] running {len(mutants)} mutants")
        script = (
            "cd /app && git apply --whitespace=nowarn /stage/solution.patch && "
            "cp /stage/feature/*.py tests/ && python -m pytest -q -p no:cacheprovider "
            + " ".join(f"tests/{f.name}" for f in feature)
            + " > /stage/sanity.txt 2>&1 && python /stage/driver.py"
        )
        run(["docker", "run", "--rm", "--network", "none", "-v", f"{stage}:/stage",
             image, "bash", "-c", script], timeout=7200)
        results = json.loads((stage / "mutation_results.json").read_text())

    valid = [r for r in results if r["status"] != "invalid"]
    killed = [r for r in valid if r["status"] == "killed"]
    return {
        "task": task_dir.name,
        "mutants_total": len(results),
        "mutants_valid": len(valid),
        "killed": len(killed),
        "survived": len(valid) - len(killed),
        "score": round(len(killed) / len(valid), 4) if valid else None,
        "survivors": [
            {k: r[k] for k in ("id", "op", "file", "line", "original", "mutated")}
            for r in valid if r["status"] == "survived"
        ],
        "results": results,
    }
