"""Validation matrix: run Harbor's nop and oracle agents on every task package.

Expected: nop -> 0.0 (feature tests fail, regressions pass),
          oracle -> 1.0 (all feature and regression tests pass).
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from .util import log, run

EXPECTED = {"nop": 0.0, "oracle": 1.0}


def _latest_trial(out_dir: Path) -> Path | None:
    trials = sorted(p for p in out_dir.glob("*/*/result.json"))
    return trials[-1].parent if trials else None


def run_agent(task_dir: Path, agent: str, out_root: Path) -> dict:
    out_dir = out_root / task_dir.name / agent
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True)
    cmd = ["harbor", "run", "-p", str(task_dir), "-a", agent, "-k", "1",
           "-o", str(out_dir), "--no-delete", "-y"]
    log(f"[{task_dir.name}] harbor {agent}")
    proc = run(cmd, check=False, timeout=3600)
    (out_dir / "harbor_cli.log").write_text((proc.stdout or "") + (proc.stderr or ""))
    trial = _latest_trial(out_dir)
    reward = None
    grading = None
    if trial is not None:
        result = json.loads((trial / "result.json").read_text())
        vr = result.get("verifier_result") or {}
        reward = (vr.get("rewards") or {}).get("reward")
        gp = trial / "verifier" / "grading_report.json"
        if gp.exists():
            grading = json.loads(gp.read_text())
    return {
        "agent": agent,
        "command": " ".join(cmd),
        "reward": reward,
        "expected": EXPECTED[agent],
        "pass": reward is not None and abs(reward - EXPECTED[agent]) < 1e-9,
        "trial_dir": str(trial) if trial else None,
        "f2p_passed": grading and grading["fail_to_pass"]["passed"],
        "f2p_total": grading and grading["fail_to_pass"]["total"],
        "p2p_failed": grading and grading["pass_to_pass"]["failed"],
        "p2p_total": grading and grading["pass_to_pass"]["total"],
    }


def validate_task(task_dir: Path, out_root: Path) -> dict:
    results = {agent: run_agent(task_dir, agent, out_root) for agent in EXPECTED}
    return {
        "task": task_dir.name,
        "valid": all(r["pass"] for r in results.values()),
        **results,
    }
