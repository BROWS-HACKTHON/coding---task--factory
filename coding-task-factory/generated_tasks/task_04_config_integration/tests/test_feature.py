from __future__ import annotations

import pytest

import click
from click.testing import CliRunner


@pytest.fixture
def runner() -> CliRunner:
    return CliRunner()


def test_load_config_json_toml_ini(tmp_path) -> None:
    jfile = tmp_path / "cfg.json"
    jfile.write_text('{"host": "127.0.0.1", "tool": {"app": {"port": 9000}}}', encoding="utf-8")
    assert click.load_config(jfile) == {"host": "127.0.0.1", "tool": {"app": {"port": 9000}}}
    assert click.load_config(jfile, section="tool.app") == {"port": 9000}

    tfile = tmp_path / "cfg.toml"
    tfile.write_text('[app]\nport = 8080\ndebug = true\n', encoding="utf-8")
    assert click.load_config(tfile, section="app") == {"port": 8080, "debug": True}

    ifile = tmp_path / "cfg.ini"
    ifile.write_text("[serve]\nhost = 0.0.0.0\nport = 7070\n", encoding="utf-8")
    assert click.load_config(ifile) == {"serve": {"host": "0.0.0.0", "port": "7070"}}
    assert click.load_config(ifile, section="serve") == {"host": "0.0.0.0", "port": "7070"}


def test_load_config_errors(tmp_path) -> None:
    with pytest.raises(click.FileError):
        click.load_config(tmp_path / "missing.json")

    bad_ext = tmp_path / "cfg.xyz"
    bad_ext.write_text("{}", encoding="utf-8")
    with pytest.raises(click.BadParameter):
        click.load_config(bad_ext)

    bad_json = tmp_path / "bad.json"
    bad_json.write_text("{not valid", encoding="utf-8")
    with pytest.raises(click.BadParameter):
        click.load_config(bad_json)

    list_json = tmp_path / "list.json"
    list_json.write_text("[1, 2, 3]", encoding="utf-8")
    with pytest.raises(click.BadParameter):
        click.load_config(list_json)

    cfg = tmp_path / "ok.json"
    cfg.write_text('{"a": 1}', encoding="utf-8")
    with pytest.raises(click.BadParameter):
        click.load_config(cfg, section="missing.sub")


def test_context_apply_config_merge_and_override() -> None:
    cmd = click.Command("run")
    ctx = click.Context(cmd, default_map={"port": 5000, "sub": {"a": 1}})
    ctx.apply_config({"port": 8000, "host": "localhost", "sub": {"a": 2, "b": 3}})
    assert ctx.default_map == {"port": 5000, "host": "localhost", "sub": {"a": 1, "b": 3}}

    ctx.apply_config({"port": 9000, "sub": {"a": 9}}, override=True)
    assert ctx.default_map == {"port": 9000, "host": "localhost", "sub": {"a": 9, "b": 3}}


def test_config_option_precedence_cli_env_config_default(runner, tmp_path) -> None:
    cfg = tmp_path / "app.toml"
    cfg.write_text('host = "cfg-host"\nport = 8100\nworkers = 4\n', encoding="utf-8")

    @click.command()
    @click.config_option()
    @click.option("--host", default="def-host", envvar="APP_HOST")
    @click.option("--port", type=int, default=8000, envvar="APP_PORT")
    @click.option("--workers", type=int, default=1)
    def serve(host: str, port: int, workers: int) -> None:
        ctx = click.get_current_context()
        src = ctx.get_parameter_source("workers")
        click.echo(f"{host}:{port}:{workers}:{src.name if src else None}")

    # Config overrides parameter default, CLI overrides env, env overrides config
    res = runner.invoke(
        serve,
        ["--config", str(cfg), "--host", "cli-host"],
        env={"APP_HOST": "env-host", "APP_PORT": "9200"},
    )
    assert res.exit_code == 0
    assert res.output == "cli-host:9200:4:DEFAULT_MAP\n"


def test_config_option_with_group_and_subcommands(runner, tmp_path) -> None:
    cfg = tmp_path / "cli.json"
    cfg.write_text('{"verbose": true, "deploy": {"env": "staging", "replicas": 3}}', encoding="utf-8")

    @click.group()
    @click.config_option("-c", "--config")
    @click.option("--verbose", is_flag=True, default=False)
    def cli(verbose: bool) -> None:
        click.echo(f"verbose={verbose}")

    @cli.command()
    @click.option("--env", default="dev")
    @click.option("--replicas", type=int, default=1)
    def deploy(env: str, replicas: int) -> None:
        click.echo(f"deploy:{env}:{replicas}")

    res = runner.invoke(cli, ["-c", str(cfg), "deploy", "--replicas", "5"])
    assert res.exit_code == 0
    assert res.output == "verbose=True\ndeploy:staging:5\n"


def test_config_option_missing_optional_default_vs_explicit(runner, tmp_path) -> None:
    missing = tmp_path / "nonexistent.json"

    @click.command()
    @click.config_option(default=str(missing))
    @click.option("--name", default="world")
    def greet(name: str) -> None:
        click.echo(f"hi {name}")

    ok = runner.invoke(greet, [])
    assert ok.exit_code == 0
    assert ok.output == "hi world\n"

    bad = runner.invoke(greet, ["--config", str(missing)])
    assert bad.exit_code != 0
