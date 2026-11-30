"""Render evidence/*.json into a human-readable VALIDATION_REPORT.md."""

from __future__ import annotations

import json
import tomllib
from pathlib import Path


def _load(p: Path) -> dict | None:
    return json.loads(p.read_text()) if p.exists() else None


def write(evidence: Path, tasks: Path) -> Path:
    gen = _load(evidence / "generation.json")
    val = _load(evidence / "validation.json")
    mut = _load(evidence / "mutation.json")
    var = _load(evidence / "variation.json")
    det = _load(evidence / "determinism.json")

    out = ["# Validation report", ""]
    if gen:
        out += [
            f"- Repository: **{gen['repo']}**",
            f"- Starting commit: `{gen['base_commit']}` ({gen['base_ref']})",
            f"- Baseline suite at starting commit: {gen['baseline_passed']} passed, "
            f"{gen['baseline_failed']} failed",
            f"- Blueprints accepted: **{gen['accepted']}**, rejected: {gen['rejected']}",
            f"- Generation time: {gen['seconds']} s",
            "",
        ]

    out += ["## Tasks", "",
            "| Task | Category | Extension point | F2P | P2P | Added lines |",
            "|---|---|---|---|---|---|"]
    for d in sorted(p for p in tasks.resolve().iterdir() if (p / "task.toml").exists()):
        m = tomllib.loads((d / "task.toml").read_text())["metadata"]
        added = sum(1 for line in (d / "solution" / "solution.patch").read_text().splitlines()
                    if line.startswith("+") and not line.startswith("+++"))
        out.append(f"| `{d.name}` | {m['category']} | `{m['extension_point']}` | "
                   f"{m['fail_to_pass_count']} | {m['pass_to_pass_count']} | {added} |")
    out.append("")

    if val:
        out += ["## Harbor validation matrix", "",
                "| Task | nop reward (expect 0.0) | oracle reward (expect 1.0) | "
                "nop F2P passed | oracle F2P passed | P2P failures (nop/oracle) | Result |",
                "|---|---|---|---|---|---|---|"]
        for r in val["tasks"]:
            n, o = r["nop"], r["oracle"]
            out.append(
                f"| `{r['task']}` | {n['reward']} | {o['reward']} | "
                f"{n['f2p_passed']}/{n['f2p_total']} | {o['f2p_passed']}/{o['f2p_total']} | "
                f"{n['p2p_failed']}/{o['p2p_failed']} | {'PASS' if r['valid'] else 'FAIL'} |"
            )
        out += ["", f"All tasks valid: **{val['all_valid']}**", ""]

    if mut:
        out += ["## Mutation testing", "",
                "Deliberately broken versions of each reference solution; a mutant is "
                "*killed* when at least one hidden feature test fails.", "",
                "| Task | Mutants (valid) | Killed | Survived | Score |",
                "|---|---|---|---|---|"]
        for r in mut["tasks"]:
            out.append(f"| `{r['task']}` | {r['mutants_total']} ({r['mutants_valid']}) | "
                       f"{r['killed']} | {r['survived']} | {r['score']} |")
        total_v = sum(r["mutants_valid"] for r in mut["tasks"])
        total_k = sum(r["killed"] for r in mut["tasks"])
        if total_v:
            out += ["", f"Overall mutation score: **{total_k}/{total_v} = "
                    f"{total_k / total_v:.1%}**", ""]
        surv = [(r["task"], s) for r in mut["tasks"] for s in r["survivors"]]
        if surv:
            out += ["### Surviving mutants", "",
                    "Each survivor is reviewed in [MUTANT_REVIEW.md](MUTANT_REVIEW.md).", ""]
            for task, s in surv:
                out.append(f"- `{task}` {s['file']}:{s['line']} `{s['op']}`: "
                           f"`{s['original'].strip()}` -> `{s['mutated'].strip()}`")
            out.append("")

    if var:
        out += ["## Variation analysis", "",
                f"Gate thresholds: {var['thresholds']}", "",
                "| Pair | Same category | Symbol overlap | Code overlap | Instruction similarity | Distinct |",
                "|---|---|---|---|---|---|"]
        for p in var["pairs"]:
            out.append(f"| {p['a']} / {p['b']} | {p['same_category']} | {p['symbols']} | "
                       f"{p['code']} | {p['instruction']} | {p['distinct']} |")
        out += ["", f"All pairs distinct: **{var['all_distinct']}**", ""]

    if det:
        out += ["## Repeatability", "",
                f"Two independent generation runs produced byte-identical task packages: "
                f"**{det['identical']}**", ""]

    for rb in sorted(evidence.glob("rebase_*")):
        g, v = _load(rb / "generation.json"), _load(rb / "validation.json")
        if not (g and v):
            continue
        out += [f"## Re-targeting to another commit: {g['base_ref']}", "",
                f"The same blueprints were generated against `{g['base_commit']}` "
                f"({g['base_ref']}); baseline {g['baseline_passed']} passed / "
                f"{g['baseline_failed']} failed.", "",
                "| Task | Patch applied with | F2P | P2P | nop | oracle | Result |",
                "|---|---|---|---|---|---|---|"]
        vals = {r["task"]: r for r in v["tasks"]}
        for t in g["tasks"]:
            name = (t["task_dir"] or "").rsplit("/", 1)[-1]
            r = vals.get(name, {})
            out.append(f"| `{name or t['blueprint']}` | `{t['stats'].get('reference_applied_with')}` | "
                       f"{t['stats'].get('f2p')} | {t['stats'].get('p2p')} | "
                       f"{r.get('nop', {}).get('reward')} | {r.get('oracle', {}).get('reward')} | "
                       f"{'PASS' if r.get('valid') else 'FAIL'} |")
        out.append("")

    path = evidence / "VALIDATION_REPORT.md"
    path.write_text("\n".join(out) + "\n")
    return path
