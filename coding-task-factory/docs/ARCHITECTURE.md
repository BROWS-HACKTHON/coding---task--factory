# Coding Task Factory Architecture

## Overview

The Coding Task Factory (`task_factory`) is an automated 9-stage pipeline that ingests a Git software repository at an immutable release commit, analyzes its AST and test structure, discovers and novelty-filters candidate feature proposals, selects a diverse portfolio of five substantively distinct features, synthesizes Harbor 0.25.x task packages, verifies baseline/oracle/mutation behavior locally, and validates every task inside isolated Docker containers using Harbor (`nop` and `oracle` agents).

## Pipeline Stages

1. **Stage 1 — Repository Ingestion (`repository.py`, `commit_manager.py`)**
   - Validates local Git repository path, remote URL, working-tree cleanliness, and existence of the exact 40-char `base_commit` (`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`).
   - Detects language (`Python`), package manager (`pip/flit`), test runner (`pytest`), Python requirement (`>=3.10`), and license (`BSD-3-Clause`).
   - Creates isolated clones (`git clone --local --no-checkout` + detached checkout) under `output/worktrees/` so the source Click repository is never mutated.

2. **Stage 2 — Repository Analysis (`repository_analyzer.py`)**
   - Parses `pyproject.toml`, `CHANGES.md`, `docs/`, `examples/`, `src/click/`, and `tests/`.
   - Uses Python `ast` to catalog classes, methods, functions, parameter lists, `__all__` exports, and test node identifiers.
   - Maps architectural extension points (`command_dispatch`, `parameter_validation`, `interactive_prompting`, `context_defaults`, `lifecycle_execution`, `param_types`, `help_formatting`, `shell_completion`).

3. **Stage 3 — Feature Discovery (`feature_discovery.py`)**
   - Generates candidate feature proposals grounded in the repository's detected extension points (supporting deterministic offline synthesis by default, with an optional `hybrid` LLM hook).
   - Evaluates both core architectural feature ideas and negative-control / prototype candidates (e.g., `ParamType` clones, bug-fix proposals, and example-recipe duplicates).

4. **Stage 4 — Novelty & Quality Filtering (`novelty_checker.py`)**
   - Rejects bug-fix-only proposals (`rejected_bug_fix`), underspecified/untestable proposals (`rejected_untestable`), proposals whose symbols already exist in source AST or repository examples (`rejected_existing_feature`), and near-duplicate proposals using Jaccard similarity (`rejected_duplicate`).
   - Records file/line `EvidenceHit` traces and an explicit offline `uncertainty_note`.

5. **Stage 5 — Diversity-Aware Task Selection (`task_planner.py`)**
   - Scores surviving candidates across 7 weighted dimensions: `feature_distinctness`, `implementation_feasibility`, `user_value`, `testability`, `repository_fit`, `novelty_evidence`, and `regression_safety`.
   - Applies a greedy diversity penalty (`-0.25` per repeated `extension_point`) to prevent portfolio collapse onto a single extension point (such as five `ParamType` wrappers).

6. **Stage 6 — Task Package Generation (`task_generator.py` & sub-generators)**
   - Generates five independent packages under `generated_tasks/`:
     - `instruction.md` (clean specification, zero patch/test leakage)
     - `task.toml` (Harbor 0.25.0 `schema_version = "1.4"`, full `base_commit`, license, resource limits)
     - `environment/Dockerfile` (pinned `python:3.13-slim`, pinned Click `8.5.1` commit verification, pinned `flit_core==3.12.0` & `pytest==9.2.0`)
     - `solution/reference.patch` (unified `git diff` generated dynamically from an isolated snapshot) + `solution/solve.sh`
     - `tests/test_feature.py`, `tests/fail_to_pass.json`, `tests/pass_to_pass.json`, `tests/test.sh`, `tests/run_verifier.py`

7. **Stage 7 — Regression & Mutation Verification (`regression_collector.py`)**
   - Executes `pass_to_pass` and `fail_to_pass` tests in isolated snapshots before and after `git apply reference.patch` (plus optional full upstream suite and mutation checks).

8. **Stage 8 — Package & Harbor Validation (`package_validator.py`, `harbor_runner.py`)**
   - Validates file layout, `TaskConfig` schema via Harbor 0.25.0, `harbor lint`, and `git apply --check`.
   - Runs `harbor run -p <task_dir> -a nop -k 1 -o <out_dir> --no-delete -y` (expected reward `0.0`) and `harbor run -p <task_dir> -a oracle -k 1 -o <out_dir> --no-delete -y` (expected reward `1.0`).

9. **Stage 9 — Automated Reporting (`result_collector.py`, `report_generator.py`)**
   - Emits machine-readable JSON artifacts and Markdown summaries in `output/reports/` and `output/metrics/`.
