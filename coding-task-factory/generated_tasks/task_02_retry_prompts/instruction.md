# Retry-Limited Interactive Prompts

## Repository Context
- Target Project: `click` (`https://github.com/pallets/click`)
- Base Commit: `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`
- License: `BSD-3-Clause`
- Language / Test Runner: `Python` / `pytest`

## Problem Statement
click.prompt() and click.confirm() loop indefinitely when validation fails or confirmation inputs mismatch, risking infinite hangs in automated or interactive workflows.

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

## Implementation Constraints
- Modify the repository in `/app` starting cleanly from commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`.
- Preserve all existing public APIs, CLI behavior, `to_info_dict()` schemas, and light top-level import behavior (`tests/test_imports.py`).
- Ensure your implementation introduces no Python warnings under Click's strict `filterwarnings = ["error"]` pytest configuration.
- Do not modify existing Click regression tests merely to force passing behavior.
