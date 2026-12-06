# Built-in Command Aliases

## Repository Context
- Target Project: `click` (`https://github.com/pallets/click`)
- Base Commit: `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`
- License: `BSD-3-Clause`
- Language / Test Runner: `Python` / `pytest`

## Problem Statement
Click only documents a manual Group subclass recipe in examples/aliases and lacks first-class command alias registration, collision checking, help formatting, and shell completion for aliases.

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

## Implementation Constraints
- Modify the repository in `/app` starting cleanly from commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`.
- Preserve all existing public APIs, CLI behavior, `to_info_dict()` schemas, and light top-level import behavior (`tests/test_imports.py`).
- Ensure your implementation introduces no Python warnings under Click's strict `filterwarnings = ["error"]` pytest configuration.
- Do not modify existing Click regression tests merely to force passing behavior.
