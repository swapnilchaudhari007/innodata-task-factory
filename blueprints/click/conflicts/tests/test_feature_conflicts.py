import pytest

import click
from click.testing import CliRunner


def make_cli(**opt_kwargs):
    @click.command()
    @click.option("--json", "as_json", is_flag=True, conflicts_with=["as_yaml"], **opt_kwargs)
    @click.option("--yaml", "as_yaml", is_flag=True)
    @click.option("--verbose", is_flag=True)
    def cli(as_json, as_yaml, verbose):
        click.echo(f"json={as_json} yaml={as_yaml} verbose={verbose}")

    return cli


def test_attribute_defaults_to_empty_tuple():
    opt = click.Option(["--a"])
    assert opt.conflicts_with == ()


def test_attribute_is_tuple():
    opt = click.Option(["--a"], conflicts_with=["b", "c"])
    assert opt.conflicts_with == ("b", "c")


def test_string_is_single_name():
    opt = click.Option(["--a"], conflicts_with="other")
    assert opt.conflicts_with == ("other",)


def test_both_given_fails():
    result = CliRunner().invoke(make_cli(), ["--json", "--yaml"])
    assert result.exit_code == 2
    assert "Error: '--json' cannot be used together with '--yaml'." in result.output


def test_order_on_command_line_does_not_matter():
    result = CliRunner().invoke(make_cli(), ["--yaml", "--json"])
    assert result.exit_code == 2
    assert "'--json' cannot be used together with '--yaml'." in result.output


def test_one_side_ok():
    runner = CliRunner()
    assert runner.invoke(make_cli(), ["--json"]).output.strip() == "json=True yaml=False verbose=False"
    assert runner.invoke(make_cli(), ["--yaml", "--verbose"]).output.strip() == "json=False yaml=True verbose=True"
    assert runner.invoke(make_cli(), ["--json", "--verbose"]).exit_code == 0


def test_defaults_do_not_conflict():
    @click.command()
    @click.option("--mode", default="fast", conflicts_with=["level"])
    @click.option("--level", default=3, type=int)
    def cli(mode, level):
        click.echo(f"{mode} {level}")

    runner = CliRunner()
    assert runner.invoke(cli, []).output.strip() == "fast 3"
    assert runner.invoke(cli, ["--level", "5"]).output.strip() == "fast 5"
    assert runner.invoke(cli, ["--mode", "slow"]).output.strip() == "slow 3"
    assert runner.invoke(cli, ["--mode", "slow", "--level", "1"]).exit_code == 2


def test_default_map_does_not_count_as_explicit():
    @click.command(context_settings={"default_map": {"level": 9}})
    @click.option("--mode", conflicts_with=["level"])
    @click.option("--level", type=int)
    def cli(mode, level):
        click.echo(f"{mode} {level}")

    result = CliRunner().invoke(cli, ["--mode", "x"])
    assert result.exit_code == 0
    assert result.output.strip() == "x 9"


def test_environment_counts_as_explicit():
    @click.command()
    @click.option("--token", envvar="TOKEN", conflicts_with=["token_file"])
    @click.option("--token-file", "token_file")
    def cli(token, token_file):
        click.echo("ok")

    result = CliRunner().invoke(cli, ["--token-file", "t.txt"], env={"TOKEN": "abc"})
    assert result.exit_code == 2
    assert "'--token' cannot be used together with '--token-file'." in result.output


def test_conflict_with_argument():
    @click.command()
    @click.option("--stdin", is_flag=True, conflicts_with=["path"])
    @click.argument("path", required=False)
    def cli(stdin, path):
        click.echo("ok")

    runner = CliRunner()
    assert runner.invoke(cli, ["--stdin"]).exit_code == 0
    assert runner.invoke(cli, ["file.txt"]).exit_code == 0
    result = runner.invoke(cli, ["--stdin", "file.txt"])
    assert result.exit_code == 2
    assert "'--stdin' cannot be used together with '[PATH]'." in result.output


def test_unknown_names_are_ignored():
    @click.command()
    @click.option("--a", is_flag=True, conflicts_with=["does_not_exist"])
    def cli(a):
        click.echo("ok")

    result = CliRunner().invoke(cli, ["--a"])
    assert result.exit_code == 0
    assert result.output.strip() == "ok"


def test_first_declared_conflict_reported():
    @click.command()
    @click.option("--a", is_flag=True, conflicts_with=["c", "b"])
    @click.option("--b", is_flag=True)
    @click.option("--c", is_flag=True)
    def cli(a, b, c):
        pass

    result = CliRunner().invoke(cli, ["--a", "--b", "--c"])
    assert "'--a' cannot be used together with '--c'." in result.output


def test_callback_not_invoked_on_conflict():
    calls = []

    @click.command()
    @click.option("--a", is_flag=True, conflicts_with=["b"])
    @click.option("--b", is_flag=True)
    def cli(a, b):
        calls.append(1)

    CliRunner().invoke(cli, ["--a", "--b"])
    assert calls == []


def test_works_in_subcommand():
    @click.group()
    def grp():
        pass

    @grp.command()
    @click.option("--x", is_flag=True, conflicts_with=["y"])
    @click.option("--y", is_flag=True)
    def sub(x, y):
        click.echo("ran")

    runner = CliRunner()
    assert runner.invoke(grp, ["sub", "--x"]).output.strip() == "ran"
    result = runner.invoke(grp, ["sub", "--x", "--y"])
    assert result.exit_code == 2
    assert "'--x' cannot be used together with '--y'." in result.output


def test_self_reference_is_ignored():
    @click.command()
    @click.option("--a", is_flag=True, conflicts_with=["a", "b"])
    @click.option("--b", is_flag=True)
    def cli(a, b):
        click.echo("ok")

    runner = CliRunner()
    result = runner.invoke(cli, ["--a"])
    assert result.exit_code == 0, result.output
    assert result.output.strip() == "ok"
    assert "'--a' cannot be used together with '--b'." in runner.invoke(cli, ["--a", "--b"]).output
