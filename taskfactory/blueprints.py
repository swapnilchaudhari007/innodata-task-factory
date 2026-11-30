"""Feature blueprints: the compact, declarative input of the factory.

A blueprint directory contains::

    blueprint.toml     id, title, category, extension point, novelty markers
    instruction.md     the requirement document shown to the coding agent
    reference.patch    reference implementation (source files only)
    tests/*.py         hidden feature tests (become fail_to_pass candidates)

Everything else in a task package (environment, solution patch rebased onto
the chosen commit, fail_to_pass / pass_to_pass lists, verifier, metadata) is
derived automatically by the pipeline.
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path

REQUIRED = ("id", "title", "category", "extension_point", "behaviour")


@dataclass
class Blueprint:
    path: Path
    meta: dict

    @property
    def id(self) -> str:
        return self.meta["id"]

    @property
    def instruction(self) -> str:
        return (self.path / "instruction.md").read_text(encoding="utf-8")

    @property
    def patch(self) -> Path:
        return self.path / "reference.patch"

    @property
    def test_files(self) -> list[Path]:
        return sorted((self.path / "tests").glob("*.py"))


def load(directory: Path, only: list[str] | None = None) -> list[Blueprint]:
    out = []
    for meta_path in sorted(directory.resolve().glob("*/blueprint.toml")):
        meta = tomllib.loads(meta_path.read_text(encoding="utf-8"))
        missing = [k for k in REQUIRED if k not in meta]
        if missing:
            raise ValueError(f"{meta_path}: missing keys {missing}")
        bp = Blueprint(meta_path.parent, meta)
        for needed in (bp.patch, bp.path / "instruction.md"):
            if not needed.exists():
                raise ValueError(f"{bp.path}: missing {needed.name}")
        if not bp.test_files:
            raise ValueError(f"{bp.path}: no feature tests")
        if only and bp.id not in only:
            continue
        out.append(bp)
    return out
