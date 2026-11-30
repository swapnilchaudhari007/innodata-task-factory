# Feature: mutually exclusive options (`conflicts_with`)

The repository at `/app` is the **Click** command-line toolkit (Python). CLI authors
often need options that cannot be combined (`--json` vs `--yaml`). Add first-class
support through a new `conflicts_with` argument on `click.Option`.

## API

- `click.Option(..., conflicts_with=...)` (and therefore `@click.option(...)`)
  accepts a sequence of **parameter names** (the Python identifier, e.g. `"as_yaml"`,
  not the flag string). A single string is treated as a one-element sequence.
- The value is stored on the option as the attribute `conflicts_with`, always a
  `tuple` of strings; the default is the empty tuple `()`.

## Behaviour

- A parameter counts as **explicitly supplied** only when its value source
  (`ctx.get_parameter_source(name)`) is `ParameterSource.COMMANDLINE` or
  `ParameterSource.ENVIRONMENT`. Defaults, `default_map` values and prompts never
  trigger a conflict.
- After all parameters of a command have been parsed and processed, and before the
  command callback runs, check the command's parameters **in declaration order**
  (the order of `command.get_params(ctx)`). For the first option that is explicitly
  supplied and has a non-empty `conflicts_with`, check its listed names **in the
  order given**; the first listed parameter that is also explicitly supplied causes a
  `click.UsageError` with the message

  `"{a} cannot be used together with {b}."`

  where `{a}` and `{b}` are `param.get_error_hint(ctx)` of the declaring option and
  of the conflicting parameter respectively. Example output:
  `Error: '--json' cannot be used together with '--yaml'.` (exit code 2).
- The order of the flags on the command line does not matter; the message is always
  built from the declaring option's point of view.
- The conflicting parameter may be an argument (for an optional argument `path` the
  hint is `'[PATH]'`).
- Names that do not match any parameter of the command, and a name that refers to the
  declaring option itself, are ignored.
- The check is skipped when `ctx.resilient_parsing` is true (shell completion).
- It must work for commands inside groups as well.

Do not change any existing behaviour; all existing tests must keep passing.
