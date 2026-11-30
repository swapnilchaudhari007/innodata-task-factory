"""Repository profiles: everything the factory needs to know about a starter repo.

Only the language-specific bits live here; the rest of the pipeline is generic.
The pipeline itself is Python, but every generated task runs on the repository's
own language, dependencies and test runner.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class RepoProfile:
    key: str
    name: str
    repo_url: str
    language: str
    test_runner: str
    license: str
    base_image: str
    install_cmd: str
    source_dirs: tuple[str, ...]
    test_dir: str
    feature_test_glob: str
    default_ref: str
    notes: str = ""
    extension_points: dict[str, str] = field(default_factory=dict)


PROFILES: dict[str, RepoProfile] = {
    "click": RepoProfile(
        key="click",
        name="pallets/click",
        repo_url="https://github.com/pallets/click.git",
        language="python",
        test_runner="pytest",
        license="BSD-3-Clause",
        base_image="python:3.12-slim",
        install_cmd="pip install --no-cache-dir -e /app pytest==9.2.0",
        source_dirs=("src/click",),
        test_dir="tests",
        feature_test_glob="test_feature_*.py",
        default_ref="8.5.1",
        extension_points={
            "click.types.ParamType": "src/click/types.py",
            "click.core.Option": "src/click/core.py",
            "click.core.Command": "src/click/core.py",
            "click.core.Group": "src/click/core.py",
            "click.formatting.HelpFormatter": "src/click/formatting.py",
        },
    ),
}


def get_profile(key: str) -> RepoProfile:
    try:
        return PROFILES[key]
    except KeyError:
        raise SystemExit(
            f"Unknown repository profile {key!r}. Available: {', '.join(PROFILES)}"
        ) from None
