import pytest

import click
from click.testing import CliRunner


def make_cli():
    @click.group()
    @click.pass_context
    def cli(ctx):
        pass

    @cli.command(aliases=["ls", "l"])
    @click.pass_context
    def list(ctx):
        """List all items."""
        click.echo(f"list invoked as {ctx.info_name}")

    @cli.command(aliases=["rm"])
    @click.argument("item")
    def remove(item):
        """Remove an item."""
        click.echo(f"removed {item}")

    @cli.command()
    def status():
        """Show status."""
        click.echo("status ok")

    return cli


def test_default_aliases_empty():
    assert click.Command("x").aliases == ()


def test_aliases_stored_as_tuple():
    cmd = click.Command("x", aliases=["a", "b"])
    assert cmd.aliases == ("a", "b")
    assert click.Command("y", aliases="zz").aliases == ("zz",)


@pytest.mark.parametrize("name", ["list", "ls", "l"])
def test_invoke_by_name_or_alias(name):
    result = CliRunner().invoke(make_cli(), [name])
    assert result.exit_code == 0, result.output
    assert result.output.strip() == "list invoked as list"


def test_alias_with_arguments():
    result = CliRunner().invoke(make_cli(), ["rm", "foo"])
    assert result.output.strip() == "removed foo"


def test_invoked_subcommand_is_canonical():
    seen = []

    @click.group()
    @click.pass_context
    def cli(ctx):
        seen.append(ctx.invoked_subcommand)

    @cli.command(aliases=["b"])
    def build():
        pass

    CliRunner().invoke(cli, ["b"])
    assert seen == ["build"]


def test_get_command_by_alias():
    cli = make_cli()
    ctx = click.Context(cli)
    assert cli.get_command(ctx, "ls") is cli.commands["list"]
    assert cli.get_command(ctx, "nope") is None


def test_list_commands_only_canonical():
    cli = make_cli()
    assert cli.list_commands(click.Context(cli)) == ["list", "remove", "status"]


def test_help_shows_aliases():
    result = CliRunner().invoke(make_cli(), ["--help"])
    lines = result.output.splitlines()
    assert any(line.strip().startswith("list (ls, l)") and "List all items." in line for line in lines)
    assert any(line.strip().startswith("remove (rm)") and "Remove an item." in line for line in lines)
    assert any(line.strip().startswith("status") and "(" not in line for line in lines)


def test_subcommand_usage_uses_canonical_name():
    result = CliRunner().invoke(make_cli(), ["rm", "--help"])
    assert "Usage: cli remove [OPTIONS] ITEM" in result.output


def test_unknown_command_still_errors():
    result = CliRunner().invoke(make_cli(), ["lst2"])
    assert result.exit_code == 2
    assert "No such command 'lst2'" in result.output


def test_alias_conflicts_with_existing_name():
    cli = make_cli()
    with pytest.raises(ValueError, match="conflicts"):
        cli.add_command(click.Command("other", aliases=["status"]))


def test_alias_conflicts_with_existing_alias():
    cli = make_cli()
    with pytest.raises(ValueError, match="conflicts"):
        cli.add_command(click.Command("other", aliases=["ls"]))


def test_name_conflicts_with_existing_alias():
    cli = make_cli()
    with pytest.raises(ValueError, match="conflicts"):
        cli.add_command(click.Command("rm"))


def test_alias_equal_to_own_name_or_duplicated():
    grp = click.Group()
    with pytest.raises(ValueError, match="duplicated"):
        grp.add_command(click.Command("go", aliases=["go"]))
    with pytest.raises(ValueError, match="duplicated"):
        grp.add_command(click.Command("run", aliases=["r", "r"]))


def test_reregistering_same_name_allowed():
    grp = click.Group()
    grp.add_command(click.Command("go", aliases=["g"]))
    grp.add_command(click.Command("go", aliases=["g"]))
    assert grp.get_command(click.Context(grp), "g") is grp.commands["go"]


def test_chained_group_aliases():
    @click.group(chain=True)
    def cli():
        pass

    @cli.command(aliases=["a"])
    def alpha():
        click.echo("alpha")

    @cli.command(aliases=["b"])
    def beta():
        click.echo("beta")

    result = CliRunner().invoke(cli, ["a", "b", "alpha"])
    assert result.output.split() == ["alpha", "beta", "alpha"]
