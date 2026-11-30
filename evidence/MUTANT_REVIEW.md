# Manual review of surviving mutants

Every surviving mutant from `mutation.json` was inspected by hand. All survivors
are **equivalent mutants** (they do not change observable behaviour) or change
only text the instructions deliberately leave unspecified. None reveals a gap
in the hidden tests.

| Task | Mutant | Why it survives | Verdict |
|---|---|---|---|
| click-aliases | `_resolve_alias`: `return None` -> `pass` | A Python function without `return` already returns `None`. | Equivalent |
| click-aliases | `resolve_command`: `cmd is not None and cmd_name not in commands` -> `or` | When `cmd is None` the method has already raised `NoSuchCommand` (or, in resilient parsing, `_resolve_alias` finds nothing and the name is discarded). | Equivalent |
| click-conflicts | `if not names or param.name is None` -> `and` | With empty `names` the following loop body never runs, so skipping early is only an optimisation. | Equivalent |
| click-conflicts | `continue` -> `pass` (same guard) | Same reason: the loop over an empty tuple is a no-op. | Equivalent |
| click-duration | `get_metavar`: `return "DURATION"` -> `pass` | Click falls back to `type.name.upper()` which is also `DURATION`. The explicit override is kept for clarity. | Equivalent |
| click-response-files | ValueError message `must not be empty` -> `must be empty` | The instruction only requires a `ValueError`; the message wording is not part of the contract. | Unspecified text |
| click-response-files | `e.strerror or str(e)` -> `and` | For every `OSError` raised by `open()` `strerror` is set, so both produce the same reason text. | Equivalent |

## Mutants that were killed only after strengthening the tests

The first factory run reported a lower score. The survivors pointed at real test
gaps, which were fixed in the blueprints (and are now killed):

- `click-aliases`: `aliases = (aliases,)` deletion survived because the test used a
  one-character alias (`tuple("z") == ("z",)`). The test now uses `"zz"`.
- `click-conflicts`: the same single-character issue for `conflicts_with="b"`, and the
  `other is param` guard was untested. Added `test_self_reference_is_ignored` and the
  matching rule to the instruction.
- `click-response-files`: deleting `out.append("--")` and `return list(args)` survived
  because Click's parser hides the difference. Added direct tests of
  `Command.expand_response_files`.

Score moved from 115/128 (89.8%) to 121/128 (94.5%); the remaining 7 are the
equivalent mutants above.
