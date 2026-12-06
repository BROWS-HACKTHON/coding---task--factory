"""Typer CLI entry point for the Coding Task Factory."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.table import Table

from task_factory.config import load_config
from task_factory.pipeline import TaskFactoryPipeline

app = typer.Typer(
    name="task-factory",
    help="Automated Coding Task Factory for generating and validating Harbor 0.25.x feature tasks.",
)
console = Console()


def _configure_logging(verbose: bool) -> None:
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )


def _pipeline(
    config: Optional[Path],
    repo: Optional[str],
    output: Optional[str],
    base_commit: Optional[str],
    verbose: bool,
) -> TaskFactoryPipeline:
    _configure_logging(verbose)
    cfg = load_config(
        config,
        repo_override=repo,
        output_override=output,
        base_commit_override=base_commit,
    )
    return TaskFactoryPipeline(cfg)


@app.command()
def inspect(
    config: Optional[Path] = typer.Option(None, "--config", "-c", help="Path to factory.yaml"),
    repo: Optional[str] = typer.Option(None, "--repo", help="Override target repository path"),
    output: Optional[str] = typer.Option(None, "--output", "-o", help="Override output directory"),
    base_commit: Optional[str] = typer.Option(None, "--base-commit", help="Override base commit SHA"),
    verbose: bool = typer.Option(False, "--verbose", "-v"),
) -> None:
    """Stage 1-2: Ingest and analyze the target repository."""
    pipe = _pipeline(config, repo, output, base_commit, verbose)
    analysis = pipe.stage_inspect()
    console.print(
        f"[green]Inspected[/green] {analysis.repo.package_name} @ {analysis.repo.base_commit[:12]} "
        f"({len(analysis.source_modules)} source modules, {len(analysis.test_files)} test files)"
    )


@app.command()
def discover(
    config: Optional[Path] = typer.Option(None, "--config", "-c"),
    repo: Optional[str] = typer.Option(None, "--repo"),
    output: Optional[str] = typer.Option(None, "--output", "-o"),
    base_commit: Optional[str] = typer.Option(None, "--base-commit"),
    verbose: bool = typer.Option(False, "--verbose", "-v"),
) -> None:
    """Stage 3-5: Discover, novelty-filter, score, and select 5 feature proposals."""
    pipe = _pipeline(config, repo, output, base_commit, verbose)
    _, proposals, assessments, selection = pipe.stage_discover()
    table = Table(title="Selected Feature Portfolio")
    table.add_column("Rank", justify="right")
    table.add_column("Task ID")
    table.add_column("Feature")
    table.add_column("Extension Point")
    table.add_column("Score", justify="right")
    for p in selection.selected_tasks:
        table.add_row(str(p.rank), p.task_dir_name, p.proposal.title, p.proposal.extension_point, f"{p.scores.total_score:.4f}")
    console.print(table)
    console.print(f"Discovered {len(proposals)} candidates; rejected {len(selection.rejected_candidates)}.")


@app.command()
def generate(
    config: Optional[Path] = typer.Option(None, "--config", "-c"),
    repo: Optional[str] = typer.Option(None, "--repo"),
    output: Optional[str] = typer.Option(None, "--output", "-o"),
    base_commit: Optional[str] = typer.Option(None, "--base-commit"),
    dry_run: bool = typer.Option(False, "--dry-run", help="Plan tasks without writing packages"),
    verbose: bool = typer.Option(False, "--verbose", "-v"),
) -> None:
    """Stage 6: Generate all 5 Harbor-compatible task packages."""
    pipe = _pipeline(config, repo, output, base_commit, verbose)
    packages = pipe.stage_generate(dry_run=dry_run)
    for pkg in packages:
        console.print(f"[green]Generated[/green] {pkg.task_id} -> {pkg.task_dir}")


@app.command()
def validate(
    config: Optional[Path] = typer.Option(None, "--config", "-c"),
    repo: Optional[str] = typer.Option(None, "--repo"),
    output: Optional[str] = typer.Option(None, "--output", "-o"),
    base_commit: Optional[str] = typer.Option(None, "--base-commit"),
    harbor: bool = typer.Option(True, "--harbor/--no-harbor", help="Execute Harbor NOP and Oracle runs"),
    full_suite: bool = typer.Option(False, "--full-suite", help="Run full upstream pytest suite per task"),
    mutation: bool = typer.Option(True, "--mutation/--no-mutation", help="Run mutation checks"),
    task: Optional[str] = typer.Option(None, "--task", help="Filter to a single task ID"),
    verbose: bool = typer.Option(False, "--verbose", "-v"),
) -> None:
    """Stage 7-8: Validate packages locally and with Harbor NOP/Oracle."""
    pipe = _pipeline(config, repo, output, base_commit, verbose)
    summaries = pipe.stage_validate(
        run_harbor=harbor,
        run_full_suite=full_suite,
        run_mutation=mutation,
        task_filter=task,
    )
    failed = [s for s in summaries if not s.overall_valid]
    for s in summaries:
        status = "[green]PASS[/green]" if s.overall_valid else "[red]FAIL[/red]"
        console.print(f"{status} {s.task_id}")
    if failed:
        raise typer.Exit(code=1)


@app.command()
def report(
    config: Optional[Path] = typer.Option(None, "--config", "-c"),
    output: Optional[str] = typer.Option(None, "--output", "-o"),
    verbose: bool = typer.Option(False, "--verbose", "-v"),
) -> None:
    """Stage 9: Regenerate consolidated JSON and Markdown reports."""
    pipe = _pipeline(config, None, output, None, verbose)
    metrics = pipe.stage_report()
    console.print(
        f"Reports updated: tasks={metrics.tasks_generated}, "
        f"local_ok={metrics.tasks_validated_local}, "
        f"harbor_nop={metrics.harbor_nop_passed}, harbor_oracle={metrics.harbor_oracle_passed}"
    )


@app.command("run-all")
def run_all(
    config: Optional[Path] = typer.Option(None, "--config", "-c"),
    repo: Optional[str] = typer.Option(None, "--repo"),
    output: Optional[str] = typer.Option(None, "--output", "-o"),
    base_commit: Optional[str] = typer.Option(None, "--base-commit"),
    dry_run: bool = typer.Option(False, "--dry-run"),
    harbor: bool = typer.Option(True, "--harbor/--no-harbor"),
    full_suite: bool = typer.Option(False, "--full-suite"),
    mutation: bool = typer.Option(True, "--mutation/--no-mutation"),
    verbose: bool = typer.Option(False, "--verbose", "-v"),
) -> None:
    """Run the full Stage 1-9 Coding Task Factory pipeline end-to-end."""
    pipe = _pipeline(config, repo, output, base_commit, verbose)
    metrics = pipe.run_all(
        dry_run=dry_run,
        run_harbor=harbor,
        run_full_suite=full_suite,
        run_mutation=mutation,
    )
    console.print(
        f"[bold green]Pipeline finished[/bold green] in {metrics.duration_sec}s: "
        f"generated={metrics.tasks_generated}, local_ok={metrics.tasks_validated_local}, "
        f"nop={metrics.harbor_nop_passed}, oracle={metrics.harbor_oracle_passed}"
    )


def main() -> None:
    app()


if __name__ == "__main__":
    main()
