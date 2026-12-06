"""End-to-end pipeline dry-run and reporting tests."""

from __future__ import annotations

from pathlib import Path

from task_factory.config import load_config
from task_factory.pipeline import TaskFactoryPipeline


def test_pipeline_dry_run_produces_reports_without_writing_tasks(tmp_path: Path) -> None:
    cfg = load_config(output_override=str(tmp_path / "out"))
    cfg.pipeline.generated_tasks_dir = str(tmp_path / "gen_tasks")
    cfg.pipeline.worktree_base = str(tmp_path / "wt")

    pipe = TaskFactoryPipeline(cfg)
    metrics = pipe.run_all(dry_run=True, run_harbor=False)

    assert metrics.tasks_generated == 0
    assert metrics.total_candidates_discovered >= 8
    assert metrics.novelty_passed_count >= 5
    assert not (tmp_path / "gen_tasks").exists()
    assert (cfg.reports_path / "repo_analysis.json").is_file()
    assert (cfg.reports_path / "task_selection.json").is_file()
    assert (cfg.reports_path / "FEATURE_PORTFOLIO_REPORT.md").is_file()
    assert (cfg.metrics_path / "pipeline_metrics.json").is_file()


def test_cli_run_all_dry_run(tmp_path: Path) -> None:
    from typer.testing import CliRunner

    from task_factory.cli import app

    runner = CliRunner()
    out_dir = tmp_path / "cli_out"
    res = runner.invoke(app, ["run-all", "--dry-run", "--output", str(out_dir)])
    assert res.exit_code == 0
    assert "Pipeline finished" in res.output
    assert (out_dir / "reports" / "repo_analysis.json").is_file()
