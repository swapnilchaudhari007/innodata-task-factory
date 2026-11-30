# Feature: response files (`@args.txt`)

The repository at `/app` is the **Click** command-line toolkit (Python). Long
command lines are hard to manage, so many tools accept *response files*: an argument
such as `@args.txt` is replaced by the arguments stored in that file. Add opt-in
support for this to Click commands.

## API

- `click.Command(..., response_file_prefix=None)` (works through `@click.command(...)`
  and `@click.group(...)`). Stored as attribute `response_file_prefix`.
  `None` (the default) disables the feature. An empty string raises `ValueError`.
- New public method `Command.expand_response_files(ctx, args) -> list[str]` that returns
  the expanded argument list (a new list). With the feature disabled it returns a copy
  of `args` unchanged.
- `Command.parse_args` expands the arguments (when enabled) **before** any other
  processing, so groups expand the arguments meant for their subcommands as well.

## Expansion rules

1. A token is a reference only if it starts with the prefix **and** is longer than the
   prefix (a bare `@` is a normal argument). The rest of the token is the file path.
2. The file is read as UTF-8 text. Each line is stripped of surrounding whitespace;
   empty lines and lines starting with `#` are skipped; every remaining line is exactly
   one argument (spaces inside a line are kept: `Ada Lovelace` is one argument).
3. The file's arguments replace the reference at the same position.
4. Expansion is recursive: references inside a file are expanded too. A relative path
   inside a file is resolved relative to the **directory of that file**; relative paths
   given on the command line are resolved relative to the current working directory.
5. A file that (directly or indirectly) references itself raises `click.UsageError`
   whose message contains `includes itself recursively`.
6. A file that cannot be read raises `click.UsageError` with the message
   `"Could not read response file {path!r}: {reason}"` where `path` is the path as
   written after the prefix and `reason` is the OS error text. Exit code 2.
7. Once a token exactly equal to `--` has been produced (from the command line or from a
   file), no further tokens are expanded; they are passed through verbatim.
8. Only the configured prefix is recognised (with `response_file_prefix="+"`, `@x` is a
   normal argument).

All existing tests must keep passing.
