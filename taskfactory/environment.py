"""Docker environment rendering and in-container test execution."""

from __future__ import annotations

import json
import shutil
import tempfile
from pathlib import Path

from .profiles import RepoProfile
from .util import TEMPLATES, log, run


def render_dockerfile(profile: RepoProfile, sha: str) -> str:
    tmpl = (TEMPLATES / "Dockerfile.tmpl").read_text()
    return tmpl.format(
        repo_name=profile.name,
        base_commit=sha,
        base_image=profile.base_image,
        repo_url=profile.repo_url,
        install_cmd=profile.install_cmd,
    )


def image_tag(profile: RepoProfile, sha: str) -> str:
    return f"taskfactory/{profile.key}:{sha[:12]}"


def build_image(profile: RepoProfile, sha: str, force: bool = False) -> str:
    tag = image_tag(profile, sha)
    if not force:
        if run(["docker", "image", "inspect", tag], check=False).returncode == 0:
            return tag
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / "Dockerfile").write_text(render_dockerfile(profile, sha))
        log(f"building environment image {tag}")
        run(["docker", "build", "-q", "-t", tag, tmp], timeout=1800)
    return tag


def run_suite(
    tag: str,
    feature_tests: list[Path],
    patch: Path | None = None,
    timeout: int = 1200,
) -> dict[str, str]:
    """Run the full test suite (plus feature tests) inside the environment
    image, optionally after applying ``patch``. Returns nodeid -> outcome."""
    with tempfile.TemporaryDirectory() as tmp:
        stage = Path(tmp)
        (stage / "feature").mkdir()
        for f in feature_tests:
            shutil.copy(f, stage / "feature" / f.name)
        shutil.copy(TEMPLATES / "grade.py", stage / "grade.py")
        apply = ""
        if patch is not None:
            shutil.copy(patch, stage / "solution.patch")
            apply = "git apply --whitespace=nowarn /stage/solution.patch && "
        script = (
            f"cd /app && {apply}(cp /stage/feature/*.py /app/tests/ 2>/dev/null || true) && "
            "python /stage/grade.py --results /stage/out.json > /stage/log.txt 2>&1"
        )
        run(
            ["docker", "run", "--rm", "--network", "none", "-v", f"{stage}:/stage",
             tag, "bash", "-c", script],
            timeout=timeout,
        )
        return json.loads((stage / "out.json").read_text())
