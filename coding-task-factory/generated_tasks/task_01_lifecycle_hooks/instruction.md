# Command Lifecycle Hooks

## Repository Context
- Target Project: `click` (`https://github.com/pallets/click`)
- Base Commit: `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`
- License: `BSD-3-Clause`
- Language / Test Runner: `Python` / `pytest`

## Problem Statement
Click only provides Group.result_callback() for post-execution on groups, leaving standalone commands and subcommands without structured before_invoke, after_invoke, or on_error lifecycle hooks.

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

## Implementation Constraints
- Modify the repository in `/app` starting cleanly from commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`.
- Preserve all existing public APIs, CLI behavior, `to_info_dict()` schemas, and light top-level import behavior (`tests/test_imports.py`).
- Ensure your implementation introduces no Python warnings under Click's strict `filterwarnings = ["error"]` pytest configuration.
- Do not modify existing Click regression tests merely to force passing behavior.
