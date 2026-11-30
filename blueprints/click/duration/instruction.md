# Feature: `click.Duration` parameter type

The repository at `/app` is the **Click** command-line toolkit (Python). Add a new
parameter type, `click.Duration`, that converts human-friendly duration strings
into `datetime.timedelta` objects so CLI authors can write
`@click.option("--timeout", type=click.Duration())`.

## Public API

- Implement `Duration` in `src/click/types.py` as a subclass of `click.ParamType`
  and export it from the top-level package (`click.Duration`).
- Constructor: `Duration(min: timedelta | None = None, max: timedelta | None = None)`.
- Class attribute `name = "duration"`; `repr(click.Duration())` must be `"Duration"`.
- `get_metavar(...)` returns `"DURATION"`, so help shows `--timeout DURATION`.

## Conversion rules (`convert(value, param, ctx)`)

1. A `datetime.timedelta` value is returned unchanged (the same object).
2. An `int` or `float` (not `bool`) is interpreted as seconds.
3. A string that is a plain non-negative number (`"90"`, `"2.5"`) is seconds.
4. Otherwise the string must consist of one or more `<number><unit>` segments with
   **no separators or whitespace**, e.g. `1h30m`, `1w2d`, `1s250ms`, `1.5h`.
   - `<number>` is digits with an optional fractional part (`1`, `1.5`);
     forms like `.5` or `1.` are invalid. Signs are not allowed.
   - Units (case-sensitive): `w` weeks, `d` days, `h` hours, `m` minutes,
     `s` seconds, `ms` milliseconds.
   - Each unit may appear at most once, and units must appear from largest to
     smallest (`w, d, h, m, s, ms`). `30m1h` and `1h1h` are invalid.
   - A trailing number without a unit after other segments (`1h30`) is invalid.
5. Invalid input fails (via `self.fail`) with the message
   `"{value!r} is not a valid duration."` — e.g. `'soon' is not a valid duration.`
   The empty string is invalid.

## Bounds

After conversion, bounds are checked inclusively:

- below `min`: `"{value!r} is shorter than the minimum of {min}."`
- above `max`: `"{value!r} is longer than the maximum of {max}."`

`{value!r}` is the original input and `{min}`/`{max}` use `str(timedelta)`, e.g.
`'9s' is shorter than the minimum of 0:00:10.`

Defaults and environment-variable values must go through the same conversion.
Do not change the behaviour of any existing type. All existing tests must keep passing.
