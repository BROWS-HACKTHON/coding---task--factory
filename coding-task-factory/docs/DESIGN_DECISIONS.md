# Design Decisions & Portfolio Rationale

## 1. Portfolio Diversity Decision (Replacing Phase 1 Parameter-Type Clones)

The Phase 1 competition prototype pack contained five `ParamType` tasks (`JsonParamType`, `DurationParamType`, `UrlParamType`, `EmailParamType`, `PathListParamType`). As identified in `PHASE_1_ENGINEERING_AUDIT.md`, submitting five tasks targeting the same `ParamType.convert` extension point yields low behavioral diversity.

Our factory explicitly models extension-point diversity in Stage 5 (`task_planner.py`):
- `feat-lifecycle-hooks` targets `lifecycle_execution` (`Command` / `Group` execution hooks)
- `feat-retry-prompts` targets `interactive_prompting` (`termui.prompt` / `confirm` / `Option`)
- `feat-option-constraints` targets `parameter_validation` (`MutuallyExclusive`, `RequiredTogether`, `Requires`, `Conflicts`, `@click.constraint`)
- `feat-config-integration` targets `context_defaults` (`load_config`, `Context.apply_config`, `@click.config_option`)
- `feat-command-aliases` targets `command_dispatch` (`Command.aliases`, `Group` resolution, help formatting, shell completion)

Meanwhile, the three prototype `ParamType` candidates, a synthetic bug-fix proposal, an `AliasedGroup` recipe duplicate, and a vague untestable proposal are included in Stage 3 discovery so Stage 4 and Stage 5 demonstrably filter and reject them with logged evidence.

## 2. Offline-First Deterministic Architecture

Per security and reliability requirements, the factory does not depend on external paid LLM APIs. Stage 3 supports an optional `hybrid` mode if an API key is explicitly provided, while `deterministic` mode executes end-to-end offline using AST analysis and verified synthesis blueprints.

## 3. Preserving Click 8.5.1 Invariants

Inspection of Click 8.5.1 tests revealed two strict invariants:
1. `tests/test_imports.py` enforces an allowlist of stdlib modules imported at `import click` time (`json` and `tomllib` are excluded). Therefore, `load_config()` lazy-imports `json`, `tomllib`, and `configparser` inside the function body.
2. `tests/test_info_dict.py` asserts exact dictionary equality on `Command.to_info_dict()` and `Group.to_info_dict()`. Therefore, new attributes (`aliases`, `constraints`, hooks) do not inject unexpected keys into `to_info_dict()`.

## 4. Harbor 0.25.0 Schema & Verifier Contract

Inspecting the installed `harbor==0.25.0` package (`harbor.models.task.config.TaskConfig` and `harbor.lint.task`) revealed:
- `TaskConfig` uses `schema_version = "1.4"` and accepts arbitrary task provenance keys under `[metadata]` (`base_commit`, `repository_url`, `license`).
- `[environment]` uses `memory_mb`, `storage_mb`, and `network_mode` (replacing deprecated `memory`, `storage`, and `allow_internet`).
- `OracleAgent` executes `/solution/solve.sh` inside the container, while `Verifier` executes `/tests/test.sh` and reads `/logs/verifier/reward.txt`.
- Every generated `solution/` ships both `reference.patch` (spec requirement) and `solve.sh` (`git apply /solution/reference.patch`).
- Every generated `tests/` ships `test_feature.py`, `fail_to_pass.json`, `pass_to_pass.json`, `test.sh`, and `run_verifier.py` implementing the exact Participant Guide reward formula (`0.0` if any regression test fails; otherwise `passed_f2p / total_f2p`).
