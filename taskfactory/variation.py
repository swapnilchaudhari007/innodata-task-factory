"""Variation analysis: proves the generated tasks are substantively different.

For every pair of tasks we measure
  * behaviour category / extension point (must differ),
  * Jaccard overlap of the code symbols the reference solutions touch,
  * Jaccard overlap of the normalised lines the reference solutions add,
  * cosine similarity of the instruction documents (bag of words, stop-words removed).
A pair fails the gate when it shares a category, or when symbol overlap > 0.5,
or added-code overlap > 0.3, or instruction similarity > 0.85.
"""

from __future__ import annotations

import itertools
import math
import re
import tomllib
from collections import Counter
from pathlib import Path

STOP = set("""a an the and or of to in is are be for with on as by it this that must
not no if any each its at from all when only into than then their there these those
will can may should which was were has have do does same e g""".split())

THRESHOLDS = {"symbols": 0.5, "code": 0.3, "instruction": 0.85}

# Click plumbing that almost every feature touches; it is not a behaviour signal.
SHARED_PLUMBING = {"click.core.Option.__init__", "click.core.Command.__init__"}


def _words(text: str) -> Counter:
    words = re.findall(r"[a-z_]{3,}", text.lower())
    return Counter(w for w in words if w not in STOP)


def _cos(a: Counter, b: Counter) -> float:
    dot = sum(a[k] * b[k] for k in a.keys() & b.keys())
    na = math.sqrt(sum(v * v for v in a.values()))
    nb = math.sqrt(sum(v * v for v in b.values()))
    return dot / (na * nb) if na and nb else 0.0


def _jac(a: set, b: set) -> float:
    return len(a & b) / len(a | b) if a | b else 0.0


def _added(patch: str) -> set[str]:
    return {
        re.sub(r"\s+", " ", line[1:].strip())
        for line in patch.splitlines()
        if line.startswith("+") and not line.startswith("+++") and len(line[1:].strip()) > 3
    }


def analyse(task_dirs: list[Path]) -> dict:
    info = {}
    for d in task_dirs:
        meta = tomllib.loads((d / "task.toml").read_text())["metadata"]
        info[d.name] = {
            "category": meta["category"],
            "extension_point": meta["extension_point"],
            "symbols": set(meta["touched_symbols"]) - SHARED_PLUMBING,
            "code": _added((d / "solution" / "solution.patch").read_text()),
            "words": _words((d / "instruction.md").read_text()),
        }

    pairs = []
    for a, b in itertools.combinations(sorted(info), 2):
        ia, ib = info[a], info[b]
        row = {
            "a": a,
            "b": b,
            "same_category": ia["category"] == ib["category"],
            "symbols": round(_jac(ia["symbols"], ib["symbols"]), 3),
            "code": round(_jac(ia["code"], ib["code"]), 3),
            "instruction": round(_cos(ia["words"], ib["words"]), 3),
        }
        row["distinct"] = not (
            row["same_category"]
            or row["symbols"] > THRESHOLDS["symbols"]
            or row["code"] > THRESHOLDS["code"]
            or row["instruction"] > THRESHOLDS["instruction"]
        )
        pairs.append(row)

    return {
        "thresholds": THRESHOLDS,
        "categories": {k: v["category"] for k, v in info.items()},
        "pairs": pairs,
        "all_distinct": all(p["distinct"] for p in pairs),
        "max": {
            m: max((p[m] for p in pairs), default=0.0)
            for m in ("symbols", "code", "instruction")
        },
    }
