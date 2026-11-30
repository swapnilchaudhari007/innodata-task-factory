"""Local clone management: one cached clone, clean worktrees per operation."""

from __future__ import annotations

import shutil
from pathlib import Path

from .profiles import RepoProfile
from .util import log, run


def ensure_clone(profile: RepoProfile, cache: Path) -> Path:
    path = cache / profile.key
    if not (path / ".git").exists():
        log(f"cloning {profile.repo_url} -> {path}")
        path.parent.mkdir(parents=True, exist_ok=True)
        run(["git", "clone", "-q", profile.repo_url, str(path)], capture=True)
    else:
        run(["git", "fetch", "-q", "--tags", "origin"], cwd=path, check=False)
    return path


def resolve_commit(clone: Path, ref: str) -> str:
    sha = run(["git", "rev-parse", f"{ref}^{{commit}}"], cwd=clone).stdout.strip()
    if len(sha) != 40:
        raise RuntimeError(f"could not resolve {ref!r} to a full commit hash")
    return sha


def describe(clone: Path, sha: str) -> str:
    proc = run(["git", "describe", "--tags", "--exact-match", sha], cwd=clone, check=False)
    return proc.stdout.strip() if proc.returncode == 0 else ""


def fresh_worktree(clone: Path, sha: str, dest: Path) -> Path:
    """Create a pristine checkout of ``sha`` in ``dest`` that shares objects with
    the cached clone (so 3-way merges can find the original blobs)."""
    if dest.exists():
        shutil.rmtree(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    run(["git", "clone", "-q", "--shared", "--no-checkout", str(clone), str(dest)])
    run(["git", "-c", "advice.detachedHead=false", "checkout", "-q", sha], cwd=dest)
    return dest


def apply_reference(worktree: Path, patch: Path) -> tuple[bool, str]:
    """Apply a blueprint reference patch, falling back to a 3-way merge so the
    same blueprint can be rebased onto nearby commits."""
    for args in (["git", "apply", "--whitespace=nowarn"],
                 ["git", "apply", "--3way", "--whitespace=nowarn"]):
        proc = run([*args, str(patch)], cwd=worktree, check=False)
        if proc.returncode == 0:
            return True, " ".join(args[1:])
        last = proc.stderr
    return False, last


def diff_against_base(worktree: Path, exclude_tests: str) -> str:
    run(["git", "add", "-A"], cwd=worktree)
    return run(
        ["git", "diff", "--cached", "--binary", "HEAD", "--", ".",
         f":(exclude){exclude_tests}"],
        cwd=worktree,
    ).stdout
