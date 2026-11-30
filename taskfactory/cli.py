"""taskfactory command line.

    python -m taskfactory all        --repo click --ref 8.5.1
    python -m taskfactory generate   --repo click --ref 8.5.1 --out tasks
    python -m taskfactory validate   --tasks tasks
    python -m taskfactory mutate     --repo click --ref 8.5.1 --tasks tasks
    python -m taskfactory variation  --tasks tasks
    python -m taskfactory report
    python -m taskfactory determinism --repo click --ref 8.5.1
    python -m taskfactory inventory  --repo click --ref 8.5.1
    python -m taskfactory draft      --repo click --dry-run   (experimental, LLM)
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import tempfile
import time
from pathlib import Path

from . import analyzer, blueprints, draft, builder, environment, mutation, repo, report, validate, variation
from .profiles import get_profile
from .util import ROOT, log, tree_digest, write_json


def _ctx(ns: argparse.Namespace):
    profile = get_profile(ns.repo)
    clone = repo.ensure_clone(profile, Path(ns.cache).resolve())
    ref = ns.ref or profile.default_ref
    sha = repo.resolve_commit(clone, ref)
    return profile, clone, ref, sha


def cmd_generate(ns: argparse.Namespace) -> int:
    profile, clone, ref, sha = _ctx(ns)
    label = repo.describe(clone, sha) or ref
    log(f"starting commit {sha} ({label})")
    image = environment.build_image(profile, sha, force=ns.rebuild)

    # baseline gate: every existing test must pass at the starting commit
    baseline = environment.run_suite(image, [])
    failing = sorted(k for k, v in baseline.items() if v == "failed")
    log(f"baseline: {sum(v == 'passed' for v in baseline.values())} passed, "
        f"{len(failing)} failed")
    if failing:
        log(f"starting commit is not green: {failing[:5]}")
        return 1

    bps = blueprints.load(Path(ns.blueprints) / profile.key, ns.only)
    out = Path(ns.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    results = []
    t0 = time.time()
    for bp in bps:
        t = time.time()
        res = builder.build_task(profile, bp, clone, sha, label, image, out)
        results.append({
            "blueprint": bp.id,
            "ok": res.ok,
            "task_dir": str(res.task_dir.relative_to(out.parent)) if res.task_dir else None,
            "reasons": res.reasons,
            "stats": res.stats,
            "seconds": round(time.time() - t, 1),
        })
        log(f"[{bp.id}] {'OK' if res.ok else 'REJECTED: ' + '; '.join(res.reasons)}")

    summary = {
        "repo": profile.name,
        "base_commit": sha,
        "base_ref": label,
        "environment_image": image,
        "baseline_passed": sum(v == "passed" for v in baseline.values()),
        "baseline_failed": len(failing),
        "tasks": results,
        "accepted": sum(r["ok"] for r in results),
        "rejected": sum(not r["ok"] for r in results),
        "seconds": round(time.time() - t0, 1),
    }
    write_json(Path(ns.evidence) / "generation.json", summary)
    print(json.dumps({k: summary[k] for k in ("base_commit", "accepted", "rejected")}))
    return 0 if summary["rejected"] == 0 else 1


def _task_dirs(ns: argparse.Namespace) -> list[Path]:
    dirs = sorted(p for p in Path(ns.tasks).resolve().iterdir() if (p / "task.toml").exists())
    if ns.only:
        dirs = [d for d in dirs if any(d.name.endswith(o.replace("_", "-")) for o in ns.only)]
    return dirs


def cmd_validate(ns: argparse.Namespace) -> int:
    out_root = Path(ns.evidence).resolve() / "harbor"
    rows = [validate.validate_task(d, out_root) for d in _task_dirs(ns)]
    for r in rows:
        log(f"[{r['task']}] nop={r['nop']['reward']} oracle={r['oracle']['reward']} "
            f"-> {'VALID' if r['valid'] else 'INVALID'}")
    write_json(Path(ns.evidence) / "validation.json",
               {"tasks": rows, "all_valid": all(r["valid"] for r in rows)})
    return 0 if all(r["valid"] for r in rows) else 1


def cmd_mutate(ns: argparse.Namespace) -> int:
    profile, clone, _ref, sha = _ctx(ns)
    image = environment.build_image(profile, sha)
    rows = [mutation.mutate_task(d, clone, sha, image, ns.limit) for d in _task_dirs(ns)]
    for r in rows:
        log(f"[{r['task']}] mutation score {r['score']} "
            f"({r['killed']}/{r['mutants_valid']} killed)")
    write_json(Path(ns.evidence) / "mutation.json", {"tasks": rows})
    return 0


def cmd_variation(ns: argparse.Namespace) -> int:
    res = variation.analyse(_task_dirs(ns))
    write_json(Path(ns.evidence) / "variation.json", res)
    log(f"variation gate: {'PASS' if res['all_distinct'] else 'FAIL'} max={res['max']}")
    return 0 if res["all_distinct"] else 1


def cmd_report(ns: argparse.Namespace) -> int:
    path = report.write(Path(ns.evidence), Path(ns.tasks))
    log(f"wrote {path}")
    return 0


def cmd_determinism(ns: argparse.Namespace) -> int:
    digests = []
    for i in range(2):
        with tempfile.TemporaryDirectory() as tmp:
            sub = argparse.Namespace(**{**vars(ns), "out": f"{tmp}/tasks",
                                        "evidence": f"{tmp}/ev", "rebuild": False})
            cmd_generate(sub)
            digests.append({d.name: tree_digest(d) for d in sorted(Path(sub.out).iterdir())})
    same = digests[0] == digests[1]
    write_json(Path(ns.evidence) / "determinism.json",
               {"identical": same, "run1": digests[0], "run2": digests[1]})
    log(f"determinism: {'IDENTICAL' if same else 'DIFFERENT'}")
    return 0 if same else 1


def cmd_inventory(ns: argparse.Namespace) -> int:
    profile, clone, _ref, sha = _ctx(ns)
    with tempfile.TemporaryDirectory() as tmp:
        wt = repo.fresh_worktree(clone, sha, Path(tmp) / "wt")
        inv = analyzer.inventory(wt, profile)
    write_json(Path(ns.evidence) / "inventory.json", inv)
    for name, item in inv.items():
        print(f"{name}({', '.join(item['bases'])}): {len(item['methods'])} methods, "
              f"init kwargs: {', '.join(item['init_kwargs'][:8])}")
    return 0


def cmd_draft(ns: argparse.Namespace) -> int:
    profile, clone, _ref, sha = _ctx(ns)
    with tempfile.TemporaryDirectory() as tmp:
        wt = repo.fresh_worktree(clone, sha, Path(tmp) / "wt")
        inv = analyzer.inventory(wt, profile)
    bps = blueprints.load(Path(ns.blueprints) / profile.key)
    prompt = draft.build_prompt(profile.name, inv, bps[0].path,
                                sorted({b.meta["category"] for b in bps}), ns.hint)
    if ns.dry_run:
        print(prompt)
        return 0
    answer = draft.call_model(prompt, ns.model)
    dest = draft.write_draft(answer, ROOT / "drafts" / profile.key)
    log(f"draft written to {dest}; gate it with: python -m taskfactory generate "
        f"--blueprints drafts --only {dest.name} --out draft_tasks")
    return 0


def cmd_all(ns: argparse.Namespace) -> int:
    if Path(ns.out).exists() and not ns.only:
        shutil.rmtree(ns.out)
    rc = cmd_generate(ns)
    if not Path(ns.out).exists():
        return rc
    ns.tasks = ns.out
    rc |= cmd_variation(ns)
    rc |= cmd_validate(ns)
    if not ns.skip_mutation:
        rc |= cmd_mutate(ns)
    cmd_report(ns)
    return rc


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="taskfactory", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", default="click")
    ap.add_argument("--ref", default=None, help="tag, branch or commit (default: profile)")
    ap.add_argument("--cache", default=str(ROOT / ".cache"))
    ap.add_argument("--blueprints", default=str(ROOT / "blueprints"))
    ap.add_argument("--out", default=str(ROOT / "tasks"))
    ap.add_argument("--tasks", default=str(ROOT / "tasks"))
    ap.add_argument("--evidence", default=str(ROOT / "evidence"))
    ap.add_argument("--only", nargs="*", help="restrict to these blueprint ids")
    ap.add_argument("--limit", type=int, default=40, help="max mutants per task")
    ap.add_argument("--rebuild", action="store_true", help="rebuild environment image")
    ap.add_argument("--skip-mutation", action="store_true")
    ap.add_argument("--hint", help="draft: optional feature idea for the model")
    ap.add_argument("--model", default="claude-sonnet-4-5", help="draft: model id")
    ap.add_argument("--dry-run", action="store_true", help="draft: print prompt only")
    ap.add_argument("command", choices=["all", "generate", "validate", "mutate", "variation",
                                        "report", "determinism", "inventory", "draft"])
    ns = ap.parse_args(argv)
    handler = globals()[f"cmd_{ns.command}"]
    return handler(ns)


if __name__ == "__main__":
    sys.exit(main())
