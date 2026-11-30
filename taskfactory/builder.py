"""Turn a blueprint + starting commit into a Harbor 0.25 task package."""

from __future__ import annotations

import shutil
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from . import analyzer, environment, repo
from .blueprints import Blueprint
from .profiles import RepoProfile
from .util import TEMPLATES, log, write_json


@dataclass
class BuildResult:
    blueprint: str
    task_dir: Path | None
    ok: bool
    reasons: list[str] = field(default_factory=list)
    stats: dict = field(default_factory=dict)


def _toml_str(v: str) -> str:
    return '"' + v.replace("\\", "\\\\").replace('"', '\\"') + '"'


def _toml_list(vs: list[str]) -> str:
    return "[" + ", ".join(_toml_str(v) for v in vs) + "]"


def render_task_toml(profile: RepoProfile, bp: Blueprint, sha: str, tag: str,
                     stats: dict) -> str:
    m = bp.meta
    return f"""schema_version = "1.4"
artifacts = []

[task]
name = {_toml_str(f"innodata/{profile.key}-{bp.id.replace('_', '-')}")}
version = "1.0.0"
description = {_toml_str(m['title'])}
authors = []
keywords = {_toml_list([profile.key, profile.language, "feature-development", m['category']])}

[metadata]
repo = {_toml_str(profile.name)}
repo_url = {_toml_str(profile.repo_url)}
base_commit = {_toml_str(sha)}
base_ref = {_toml_str(tag)}
language = {_toml_str(profile.language)}
test_runner = {_toml_str(profile.test_runner)}
repo_license = {_toml_str(profile.license)}
task_license = "BSD-3-Clause"
task_type = "feature"
category = {_toml_str(m['category'])}
extension_point = {_toml_str(m['extension_point'])}
behaviour = {_toml_str(m['behaviour'])}
difficulty = {_toml_str(m.get('difficulty', 'medium'))}
touched_symbols = {_toml_list(stats['touched_symbols'])}
fail_to_pass_count = {stats['f2p']}
pass_to_pass_count = {stats['p2p']}
generator = "taskfactory"

[verifier]
timeout_sec = 900.0
environment_mode = "shared"
collect = []

[verifier.env]

[agent]
timeout_sec = 3600.0

[environment]
network_mode = "public"
build_timeout_sec = 1200.0
os = "linux"
mcp_servers = []

[environment.env]

[solution.env]
"""


def build_task(
    profile: RepoProfile,
    bp: Blueprint,
    clone: Path,
    sha: str,
    ref_label: str,
    image: str,
    out_dir: Path,
) -> BuildResult:
    res = BuildResult(bp.id, None, False)
    with tempfile.TemporaryDirectory() as tmp:
        wt = repo.fresh_worktree(clone, sha, Path(tmp) / "wt")

        # 1. novelty: the feature must not already exist upstream
        present = analyzer.feature_absent(wt, profile, bp.meta.get("must_not_exist", []))
        if present:
            res.reasons.append(f"feature markers already present upstream: {present}")
            return res

        # 2. rebase the reference implementation onto the chosen commit
        ok, how = repo.apply_reference(wt, bp.patch)
        if not ok:
            res.reasons.append(f"reference patch does not apply: {how.strip()[:300]}")
            return res
        patch_text = repo.diff_against_base(wt, f"{profile.test_dir}/**")
        if not patch_text.strip():
            res.reasons.append("reference patch is empty after rebasing")
            return res
        touched = analyzer.touched_symbols(patch_text, wt)

        solution_patch = Path(tmp) / "solution.patch"
        solution_patch.write_text(patch_text)

        # 3. execute the suite before/after inside the task environment
        log(f"[{bp.id}] running suite on base commit")
        before = environment.run_suite(image, bp.test_files)
        log(f"[{bp.id}] running suite with reference solution")
        after = environment.run_suite(image, bp.test_files, solution_patch)

        feature_names = {f.name for f in bp.test_files}

        def is_feature(nodeid: str) -> bool:
            return nodeid.split("::")[0].rsplit("/", 1)[-1] in feature_names

        passed_before = {k for k, v in before.items() if v == "passed"}
        passed_after = {k for k, v in after.items() if v == "passed"}

        f2p = sorted(k for k in passed_after - passed_before if is_feature(k))
        p2p = sorted(passed_before & passed_after)
        regressions = sorted(passed_before - passed_after)
        feature_failing = sorted(
            k for k, v in after.items() if is_feature(k) and v != "passed"
        )

        if regressions:
            res.reasons.append(f"reference breaks existing tests: {regressions[:5]}")
        if feature_failing:
            res.reasons.append(f"reference fails its own tests: {feature_failing[:5]}")
        if not f2p:
            res.reasons.append("no fail_to_pass tests (feature already satisfied?)")
        res.stats = {
            "f2p": len(f2p),
            "p2p": len(p2p),
            "feature_tests_passing_at_base": sorted(
                k for k in passed_before if is_feature(k)
            ),
            "touched_symbols": touched,
            "patch_lines_added": sum(
                1 for line in patch_text.splitlines()
                if line.startswith("+") and not line.startswith("+++")
            ),
            "reference_applied_with": how,
        }
        if res.reasons:
            return res

        # 4. write the Harbor package
        task_dir = out_dir / f"{profile.key}-{bp.id.replace('_', '-')}"
        if task_dir.exists():
            shutil.rmtree(task_dir)
        (task_dir / "environment").mkdir(parents=True)
        (task_dir / "solution").mkdir()
        (task_dir / "tests" / "feature").mkdir(parents=True)

        (task_dir / "instruction.md").write_text(bp.instruction)
        (task_dir / "environment" / "Dockerfile").write_text(
            environment.render_dockerfile(profile, sha)
        )
        shutil.copy(solution_patch, task_dir / "solution" / "solution.patch")
        shutil.copy(TEMPLATES / "solve.sh", task_dir / "solution" / "solve.sh")
        shutil.copy(TEMPLATES / "test.sh", task_dir / "tests" / "test.sh")
        shutil.copy(TEMPLATES / "grade.py", task_dir / "tests" / "grade.py")
        for f in bp.test_files:
            shutil.copy(f, task_dir / "tests" / "feature" / f.name)
        write_json(task_dir / "tests" / "fail_to_pass.json", f2p)
        write_json(task_dir / "tests" / "pass_to_pass.json", p2p)
        for script in ("solution/solve.sh", "tests/test.sh"):
            (task_dir / script).chmod(0o755)
        (task_dir / "task.toml").write_text(
            render_task_toml(profile, bp, sha, ref_label, res.stats)
        )
        res.task_dir = task_dir
        res.ok = True
        return res
