from __future__ import annotations

import pytest

import click
from click.testing import CliRunner


@pytest.fixture
def runner() -> CliRunner:
    return CliRunner()


def test_command_hooks_execution_order_and_return_value(runner) -> None:
    events: list[str] = []

    @click.command()
    @click.option("--name", default="world")
    def greet(name: str) -> str:
        events.append(f"body:{name}")
        return f"hello {name}"

    @greet.before_invoke
    def b1(ctx: click.Context) -> None:
        events.append(f"before1:{ctx.params['name']}")

    @greet.before_invoke
    def b2(ctx: click.Context) -> None:
        events.append("before2")
        ctx.params["name"] = ctx.params["name"].upper()

    @greet.after_invoke
    def a1(ctx: click.Context, result: object) -> str:
        events.append(f"after1:{result}")
        return "should-not-override"

    @greet.after_invoke
    def a2(ctx: click.Context, result: object) -> None:
        events.append(f"after2:{result}")

    res = runner.invoke(greet, ["--name", "alice"], standalone_mode=False)
    assert res.return_value == "hello ALICE"
    assert events == [
        "before1:alice",
        "before2",
        "body:ALICE",
        "after1:hello ALICE",
        "after2:hello ALICE",
    ]


def test_before_hook_error_skips_body_and_after_runs_on_error(runner) -> None:
    events: list[str] = []

    def bad_before(ctx: click.Context) -> None:
        events.append("before")
        raise RuntimeError("boom-before")

    def on_err(ctx: click.Context, exc: BaseException) -> None:
        events.append(f"error:{exc}")

    @click.command(before_invoke=bad_before, on_error=on_err)
    def cmd() -> None:
        events.append("body")

    @cmd.after_invoke
    def after(ctx: click.Context, result: object) -> None:
        events.append("after")

    res = runner.invoke(cmd, [])
    assert res.exit_code == 1
    assert isinstance(res.exception, RuntimeError)
    assert events == ["before", "error:boom-before"]


def test_body_and_after_error_trigger_on_error(runner) -> None:
    seen: list[str] = []

    @click.command(
        on_error=[
            lambda ctx, exc: seen.append(f"e1:{type(exc).__name__}"),
            lambda ctx, exc: seen.append(f"e2:{exc}"),
        ]
    )
    def fail_body() -> None:
        raise click.ClickException("bad state")

    res1 = runner.invoke(fail_body, [])
    assert res1.exit_code == 1
    assert seen == ["e1:ClickException", "e2:bad state"]

    seen.clear()

    @click.command(on_error=lambda ctx, exc: seen.append(f"after_err:{exc}"))
    def fail_after() -> str:
        return "ok"

    @fail_after.after_invoke
    def boom(ctx: click.Context, result: object) -> None:
        raise ValueError(f"bad:{result}")

    res2 = runner.invoke(fail_after, [])
    assert res2.exit_code == 1
    assert seen == ["after_err:bad:ok"]


def test_group_and_subcommand_hook_ordering(runner) -> None:
    trace: list[str] = []

    @click.group(
        before_invoke=lambda ctx: trace.append("grp:before"),
        after_invoke=lambda ctx, res: trace.append(f"grp:after:{res}"),
        on_error=lambda ctx, exc: trace.append(f"grp:err:{exc}"),
    )
    def cli() -> None:
        trace.append("grp:body")

    @cli.result_callback()
    def process_res(res: object) -> str:
        trace.append(f"grp:result_cb:{res}")
        return f"wrapped({res})"

    @cli.command(
        before_invoke=lambda ctx: trace.append("sub:before"),
        after_invoke=lambda ctx, res: trace.append(f"sub:after:{res}"),
    )
    def run() -> str:
        trace.append("sub:body")
        return "done"

    res = runner.invoke(cli, ["run"], standalone_mode=False)
    assert res.return_value == "wrapped(done)"
    assert trace == [
        "grp:before",
        "grp:body",
        "sub:before",
        "sub:body",
        "sub:after:done",
        "grp:result_cb:done",
        "grp:after:wrapped(done)",
    ]


def test_subcommand_error_propagates_to_group_on_error(runner) -> None:
    trace: list[str] = []

    @click.group(on_error=lambda ctx, exc: trace.append(f"grp:{exc}"))
    def cli() -> None:
        pass

    @cli.command(on_error=lambda ctx, exc: trace.append(f"sub:{exc}"))
    def explode() -> None:
        raise RuntimeError("kaboom")

    res = runner.invoke(cli, ["explode"])
    assert res.exit_code == 1
    assert trace == ["sub:kaboom", "grp:kaboom"]


def test_help_exit_zero_does_not_trigger_on_error(runner) -> None:
    errors: list[BaseException] = []

    @click.command(on_error=lambda ctx, exc: errors.append(exc))
    def cmd() -> None:
        pass

    res = runner.invoke(cmd, ["--help"])
    assert res.exit_code == 0
    assert errors == []
