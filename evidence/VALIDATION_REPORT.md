# Validation report

- Repository: **pallets/click**
- Starting commit: `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1` (8.5.1)
- Baseline suite at starting commit: 2434 passed, 0 failed
- Blueprints accepted: **5**, rejected: 0
- Generation time: 66.2 s

## Tasks

| Task | Category | Extension point | F2P | P2P | Added lines |
|---|---|---|---|---|---|
| `click-aliases` | command-dispatch | `click.core.Group (add_command / get_command / resolve_command / format_commands)` | 18 | 2434 | 72 |
| `click-conflicts` | cross-parameter-validation | `click.core.Command.parse_args / click.core.Option` | 15 | 2434 | 42 |
| `click-duration` | new-param-type | `click.types.ParamType` | 31 | 2434 | 115 |
| `click-help-groups` | help-rendering | `click.core.Command.format_options / click.core.Option` | 11 | 2435 | 35 |
| `click-response-files` | argv-preprocessing | `click.core.Command.parse_args` | 16 | 2434 | 73 |

## Harbor validation matrix

| Task | nop reward (expect 0.0) | oracle reward (expect 1.0) | nop F2P passed | oracle F2P passed | P2P failures (nop/oracle) | Result |
|---|---|---|---|---|---|---|
| `click-aliases` | 0.0 | 1.0 | 0/18 | 18/18 | 0/0 | PASS |
| `click-conflicts` | 0.0 | 1.0 | 0/15 | 15/15 | 0/0 | PASS |
| `click-duration` | 0.0 | 1.0 | 0/31 | 31/31 | 0/0 | PASS |
| `click-help-groups` | 0.0 | 1.0 | 0/11 | 11/11 | 0/0 | PASS |
| `click-response-files` | 0.0 | 1.0 | 0/16 | 16/16 | 0/0 | PASS |

All tasks valid: **True**

## Mutation testing

Deliberately broken versions of each reference solution; a mutant is *killed* when at least one hidden feature test fails.

| Task | Mutants (valid) | Killed | Survived | Score |
|---|---|---|---|---|
| `click-aliases` | 40 (30) | 28 | 2 | 0.9333 |
| `click-conflicts` | 27 (20) | 18 | 2 | 0.9 |
| `click-duration` | 40 (27) | 26 | 1 | 0.963 |
| `click-help-groups` | 19 (17) | 17 | 0 | 1.0 |
| `click-response-files` | 40 (34) | 32 | 2 | 0.9412 |

Overall mutation score: **121/128 = 94.5%**

### Surviving mutants

Each survivor is reviewed in [MUTANT_REVIEW.md](MUTANT_REVIEW.md).

- `click-aliases` src/click/core.py:1861 `delete-stmt`: `return None` -> `pass`
- `click-aliases` src/click/core.py:2176 `and->or`: `if cmd is not None and cmd_name not in self.commands:` -> `if cmd is not None or cmd_name not in self.commands:`
- `click-conflicts` src/click/core.py:1414 `or->and`: `if not names or param.name is None:` -> `if not names and param.name is None:`
- `click-conflicts` src/click/core.py:1415 `delete-stmt`: `continue` -> `pass`
- `click-duration` src/click/types.py:633 `delete-stmt`: `return "DURATION"` -> `pass`
- `click-response-files` src/click/core.py:1082 `drop-not`: `raise ValueError("'response_file_prefix' must not be empty.")` -> `raise ValueError("'response_file_prefix' must be empty.")`
- `click-response-files` src/click/core.py:1425 `or->and`: `path=path, reason=e.strerror or str(e)` -> `path=path, reason=e.strerror and str(e)`

## Variation analysis

Gate thresholds: {'code': 0.3, 'instruction': 0.85, 'symbols': 0.5}

| Pair | Same category | Symbol overlap | Code overlap | Instruction similarity | Distinct |
|---|---|---|---|---|---|
| click-aliases / click-conflicts | False | 0.0 | 0.0 | 0.338 | True |
| click-aliases / click-duration | False | 0.0 | 0.017 | 0.138 | True |
| click-aliases / click-help-groups | False | 0.0 | 0.014 | 0.278 | True |
| click-aliases / click-response-files | False | 0.0 | 0.011 | 0.286 | True |
| click-conflicts / click-duration | False | 0.0 | 0.0 | 0.246 | True |
| click-conflicts / click-help-groups | False | 0.0 | 0.02 | 0.374 | True |
| click-conflicts / click-response-files | False | 0.333 | 0.041 | 0.341 | True |
| click-duration / click-help-groups | False | 0.0 | 0.01 | 0.145 | True |
| click-duration / click-response-files | False | 0.0 | 0.008 | 0.193 | True |
| click-help-groups / click-response-files | False | 0.0 | 0.028 | 0.226 | True |

All pairs distinct: **True**

## Repeatability

Two independent generation runs produced byte-identical task packages: **True**

## Re-targeting to another commit: 8.5.0

The same blueprints were generated against `8b19813f2bfca99f1018a587a8cf54fc959f2e5d` (8.5.0); baseline 1991 passed / 0 failed.

| Task | Patch applied with | F2P | P2P | nop | oracle | Result |
|---|---|---|---|---|---|---|
| `click-aliases` | `apply --whitespace=nowarn` | 18 | 1991 | 0.0 | 1.0 | PASS |
| `click-conflicts` | `apply --3way --whitespace=nowarn` | 15 | 1991 | 0.0 | 1.0 | PASS |
| `click-duration` | `apply --whitespace=nowarn` | 31 | 1991 | 0.0 | 1.0 | PASS |
| `click-help-groups` | `apply --3way --whitespace=nowarn` | 11 | 1992 | 0.0 | 1.0 | PASS |
| `click-response-files` | `apply --whitespace=nowarn` | 16 | 1991 | 0.0 | 1.0 | PASS |

