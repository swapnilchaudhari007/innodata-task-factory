import pytest

import click
from click.testing import CliRunner


def make_cli():
    @click.command()
    @click.option("--host", help="Server host.", help_group="Connection")
    @click.option("--verbose", is_flag=True, help="Be chatty.")
    @click.option("--format", help="Output format.", help_group="Output")
    @click.option("--port", type=int, help="Server port.", help_group="Connection")
    @click.option("--color", is_flag=True, help="Colorize.", help_group="Output")
    @click.option("--secret", hidden=True, help_group="Hidden only")
    @click.argument("target", required=False)
    def cli(host, verbose, format, port, color, secret, target):
        pass

    return cli


def help_text(cli):
    result = CliRunner().invoke(cli, ["--help"])
    assert result.exit_code == 0, result.output
    return result.output


def section(text, title):
    lines = text.splitlines()
    start = lines.index(f"{title}:")
    body = []
    for line in lines[start + 1 :]:
        if line and not line.startswith(" "):
            break
        if line.strip():
            body.append(line.strip().split()[0])
    return body


def test_default_none():
    assert click.Option(["--x"]).help_group is None
    assert click.Option(["--x"], help_group="Misc").help_group == "Misc"


@pytest.mark.parametrize("bad", ["", "   "])
def test_empty_group_rejected(bad):
    with pytest.raises(ValueError):
        click.Option(["--x"], help_group=bad)


def test_ungrouped_in_default_section():
    text = help_text(make_cli())
    assert section(text, "Options") == ["--verbose", "--help"]


def test_grouped_sections_contents_in_declaration_order():
    text = help_text(make_cli())
    assert section(text, "Connection") == ["--host", "--port"]
    assert section(text, "Output") == ["--format", "--color"]


def test_section_order():
    text = help_text(make_cli())
    assert text.index("Options:") < text.index("Connection:") < text.index("Output:")


def test_hidden_only_group_omitted():
    text = help_text(make_cli())
    assert "Hidden only:" not in text
    assert "--secret" not in text


def test_help_text_rendered_in_group():
    text = help_text(make_cli())
    host_line = next(l for l in text.splitlines() if l.strip().startswith("--host"))
    assert "Server host." in host_line


def test_group_named_options_merges_into_default():
    @click.command()
    @click.option("--a", help_group="Options")
    @click.option("--b")
    def cli(a, b):
        pass

    text = help_text(cli)
    assert text.count("Options:") == 1
    assert section(text, "Options") == ["--a", "--b", "--help"]


def test_no_groups_output_unchanged():
    @click.command()
    @click.option("--a", help="A.")
    def cli(a):
        pass

    text = help_text(cli)
    assert section(text, "Options") == ["--a", "--help"]
    assert text.count(":\n") == 1


def test_group_sections_before_commands():
    @click.group()
    @click.option("--debug", is_flag=True, help_group="Debugging")
    def grp(debug):
        pass

    @grp.command()
    def sub():
        pass

    text = help_text(grp)
    assert text.index("Options:") < text.index("Debugging:") < text.index("Commands:")
    assert section(text, "Debugging") == ["--debug"]


def test_parsing_unaffected():
    @click.command()
    @click.option("--host", help_group="Connection")
    def cli(host):
        click.echo(host)

    result = CliRunner().invoke(cli, ["--host", "example.org"])
    assert result.output.strip() == "example.org"
