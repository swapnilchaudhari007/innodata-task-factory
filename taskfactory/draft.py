"""EXPERIMENTAL: draft new blueprints with an LLM.

The submitted sample tasks were NOT produced by this module; they come from the
reviewed blueprints in ``blueprints/``. This module lets the factory keep
producing new candidates: it shows a model the repository's extension-point
inventory plus one complete example blueprint, asks for a new feature that
does not exist upstream, and writes the answer to ``drafts/<repo>/<id>/``.

A draft is only a candidate. It becomes a task only if it passes exactly the
same automated gates as every other blueprint (novelty markers, patch applies,
fail_to_pass non-empty, no regressions, Harbor nop/oracle, mutation, variation):

    python -m taskfactory draft --repo click --hint "a ByteSize param type"
    python -m taskfactory generate --repo click --blueprints drafts --out draft_tasks

Requires ANTHROPIC_API_KEY. Model: ``--model`` (default claude-sonnet-4-5).
``--dry-run`` prints the prompt without calling any API.
"""

from __future__ import annotations

import json
import os
import re
import urllib.request
from pathlib import Path

FILE_RE = re.compile(r"^=== FILE: (?P<name>[\w./-]+) ===\s*$", re.M)
ALLOWED = re.compile(r"^(blueprint\.toml|instruction\.md|reference\.patch|tests/test_feature_\w+\.py)$")


def build_prompt(profile_name: str, inventory: dict, example: Path, existing: list[str],
                 hint: str | None) -> str:
    ex = []
    for rel in ("blueprint.toml", "instruction.md", "reference.patch"):
        ex.append(f"=== FILE: {rel} ===\n{(example / rel).read_text()}")
    for t in sorted((example / "tests").glob("*.py")):
        ex.append(f"=== FILE: tests/{t.name} ===\n{t.read_text()}")
    inv = "\n".join(
        f"- {k}({', '.join(v['bases'])}): methods={v['methods'][:12]} init={v['init_kwargs'][:12]}"
        for k, v in inventory.items() if not k.startswith("_")
    )
    return f"""You design realistic feature-development tasks for the open-source repository {profile_name}.

Extension points found by static analysis:
{inv}

Existing task categories (your feature MUST use a different behaviour and category): {', '.join(existing)}
{f'Author hint: {hint}' if hint else ''}

Write ONE new feature that does not exist upstream. Requirements:
- realistic for the library's users; a new feature or behaviour change, never a bug fix
- precise instruction.md (public API, rules, exact error messages) so hidden tests are fair
- reference.patch: a unified git diff against the starting commit touching only source files
- tests/test_feature_<id>.py: pytest tests that fail before and pass after the patch
- blueprint.toml with keys id, title, category, extension_point, behaviour,
  touched_symbols, must_not_exist (strings that must not occur upstream), difficulty

Answer with the files only, each starting with a line `=== FILE: <name> ===`,
in the same format as this complete example:

{chr(10).join(ex)}
"""


def call_model(prompt: str, model: str) -> str:
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        raise SystemExit("ANTHROPIC_API_KEY is not set (use --dry-run to inspect the prompt)")
    body = json.dumps({
        "model": model,
        "max_tokens": 16000,
        "messages": [{"role": "user", "content": prompt}],
    }).encode()
    req = urllib.request.Request(
        "https://api.anthropic.com/v1/messages",
        data=body,
        headers={"x-api-key": key, "anthropic-version": "2023-06-01",
                 "content-type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=600) as resp:
        data = json.loads(resp.read())
    return "".join(b.get("text", "") for b in data.get("content", []))


def write_draft(answer: str, out_root: Path) -> Path:
    parts = FILE_RE.split(answer)
    files = {parts[i]: parts[i + 1].strip("\n") + "\n" for i in range(1, len(parts) - 1, 2)}
    bad = [n for n in files if not ALLOWED.match(n)]
    if bad or "blueprint.toml" not in files:
        raise ValueError(f"unexpected draft layout: {sorted(files)}")
    m = re.search(r'^id\s*=\s*"(\w+)"', files["blueprint.toml"], re.M)
    if not m:
        raise ValueError("draft blueprint.toml has no id")
    dest = out_root / m.group(1)
    for name, text in files.items():
        (dest / name).parent.mkdir(parents=True, exist_ok=True)
        (dest / name).write_text(text)
    return dest
