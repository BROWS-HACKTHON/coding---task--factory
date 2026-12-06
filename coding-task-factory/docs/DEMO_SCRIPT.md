# End-to-End Demo Script

**Target Duration**: ~4 minutes  
**Environment**: Windows PowerShell, Python 3.13, Docker Desktop (Linux containers), Harbor 0.25.0

## Step 1: Verify Clean Source Repository & Toolchain (0:00 - 0:30)
```powershell
git -C "C:\Users\Ellur Gowrav\click" status
git -C "C:\Users\Ellur Gowrav\click" rev-parse HEAD
docker --version
harbor --version
```
Highlight that `pallets/click` is untouched at release 8.5.1 (`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`).

## Step 2: Run Factory Unit Tests (0:30 - 1:00)
```powershell
cd "C:\Users\Ellur Gowrav\coding-task-factory"
python -m pytest tests/
```

## Step 3: Stage 1-5 Inspection, Discovery & Novelty Filtering (1:00 - 2:00)
```powershell
python -m task_factory.cli inspect
python -m task_factory.cli discover
```
Show the portfolio table in terminal and open `output/reports/FEATURE_PORTFOLIO_REPORT.md` to walk through why bug-fix, duplicate, untestable, and redundant `ParamType` candidates were filtered out.

## Step 4: Stage 6-7 Task Generation & Local Regression/Mutation Checks (2:00 - 2:45)
```powershell
python -m task_factory.cli generate
python -m task_factory.cli validate --no-harbor
```
Show the generated files inside `generated_tasks/task_03_option_constraints/` (`instruction.md`, `task.toml`, `environment/Dockerfile`, `solution/reference.patch`, `tests/test_feature.py`, `tests/fail_to_pass.json`, `tests/pass_to_pass.json`).

## Step 5: Stage 8-9 Harbor NOP & Oracle Docker Validation (2:45 - 4:00)
```powershell
harbor run -p generated_tasks\task_01_lifecycle_hooks -a nop -k 1 -o output\demo_nop --no-delete -y
harbor run -p generated_tasks\task_01_lifecycle_hooks -a oracle -k 1 -o output\demo_oracle --no-delete -y
```
Point out `reward = 0.0` on NOP (regression tests pass, feature tests fail) and `reward = 1.0` on Oracle (solution applies cleanly, all feature and regression tests pass), followed by `output/reports/VALIDATION_SUMMARY.md`.
