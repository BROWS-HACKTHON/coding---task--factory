from __future__ import annotations

import pytest

import click
from click.testing import CliRunner


@pytest.fixture
def runner() -> CliRunner:
    return CliRunner()


def test_prompt_succeeds_within_retry_limit(runner) -> None:
    @click.command()
    def cmd() -> None:
        val = click.prompt("Port", type=int, max_retries=2)
        click.echo(f"port={val}")

    # 2 invalid attempts + 1 valid attempt = 3 total attempts (within max_retries=2)
    res = runner.invoke(cmd, input="bad\nnope\n8080\n")
    assert res.exit_code == 0
    assert "port=8080" in res.output


def test_prompt_exhausts_retries_and_fails(runner) -> None:
    @click.command()
    def cmd() -> None:
        click.prompt("Port", type=int, max_retries=1)

    res = runner.invoke(cmd, input="bad\nstill_bad\n")
    assert res.exit_code == 2
    assert "Maximum prompt retries (1) exceeded" in res.output


def test_prompt_zero_retries_fails_immediately(runner) -> None:
    @click.command()
    def cmd() -> None:
        click.prompt("Count", type=int, max_retries=0)

    res = runner.invoke(cmd, input="abc\n")
    assert res.exit_code == 2


def test_prompt_negative_retries_raises_value_error() -> None:
    with pytest.raises(ValueError):
        click.prompt("Name", max_retries=-1)
    with pytest.raises(ValueError):
        click.confirm("Continue", max_retries=-1)
    with pytest.raises(ValueError):
        click.Option(["--x"], prompt=True, max_retries=-1)


def test_prompt_confirmation_mismatch_counts_against_retries(runner) -> None:
    @click.command()
    def cmd() -> None:
        pw = click.prompt(
            "Password",
            hide_input=True,
            confirmation_prompt=True,
            max_retries=1,
        )
        click.echo(f"ok:{pw}")

    res_fail = runner.invoke(cmd, input="abc\nxyz\nabc\n123\n")
    assert res_fail.exit_code == 2

    res_ok = runner.invoke(cmd, input="abc\nxyz\nabc\nabc\n")
    assert res_ok.exit_code == 0
    assert "ok:abc" in res_ok.output


def test_prompt_hidden_input_masks_secret_on_retry_error(runner) -> None:
    @click.command()
    def cmd() -> None:
        click.prompt("Secret", type=int, hide_input=True, max_retries=0)

    res = runner.invoke(cmd, input="topsecret\n")
    assert res.exit_code == 2
    assert "topsecret" not in res.output


def test_confirm_retry_limits_and_abort(runner) -> None:
    @click.command()
    def cmd() -> None:
        ans = click.confirm("Proceed", default=None, max_retries=1)
        click.echo(f"ans={ans}")

    res_ok = runner.invoke(cmd, input="maybe\nyes\n")
    assert res_ok.exit_code == 0
    assert "ans=True" in res_ok.output

    res_fail = runner.invoke(cmd, input="maybe\nwhat\n")
    assert res_fail.exit_code == 2

    # EOF / abort still raises Abort immediately
    res_eof = runner.invoke(cmd, input="")
    assert res_eof.exit_code == 1
    assert "Aborted!" in res_eof.output


def test_option_prompt_forwards_max_retries(runner) -> None:
    @click.command()
    @click.option("--num", type=int, prompt=True, max_retries=1)
    @click.option("--flag", is_flag=True, prompt="Enable", default=None, max_retries=1)
    def cli(num: int, flag: bool) -> None:
        click.echo(f"{num}:{flag}")

    ok = runner.invoke(cli, input="bad\n42\nmaybe\ny\n")
    assert ok.exit_code == 0
    assert "42:True" in ok.output

    bad_opt = runner.invoke(cli, input="bad\nstill_bad\n")
    assert bad_opt.exit_code == 2

    bad_flag = runner.invoke(cli, ["--num", "7"], input="maybe\nstill_bad\n")
    assert bad_flag.exit_code == 2
