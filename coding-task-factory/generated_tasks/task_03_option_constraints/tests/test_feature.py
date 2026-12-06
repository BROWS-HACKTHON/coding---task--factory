from __future__ import annotations

import pytest

import click
from click.shell_completion import ShellComplete
from click.testing import CliRunner


@pytest.fixture
def runner() -> CliRunner:
    return CliRunner()


def test_mutually_exclusive_basic_and_default_flag(runner) -> None:
    @click.command()
    @click.option("--json", "as_json", is_flag=True, default=False)
    @click.option("--yaml", "as_yaml", is_flag=True, default=False)
    @click.constraint(click.MutuallyExclusive("as_json", "as_yaml"))
    def export(as_json: bool, as_yaml: bool) -> None:
        click.echo(f"json={as_json},yaml={as_yaml}")

    r_none = runner.invoke(export, [])
    assert r_none.exit_code == 0
    assert r_none.output == "json=False,yaml=False\n"

    r_one = runner.invoke(export, ["--json"])
    assert r_one.exit_code == 0
    assert r_one.output == "json=True,yaml=False\n"

    r_both = runner.invoke(export, ["--json", "--yaml"])
    assert r_both.exit_code == 2
    assert "mutually exclusive" in r_both.output.lower()


def test_mutually_exclusive_required_and_help(runner) -> None:
    @click.command(
        constraints=[click.MutuallyExclusive("token", "keyfile", required=True)]
    )
    @click.option("--token")
    @click.option("--keyfile")
    def auth(token: str | None, keyfile: str | None) -> None:
        click.echo(f"{token}:{keyfile}")

    r_help = runner.invoke(auth, ["--help"])
    assert r_help.exit_code == 0

    r_missing = runner.invoke(auth, [])
    assert r_missing.exit_code == 2

    r_ok = runner.invoke(auth, ["--token", "abc"])
    assert r_ok.exit_code == 0
    assert r_ok.output == "abc:None\n"


def test_required_together(runner) -> None:
    @click.command()
    @click.option("--user")
    @click.option("--password")
    @click.constraint(click.RequiredTogether("user", "password"))
    def login(user: str | None, password: str | None) -> None:
        click.echo(f"{user}/{password}")

    assert runner.invoke(login, []).exit_code == 0
    assert runner.invoke(login, ["--user", "alice", "--password", "s3cr3t"]).exit_code == 0

    partial = runner.invoke(login, ["--user", "alice"])
    assert partial.exit_code == 2


def test_requires_and_conflicts(runner) -> None:
    @click.command()
    @click.option("--ssl", is_flag=True)
    @click.option("--cert")
    @click.option("--key")
    @click.option("--insecure", is_flag=True)
    @click.constraint(click.Requires("ssl", ["cert", "key"]))
    @click.constraint(click.Conflicts("ssl", "insecure"))
    def serve(ssl: bool, cert: str | None, key: str | None, insecure: bool) -> None:
        click.echo("serving")

    assert runner.invoke(serve, []).exit_code == 0
    assert runner.invoke(serve, ["--ssl", "--cert", "c.pem", "--key", "k.pem"]).exit_code == 0

    missing_req = runner.invoke(serve, ["--ssl", "--cert", "c.pem"])
    assert missing_req.exit_code == 2

    conflict = runner.invoke(
        serve, ["--ssl", "--cert", "c.pem", "--key", "k.pem", "--insecure"]
    )
    assert conflict.exit_code == 2


def test_envvar_and_default_map_sources_count_as_provided(runner) -> None:
    @click.command()
    @click.option("--a", envvar="OPT_A")
    @click.option("--b")
    @click.constraint(click.MutuallyExclusive("a", "b"))
    def cmd(a: str | None, b: str | None) -> None:
        click.echo(f"{a}:{b}")

    r_env = runner.invoke(cmd, ["--b", "2"], env={"OPT_A": "1"})
    assert r_env.exit_code == 2

    r_dmap = runner.invoke(cmd, ["--b", "2"], default_map={"a": "1"})
    assert r_dmap.exit_code == 2


def test_custom_error_message_and_group_constraints(runner) -> None:
    @click.group(
        constraints=[
            click.MutuallyExclusive(
                "quiet", "verbose", message="Cannot use quiet and verbose together."
            )
        ]
    )
    @click.option("--quiet", is_flag=True)
    @click.option("--verbose", is_flag=True)
    def cli(quiet: bool, verbose: bool) -> None:
        pass

    @cli.command()
    def ping() -> None:
        click.echo("pong")

    bad = runner.invoke(cli, ["--quiet", "--verbose", "ping"])
    assert bad.exit_code == 2
    assert "Cannot use quiet and verbose together." in bad.output


def test_invalid_constraint_definitions_and_resilient_parsing(runner) -> None:
    with pytest.raises(ValueError):
        click.MutuallyExclusive("only_one")
    with pytest.raises(ValueError):
        click.RequiredTogether("only_one")

    @click.command()
    @click.option("--alpha")
    @click.constraint(click.Requires("alpha", "does_not_exist"))
    def broken(alpha: str | None) -> None:
        pass

    with pytest.raises(ValueError):
        broken.main(["--alpha", "1"], standalone_mode=False)

    @click.command()
    @click.option("--x")
    @click.option("--y")
    @click.constraint(click.MutuallyExclusive("x", "y", required=True))
    def comp_cmd(x: str | None, y: str | None) -> None:
        pass

    comp = ShellComplete(comp_cmd, {}, "comp_cmd", "_COMP_COMPLETE")
    items = [item.value for item in comp.get_completions([], "--")]
    assert "--x" in items
    assert "--y" in items
