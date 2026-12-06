# Coding Task Factory — Innodata AI Hackathon (Track 1)

An automated, repeatable **Coding Task Factory** (`task_factory`) that ingests a Git repository, analyzes its codebase and test suite, discovers and novelty-filters feature-development proposals, selects a diverse portfolio of five distinct features, generates Harbor `0.25.x` task packages, verifies baseline/oracle/mutation behavior in isolated snapshots, and validates every task inside Docker using Harbor (`nop` and `oracle`).

## Selected Target Repository

- **Repository**: `pallets/click` (`https://github.com/pallets/click`)
- **Pinned Release / Base Commit**: `8.5.1` (`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`)
- **License**: `BSD-3-Clause`
- **Test Runner**: `pytest` (`pyproject.toml` `[dependency-groups].tests`)

## Generated 5-Task Feature Portfolio

| Rank | Task ID | Feature | Extension Point | Score |
|---:|---|---|---|---:|
| 1 | `task_01_lifecycle_hooks` | Command Lifecycle Hooks (`before_invoke`, `after_invoke`, `on_error`) | `lifecycle_execution` | 0.9396 |
| 2 | `task_02_retry_prompts` | Retry-Limited Interactive Prompts (`max_retries` on `prompt`, `confirm`, `Option`) | `interactive_prompting` | 0.9396 |
| 3 | `task_03_option_constraints` | Declarative Option Constraints (`MutuallyExclusive`, `RequiredTogether`, `Requires`, `Conflicts`) | `parameter_validation` | 0.9316 |
| 4 | `task_04_config_integration` | Configuration-File Integration (`load_config`, `apply_config`, `@click.config_option`) | `context_defaults` | 0.9180 |
| 5 | `task_05_command_aliases` | Built-in Command Aliases (`Command(aliases=...)`, `Group` resolution, help & completion) | `command_dispatch` | 0.8996 |

## Prerequisites

- Windows PowerShell (or cross-platform Python 3.11+)
- Python `3.13.14` (tested)
- Git `2.54+`
- Docker Desktop running in Linux container mode
- Harbor `0.25.0` (`pip install "harbor==0.25.*"`)

## Installation & Quick Start

```powershell
cd "C:\Users\Ellur Gowrav\coding-task-factory"
.\scripts\setup.ps1
```

Or manually:

```powershell
cd "C:\Users\Ellur Gowrav\coding-task-factory"
python -m pip install --no-deps -e .
python -m pytest tests/
```

## CLI Commands

```powershell
# Stage 1-2: Ingest and analyze repository AST/tests/docs
python -m task_factory.cli inspect

# Stage 3-5: Discover, novelty-filter, and select top 5 diverse features
python -m task_factory.cli discover

# Stage 6: Generate all 5 Harbor task packages (supports --dry-run)
python -m task_factory.cli generate

# Stage 7-8: Run local regression/mutation + Harbor NOP & Oracle Docker validations
python -m task_factory.cli validate --harbor --full-suite

# Stage 9: Regenerate consolidated reports
python -m task_factory.cli report

# Full end-to-end pipeline (Stages 1-9)
python -m task_factory.cli run-all --harbor --full-suite
```

Equivalent PowerShell scripts are provided in `scripts/`:
- `scripts\setup.ps1`
- `scripts\run_factory.ps1`
- `scripts\validate_tasks.ps1`
- `scripts\package_submission.ps1`

## Project Structure

- `config/factory.yaml` — Pipeline, repository, Docker, Harbor, and scoring configuration
- `src/task_factory/` — Modular Stage 1–9 implementation (`repository.py`, `commit_manager.py`, `repository_analyzer.py`, `feature_discovery.py`, `novelty_checker.py`, `task_planner.py`, `feature_blueprints.py`, `*_generator.py`, `regression_collector.py`, `package_validator.py`, `harbor_runner.py`, `result_collector.py`, `report_generator.py`, `pipeline.py`, `cli.py`)
- `templates/` — Jinja2/string templates for `instruction.md`, `task.toml`, `Dockerfile`, `solve.sh`, `test.sh`, `run_verifier.py`
- `tests/` — Factory unit and integration tests
- `generated_tasks/` — Five validated Harbor 0.25.0 task packages
- `output/reports/`, `output/metrics/`, `output/logs/`, `output/harbor_trials/` — Generated artifacts and validation logs
- `docs/` — Architecture, design decisions, requirements traceability, validation report, demo script, and presentation outline

## Known Limitations

- **Offline Novelty Verification**: In deterministic mode, novelty checks inspect the pinned repository's source AST, tests, docs, examples, and `CHANGES.md`. Upstream GitHub PRs or third-party ecosystem packages (such as `cloup` or `click-extra`) beyond commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1` are not queried offline.
- **Blueprint Scope**: Automated implementation synthesis (`feature_blueprints.py`) currently targets `pallets/click` 8.5.1 extension points; onboarding another starter repository (`zod` or `jsoncpp`) requires adding corresponding blueprints or enabling `hybrid` LLM synthesis.
- **Harbor `shared-verifier` Rule**: `harbor lint` reports the informational `shared-verifier` finding because coding-task evaluation verifies agent edits directly inside `/app`.
