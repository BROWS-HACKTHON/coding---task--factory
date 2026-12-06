# Requirements Traceability Matrix

| Requirement | Implementation Module(s) | Verification Evidence |
|---|---|---|
| Stage 1: Repo ingestion, remote URL, language, test runner, base commit check | `src/task_factory/repository.py`, `commit_manager.py` | `tests/test_repository.py`, `output/reports/repo_analysis.json` |
| Stage 2: AST inspection of `src/`, `tests/`, `pyproject.toml`, `CHANGES.md`, `docs/` | `src/task_factory/repository_analyzer.py` | `output/reports/repo_analysis.json` |
| Stage 3: Candidate feature pool with full schema | `src/task_factory/feature_discovery.py`, `models.py` | `tests/test_feature_discovery.py`, `output/reports/feature_discovery.json` |
| Stage 4: Novelty filtering (bug-fix, existing, untestable, duplicate) + uncertainty | `src/task_factory/novelty_checker.py` | `tests/test_novelty_checker.py`, `output/reports/novelty_assessment.json` |
| Stage 5: 7-dimension scoring & 5-task diversity selection | `src/task_factory/task_planner.py` | `output/reports/task_selection.json`, `FEATURE_PORTFOLIO_REPORT.md` |
| Stage 6: 5 Harbor 0.25.x task packages from same pinned `base_commit` | `src/task_factory/*_generator.py`, `templates/` | `tests/test_package_validator.py`, `generated_tasks/task_01..05/` |
| Stage 7: Baseline F2P fail, P2P pass, Oracle F2P+P2P pass, full suite & mutation | `src/task_factory/regression_collector.py` | `output/reports/validation_results.json`, `output/logs/` |
| Stage 8: Harbor NOP (reward=0.0) & Oracle (reward=1.0) in Docker | `src/task_factory/package_validator.py`, `harbor_runner.py` | `output/harbor_trials/`, `output/reports/VALIDATION_SUMMARY.md` |
| Stage 9: Machine-readable JSON & Markdown reports | `src/task_factory/result_collector.py`, `report_generator.py` | `output/reports/`, `output/metrics/pipeline_metrics.json` |
| CLI & PowerShell automation + dry-run + resume | `src/task_factory/cli.py`, `scripts/*.ps1` | `tests/test_pipeline.py`, CLI execution logs |
| Original Click repository preserved unmodified | `commit_manager.py` (isolated clones) | `git -C "C:\Users\Ellur Gowrav\click" status` |
