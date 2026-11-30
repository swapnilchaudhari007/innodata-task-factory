# Feature: grouped option sections in help output

The repository at `/app` is the **Click** command-line toolkit (Python). Commands with
many options produce one long "Options:" list. Let CLI authors organise options into
titled help sections.

## API

- `click.Option(..., help_group=None)` (and `@click.option(..., help_group="Output")`).
  Stored as attribute `help_group`; default `None`.
- A `help_group` that is an empty or whitespace-only string raises `ValueError`.

## Rendering (`Command.format_options`)

- Options without a `help_group` are listed in the default `Options` section exactly as
  today (this includes the automatic `--help` option).
- An option whose `help_group` equals the default section title `"Options"` is merged into
  the default section (there must be only one `Options:` heading).
- Every other group gets its own section, written with the standard
  `formatter.section(title)` (heading `"<title>:"`), **after** the default section.
- Sections appear in the order in which their group is first used by the command's
  parameters (declaration order); options inside a section keep declaration order.
- Hidden options are not shown; a group whose options are all hidden produces no section.
- Positional arguments are unaffected.
- For groups, the option sections still come before the `Commands:` section.
- A command that uses no groups must render byte-for-byte as before.
- Parsing behaviour does not change.

All existing tests must keep passing.
