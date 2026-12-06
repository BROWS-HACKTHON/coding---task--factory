from __future__ import annotations

import pytest

import click
from click.shell_completion import ShellComplete
from click.testing import CliRunner


@pytest.fixture
def runner() -> CliRunner:
    return CliRunner()


def _make_cli() -> click.Group:
    @click.group()
    def cli() -> None:
        pass

    @cli.command(aliases=["co", "ci"])
    def commit() -> None:
        """Commit staged changes."""
        ctx = click.get_current_context()
        click.echo(f"invoked:{ctx.info_name}:{ctx.parent.invoked_subcommand}")

    @cli.command(aliases=["st"])
    def status() -> None:
        """Show working tree status."""
        click.echo("status-ok")

    @cli.command(aliases=["sec"], hidden=True)
    def secret() -> None:
        """Hidden admin command."""
        click.echo("secret-ok")

    return cli


def test_command_aliases_attribute_normalized() -> None:
    cmd = click.Command("deploy", aliases=["dep", "d", "dep", "deploy"])
    assert cmd.aliases == ("dep", "d")


def test_invalid_empty_alias_raises() -> None:
    with pytest.raises(ValueError):
        click.Command("deploy", aliases=[""])
    with pytest.raises(ValueError):
        click.Command("deploy", aliases=["   "])


def test_invoke_canonical_and_alias_names(runner) -> None:
    cli = _make_cli()
    r1 = runner.invoke(cli, ["commit"])
    assert r1.exit_code == 0
    assert r1.output == "invoked:commit:commit\n"

    r2 = runner.invoke(cli, ["co"])
    assert r2.exit_code == 0
    assert r2.output == "invoked:commit:commit\n"

    r3 = runner.invoke(cli, ["ci"])
    assert r3.exit_code == 0
    assert r3.output == "invoked:commit:commit\n"


def test_list_commands_returns_canonical_only() -> None:
    cli = _make_cli()
    with click.Context(cli) as ctx:
        assert cli.list_commands(ctx) == ["commit", "secret", "status"]
        assert cli.get_command(ctx, "co") is cli.get_command(ctx, "commit")


def test_add_command_extra_aliases_and_group_init() -> None:
    sub = click.Command("build", callback=lambda: click.echo("built"), aliases=["b"])
    grp = click.Group("app", commands=[sub])

    extra = click.Command("test", callback=lambda: click.echo("tested"))
    grp.add_command(extra, aliases=["t", "chk"])

    from click.testing import CliRunner

    runner = CliRunner()
    assert runner.invoke(grp, ["b"]).output == "built\n"
    assert runner.invoke(grp, ["t"]).output == "tested\n"
    assert runner.invoke(grp, ["chk"]).output == "tested\n"


def test_alias_collision_detection() -> None:
    grp = click.Group("app")
    grp.add_command(click.Command("push", aliases=["p"]))

    with pytest.raises(ValueError):
        grp.add_command(click.Command("pull", aliases=["p"]))

    with pytest.raises(ValueError):
        grp.add_command(click.Command("deploy", aliases=["push"]))

    with pytest.raises(ValueError):
        grp.add_command(click.Command("p"))


def test_help_displays_aliases_and_skips_hidden(runner) -> None:
    cli = _make_cli()
    res = runner.invoke(cli, ["--help"])
    assert res.exit_code == 0
    assert "commit (co, ci)" in res.output
    assert "status (st)" in res.output
    assert "secret" not in res.output
    assert "sec" not in res.output


def test_alias_with_subgroup_and_token_normalize(runner) -> None:
    @click.group(context_settings={"token_normalize_func": str.lower})
    def root() -> None:
        pass

    @root.group(aliases=["db"])
    def database() -> None:
        pass

    @database.command(aliases=["mig"])
    def migrate() -> None:
        click.echo("migrated")

    res = runner.invoke(root, ["DB", "MIG"])
    assert res.exit_code == 0
    assert res.output == "migrated\n"


def test_alias_chain_and_shell_completion(runner) -> None:
    @click.group(chain=True)
    def pipe() -> None:
        pass

    @pipe.command(aliases=["l"])
    def lint() -> None:
        click.echo("lint")

    @pipe.command(aliases=["f"])
    def format_cmd() -> None:
        click.echo("fmt")

    res = runner.invoke(pipe, ["l", "f"])
    assert res.exit_code == 0
    assert res.output == "lint\nfmt\n"

    cli = _make_cli()
    comp = ShellComplete(cli, {}, "cli", "_CLI_COMPLETE")
    items = [item.value for item in comp.get_completions([], "c")]
    assert "commit" in items
    assert "co" in items
    assert "ci" in items
    hidden_items = [item.value for item in comp.get_completions([], "se")]
    assert "sec" not in hidden_items
