"""Deterministic specification, test-suite, and AST/anchor synthesis blueprints."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable


def _replace_once(path: Path, target: str, replacement: str) -> None:
    text = path.read_text(encoding="utf-8")
    count = text.count(target)
    if count != 1:
        raise RuntimeError(
            f"Expected exact single match in {path.name} for anchor {target[:60]!r}, found {count}."
        )
    path.write_text(text.replace(target, replacement, 1), encoding="utf-8")


@dataclass(frozen=True)
class FeatureBlueprint:
    feature_id: str
    instruction_details: str
    feature_tests: str
    test_node_ids: list[str]
    regression_test_files: list[str]
    apply_solution: Callable[[Path], None]
    apply_mutant: Callable[[Path], None]
    mutant_description: str


# ---------------------------------------------------------------------------
# 1. Built-in Command Aliases
# ---------------------------------------------------------------------------

_ALIASES_INSTRUCTION = """
## Feature Specification: Built-in Command Aliases

Add first-class support for command aliases directly on `click.Command` and `click.Group`.

### Required Public Behavior

1. **Declaring aliases on `Command` and `Group`**:
   - `Command.__init__` (and therefore `Group`, `@click.command(...)`, `@click.group(...)`, `@group.command(...)`, and `@group.group(...)`) must accept `aliases: Sequence[str] | None = None`.
   - Normalize `self.aliases` as a `tuple[str, ...]` preserving declaration order while removing duplicates and ignoring the command's own canonical name if repeated.
   - Reject empty or whitespace-only alias strings with `ValueError`.

2. **Registering and resolving aliases on `Group`**:
   - `Group.add_command(cmd, name=None, *, aliases=None)` must register both `cmd.aliases` and any `aliases` passed to `add_command`.
   - `Group` constructed with `commands=[...]` or `commands={...}` must also register aliases from those commands.
   - Alias collisions must fail loudly with `ValueError`:
     - Registering an alias that matches an existing canonical command name (for a different command).
     - Registering an alias that is already registered for a different command.
     - Adding a command whose canonical name conflicts with an existing alias for another command.
   - `Group.get_command(ctx, cmd_name)` must return the target `Command` when given either the canonical name or a registered alias.
   - `Group.list_commands(ctx)` must continue returning **only** canonical command names (no duplicate alias entries).
   - `Group.resolve_command(ctx, args)` must resolve aliases (including after `ctx.token_normalize_func` when applicable) and return the **canonical** command name `(canonical_name, cmd, remaining_args)` so `ctx.invoked_subcommand` and `sub_ctx.info_name` reflect the canonical command name.

3. **Help formatting and shell completion**:
   - `Group.format_commands(ctx, formatter)` must display registered aliases inline next to the canonical command name, formatted as `name (alias1, alias2)`, while keeping commands without aliases unchanged.
   - Hidden commands (`hidden=True`) must remain hidden from help and shell completion, including their aliases.
   - `Group.shell_complete(ctx, incomplete)` must include `CompletionItem` entries for visible command aliases matching `incomplete` alongside canonical commands.
   - Existing `Command.to_info_dict()` and `Group.to_info_dict()` schemas must remain backward-compatible.
"""

_ALIASES_TESTS = '''from __future__ import annotations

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
    assert r1.output == "invoked:commit:commit\\n"

    r2 = runner.invoke(cli, ["co"])
    assert r2.exit_code == 0
    assert r2.output == "invoked:commit:commit\\n"

    r3 = runner.invoke(cli, ["ci"])
    assert r3.exit_code == 0
    assert r3.output == "invoked:commit:commit\\n"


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
    assert runner.invoke(grp, ["b"]).output == "built\\n"
    assert runner.invoke(grp, ["t"]).output == "tested\\n"
    assert runner.invoke(grp, ["chk"]).output == "tested\\n"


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
    assert res.output == "migrated\\n"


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
    assert res.output == "lint\\nfmt\\n"

    cli = _make_cli()
    comp = ShellComplete(cli, {}, "cli", "_CLI_COMPLETE")
    items = [item.value for item in comp.get_completions([], "c")]
    assert "commit" in items
    assert "co" in items
    assert "ci" in items
    hidden_items = [item.value for item in comp.get_completions([], "se")]
    assert "sec" not in hidden_items
'''


def _apply_aliases_solution(root: Path) -> None:
    core = root / "src" / "click" / "core.py"

    _replace_once(
        core,
        """    hidden: bool
    deprecated: bool | str

    def __init__(
        self,
        name: str | None,
        context_settings: cabc.MutableMapping[str, t.Any] | None = None,
        callback: t.Callable[..., t.Any] | None = None,
        params: list[Parameter] | None = None,
        help: str | None = None,
        epilog: str | None = None,
        short_help: str | None = None,
        options_metavar: str | None = "[OPTIONS]",
        add_help_option: bool = True,
        no_args_is_help: bool = False,
        hidden: bool = False,
        deprecated: bool | str = False,
    ) -> None:""",
        """    hidden: bool
    deprecated: bool | str
    aliases: tuple[str, ...]

    def __init__(
        self,
        name: str | None,
        context_settings: cabc.MutableMapping[str, t.Any] | None = None,
        callback: t.Callable[..., t.Any] | None = None,
        params: list[Parameter] | None = None,
        help: str | None = None,
        epilog: str | None = None,
        short_help: str | None = None,
        options_metavar: str | None = "[OPTIONS]",
        add_help_option: bool = True,
        no_args_is_help: bool = False,
        hidden: bool = False,
        deprecated: bool | str = False,
        aliases: cabc.Sequence[str] | None = None,
    ) -> None:""",
    )

    _replace_once(
        core,
        """        self.no_args_is_help = no_args_is_help
        self.hidden = hidden
        self.deprecated = deprecated""",
        """        self.no_args_is_help = no_args_is_help
        self.hidden = hidden
        self.deprecated = deprecated
        self.aliases = _normalize_command_aliases(name, aliases)""",
    )

    _replace_once(
        core,
        """def _format_deprecated_suffix(deprecated: bool | str) -> str:""",
        """def _normalize_command_aliases(
    canonical_name: str | None, aliases: cabc.Sequence[str] | None
) -> tuple[str, ...]:
    if not aliases:
        return ()
    seen: list[str] = []
    for raw in aliases:
        if not isinstance(raw, str) or not raw.strip():
            raise ValueError("Command aliases must be non-empty strings.")
        alias = raw.strip()
        if alias != raw:
            raise ValueError("Command aliases must not contain leading/trailing whitespace.")
        if alias == canonical_name or alias in seen:
            continue
        seen.append(alias)
    return tuple(seen)


def _format_deprecated_suffix(deprecated: bool | str) -> str:""",
    )

    _replace_once(
        core,
        """        #: The registered subcommands by their exported names.
        self.commands = commands""",
        """        #: The registered subcommands by their exported names.
        self.commands = commands
        self._command_aliases: dict[str, str] = {}
        self._canonical_aliases: dict[str, tuple[str, ...]] = {}
        for cmd_name, cmd_obj in list(self.commands.items()):
            self._register_command_aliases(cmd_name, cmd_obj.aliases)""",
    )

    _replace_once(
        core,
        """    def add_command(self, cmd: Command, name: str | None = None) -> None:
        \"\"\"Registers another :class:`Command` with this group.  If the name
        is not provided, the name of the command is used.
        \"\"\"
        name = name or cmd.name
        if name is None:
            raise TypeError("Command has no name.")
        _check_nested_chain(self, name, cmd, register=True)
        self.commands[name] = cmd""",
        """    def _register_command_aliases(
        self, name: str, aliases: cabc.Sequence[str] | None
    ) -> None:
        normalized = _normalize_command_aliases(name, aliases)
        existing_alias_target = self._command_aliases.get(name)
        if existing_alias_target is not None and existing_alias_target != name:
            raise ValueError(
                f"Command name {name!r} conflicts with an alias for {existing_alias_target!r}."
            )
        for alias in normalized:
            if alias in self.commands and alias != name:
                raise ValueError(
                    f"Alias {alias!r} conflicts with existing command {alias!r}."
                )
            target = self._command_aliases.get(alias)
            if target is not None and target != name:
                raise ValueError(
                    f"Alias {alias!r} is already registered for command {target!r}."
                )

        old_aliases = self._canonical_aliases.pop(name, ())
        for old in old_aliases:
            if self._command_aliases.get(old) == name:
                del self._command_aliases[old]

        self._canonical_aliases[name] = normalized
        for alias in normalized:
            self._command_aliases[alias] = name

    def add_command(
        self,
        cmd: Command,
        name: str | None = None,
        *,
        aliases: cabc.Sequence[str] | None = None,
    ) -> None:
        \"\"\"Registers another :class:`Command` with this group.  If the name
        is not provided, the name of the command is used.
        \"\"\"
        name = name or cmd.name
        if name is None:
            raise TypeError("Command has no name.")
        _check_nested_chain(self, name, cmd, register=True)
        combined = (*cmd.aliases, *(aliases or ()))
        self._register_command_aliases(name, combined)
        self.commands[name] = cmd""",
    )

    _replace_once(
        core,
        """    def get_command(self, ctx: Context, cmd_name: str) -> Command | None:
        \"\"\"Given a context and a command name, this returns a :class:`Command`
        object if it exists or returns ``None``.
        \"\"\"
        return self.commands.get(cmd_name)""",
        """    def get_command(self, ctx: Context, cmd_name: str) -> Command | None:
        \"\"\"Given a context and a command name, this returns a :class:`Command`
        object if it exists or returns ``None``.
        \"\"\"
        cmd = self.commands.get(cmd_name)
        if cmd is not None:
            return cmd
        canonical = self._command_aliases.get(cmd_name)
        if canonical is not None:
            return self.commands.get(canonical)
        return None""",
    )

    _replace_once(
        core,
        """            commands.append((subcommand, cmd))

        # allow for 3 times the default spacing
        if len(commands):
            limit = formatter.width - 6 - max(len(cmd[0]) for cmd in commands)

            rows = []
            for subcommand, cmd in commands:
                help = cmd.get_short_help_str(limit)
                rows.append((subcommand, help))""",
        """            aliases = self._canonical_aliases.get(subcommand, ())
            label = f"{subcommand} ({', '.join(aliases)})" if aliases else subcommand
            commands.append((label, cmd))

        # allow for 3 times the default spacing
        if len(commands):
            limit = formatter.width - 6 - max(len(cmd[0]) for cmd in commands)

            rows = []
            for label, cmd in commands:
                help = cmd.get_short_help_str(limit)
                rows.append((label, help))""",
    )

    _replace_once(
        core,
        """        if cmd is None and not ctx.resilient_parsing:
            if _split_opt(cmd_name)[0]:
                self.parse_args(ctx, args)
            raise NoSuchCommand(cmd_name, possibilities=self.commands, ctx=ctx)
        return cmd_name if cmd else None, cmd, args[1:]""",
        """        if cmd is None and not ctx.resilient_parsing:
            if _split_opt(cmd_name)[0]:
                self.parse_args(ctx, args)
            possibilities = (
                [*self.commands, *self._command_aliases]
                if self._command_aliases
                else self.commands
            )
            raise NoSuchCommand(cmd_name, possibilities=possibilities, ctx=ctx)
        if cmd is not None:
            resolved_name = self._command_aliases.get(cmd_name, cmd_name)
            return resolved_name, cmd, args[1:]
        return None, None, args[1:]""",
    )

    _replace_once(
        core,
        """        results = [
            CompletionItem(name, help=command.get_short_help_str())
            for name, command in _complete_visible_commands(ctx, incomplete)
        ]
        results.extend(super().shell_complete(ctx, incomplete))
        return results""",
        """        results = [
            CompletionItem(name, help=command.get_short_help_str())
            for name, command in _complete_visible_commands(ctx, incomplete)
        ]
        for alias, canonical in sorted(self._command_aliases.items()):
            if alias.startswith(incomplete):
                command = self.get_command(ctx, canonical)
                if command is not None and not command.hidden:
                    results.append(
                        CompletionItem(alias, help=command.get_short_help_str())
                    )
        results.extend(super().shell_complete(ctx, incomplete))
        return results""",
    )


def _apply_aliases_mutant(root: Path) -> None:
    _apply_aliases_solution(root)
    # Break collision detection so colliding aliases silently overwrite
    core = root / "src" / "click" / "core.py"
    _replace_once(
        core,
        """            if target is not None and target != name:
                raise ValueError(
                    f"Alias {alias!r} is already registered for command {target!r}."
                )""",
        """            if target is not None and target != name:
                pass""",
    )


# ---------------------------------------------------------------------------
# 2. Declarative Option Constraints
# ---------------------------------------------------------------------------

_CONSTRAINTS_INSTRUCTION = """
## Feature Specification: Declarative Option Constraints

Add declarative cross-option constraint validation to Click commands and groups.

### Required Public Behavior

1. **Constraint Classes (exported from `click`)**:
   - `OptionConstraint`: base class for declarative option constraints.
   - `MutuallyExclusive(*options: str, required: bool = False, message: str | None = None)`:
     - Requires at least 2 option parameter names (otherwise raise `ValueError`).
     - Fails with `click.UsageError` if more than one of the specified options was explicitly provided.
     - When `required=True`, also fails with `click.UsageError` if none of the specified options was explicitly provided.
   - `RequiredTogether(*options: str, message: str | None = None)`:
     - Requires at least 2 option parameter names (otherwise raise `ValueError`).
     - Succeeds when either none or all of the specified options were explicitly provided; raises `click.UsageError` when only a proper subset was provided.
   - `Requires(option: str, requires: str | Sequence[str], message: str | None = None)`:
     - Fails with `click.UsageError` when `option` is explicitly provided while any option in `requires` is not provided.
   - `Conflicts(option: str, conflicts_with: str | Sequence[str], message: str | None = None)`:
     - Fails with `click.UsageError` when `option` is explicitly provided alongside any option in `conflicts_with`.
   - All constraint classes accept an optional custom `message: str | None = None` used instead of the default diagnostic when violated.

2. **Attaching Constraints to Commands**:
   - `Command.__init__` (and therefore `Group`, `@click.command`, `@click.group`) accepts `constraints: Sequence[OptionConstraint] | None = None`.
   - `@click.constraint(*constraints: OptionConstraint)` decorator attaches one or more constraints to a command function or `Command` instance.

3. **Evaluation Rules and Precedence**:
   - Constraints are evaluated during `Command.parse_args` after all parameters have been processed.
   - An option counts as "provided" if and only if `ctx.get_parameter_source(name)` is neither `None` nor `ParameterSource.DEFAULT` (so command-line flags/values, environment variables, and `default_map` entries count, while static parameter defaults do not).
   - Unknown parameter names referenced in a constraint raise `ValueError`.
   - Constraints are skipped when `ctx.resilient_parsing` is `True` (e.g., during shell completion).
   - Eager options such as `--help` continue working even when `MutuallyExclusive(..., required=True)` is configured.
   - Maintain Click's light top-level import guarantees and `to_info_dict()` compatibility.
"""

_CONSTRAINTS_TESTS = '''from __future__ import annotations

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
    assert r_none.output == "json=False,yaml=False\\n"

    r_one = runner.invoke(export, ["--json"])
    assert r_one.exit_code == 0
    assert r_one.output == "json=True,yaml=False\\n"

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
    assert r_ok.output == "abc:None\\n"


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
'''


def _apply_constraints_solution(root: Path) -> None:
    core = root / "src" / "click" / "core.py"
    decorators = root / "src" / "click" / "decorators.py"
    init = root / "src" / "click" / "__init__.py"

    _replace_once(
        core,
        """class Command:""",
        """class OptionConstraint(ABC):
    \"\"\"Base class for declarative cross-parameter constraints on a :class:`Command`.\"\"\"

    @abstractmethod
    def validate(
        self, ctx: Context, params_by_name: dict[str, Parameter]
    ) -> None:
        \"\"\"Validate constraint against parsed parameters in *ctx*.\"\"\"

    @staticmethod
    def _ensure_known(
        names: cabc.Sequence[str], params_by_name: dict[str, Parameter]
    ) -> None:
        for name in names:
            if name not in params_by_name:
                raise ValueError(
                    f"Unknown parameter {name!r} referenced in option constraint."
                )

    @staticmethod
    def _is_provided(ctx: Context, name: str) -> bool:
        source = ctx.get_parameter_source(name)
        return source is not None and source is not ParameterSource.DEFAULT

    @staticmethod
    def _format_option_name(
        name: str, params_by_name: dict[str, Parameter]
    ) -> str:
        param = params_by_name.get(name)
        if param is not None and param.opts:
            return param.opts[0]
        return name


class MutuallyExclusive(OptionConstraint):
    \"\"\"Require that at most one (or exactly one if *required=True*) option is provided.\"\"\"

    def __init__(
        self,
        *options: str,
        required: bool = False,
        message: str | None = None,
    ) -> None:
        if len(options) < 2:
            raise ValueError(
                "MutuallyExclusive requires at least two parameter names."
            )
        self.options = tuple(dict.fromkeys(options))
        self.required = required
        self.message = message

    def validate(
        self, ctx: Context, params_by_name: dict[str, Parameter]
    ) -> None:
        self._ensure_known(self.options, params_by_name)
        provided = [name for name in self.options if self._is_provided(ctx, name)]
        if len(provided) > 1:
            labels = ", ".join(
                self._format_option_name(n, params_by_name) for n in provided
            )
            raise UsageError(
                self.message
                or f"Options {labels} are mutually exclusive and cannot be used together.",
                ctx=ctx,
            )
        if self.required and not provided:
            labels = ", ".join(
                self._format_option_name(n, params_by_name) for n in self.options
            )
            raise UsageError(
                self.message
                or f"Exactly one of the mutually exclusive options ({labels}) is required.",
                ctx=ctx,
            )


class RequiredTogether(OptionConstraint):
    \"\"\"Require that either none or all of *options* are provided together.\"\"\"

    def __init__(self, *options: str, message: str | None = None) -> None:
        if len(options) < 2:
            raise ValueError(
                "RequiredTogether requires at least two parameter names."
            )
        self.options = tuple(dict.fromkeys(options))
        self.message = message

    def validate(
        self, ctx: Context, params_by_name: dict[str, Parameter]
    ) -> None:
        self._ensure_known(self.options, params_by_name)
        provided = [name for name in self.options if self._is_provided(ctx, name)]
        if 0 < len(provided) < len(self.options):
            missing = [n for n in self.options if n not in provided]
            labels = ", ".join(
                self._format_option_name(n, params_by_name) for n in missing
            )
            raise UsageError(
                self.message
                or f"All options in this group must be provided together; missing: {labels}.",
                ctx=ctx,
            )


class Requires(OptionConstraint):
    \"\"\"Require *requires* options whenever *option* is explicitly provided.\"\"\"

    def __init__(
        self,
        option: str,
        requires: str | cabc.Sequence[str],
        message: str | None = None,
    ) -> None:
        req_seq = (requires,) if isinstance(requires, str) else tuple(requires)
        if not req_seq:
            raise ValueError("Requires must specify at least one required option.")
        self.option = option
        self.requires = req_seq
        self.message = message

    def validate(
        self, ctx: Context, params_by_name: dict[str, Parameter]
    ) -> None:
        self._ensure_known((self.option, *self.requires), params_by_name)
        if not self._is_provided(ctx, self.option):
            return
        missing = [n for n in self.requires if not self._is_provided(ctx, n)]
        if missing:
            opt_label = self._format_option_name(self.option, params_by_name)
            missing_labels = ", ".join(
                self._format_option_name(n, params_by_name) for n in missing
            )
            raise UsageError(
                self.message
                or f"Option {opt_label} requires option(s): {missing_labels}.",
                ctx=ctx,
            )


class Conflicts(OptionConstraint):
    \"\"\"Forbid *conflicts_with* options whenever *option* is explicitly provided.\"\"\"

    def __init__(
        self,
        option: str,
        conflicts_with: str | cabc.Sequence[str],
        message: str | None = None,
    ) -> None:
        conf_seq = (
            (conflicts_with,)
            if isinstance(conflicts_with, str)
            else tuple(conflicts_with)
        )
        if not conf_seq:
            raise ValueError("Conflicts must specify at least one conflicting option.")
        self.option = option
        self.conflicts_with = conf_seq
        self.message = message

    def validate(
        self, ctx: Context, params_by_name: dict[str, Parameter]
    ) -> None:
        self._ensure_known((self.option, *self.conflicts_with), params_by_name)
        if not self._is_provided(ctx, self.option):
            return
        present = [n for n in self.conflicts_with if self._is_provided(ctx, n)]
        if present:
            opt_label = self._format_option_name(self.option, params_by_name)
            present_labels = ", ".join(
                self._format_option_name(n, params_by_name) for n in present
            )
            raise UsageError(
                self.message
                or f"Option {opt_label} conflicts with option(s): {present_labels}.",
                ctx=ctx,
            )


class Command:""",
    )

    _replace_once(
        core,
        """    hidden: bool
    deprecated: bool | str

    def __init__(
        self,
        name: str | None,
        context_settings: cabc.MutableMapping[str, t.Any] | None = None,
        callback: t.Callable[..., t.Any] | None = None,
        params: list[Parameter] | None = None,
        help: str | None = None,
        epilog: str | None = None,
        short_help: str | None = None,
        options_metavar: str | None = "[OPTIONS]",
        add_help_option: bool = True,
        no_args_is_help: bool = False,
        hidden: bool = False,
        deprecated: bool | str = False,
    ) -> None:""",
        """    hidden: bool
    deprecated: bool | str
    constraints: list[OptionConstraint]

    def __init__(
        self,
        name: str | None,
        context_settings: cabc.MutableMapping[str, t.Any] | None = None,
        callback: t.Callable[..., t.Any] | None = None,
        params: list[Parameter] | None = None,
        help: str | None = None,
        epilog: str | None = None,
        short_help: str | None = None,
        options_metavar: str | None = "[OPTIONS]",
        add_help_option: bool = True,
        no_args_is_help: bool = False,
        hidden: bool = False,
        deprecated: bool | str = False,
        constraints: cabc.Sequence[OptionConstraint] | None = None,
    ) -> None:""",
    )

    _replace_once(
        core,
        """        self.no_args_is_help = no_args_is_help
        self.hidden = hidden
        self.deprecated = deprecated""",
        """        self.no_args_is_help = no_args_is_help
        self.hidden = hidden
        self.deprecated = deprecated
        self.constraints = list(constraints or [])""",
    )

    _replace_once(
        core,
        """        for name, value in ctx.params.items():
            if value is UNSET:
                ctx.params[name] = None""",
        """        for name, value in ctx.params.items():
            if value is UNSET:
                ctx.params[name] = None

        if self.constraints and not ctx.resilient_parsing:
            params_by_name = {
                param.name: param for param in self.get_params(ctx) if param.name
            }
            for constraint_obj in self.constraints:
                constraint_obj.validate(ctx, params_by_name)""",
    )

    _replace_once(
        decorators,
        """        attr_params = attrs.pop("params", None)
        params = attr_params if attr_params is not None else []""",
        """        attr_params = attrs.pop("params", None)
        params = attr_params if attr_params is not None else []

        attr_constraints = attrs.pop("constraints", None)
        constraints_list = list(attr_constraints) if attr_constraints is not None else []
        try:
            decorator_constraints = f.__click_constraints__  # type: ignore
        except AttributeError:
            pass
        else:
            del f.__click_constraints__  # type: ignore
            constraints_list.extend(reversed(decorator_constraints))
        if constraints_list:
            attrs["constraints"] = constraints_list""",
    )

    _replace_once(
        decorators,
        """    kwargs.setdefault("callback", show_help)

    return option(*param_decls, **kwargs)""",
        """    kwargs.setdefault("callback", show_help)

    return option(*param_decls, **kwargs)


def constraint(*constraints: OptionConstraint) -> t.Callable[[FC], FC]:
    \"\"\"Attach one or more declarative :class:`~click.OptionConstraint` objects to a command.\"\"\"

    def decorator(f: FC) -> FC:
        if isinstance(f, Command):
            f.constraints.extend(constraints)
        else:
            if not hasattr(f, "__click_constraints__"):
                f.__click_constraints__ = []  # type: ignore
            f.__click_constraints__.extend(reversed(constraints))  # type: ignore
        return f

    return decorator""",
    )

    _replace_once(
        decorators,
        """from .core import Parameter""",
        """from .core import OptionConstraint
from .core import Parameter""",
    )

    _replace_once(
        init,
        """from .core import Argument as Argument""",
        """from .core import Argument as Argument
from .core import Conflicts as Conflicts
from .core import MutuallyExclusive as MutuallyExclusive
from .core import OptionConstraint as OptionConstraint
from .core import RequiredTogether as RequiredTogether
from .core import Requires as Requires""",
    )

    _replace_once(
        init,
        """from .decorators import command as command""",
        """from .decorators import command as command
from .decorators import constraint as constraint""",
    )


def _apply_constraints_mutant(root: Path) -> None:
    _apply_constraints_solution(root)
    # Break ParameterSource.DEFAULT filtering so defaults falsely count as provided
    core = root / "src" / "click" / "core.py"
    _replace_once(
        core,
        """        return source is not None and source is not ParameterSource.DEFAULT""",
        """        return source is not None""",
    )


# ---------------------------------------------------------------------------
# 3. Retry-Limited Interactive Prompts
# ---------------------------------------------------------------------------

_RETRY_INSTRUCTION = """
## Feature Specification: Retry-Limited Interactive Prompts

Add bounded retry limits to `click.prompt`, `click.confirm`, and `click.Option`.

### Required Public Behavior

1. **`click.prompt(..., max_retries: int | None = None)`**:
   - When `max_retries` is `None` (default), preserve existing unlimited retry behavior.
   - When `max_retries < 0`, raise `ValueError` immediately before prompting.
   - When `max_retries >= 0`, allow 1 initial attempt plus up to `max_retries` retries (`max_retries + 1` total attempts) when `type`/`value_proc` raises `UsageError` or when `confirmation_prompt` inputs do not match.
   - If retries are exhausted, raise `click.UsageError` with a clear message after echoing the validation/confirmation error.
   - Maintain `hide_input=True` masking on error messages and immediate `click.Abort` on `KeyboardInterrupt` / `EOFError`.

2. **`click.confirm(..., max_retries: int | None = None)`**:
   - When `max_retries` is `None`, preserve existing unlimited retry behavior.
   - When `max_retries < 0`, raise `ValueError` immediately.
   - When `max_retries >= 0`, allow 1 initial attempt plus up to `max_retries` retries on unrecognized yes/no input before raising `click.UsageError`.
   - Maintain immediate `click.Abort` on `KeyboardInterrupt` / `EOFError` or when `abort=True` and the user answers no.

3. **`click.Option(..., max_retries: int | None = None)`**:
   - Store `self.max_retries` on `Option` and validate `max_retries >= 0` if non-`None`.
   - Forward `max_retries` from `Option.prompt_for_value` to both `prompt(...)` and `confirm(...)` (for boolean flag prompts).
   - Works seamlessly with `@click.option(..., prompt=True, max_retries=...)` and `CliRunner`.
"""

_RETRY_TESTS = '''from __future__ import annotations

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
    res = runner.invoke(cmd, input="bad\\nnope\\n8080\\n")
    assert res.exit_code == 0
    assert "port=8080" in res.output


def test_prompt_exhausts_retries_and_fails(runner) -> None:
    @click.command()
    def cmd() -> None:
        click.prompt("Port", type=int, max_retries=1)

    res = runner.invoke(cmd, input="bad\\nstill_bad\\n")
    assert res.exit_code == 2
    assert "Maximum prompt retries (1) exceeded" in res.output


def test_prompt_zero_retries_fails_immediately(runner) -> None:
    @click.command()
    def cmd() -> None:
        click.prompt("Count", type=int, max_retries=0)

    res = runner.invoke(cmd, input="abc\\n")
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

    res_fail = runner.invoke(cmd, input="abc\\nxyz\\nabc\\n123\\n")
    assert res_fail.exit_code == 2

    res_ok = runner.invoke(cmd, input="abc\\nxyz\\nabc\\nabc\\n")
    assert res_ok.exit_code == 0
    assert "ok:abc" in res_ok.output


def test_prompt_hidden_input_masks_secret_on_retry_error(runner) -> None:
    @click.command()
    def cmd() -> None:
        click.prompt("Secret", type=int, hide_input=True, max_retries=0)

    res = runner.invoke(cmd, input="topsecret\\n")
    assert res.exit_code == 2
    assert "topsecret" not in res.output


def test_confirm_retry_limits_and_abort(runner) -> None:
    @click.command()
    def cmd() -> None:
        ans = click.confirm("Proceed", default=None, max_retries=1)
        click.echo(f"ans={ans}")

    res_ok = runner.invoke(cmd, input="maybe\\nyes\\n")
    assert res_ok.exit_code == 0
    assert "ans=True" in res_ok.output

    res_fail = runner.invoke(cmd, input="maybe\\nwhat\\n")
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

    ok = runner.invoke(cli, input="bad\\n42\\nmaybe\\ny\\n")
    assert ok.exit_code == 0
    assert "42:True" in ok.output

    bad_opt = runner.invoke(cli, input="bad\\nstill_bad\\n")
    assert bad_opt.exit_code == 2

    bad_flag = runner.invoke(cli, ["--num", "7"], input="maybe\\nstill_bad\\n")
    assert bad_flag.exit_code == 2
'''


def _apply_retry_solution(root: Path) -> None:
    termui = root / "src" / "click" / "termui.py"
    core = root / "src" / "click" / "core.py"

    _replace_once(
        termui,
        """@t.overload
def prompt(
    text: str,
    default: str | None = None,
    hide_input: bool = False,
    confirmation_prompt: bool | str = False,
    type: None = None,
    value_proc: None = None,
    prompt_suffix: str = ": ",
    show_default: bool | str = True,
    err: bool = False,
    show_choices: bool = True,
) -> str: ...


@t.overload
def prompt(
    text: str,
    default: V | str | None = None,
    hide_input: bool = False,
    confirmation_prompt: bool | str = False,
    type: ParamType[V, str] | type[V] | None = None,
    value_proc: t.Callable[[str], V] | None = None,
    prompt_suffix: str = ": ",
    show_default: bool | str = True,
    err: bool = False,
    show_choices: bool = True,
) -> V: ...


def prompt(
    text: str,
    default: V | str | None = None,
    hide_input: bool = False,
    confirmation_prompt: bool | str = False,
    type: ParamType[V, str] | type[V] | None = None,
    value_proc: t.Callable[[str], V] | None = None,
    prompt_suffix: str = ": ",
    show_default: bool | str = True,
    err: bool = False,
    show_choices: bool = True,
) -> V:""",
        """@t.overload
def prompt(
    text: str,
    default: str | None = None,
    hide_input: bool = False,
    confirmation_prompt: bool | str = False,
    type: None = None,
    value_proc: None = None,
    prompt_suffix: str = ": ",
    show_default: bool | str = True,
    err: bool = False,
    show_choices: bool = True,
    max_retries: int | None = None,
) -> str: ...


@t.overload
def prompt(
    text: str,
    default: V | str | None = None,
    hide_input: bool = False,
    confirmation_prompt: bool | str = False,
    type: ParamType[V, str] | type[V] | None = None,
    value_proc: t.Callable[[str], V] | None = None,
    prompt_suffix: str = ": ",
    show_default: bool | str = True,
    err: bool = False,
    show_choices: bool = True,
    max_retries: int | None = None,
) -> V: ...


def prompt(
    text: str,
    default: V | str | None = None,
    hide_input: bool = False,
    confirmation_prompt: bool | str = False,
    type: ParamType[V, str] | type[V] | None = None,
    value_proc: t.Callable[[str], V] | None = None,
    prompt_suffix: str = ": ",
    show_default: bool | str = True,
    err: bool = False,
    show_choices: bool = True,
    max_retries: int | None = None,
) -> V:""",
    )

    _replace_once(
        termui,
        """    if value_proc is None:
        value_proc = convert_type(type, default)""",
        """    if max_retries is not None and max_retries < 0:
        raise ValueError("'max_retries' must be non-negative.")

    if value_proc is None:
        value_proc = convert_type(type, default)""",
    )

    _replace_once(
        termui,
        """    while True:
        while True:
            value = prompt_func(prompt)
            if value:
                break
            elif default is not None:
                # Defaults of any type are accepted and round trip through
                # value_proc like typed input, so the annotation is only
                # accurate for typed input.
                value = t.cast("str", default)
                break
        try:
            result = value_proc(value)
        except UsageError as e:
            message = _mask_hidden_input(e.message, value) if hide_input else e.message
            echo(_("Error: {message}").format(message=message), err=err)
            continue
        if not confirmation_prompt:
            return result
        while True:
            value2 = prompt_func(confirmation_prompt)
            is_empty = not value and not value2
            if value2 or is_empty:
                break
        if value == value2:
            return result
        echo(_("Error: The two entered values do not match."), err=err)""",
        """    failures = 0
    while True:
        while True:
            value = prompt_func(prompt)
            if value:
                break
            elif default is not None:
                # Defaults of any type are accepted and round trip through
                # value_proc like typed input, so the annotation is only
                # accurate for typed input.
                value = t.cast("str", default)
                break
        try:
            result = value_proc(value)
        except UsageError as e:
            message = _mask_hidden_input(e.message, value) if hide_input else e.message
            echo(_("Error: {message}").format(message=message), err=err)
            failures += 1
            if max_retries is not None and failures > max_retries:
                raise UsageError(
                    _("Maximum prompt retries ({max_retries}) exceeded.").format(
                        max_retries=max_retries
                    )
                ) from e
            continue
        if not confirmation_prompt:
            return result
        while True:
            value2 = prompt_func(confirmation_prompt)
            is_empty = not value and not value2
            if value2 or is_empty:
                break
        if value == value2:
            return result
        echo(_("Error: The two entered values do not match."), err=err)
        failures += 1
        if max_retries is not None and failures > max_retries:
            raise UsageError(
                _("Maximum prompt retries ({max_retries}) exceeded.").format(
                    max_retries=max_retries
                )
            )""",
    )

    _replace_once(
        termui,
        """def confirm(
    text: str,
    default: bool | None = False,
    abort: bool = False,
    prompt_suffix: str = ": ",
    show_default: bool = True,
    err: bool = False,
) -> bool:""",
        """def confirm(
    text: str,
    default: bool | None = False,
    abort: bool = False,
    prompt_suffix: str = ": ",
    show_default: bool = True,
    err: bool = False,
    max_retries: int | None = None,
) -> bool:""",
    )

    _replace_once(
        termui,
        """    prompt = _build_prompt(
        text,
        prompt_suffix,
        show_default,
        "y/n" if default is None else ("Y/n" if default else "y/N"),
    )

    while True:
        try:
            value = _readline_prompt(visible_prompt_func, prompt, err).lower().strip()
        except (KeyboardInterrupt, EOFError):
            raise Abort() from None
        if value in ("y", "yes"):
            rv = True
        elif value in ("n", "no"):
            rv = False
        elif default is not None and value == "":
            rv = default
        else:
            echo(_("Error: invalid input"), err=err)
            continue
        break""",
        """    if max_retries is not None and max_retries < 0:
        raise ValueError("'max_retries' must be non-negative.")

    prompt = _build_prompt(
        text,
        prompt_suffix,
        show_default,
        "y/n" if default is None else ("Y/n" if default else "y/N"),
    )

    failures = 0
    while True:
        try:
            value = _readline_prompt(visible_prompt_func, prompt, err).lower().strip()
        except (KeyboardInterrupt, EOFError):
            raise Abort() from None
        if value in ("y", "yes"):
            rv = True
        elif value in ("n", "no"):
            rv = False
        elif default is not None and value == "":
            rv = default
        else:
            echo(_("Error: invalid input"), err=err)
            failures += 1
            if max_retries is not None and failures > max_retries:
                raise UsageError(
                    _("Maximum confirmation retries ({max_retries}) exceeded.").format(
                        max_retries=max_retries
                    )
                )
            continue
        break""",
    )

    _replace_once(
        core,
        """    hide_input: bool
    hidden: bool""",
        """    hide_input: bool
    hidden: bool
    max_retries: int | None""",
    )

    _replace_once(
        core,
        """        hidden: bool = False,
        show_choices: bool = True,
        show_envvar: bool = False,
        deprecated: bool | str = False,
        **attrs: t.Any,
    ) -> None:""",
        """        hidden: bool = False,
        show_choices: bool = True,
        show_envvar: bool = False,
        deprecated: bool | str = False,
        max_retries: int | None = None,
        **attrs: t.Any,
    ) -> None:""",
    )

    _replace_once(
        core,
        """        self.prompt = prompt_text
        self.confirmation_prompt = confirmation_prompt
        self.prompt_required = prompt_required
        self.hide_input = hide_input
        self.hidden = hidden""",
        """        if max_retries is not None and max_retries < 0:
            raise ValueError("'max_retries' must be non-negative.")

        self.prompt = prompt_text
        self.confirmation_prompt = confirmation_prompt
        self.prompt_required = prompt_required
        self.hide_input = hide_input
        self.hidden = hidden
        self.max_retries = max_retries""",
    )

    _replace_once(
        core,
        """            return confirm(self.prompt, default)

        # If show_default is given, provide this to `prompt` as well,
        # otherwise we use `prompt`'s default behavior
        prompt_kwargs: t.Any = {}
        if self.show_default is not None:
            prompt_kwargs["show_default"] = self.show_default

        return prompt(
            self.prompt,
            # Use ``None`` to inform the prompt() function to reiterate until a valid
            # value is provided by the user if we have no default.
            default=self._hide_unset(default),
            type=self.type,
            hide_input=self.hide_input,
            show_choices=self.show_choices,
            confirmation_prompt=self.confirmation_prompt,
            value_proc=lambda x: self.process_value(ctx, x),
            **prompt_kwargs,
        )""",
        """            return confirm(self.prompt, default, max_retries=self.max_retries)

        # If show_default is given, provide this to `prompt` as well,
        # otherwise we use `prompt`'s default behavior
        prompt_kwargs: t.Any = {}
        if self.show_default is not None:
            prompt_kwargs["show_default"] = self.show_default

        return prompt(
            self.prompt,
            # Use ``None`` to inform the prompt() function to reiterate until a valid
            # value is provided by the user if we have no default.
            default=self._hide_unset(default),
            type=self.type,
            hide_input=self.hide_input,
            show_choices=self.show_choices,
            confirmation_prompt=self.confirmation_prompt,
            value_proc=lambda x: self.process_value(ctx, x),
            max_retries=self.max_retries,
            **prompt_kwargs,
        )""",
    )


def _apply_retry_mutant(root: Path) -> None:
    _apply_retry_solution(root)
    # Off-by-one bug in retry limit (>= instead of >) causes 0 retries allowed when max_retries=1
    termui = root / "src" / "click" / "termui.py"
    _replace_once(
        termui,
        """            if max_retries is not None and failures > max_retries:
                raise UsageError(
                    _("Maximum prompt retries ({max_retries}) exceeded.").format(""",
        """            if max_retries is not None and failures >= max_retries:
                raise UsageError(
                    _("Maximum prompt retries ({max_retries}) exceeded.").format(""",
    )


# ---------------------------------------------------------------------------
# 4. Configuration-File Integration
# ---------------------------------------------------------------------------

_CONFIG_INSTRUCTION = """
## Feature Specification: Configuration-File Integration

Add built-in configuration-file loading and `default_map` integration to Click while preserving Click's existing parameter precedence contract.

### Required Public Behavior

1. **`click.load_config(path, *, format=None, section=None) -> dict[str, Any]`**:
   - Load configuration mappings from JSON (`.json`), TOML (`.toml`), or INI (`.ini`, `.cfg`) files.
   - Auto-detect format from the file extension when `format` is `None`; accept explicit `format` (`"json"`, `"toml"`, `"ini"`, case-insensitive).
   - If `section` is specified, extract that section/table, supporting dotted nested paths (e.g. `"tool.myapp"`) for JSON/TOML and section names for INI.
   - Raise `click.FileError` when the file does not exist, and `click.BadParameter` for unsupported formats, malformed file syntax, non-mapping roots, or missing requested sections.
   - Lazy-import optional/heavy stdlib modules (`json`, `tomllib`, `configparser`) inside functions so `import click` stays lightweight.

2. **`Context.apply_config(data, *, override=False) -> dict[str, Any]`**:
   - Merge a configuration mapping `data` into `ctx.default_map` (initializing `{}` if `ctx.default_map` is `None`).
   - Merge nested dictionaries recursively so subcommand defaults are preserved/combined.
   - When `override=False`, existing keys in `ctx.default_map` take precedence over keys in `data`. When `override=True`, keys in `data` overwrite matching keys in `ctx.default_map`.

3. **`@click.config_option(*param_decls, format=None, section=None, override=False, **attrs)`**:
   - Pre-configured eager option (defaulting to `"--config"`, `expose_value=False`, `is_eager=True`).
   - When a config file path is supplied, loads the file via `load_config` and applies it to `ctx.default_map` via `ctx.apply_config` before non-eager parameters are resolved.
   - If a default path is configured and the file does not exist (with `ParameterSource.DEFAULT` and `required=False`), skip cleanly without failing; an explicitly supplied nonexistent path must fail cleanly.
   - Parameter resolution precedence must strictly preserve: CLI argument/flag > environment variable > config file (`ParameterSource.DEFAULT_MAP`) > parameter `default`.
   - Subcommands in a `Group` must automatically receive nested sections from the loaded configuration.
"""

_CONFIG_TESTS = '''from __future__ import annotations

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
    tfile.write_text('[app]\\nport = 8080\\ndebug = true\\n', encoding="utf-8")
    assert click.load_config(tfile, section="app") == {"port": 8080, "debug": True}

    ifile = tmp_path / "cfg.ini"
    ifile.write_text("[serve]\\nhost = 0.0.0.0\\nport = 7070\\n", encoding="utf-8")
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
    cfg.write_text('host = "cfg-host"\\nport = 8100\\nworkers = 4\\n', encoding="utf-8")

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
    assert res.output == "cli-host:9200:4:DEFAULT_MAP\\n"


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
    assert res.output == "verbose=True\\ndeploy:staging:5\\n"


def test_config_option_missing_optional_default_vs_explicit(runner, tmp_path) -> None:
    missing = tmp_path / "nonexistent.json"

    @click.command()
    @click.config_option(default=str(missing))
    @click.option("--name", default="world")
    def greet(name: str) -> None:
        click.echo(f"hi {name}")

    ok = runner.invoke(greet, [])
    assert ok.exit_code == 0
    assert ok.output == "hi world\\n"

    bad = runner.invoke(greet, ["--config", str(missing)])
    assert bad.exit_code != 0
'''


def _apply_config_solution(root: Path) -> None:
    utils = root / "src" / "click" / "utils.py"
    core = root / "src" / "click" / "core.py"
    decorators = root / "src" / "click" / "decorators.py"
    init = root / "src" / "click" / "__init__.py"

    _replace_once(
        utils,
        """def __getattr__(name: str) -> object:""",
        """def load_config(
    path: str | os.PathLike[str],
    *,
    format: str | None = None,
    section: str | None = None,
) -> dict[str, t.Any]:
    \"\"\"Load a configuration mapping from a JSON, TOML, or INI file.

    Uses lazy imports for ``json``, ``tomllib``, and ``configparser`` to keep
    ``import click`` startup lightweight.
    \"\"\"
    import configparser
    import json

    from .exceptions import BadParameter
    from .exceptions import FileError

    path_str = os.fspath(path)
    if not os.path.isfile(path_str):
        raise FileError(path_str, hint="Configuration file does not exist.")

    fmt = format.lower().lstrip(".") if format else os.path.splitext(path_str)[1].lower().lstrip(".")
    if fmt == "cfg":
        fmt = "ini"
    if fmt not in {"json", "toml", "ini"}:
        raise BadParameter(f"Unsupported configuration format: {fmt or 'unknown'!r}.")

    try:
        if fmt == "json":
            with open(path_str, encoding="utf-8") as f:
                data = json.load(f)
        elif fmt == "toml":
            import tomllib

            with open(path_str, "rb") as f:
                data = tomllib.load(f)
        else:
            parser = configparser.ConfigParser()
            with open(path_str, encoding="utf-8") as f:
                parser.read_file(f)
            data = {sec: dict(parser.items(sec)) for sec in parser.sections()}
    except Exception as exc:
        raise BadParameter(
            f"Failed to parse configuration file {path_str!r}: {exc}"
        ) from exc

    if not isinstance(data, dict):
        raise BadParameter("Configuration file root must be a mapping.")

    if section is not None:
        current: t.Any = data
        for part in section.split("."):
            if not isinstance(current, dict) or part not in current:
                raise BadParameter(
                    f"Configuration section {section!r} was not found in {path_str!r}."
                )
            current = current[part]
        if not isinstance(current, dict):
            raise BadParameter(
                f"Configuration section {section!r} must resolve to a mapping."
            )
        return dict(current)

    return dict(data)


def __getattr__(name: str) -> object:""",
    )

    _replace_once(
        core,
        """    def _default_map_has(self, name: str | None) -> bool:""",
        """    def apply_config(
        self,
        data: cabc.Mapping[str, t.Any],
        *,
        override: bool = False,
    ) -> dict[str, t.Any]:
        \"\"\"Merge configuration mapping *data* into :attr:`default_map`.\"\"\"
        if self.default_map is None:
            self.default_map = {}

        def _merge(target: cabc.MutableMapping[str, t.Any], src: cabc.Mapping[str, t.Any]) -> None:
            for key, value in src.items():
                if (
                    key in target
                    and isinstance(target[key], abc.MutableMapping)
                    and isinstance(value, abc.Mapping)
                ):
                    _merge(target[key], value)
                elif override or key not in target:
                    target[key] = dict(value) if isinstance(value, abc.Mapping) else value

        _merge(self.default_map, data)
        return dict(self.default_map)

    def _default_map_has(self, name: str | None) -> bool:""",
    )

    _replace_once(
        decorators,
        """    kwargs.setdefault("callback", show_help)

    return option(*param_decls, **kwargs)""",
        """    kwargs.setdefault("callback", show_help)

    return option(*param_decls, **kwargs)


def config_option(
    *param_decls: str,
    format: str | None = None,
    section: str | None = None,
    override: bool = False,
    **kwargs: t.Any,
) -> t.Callable[[FC], FC]:
    \"\"\"Pre-configured eager option that loads a configuration file into ``ctx.default_map``.\"\"\"
    from .core import ParameterSource
    from .types import Path as PathType
    from .utils import load_config

    def _load_config_callback(
        ctx: Context, param: Parameter, value: t.Any
    ) -> None:
        if not value or ctx.resilient_parsing:
            return
        source = ctx.get_parameter_source(param.name or "")
        if (
            source is ParameterSource.DEFAULT
            and not param.required
            and not os.path.isfile(os.fspath(value))
        ):
            return
        data = load_config(value, format=format, section=section)
        ctx.apply_config(data, override=override)

    if not param_decls:
        param_decls = ("--config",)

    kwargs.setdefault("type", PathType(dir_okay=False, resolve_path=False))
    kwargs.setdefault("expose_value", False)
    kwargs.setdefault("is_eager", True)
    kwargs.setdefault("help", _("Load option defaults from a configuration file."))
    kwargs["callback"] = _load_config_callback
    return option(*param_decls, **kwargs)""",
    )

    _replace_once(
        decorators,
        """import inspect""",
        """import inspect
import os""",
    )

    _replace_once(
        init,
        """from .decorators import command as command""",
        """from .decorators import command as command
from .decorators import config_option as config_option""",
    )

    _replace_once(
        init,
        """from .utils import get_app_dir as get_app_dir""",
        """from .utils import get_app_dir as get_app_dir
from .utils import load_config as load_config""",
    )


def _apply_config_mutant(root: Path) -> None:
    _apply_config_solution(root)
    # Break override=False so config clobbers pre-existing default_map values
    core = root / "src" / "click" / "core.py"
    _replace_once(
        core,
        """                elif override or key not in target:""",
        """                elif True or key not in target:""",
    )


# ---------------------------------------------------------------------------
# 5. Command Lifecycle Hooks
# ---------------------------------------------------------------------------

_HOOKS_INSTRUCTION = """
## Feature Specification: Command Lifecycle Hooks

Add structured `before_invoke`, `after_invoke`, and `on_error` lifecycle hooks to `click.Command` and `click.Group`.

### Required Public Behavior

1. **Hook Registration**:
   - `Command.__init__` (and therefore `Group`, `@click.command(...)`, `@click.group(...)`, `@group.command(...)`, `@group.group(...)`) must accept:
     - `before_invoke`: single callable `(ctx) -> Any` or sequence of callables.
     - `after_invoke`: single callable `(ctx, result) -> Any` or sequence of callables.
     - `on_error`: single callable `(ctx, exc) -> Any` or sequence of callables.
   - `Command` must also expose decorator/registration methods:
     - `@cmd.before_invoke`
     - `@cmd.after_invoke`
     - `@cmd.on_error`
     Each method appends the hook in FIFO registration order and returns the decorated function unchanged.

2. **Execution Semantics and Ordering**:
   - `before_invoke(ctx)` hooks run in registration order immediately before the command callback executes (after parameter parsing succeeds). They can inspect/mutate `ctx.params`, `ctx.obj`, or `ctx.meta`.
   - If a `before_invoke` hook raises an exception, the command callback and `after_invoke` hooks do not run; `on_error` hooks run instead.
   - `after_invoke(ctx, result)` hooks run in registration order after the command succeeds, receiving `(ctx, result)`. Hook return values are ignored so the command's own return value is preserved.
   - If an `after_invoke` hook raises an exception, `on_error` hooks run.
   - `on_error(ctx, exc)` hooks run in registration order whenever an exception occurs during `before_invoke`, command/subcommand execution, or `after_invoke` (excluding clean `click.exceptions.Exit(0)`). Original exceptions continue propagating.

3. **Group & Subcommand Interaction**:
   - On a `Group`, `group.before_invoke` runs before the group's callback and subcommand dispatch; `group.after_invoke` runs after the group's subcommand and `result_callback` complete, receiving the final group result.
   - Subcommands run their own `before_invoke`, callback, `after_invoke`, and `on_error` hooks independently; errors uncaught by a subcommand also trigger the parent group's `on_error` hooks.
   - Deprecated command warnings and `Command.to_info_dict()` behavior must remain intact.
"""

_HOOKS_TESTS = '''from __future__ import annotations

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
'''


def _apply_hooks_solution(root: Path) -> None:
    core = root / "src" / "click" / "core.py"

    _replace_once(
        core,
        """    hidden: bool
    deprecated: bool | str

    def __init__(
        self,
        name: str | None,
        context_settings: cabc.MutableMapping[str, t.Any] | None = None,
        callback: t.Callable[..., t.Any] | None = None,
        params: list[Parameter] | None = None,
        help: str | None = None,
        epilog: str | None = None,
        short_help: str | None = None,
        options_metavar: str | None = "[OPTIONS]",
        add_help_option: bool = True,
        no_args_is_help: bool = False,
        hidden: bool = False,
        deprecated: bool | str = False,
    ) -> None:""",
        """    hidden: bool
    deprecated: bool | str
    _before_invoke_hooks: list[t.Callable[[Context], t.Any]]
    _after_invoke_hooks: list[t.Callable[[Context, t.Any], t.Any]]
    _on_error_hooks: list[t.Callable[[Context, BaseException], t.Any]]

    def __init__(
        self,
        name: str | None,
        context_settings: cabc.MutableMapping[str, t.Any] | None = None,
        callback: t.Callable[..., t.Any] | None = None,
        params: list[Parameter] | None = None,
        help: str | None = None,
        epilog: str | None = None,
        short_help: str | None = None,
        options_metavar: str | None = "[OPTIONS]",
        add_help_option: bool = True,
        no_args_is_help: bool = False,
        hidden: bool = False,
        deprecated: bool | str = False,
        before_invoke: t.Callable[[Context], t.Any]
        | cabc.Sequence[t.Callable[[Context], t.Any]]
        | None = None,
        after_invoke: t.Callable[[Context, t.Any], t.Any]
        | cabc.Sequence[t.Callable[[Context, t.Any], t.Any]]
        | None = None,
        on_error: t.Callable[[Context, BaseException], t.Any]
        | cabc.Sequence[t.Callable[[Context, BaseException], t.Any]]
        | None = None,
    ) -> None:""",
    )

    _replace_once(
        core,
        """        self.no_args_is_help = no_args_is_help
        self.hidden = hidden
        self.deprecated = deprecated""",
        """        self.no_args_is_help = no_args_is_help
        self.hidden = hidden
        self.deprecated = deprecated
        self._before_invoke_hooks = _normalize_hooks(before_invoke)
        self._after_invoke_hooks = _normalize_hooks(after_invoke)
        self._on_error_hooks = _normalize_hooks(on_error)""",
    )

    _replace_once(
        core,
        """def _format_deprecated_suffix(deprecated: bool | str) -> str:""",
        """def _normalize_hooks(hooks: t.Any) -> list[t.Any]:
    if hooks is None:
        return []
    if callable(hooks):
        return [hooks]
    return list(hooks)


def _format_deprecated_suffix(deprecated: bool | str) -> str:""",
    )

    _replace_once(
        core,
        """    def invoke(self, ctx: Context) -> t.Any:
        \"\"\"Given a context, this invokes the attached callback (if it exists)
        in the right way.
        \"\"\"
        if self.deprecated:
            message = _(
                "DeprecationWarning: The command {name!r} is deprecated.{extra_message}"
            ).format(
                name=self.name,
                extra_message=_format_deprecated_suffix(self.deprecated),
            )
            echo(style(message, fg="red"), err=True)

        if self.callback is not None:
            return ctx.invoke(self.callback, **ctx.params)""",
        """    def before_invoke(self, func: F) -> F:
        \"\"\"Register a hook called with ``(ctx)`` before the command runs.\"\"\"
        self._before_invoke_hooks.append(func)
        return func

    def after_invoke(self, func: F) -> F:
        \"\"\"Register a hook called with ``(ctx, result)`` after the command succeeds.\"\"\"
        self._after_invoke_hooks.append(func)
        return func

    def on_error(self, func: F) -> F:
        \"\"\"Register a hook called with ``(ctx, exc)`` when command execution raises.\"\"\"
        self._on_error_hooks.append(func)
        return func

    def _run_with_hooks(self, ctx: Context, fn: t.Callable[[], t.Any]) -> t.Any:
        try:
            for hook in self._before_invoke_hooks:
                hook(ctx)
            result = fn()
            for hook in self._after_invoke_hooks:
                hook(ctx, result)
            return result
        except BaseException as exc:
            if isinstance(exc, Exit) and exc.exit_code == 0:
                raise
            for hook in self._on_error_hooks:
                hook(ctx, exc)
            raise

    def _invoke_callback(self, ctx: Context) -> t.Any:
        if self.deprecated:
            message = _(
                "DeprecationWarning: The command {name!r} is deprecated.{extra_message}"
            ).format(
                name=self.name,
                extra_message=_format_deprecated_suffix(self.deprecated),
            )
            echo(style(message, fg="red"), err=True)

        if self.callback is not None:
            return ctx.invoke(self.callback, **ctx.params)
        return None

    def invoke(self, ctx: Context) -> t.Any:
        \"\"\"Given a context, this invokes the attached callback (if it exists)
        in the right way.
        \"\"\"
        return self._run_with_hooks(ctx, lambda: self._invoke_callback(ctx))""",
    )

    _replace_once(
        core,
        """        if not ctx._protected_args:
            if self.invoke_without_command:
                # No subcommand was invoked, so the result callback is
                # invoked with the group return value for regular
                # groups, or an empty list for chained groups.
                with ctx:
                    rv = super().invoke(ctx)
                    return _process_result([] if self.chain else rv)
            ctx.fail(_("Missing command."))

        # Fetch args back out
        args = [*ctx._protected_args, *ctx.args]
        ctx.args = []
        ctx._protected_args = []

        # If we're not in chain mode, we only allow the invocation of a
        # single command but we also inform the current context about the
        # name of the command to invoke.
        if not self.chain:
            # Make sure the context is entered so we do not clean up
            # resources until the result processor has worked.
            with ctx:
                cmd_name, cmd, args = self.resolve_command(ctx, args)
                assert cmd is not None
                ctx.invoked_subcommand = cmd_name
                super().invoke(ctx)
                sub_ctx = cmd.make_context(cmd_name, args, parent=ctx)
                with sub_ctx:
                    return _process_result(sub_ctx.command.invoke(sub_ctx))

        # In chain mode we create the contexts step by step, but after the
        # base command has been invoked.  Because at that point we do not
        # know the subcommands yet, the invoked subcommand attribute is
        # set to ``*`` to inform the command that subcommands are executed
        # but nothing else.
        with ctx:
            ctx.invoked_subcommand = "*" if args else None
            super().invoke(ctx)

            # Otherwise we make every single context and invoke them in a
            # chain.  In that case the return value to the result processor
            # is the list of all invoked subcommand's results.
            contexts = []
            while args:
                cmd_name, cmd, args = self.resolve_command(ctx, args)
                assert cmd is not None
                sub_ctx = cmd.make_context(
                    cmd_name,
                    args,
                    parent=ctx,
                    allow_extra_args=True,
                    allow_interspersed_args=False,
                )
                contexts.append(sub_ctx)
                args, sub_ctx.args = sub_ctx.args, []

            rv = []
            for sub_ctx in contexts:
                with sub_ctx:
                    rv.append(sub_ctx.command.invoke(sub_ctx))
            return _process_result(rv)""",
        """        def _run_group() -> t.Any:
            if not ctx._protected_args:
                if self.invoke_without_command:
                    # No subcommand was invoked, so the result callback is
                    # invoked with the group return value for regular
                    # groups, or an empty list for chained groups.
                    with ctx:
                        rv = self._invoke_callback(ctx)
                        return _process_result([] if self.chain else rv)
                ctx.fail(_("Missing command."))

            # Fetch args back out
            args = [*ctx._protected_args, *ctx.args]
            ctx.args = []
            ctx._protected_args = []

            # If we're not in chain mode, we only allow the invocation of a
            # single command but we also inform the current context about the
            # name of the command to invoke.
            if not self.chain:
                # Make sure the context is entered so we do not clean up
                # resources until the result processor has worked.
                with ctx:
                    cmd_name, cmd, args = self.resolve_command(ctx, args)
                    assert cmd is not None
                    ctx.invoked_subcommand = cmd_name
                    self._invoke_callback(ctx)
                    sub_ctx = cmd.make_context(cmd_name, args, parent=ctx)
                    with sub_ctx:
                        return _process_result(sub_ctx.command.invoke(sub_ctx))

            # In chain mode we create the contexts step by step, but after the
            # base command has been invoked.  Because at that point we do not
            # know the subcommands yet, the invoked subcommand attribute is
            # set to ``*`` to inform the command that subcommands are executed
            # but nothing else.
            with ctx:
                ctx.invoked_subcommand = "*" if args else None
                self._invoke_callback(ctx)

                # Otherwise we make every single context and invoke them in a
                # chain.  In that case the return value to the result processor
                # is the list of all invoked subcommand's results.
                contexts = []
                while args:
                    cmd_name, cmd, args = self.resolve_command(ctx, args)
                    assert cmd is not None
                    sub_ctx = cmd.make_context(
                        cmd_name,
                        args,
                        parent=ctx,
                        allow_extra_args=True,
                        allow_interspersed_args=False,
                    )
                    contexts.append(sub_ctx)
                    args, sub_ctx.args = sub_ctx.args, []

                rv = []
                for sub_ctx in contexts:
                    with sub_ctx:
                        rv.append(sub_ctx.command.invoke(sub_ctx))
                return _process_result(rv)

        return self._run_with_hooks(ctx, _run_group)""",
    )


def _apply_hooks_mutant(root: Path) -> None:
    _apply_hooks_solution(root)
    # Break after_invoke error skipping: run after_invoke even when before_invoke failed? Or skip on_error!
    core = root / "src" / "click" / "core.py"
    _replace_once(
        core,
        """            for hook in self._on_error_hooks:
                hook(ctx, exc)""",
        """            pass""",
    )


BLUEPRINTS: dict[str, FeatureBlueprint] = {
    "feat-command-aliases": FeatureBlueprint(
        feature_id="feat-command-aliases",
        instruction_details=_ALIASES_INSTRUCTION.strip(),
        feature_tests=_ALIASES_TESTS.strip() + "\n",
        test_node_ids=[
            "tests/test_feature.py::test_command_aliases_attribute_normalized",
            "tests/test_feature.py::test_invalid_empty_alias_raises",
            "tests/test_feature.py::test_invoke_canonical_and_alias_names",
            "tests/test_feature.py::test_list_commands_returns_canonical_only",
            "tests/test_feature.py::test_add_command_extra_aliases_and_group_init",
            "tests/test_feature.py::test_alias_collision_detection",
            "tests/test_feature.py::test_help_displays_aliases_and_skips_hidden",
            "tests/test_feature.py::test_alias_with_subgroup_and_token_normalize",
            "tests/test_feature.py::test_alias_chain_and_shell_completion",
        ],
        regression_test_files=[
            "tests/test_commands.py",
            "tests/test_formatting.py",
            "tests/test_shell_completion.py",
            "tests/test_normalization.py",
            "tests/test_info_dict.py",
            "tests/test_imports.py",
        ],
        apply_solution=_apply_aliases_solution,
        apply_mutant=_apply_aliases_mutant,
        mutant_description="Disabled alias collision check in Group._register_command_aliases.",
    ),
    "feat-option-constraints": FeatureBlueprint(
        feature_id="feat-option-constraints",
        instruction_details=_CONSTRAINTS_INSTRUCTION.strip(),
        feature_tests=_CONSTRAINTS_TESTS.strip() + "\n",
        test_node_ids=[
            "tests/test_feature.py::test_mutually_exclusive_basic_and_default_flag",
            "tests/test_feature.py::test_mutually_exclusive_required_and_help",
            "tests/test_feature.py::test_required_together",
            "tests/test_feature.py::test_requires_and_conflicts",
            "tests/test_feature.py::test_envvar_and_default_map_sources_count_as_provided",
            "tests/test_feature.py::test_custom_error_message_and_group_constraints",
            "tests/test_feature.py::test_invalid_constraint_definitions_and_resilient_parsing",
        ],
        regression_test_files=[
            "tests/test_options.py",
            "tests/test_defaults.py",
            "tests/test_basic.py",
            "tests/test_context.py",
            "tests/test_info_dict.py",
            "tests/test_imports.py",
        ],
        apply_solution=_apply_constraints_solution,
        apply_mutant=_apply_constraints_mutant,
        mutant_description="Treated ParameterSource.DEFAULT as user-provided in OptionConstraint._is_provided.",
    ),
    "feat-retry-prompts": FeatureBlueprint(
        feature_id="feat-retry-prompts",
        instruction_details=_RETRY_INSTRUCTION.strip(),
        feature_tests=_RETRY_TESTS.strip() + "\n",
        test_node_ids=[
            "tests/test_feature.py::test_prompt_succeeds_within_retry_limit",
            "tests/test_feature.py::test_prompt_exhausts_retries_and_fails",
            "tests/test_feature.py::test_prompt_zero_retries_fails_immediately",
            "tests/test_feature.py::test_prompt_negative_retries_raises_value_error",
            "tests/test_feature.py::test_prompt_confirmation_mismatch_counts_against_retries",
            "tests/test_feature.py::test_prompt_hidden_input_masks_secret_on_retry_error",
            "tests/test_feature.py::test_confirm_retry_limits_and_abort",
            "tests/test_feature.py::test_option_prompt_forwards_max_retries",
        ],
        regression_test_files=[
            "tests/test_termui.py",
            "tests/test_utils/test_prompt.py",
            "tests/test_utils/test_confirm.py",
            "tests/test_options.py",
            "tests/test_imports.py",
        ],
        apply_solution=_apply_retry_solution,
        apply_mutant=_apply_retry_mutant,
        mutant_description="Introduced off-by-one retry limit check (failures >= max_retries).",
    ),
    "feat-config-integration": FeatureBlueprint(
        feature_id="feat-config-integration",
        instruction_details=_CONFIG_INSTRUCTION.strip(),
        feature_tests=_CONFIG_TESTS.strip() + "\n",
        test_node_ids=[
            "tests/test_feature.py::test_load_config_json_toml_ini",
            "tests/test_feature.py::test_load_config_errors",
            "tests/test_feature.py::test_context_apply_config_merge_and_override",
            "tests/test_feature.py::test_config_option_precedence_cli_env_config_default",
            "tests/test_feature.py::test_config_option_with_group_and_subcommands",
            "tests/test_feature.py::test_config_option_missing_optional_default_vs_explicit",
        ],
        regression_test_files=[
            "tests/test_defaults.py",
            "tests/test_context.py",
            "tests/test_options.py",
            "tests/test_imports.py",
        ],
        apply_solution=_apply_config_solution,
        apply_mutant=_apply_config_mutant,
        mutant_description="Forced Context.apply_config to overwrite existing default_map keys even when override=False.",
    ),
    "feat-lifecycle-hooks": FeatureBlueprint(
        feature_id="feat-lifecycle-hooks",
        instruction_details=_HOOKS_INSTRUCTION.strip(),
        feature_tests=_HOOKS_TESTS.strip() + "\n",
        test_node_ids=[
            "tests/test_feature.py::test_command_hooks_execution_order_and_return_value",
            "tests/test_feature.py::test_before_hook_error_skips_body_and_after_runs_on_error",
            "tests/test_feature.py::test_body_and_after_error_trigger_on_error",
            "tests/test_feature.py::test_group_and_subcommand_hook_ordering",
            "tests/test_feature.py::test_subcommand_error_propagates_to_group_on_error",
            "tests/test_feature.py::test_help_exit_zero_does_not_trigger_on_error",
        ],
        regression_test_files=[
            "tests/test_commands.py",
            "tests/test_context.py",
            "tests/test_chain.py",
            "tests/test_basic.py",
            "tests/test_info_dict.py",
            "tests/test_imports.py",
        ],
        apply_solution=_apply_hooks_solution,
        apply_mutant=_apply_hooks_mutant,
        mutant_description="Disabled on_error hook invocation inside Command._run_with_hooks.",
    ),
}
