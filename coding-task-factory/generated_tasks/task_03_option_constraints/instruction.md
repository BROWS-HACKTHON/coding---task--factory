# Declarative Option Constraints

## Repository Context
- Target Project: `click` (`https://github.com/pallets/click`)
- Base Commit: `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`
- License: `BSD-3-Clause`
- Language / Test Runner: `Python` / `pytest`

## Problem Statement
Click provides no declarative API for cross-parameter rules such as mutually exclusive options, required-together groups, dependency requirements, or pairwise conflicts, forcing users to write ad-hoc callbacks.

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

## Implementation Constraints
- Modify the repository in `/app` starting cleanly from commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`.
- Preserve all existing public APIs, CLI behavior, `to_info_dict()` schemas, and light top-level import behavior (`tests/test_imports.py`).
- Ensure your implementation introduces no Python warnings under Click's strict `filterwarnings = ["error"]` pytest configuration.
- Do not modify existing Click regression tests merely to force passing behavior.
