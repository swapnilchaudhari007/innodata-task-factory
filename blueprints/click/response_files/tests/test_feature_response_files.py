import os

import pytest

import click
from click.testing import CliRunner


def make_cli(prefix="@"):
    @click.command(response_file_prefix=prefix)
    @click.option("--name", multiple=True)
    @click.option("--count", type=int, default=1)
    @click.argument("files", nargs=-1)
    def cli(name, count, files):
        click.echo(f"name={list(name)} count={count} files={list(files)}")

    return cli


@pytest.fixture(autouse=True)
def _in_tmp_dir(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)


def write(path, text):
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def test_default_is_disabled():
    assert click.Command("x").response_file_prefix is None


def test_empty_prefix_rejected():
    with pytest.raises(ValueError):
        click.Command("x", response_file_prefix="")


def test_disabled_leaves_token_untouched():
    runner = CliRunner()
    write("args.txt", "--count\n5\n")
    result = runner.invoke(make_cli(prefix=None), ["@args.txt"])
    assert result.output.strip() == "name=[] count=1 files=['@args.txt']"


def test_basic_expansion():
    runner = CliRunner()
    write("args.txt", "--count\n5\n--name\nAda Lovelace\n")
    result = runner.invoke(make_cli(), ["@args.txt", "a.py"])
    assert result.exit_code == 0, result.output
    assert result.output.strip() == "name=['Ada Lovelace'] count=5 files=['a.py']"


def test_comments_blank_lines_and_whitespace():
    runner = CliRunner()
    write("args.txt", "# a comment\n\n   --count   \n  7\n   # indented comment\n\n")
    result = runner.invoke(make_cli(), ["@args.txt"])
    assert result.output.strip() == "name=[] count=7 files=[]"


def test_position_is_preserved():
    runner = CliRunner()
    write("mid.txt", "b\nc\n")
    result = runner.invoke(make_cli(), ["a", "@mid.txt", "d"])
    assert result.output.strip() == "name=[] count=1 files=['a', 'b', 'c', 'd']"


def test_nested_relative_to_including_file():
    runner = CliRunner()
    os.mkdir("conf")
    write(os.path.join("conf", "outer.txt"), "--name\nouter\n@inner.txt\n")
    write(os.path.join("conf", "inner.txt"), "--count\n3\n")
    result = runner.invoke(make_cli(), ["@conf/outer.txt"])
    assert result.exit_code == 0, result.output
    assert result.output.strip() == "name=['outer'] count=3 files=[]"


def test_recursion_detected():
    runner = CliRunner()
    write("a.txt", "@b.txt\n")
    write("b.txt", "@a.txt\n")
    result = runner.invoke(make_cli(), ["@a.txt"])
    assert result.exit_code == 2
    assert "includes itself recursively" in result.output


def test_missing_file_is_usage_error():
    runner = CliRunner()
    result = runner.invoke(make_cli(), ["@missing.txt"])
    assert result.exit_code == 2
    assert "Error: Could not read response file 'missing.txt':" in result.output


def test_bare_prefix_not_expanded():
    runner = CliRunner()
    result = runner.invoke(make_cli(), ["@"])
    assert result.output.strip() == "name=[] count=1 files=['@']"


def test_double_dash_stops_expansion():
    runner = CliRunner()
    write("args.txt", "x\n")
    result = runner.invoke(make_cli(), ["@args.txt", "--", "@args.txt"])
    assert result.exit_code == 0, result.output
    assert result.output.strip() == "name=[] count=1 files=['x', '@args.txt']"


def test_custom_prefix():
    runner = CliRunner()
    write("args.txt", "--count\n9\n")
    result = runner.invoke(make_cli(prefix="+"), ["+args.txt", "@args.txt"])
    assert result.output.strip() == "name=[] count=9 files=['@args.txt']"


def test_expand_response_files_method():
    runner = CliRunner()
    cli = make_cli()
    write("args.txt", "one\ntwo\n")
    ctx = click.Context(cli)
    assert cli.expand_response_files(ctx, ["zero", "@args.txt"]) == ["zero", "one", "two"]


def test_group_expands_subcommand_args():
    @click.group(response_file_prefix="@")
    def grp():
        pass

    @grp.command()
    @click.option("--level", type=int)
    def run(level):
        click.echo(f"level={level}")

    runner = CliRunner()
    write("cmd.txt", "run\n--level\n4\n")
    result = runner.invoke(grp, ["@cmd.txt"])
    assert result.exit_code == 0, result.output
    assert result.output.strip() == "level=4"


def test_expand_method_disabled_returns_copy():
    cli = make_cli(prefix=None)
    args = ["@args.txt", "x"]
    result = cli.expand_response_files(click.Context(cli), args)
    assert result == args
    assert result is not args


def test_expand_method_keeps_double_dash_token():
    cli = make_cli()
    write("args.txt", "one\n--\n@args.txt\n")
    ctx = click.Context(cli)
    assert cli.expand_response_files(ctx, ["@args.txt", "@args.txt"]) == [
        "one", "--", "@args.txt", "@args.txt"
    ]
