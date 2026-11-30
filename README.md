# Coding Task Factory — Innodata AI Hackathon 2026 (Track 1)

An automated pipeline that reads a real open-source repository at a pinned
commit and produces **validated, Harbor 0.25 feature-development task
packages** for evaluating AI coding agents.

Starter repository: **[pallets/click](https://github.com/pallets/click)** at tag
`8.5.1`, commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`.

| Result | Value |
|---|---|
| Distinct tasks generated | **5** (5 different extension points / behaviour categories) |
| Harbor validation matrix | **5/5 valid** — every `nop` = 0.0, every `oracle` = 1.0 |
| Regression tests per task (pass_to_pass) | ~2,434 (the full Click suite) |
| Hidden feature tests (fail_to_pass) | 91 in total |
| Mutation score of the hidden tests | **121/128 = 94.5%** (all 7 survivors reviewed: equivalent) |
| Repeatability | two independent runs → byte-identical task packages |
| Re-targeting | same blueprints rebuilt on release `8.5.0` (2 via 3-way merge) → 5/5 valid |
| End-to-end runtime | ≈ 6 min on a 2-core machine (generate ≈ 1 min) |

Full evidence: [`evidence/VALIDATION_REPORT.md`](evidence/VALIDATION_REPORT.md).
Design write-up: [`TECHNICAL.md`](TECHNICAL.md).

## The five tasks

| Task | What the agent must build | Extension point |
|---|---|---|
| [`click-duration`](tasks/click-duration) | `click.Duration` param type: `1h30m`, `500ms`, `1.5h` → `timedelta`, ordered units, inclusive bounds | `ParamType` (value conversion) |
| [`click-conflicts`](tasks/click-conflicts) | `Option(conflicts_with=[...])`: mutually exclusive options, only explicit sources conflict | `Command.parse_args` (cross-parameter validation) |
| [`click-aliases`](tasks/click-aliases) | Subcommand aliases: dispatch, canonical names, help listing, registration conflicts | `Group` (command dispatch) |
| [`click-response-files`](tasks/click-response-files) | `@args.txt` response files: comments, nesting relative to file, cycle detection, `--` | argv pre-processing |
| [`click-help-groups`](tasks/click-help-groups) | `Option(help_group=...)`: titled help sections in declaration order | `format_options` (help rendering) |

Each task directory is a standard Harbor package:

```
tasks/click-duration/
├── instruction.md            # the only file the coding agent sees
├── task.toml                 # Harbor config + metadata (repo, base_commit, licences, stats)
├── environment/Dockerfile    # python:3.12-slim + click checked out at base_commit
├── solution/solve.sh         # applies solution.patch
├── solution/solution.patch   # reference implementation (source files only)
└── tests/
    ├── test.sh               # verifier entry point -> /logs/verifier/reward.txt
    ├── grade.py              # runs the suite once, SWE-bench style grading
    ├── feature/test_feature_duration.py   # hidden feature tests
    ├── fail_to_pass.json     # computed automatically
    └── pass_to_pass.json     # computed automatically
```

Reward: any `pass_to_pass` test fails → 0.0; otherwise
passing `fail_to_pass` / total `fail_to_pass` (1.0 when all pass).

## Quick start

Requirements: Linux or macOS, Docker running, Git, Python ≥ 3.11.

```bash
git clone https://github.com/Swapnilchaudhari007/innodata-task-factory.git
cd innodata-task-factory
pip install "harbor==0.25.*"          # the factory itself only needs the stdlib

# Everything: generate -> variation gate -> Harbor nop/oracle -> mutation -> report
python -m taskfactory all --repo click --ref 8.5.1
```

Individual stages:

```bash
python -m taskfactory generate   --ref 8.5.1           # build task packages into tasks/
python -m taskfactory variation                         # pairwise distinctness gate
python -m taskfactory validate                          # harbor nop + oracle for every task
python -m taskfactory mutate                            # mutation testing of hidden tests
python -m taskfactory report                            # evidence/VALIDATION_REPORT.md
python -m taskfactory determinism --ref 8.5.1           # generate twice, compare hashes
python -m taskfactory inventory                         # extension-point inventory
python -m taskfactory generate --only duration aliases  # subset
```

Validate any single package directly with Harbor:

```bash
harbor run -p tasks/click-duration -a nop    -k 1 -o out/nop    --no-delete -y   # reward 0.0
harbor run -p tasks/click-duration -a oracle -k 1 -o out/oracle --no-delete -y   # reward 1.0
```

## How it works (one paragraph)

The factory takes compact **feature blueprints** (`blueprints/click/*`: metadata,
requirement document, reference patch, hidden tests) and does everything else
automatically: resolves the starting commit, builds the Docker environment and
checks that the whole existing suite is green, verifies the feature does not exist
upstream, rebases the reference implementation onto the chosen commit (`git apply`
→ 3-way fallback), runs the suite before/after inside the task image to **derive**
`fail_to_pass` and `pass_to_pass`, rejects blueprints that break existing tests or
fail their own tests, writes the Harbor package, runs Harbor's `nop`/`oracle`
matrix, mutation-tests the hidden tests, and checks pairwise variation. See
[`TECHNICAL.md`](TECHNICAL.md).

## Repository layout

```
taskfactory/          pipeline (Python stdlib only)
  cli.py              commands
  profiles.py         per-repository settings (language, image, install, test runner)
  repo.py             clone / worktrees / patch rebasing
  analyzer.py         AST inventory, novelty check, touched-symbol extraction
  blueprints.py       blueprint loader + schema checks
  environment.py      Dockerfile rendering, in-container suite execution
  builder.py          f2p/p2p derivation, quality gates, package writer
  validate.py         Harbor nop/oracle matrix
  mutation.py         mutant generation + in-container execution
  variation.py        pairwise distinctness metrics + gate
  report.py           evidence/VALIDATION_REPORT.md
  draft.py            EXPERIMENTAL LLM blueprint drafting (not used for the samples)
  templates/          Dockerfile, solve.sh, test.sh, grade.py
blueprints/click/     5 feature blueprints
tasks/                generated sample task packages (base commit cf19179e…)
evidence/             generation / validation / mutation / variation / determinism JSON,
                      Harbor trial logs, VALIDATION_REPORT.md, MUTANT_REVIEW.md
docs/                 solution deck (PDF) and demo video
```

## Tools and models declared

- Pipeline: Python 3.13 standard library, Git, Docker, Harbor 0.25.0.
- No model is called when generating the sample tasks — generation is deterministic.
- The blueprints (feature design, reference implementations, tests and
  instructions) were authored with the help of an AI coding assistant
  (Anthropic Claude) and reviewed; their correctness is established by the
  automated gates above, not by trust.
- `taskfactory draft` (experimental) can call the Anthropic Messages API to propose
  new blueprints; drafts must pass the same gates before becoming tasks.

## Licence

Pipeline code: MIT (see `LICENSE`). Generated task content derived from Click is
distributed under Click's BSD-3-Clause licence (recorded in each `task.toml`).
