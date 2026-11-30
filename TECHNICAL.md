# Technical explanation

## 1. Goal and constraints

Build a *factory*, not five hand-made tasks: given a supported repository and a
starting commit, the pipeline must repeatably emit realistic **feature** tasks
(no bug fixes, never starting from a modified repository) as Harbor 0.25
packages whose validation matrix is nop = 0.0 and oracle = 1.0.

## 2. Architecture

```
            blueprints/<repo>/<id>/                    repo profile (profiles.py)
   (instruction.md, reference.patch, tests, meta)   (image, install, test runner)
                       │                                       │
                       ▼                                       ▼
 ┌──────────┐   ┌──────────────┐   ┌──────────────┐   ┌──────────────────────┐
 │ resolve  │──▶│ environment  │──▶│ baseline gate│──▶│ per blueprint:       │
 │ ref→sha  │   │ image build  │   │ full suite   │   │  novelty check (AST/ │
 └──────────┘   │ (Dockerfile  │   │ must be green│   │  markers)            │
                │  = task env) │   └──────────────┘   │  rebase patch (apply │
                └──────────────┘                      │  → 3-way)            │
                                                      │  suite BEFORE / AFTER│
                                                      │  in container        │
                                                      │  derive F2P / P2P    │
                                                      │  reject on regression│
                                                      │  write Harbor package│
                                                      └─────────┬────────────┘
                                                                ▼
       variation gate ◀── tasks/ ──▶ Harbor nop/oracle ──▶ mutation testing ──▶ report
```

Everything runs in Docker with `--network none` for test execution, so tasks
never depend on external network access or credentials.

### 2.1 Blueprints (the only human/LLM-authored input)

A blueprint is ~4 small files. It captures what can't be derived mechanically —
*what feature is worth asking for and how to judge it*:

- `blueprint.toml` — id, title, behaviour category, extension point, novelty
  markers (`must_not_exist`), difficulty.
- `instruction.md` — the full requirement document; the only thing the agent sees.
  Written as a precise contract (public API, rules, exact error messages), so the
  hidden tests are fair and an agent never has to guess.
- `reference.patch` — reference implementation touching source files only.
- `tests/test_feature_*.py` — hidden tests.

Everything else is derived. In particular the factory never trusts the blueprint's
claims: it runs them.

### 2.2 Derived artefacts and quality gates

| Step | Automation | Rejects when |
|---|---|---|
| Starting commit | `git rev-parse <ref>^{commit}`, full 40-char hash in `task.toml` → `metadata.base_commit` | ref cannot be resolved |
| Environment | `environment/Dockerfile` rendered from the profile: official `python:3.12-slim`, shallow fetch of exactly `base_commit`, asserted with `git rev-parse`, `pip install -e . pytest==9.2.0` | — |
| Baseline | full existing suite executed in that image | any existing test fails |
| Novelty | AST/regex scan of upstream source for the blueprint's markers | feature already exists upstream |
| Patch rebasing | `git apply`, then `git apply --3way` into a clean export of the commit; regenerated `solution.patch` excludes tests | patch does not apply / empty |
| F2P / P2P | suite run twice in the image (base + hidden tests, then + reference). F2P = hidden tests failing before and passing after. P2P = every test passing in both runs (≈2,434 per task) | no F2P; reference breaks any existing test; reference fails one of its own tests |
| Touched symbols | changed lines mapped onto enclosing classes/functions via `ast` | — |
| Variation | pairwise metrics (below) | any pair not distinct |
| Validity | `harbor run -a nop` and `-a oracle` for every package | nop ≠ 0.0 or oracle ≠ 1.0 |
| Test strength | mutation testing of the reference solution | reported; survivors reviewed |

A hidden test that already passes at the base commit (e.g. `test_no_groups_output_unchanged`,
which guards that commands without groups render byte-for-byte as before) is not
discarded: it is classified automatically into P2P, where it protects against agents
that break existing behaviour.

### 2.3 Verifier

`tests/test.sh` copies the hidden tests into `/app/tests`, then `grade.py` runs
the whole suite **once** in-process with a tiny pytest plugin that records the
outcome of every node id. Grading follows the rule from the participant guide:

- any P2P test failed/errored/disappeared → **0.0**
  (a test skipped by the host platform is not a failure)
- else reward = passing F2P / total F2P

It writes `/logs/verifier/reward.txt` and a `grading_report.json` with failing ids.
The same `grade.py` is used by the factory to derive F2P/P2P, so classification and
grading can never disagree.

Verifier mode is `shared`: the verifier must test the agent's edited working tree
(SWE-bench style). Hidden tests live only in `tests/`, which Harbor copies into the
container at verification time, so they are not visible to the agent.

## 3. Task variation strategy

The five blueprints were chosen to hit **different extension points and different
kinds of reasoning**, not different wording:

| Task | Behaviour category | What makes it different |
|---|---|---|
| duration | new param type | a small grammar/parser with ordering rules and numeric bounds |
| conflicts | cross-parameter validation | reasoning about parameter *sources* (CLI/env vs default/default_map) after parsing |
| aliases | command dispatch | name resolution across `get_command`/`resolve_command`, canonical names in sub-contexts, registration invariants, help rendering |
| response_files | argv pre-processing | file I/O, recursion with cycle detection, path resolution relative to the including file, `--` termination |
| help_groups | help rendering | output layout, ordering and backwards-compatible rendering |

The variation gate measures, for every pair: same category (must differ),
Jaccard overlap of touched symbols (ignoring shared constructor plumbing), Jaccard
overlap of added code lines, and bag-of-words cosine similarity of instructions.
Measured maxima: symbols 0.33, code 0.04, instructions 0.37 (gate: 0.5 / 0.3 / 0.85).

## 4. Validation evidence

See `evidence/VALIDATION_REPORT.md` (generated) and the raw JSON next to it:

- `generation.json` — baseline result, per-blueprint F2P/P2P, touched symbols, timings
- `validation.json` + `harbor/` — exact Harbor commands, rewards and trial logs
- `mutation.json` — every mutant with its status; `MUTANT_REVIEW.md` — manual review
- `variation.json` — pairwise matrix
- `determinism.json` — content hashes of two independent runs (identical)

### Mutation testing

Mutants are generated from the lines the reference solution *adds*: comparison
and boolean operator flips, `not` removal, `is`/`in` negation, `True`/`False`
flips, constant tweaks, `continue`→`pass`, and statement deletion. Each mutant is
compiled (non-compiling mutants are discarded) and the hidden tests are run in
the task image. 121 of 128 valid mutants are killed (94.5%). The 7 survivors are
equivalent mutants (documented in `MUTANT_REVIEW.md`).

Mutation testing changed the tests: the first run scored 89.8% and exposed three
real gaps (single-character strings hiding the "string → 1-tuple" rule, an untested
self-reference guard, and `--` handling hidden by Click's parser). The tests and
one instruction were strengthened, which is exactly the loop the factory is built
to support.

### Manual fixes

None to generated outputs. All changes were made to blueprints (inputs) and the
packages were regenerated by the pipeline.

## 5. Assumptions and decisions

- **Repository**: Click — mature, fast suite (~5 s), rich extension points.
  Commit = latest release tag `8.5.1` at build time.
- **Base image** `python:3.12-slim` (Click requires ≥ 3.11); `less` is installed because
  Click's pager tests need it — without it 24 existing tests fail and the baseline gate
  refuses the commit.
- **Pinned test runner** `pytest==9.2.0` for reproducibility; `-p no:randomly` and
  `-p no:cacheprovider` keep runs deterministic and side-effect free.
- **Instructions are contracts**: exact messages and ordering rules are stated, so a
  correct but differently-worded implementation is never penalised by hidden tests
  for something the instruction did not ask for.
- **Determinism**: no timestamps or random ids in packages; JSON sorted; two runs are
  byte-identical.
- **Reused components**: Harbor (packaging/execution), pytest, git. No third-party
  Python dependency in the factory.
- **Local sandbox note**: the build machine had no access to Docker Hub, so validation
  used a locally built image with the same tag; the committed Dockerfiles reference the
  official image and need no change.

## 6. Extending the factory

- *New feature*: add a blueprint directory and run `generate --only <id>`; every gate
  runs automatically.
- *New commit*: `--ref <tag-or-sha>`; reference patches are rebased with a 3-way merge
  and any blueprint that no longer applies is rejected with a reason.
- *New repository*: add a `RepoProfile` (image, install command, test runner); the
  pipeline is language-agnostic except for `grade.py`, which is runner-specific.
- *New ideas at scale*: `taskfactory draft` (experimental) shows an LLM the AST
  inventory plus a complete example blueprint and writes a candidate to `drafts/`;
  candidates only become tasks if they pass the same gates.
