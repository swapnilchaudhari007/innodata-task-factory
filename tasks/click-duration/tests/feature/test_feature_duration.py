from datetime import timedelta

import pytest

import click
from click.testing import CliRunner


def _cmd(**kwargs):
    @click.command()
    @click.option("--wait", type=click.Duration(**kwargs))
    def cli(wait):
        click.echo(repr(wait))

    return cli


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("90", timedelta(seconds=90)),
        ("90s", timedelta(seconds=90)),
        ("2.5", timedelta(seconds=2.5)),
        ("1h30m", timedelta(hours=1, minutes=30)),
        ("1.5h", timedelta(minutes=90)),
        ("2d", timedelta(days=2)),
        ("1w2d", timedelta(weeks=1, days=2)),
        ("500ms", timedelta(milliseconds=500)),
        ("1m5s", timedelta(minutes=1, seconds=5)),
        ("1s250ms", timedelta(seconds=1, milliseconds=250)),
        ("1w1d1h1m1s1ms", timedelta(weeks=1, days=1, hours=1, minutes=1, seconds=1, milliseconds=1)),
    ],
)
def test_valid_durations(raw, expected):
    assert click.Duration().convert(raw, None, None) == expected


@pytest.mark.parametrize(
    "raw",
    ["", "abc", "10x", "1h 30m", "-5s", "30m1h", "1h1h", "h", "1.h", "5S", "1h30", ".5s"],
)
def test_invalid_durations(raw):
    with pytest.raises(click.BadParameter, match="is not a valid duration"):
        click.Duration().convert(raw, None, None)


def test_passthrough_and_numbers():
    d = timedelta(minutes=3)
    assert click.Duration().convert(d, None, None) is d
    assert click.Duration().convert(45, None, None) == timedelta(seconds=45)
    assert click.Duration().convert(1.5, None, None) == timedelta(seconds=1.5)


def test_cli_integration():
    result = CliRunner().invoke(_cmd(), ["--wait", "1h30m"])
    assert result.exit_code == 0, result.output
    assert result.output.strip() == repr(timedelta(hours=1, minutes=30))


def test_cli_invalid_message():
    result = CliRunner().invoke(_cmd(), ["--wait", "soon"])
    assert result.exit_code == 2
    assert "'soon' is not a valid duration." in result.output


def test_min_bound_inclusive_and_error():
    t = click.Duration(min=timedelta(seconds=10))
    assert t.convert("10s", None, None) == timedelta(seconds=10)
    with pytest.raises(click.BadParameter) as exc:
        t.convert("9s", None, None)
    assert exc.value.message == "'9s' is shorter than the minimum of 0:00:10."


def test_max_bound_inclusive_and_error():
    t = click.Duration(max=timedelta(hours=1))
    assert t.convert("60m", None, None) == timedelta(hours=1)
    result = CliRunner().invoke(_cmd(max=timedelta(hours=1)), ["--wait", "61m"])
    assert result.exit_code == 2
    assert "'61m' is longer than the maximum of 1:00:00." in result.output


def test_metavar_and_repr():
    @click.command()
    @click.option("--wait", type=click.Duration())
    def cli(wait):
        pass

    result = CliRunner().invoke(cli, ["--help"])
    assert "--wait DURATION" in result.output
    assert repr(click.Duration()) == "Duration"
    assert click.Duration.name == "duration"


def test_default_value_is_converted():
    @click.command()
    @click.option("--wait", type=click.Duration(), default="2m")
    def cli(wait):
        click.echo(wait.total_seconds())

    result = CliRunner().invoke(cli, [])
    assert result.output.strip() == "120.0"


def test_envvar_value():
    @click.command()
    @click.option("--wait", type=click.Duration(), envvar="WAIT")
    def cli(wait):
        click.echo(wait.total_seconds())

    result = CliRunner().invoke(cli, [], env={"WAIT": "1d"})
    assert result.output.strip() == "86400.0"
