# Feature: subcommand aliases

The repository at `/app` is the **Click** command-line toolkit (Python). Add support
for alternative names (aliases) for subcommands, so that `cli ls` runs the same
command as `cli list`.

## API

- `click.Command(..., aliases=...)` accepts a sequence of strings (a single string is
  treated as a one-element sequence). Because the decorators forward keyword
  arguments, `@group.command(aliases=["ls", "l"])` must work too.
- Stored as attribute `aliases`, always a `tuple`; default `()`.

## Dispatch (`click.Group`)

- `Group.get_command(ctx, name)` returns the command registered under `name`; if there
  is none, it returns the registered command that lists `name` among its aliases,
  otherwise `None`.
- When a command is invoked through an alias, everything downstream sees the
  **canonical (registered) name**: `ctx.invoked_subcommand`, the sub-context's
  `info_name`, and therefore usage lines (`Usage: cli remove [OPTIONS] ITEM` when
  invoked as `cli rm --help`). `Group.resolve_command` must return the canonical name.
- Aliases work in chained groups (`chain=True`) too.
- Unknown names keep raising the existing "No such command" error.
- `Group.list_commands` keeps returning only canonical names (aliases are not listed
  separately and are not offered in shell completion).

## Help output

In the "Commands" section, a command with aliases is listed as
`name (alias1, alias2)` followed by its short help, e.g. `list (ls, l)  List all items.`
Commands without aliases are rendered exactly as before.

## Registration checks (`Group.add_command`)

Raise `ValueError` when registering a command under `name` if:

- one of its aliases equals `name` or appears twice in its own alias list — the message
  must contain the word `duplicated`;
- one of its aliases equals the name or an alias of another already-registered
  command — the message must contain the word `conflicts`;
- `name` equals an alias of another already-registered command — the message must
  contain the word `conflicts`.

Re-registering a command under the same name (replacing it) is allowed. Commands passed
to the `Group(commands=...)` constructor are not validated, but their aliases still work.

All existing tests must keep passing.
