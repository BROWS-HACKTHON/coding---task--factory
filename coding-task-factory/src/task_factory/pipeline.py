"""End-to-end Coding Task Factory pipeline orchestrator."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path

from task_factory.commit_manager import isolated_snapshot
from task_factory.config import FactoryConfig
from task_factory.feature_discovery import discover_features
from task_factory.harbor_runner import run_harbor_validation
from task_factory.models import (
    FeatureProposal,
    GeneratedTaskPackage,
    NoveltyAssessment,
    PipelineMetrics,
    RepositoryAnalysis,
    TaskSelectionReport,
    TaskValidationSummary,
)
from task_factory.novelty_checker import check_novelty
from task_factory.package_validator import validate_package_structure
from task_factory.regression_collector import verify_task_regression
from task_factory.report_generator import write_stage_reports
from task_factory.repository import ingest_repository
from task_factory.repository_analyzer import analyze_repository
from task_factory.result_collector import compute_pipeline_metrics
from task_factory.task_generator import generate_all_tasks
from task_factory.task_planner import select_tasks

logger = logging.getLogger("task_factory")


class TaskFactoryPipeline:
    """Runs Stages 1-9 cleanly with dry-run, resume, and reporting support."""

    def __init__(self, cfg: FactoryConfig) -> None:
        self.cfg = cfg

    def stage_inspect(self) -> RepositoryAnalysis:
        logger.info("Stage 1-2: Ingesting and analyzing repository at %s", self.cfg.repository.local_path)
        repo_info = ingest_repository(
            self.cfg.repository.local_path,
            expected_base_commit=self.cfg.repository.base_commit,
            remote_url_fallback=self.cfg.repository.remote_url,
        )
        snap_dir = self.cfg.worktree_base_path / "inspect_snapshot"
        with isolated_snapshot(Path(repo_info.local_path), snap_dir, repo_info.base_commit, keep=False) as snap:
            analysis = analyze_repository(repo_info, snapshot_path=snap)
        write_stage_reports(self.cfg.reports_path, self.cfg.metrics_path, analysis=analysis)
        return analysis

    def _load_or_run_inspect(self) -> RepositoryAnalysis:
        cached = self.cfg.reports_path / "repo_analysis.json"
        if cached.is_file():
            return RepositoryAnalysis.model_validate_json(cached.read_text(encoding="utf-8"))
        return self.stage_inspect()

    def stage_discover(
        self, analysis: RepositoryAnalysis | None = None
    ) -> tuple[RepositoryAnalysis, list[FeatureProposal], list[NoveltyAssessment], TaskSelectionReport]:
        analysis = analysis or self._load_or_run_inspect()
        logger.info("Stage 3: Discovering feature candidates (mode=%s)", self.cfg.pipeline.mode)
        proposals = discover_features(
            analysis,
            mode=self.cfg.pipeline.mode,
            llm_provider=self.cfg.pipeline.llm_provider,
        )
        logger.info("Stage 4: Checking novelty and filtering %d candidates", len(proposals))
        snap_dir = self.cfg.worktree_base_path / "novelty_snapshot"
        with isolated_snapshot(
            Path(analysis.repo.local_path), snap_dir, analysis.repo.base_commit, keep=False
        ) as snap:
            assessments = check_novelty(proposals, analysis, snapshot_path=snap)

        logger.info("Stage 5: Scoring and selecting top %d tasks", self.cfg.pipeline.target_task_count)
        selection = select_tasks(
            proposals,
            assessments,
            self.cfg.scoring_weights,
            target_count=self.cfg.pipeline.target_task_count,
        )
        write_stage_reports(
            self.cfg.reports_path,
            self.cfg.metrics_path,
            analysis=analysis,
            proposals=proposals,
            assessments=assessments,
            selection=selection,
        )
        return analysis, proposals, assessments, selection

    def stage_generate(
        self,
        analysis: RepositoryAnalysis | None = None,
        selection: TaskSelectionReport | None = None,
        *,
        dry_run: bool = False,
    ) -> list[GeneratedTaskPackage]:
        if analysis is None or selection is None:
            analysis, _, _, selection = self.stage_discover(analysis)
        if dry_run:
            logger.info("Dry-run enabled; skipping package writes for %d tasks.", selection.selected_count)
            return []
        logger.info("Stage 6: Generating %d task packages", selection.selected_count)
        packages = generate_all_tasks(selection.selected_tasks, self.cfg, analysis)
        write_stage_reports(self.cfg.reports_path, self.cfg.metrics_path, packages=packages)
        return packages

    def _load_packages(self) -> list[GeneratedTaskPackage]:
        inv = self.cfg.reports_path / "task_inventory.json"
        if inv.is_file():
            raw = json.loads(inv.read_text(encoding="utf-8"))
            return [GeneratedTaskPackage.model_validate(item) for item in raw]
        raise FileNotFoundError("No generated tasks found. Run 'generate' first.")

    def stage_validate(
        self,
        packages: list[GeneratedTaskPackage] | None = None,
        *,
        run_harbor: bool = True,
        run_full_suite: bool = False,
        run_mutation: bool = True,
        task_filter: str | None = None,
    ) -> list[TaskValidationSummary]:
        packages = packages or self._load_packages()
        if task_filter:
            packages = [p for p in packages if p.task_id == task_filter or task_filter in p.task_id]

        source_repo = Path(self.cfg.repository.local_path)
        trials_out = self.cfg.output_path / "harbor_trials"
        summaries: list[TaskValidationSummary] = []

        for pkg in packages:
            logger.info("Stage 7-8: Validating %s", pkg.task_id)
            struct_ok, lint_clean, lint_findings, notes = validate_package_structure(
                pkg,
                expected_base_commit=self.cfg.repository.base_commit,
                source_repo=source_repo,
                worktree_base=self.cfg.worktree_base_path,
            )
            reg_res = verify_task_regression(
                pkg,
                source_repo,
                self.cfg.worktree_base_path,
                self.cfg.logs_path,
                run_full_suite=run_full_suite,
                run_mutation=run_mutation,
            )

            nop_res = None
            ora_res = None
            if run_harbor:
                nop_res = run_harbor_validation(
                    Path(pkg.task_dir),
                    pkg.task_id,
                    "nop",
                    trials_out,
                    self.cfg.logs_path,
                    harbor_bin=self.cfg.harbor.harbor_bin,
                )
                ora_res = run_harbor_validation(
                    Path(pkg.task_dir),
                    pkg.task_id,
                    "oracle",
                    trials_out,
                    self.cfg.logs_path,
                    harbor_bin=self.cfg.harbor.harbor_bin,
                )

            harbor_ok = True
            if run_harbor:
                harbor_ok = (
                    nop_res is not None
                    and nop_res.status == "passed"
                    and ora_res is not None
                    and ora_res.status == "passed"
                )

            overall = struct_ok and reg_res.passed and harbor_ok
            summaries.append(
                TaskValidationSummary(
                    task_id=pkg.task_id,
                    structure_valid=struct_ok,
                    harbor_lint_clean=lint_clean,
                    lint_findings=lint_findings,
                    regression=reg_res,
                    harbor_nop=nop_res,
                    harbor_oracle=ora_res,
                    overall_valid=overall,
                    notes=notes,
                )
            )

        write_stage_reports(self.cfg.reports_path, self.cfg.metrics_path, validations=summaries)
        return summaries

    def stage_report(
        self,
        *,
        started_at: datetime | None = None,
        analysis: RepositoryAnalysis | None = None,
        proposals: list[FeatureProposal] | None = None,
        assessments: list[NoveltyAssessment] | None = None,
        selection: TaskSelectionReport | None = None,
        packages: list[GeneratedTaskPackage] | None = None,
        validations: list[TaskValidationSummary] | None = None,
    ) -> PipelineMetrics:
        reports = self.cfg.reports_path
        if analysis is None and (reports / "repo_analysis.json").is_file():
            analysis = RepositoryAnalysis.model_validate_json((reports / "repo_analysis.json").read_text(encoding="utf-8"))
        if proposals is None and (reports / "feature_discovery.json").is_file():
            proposals = [FeatureProposal.model_validate(x) for x in json.loads((reports / "feature_discovery.json").read_text(encoding="utf-8"))]
        if assessments is None and (reports / "novelty_assessment.json").is_file():
            assessments = [NoveltyAssessment.model_validate(x) for x in json.loads((reports / "novelty_assessment.json").read_text(encoding="utf-8"))]
        if selection is None and (reports / "task_selection.json").is_file():
            selection = TaskSelectionReport.model_validate_json((reports / "task_selection.json").read_text(encoding="utf-8"))
        if packages is None and (reports / "task_inventory.json").is_file():
            packages = [GeneratedTaskPackage.model_validate(x) for x in json.loads((reports / "task_inventory.json").read_text(encoding="utf-8"))]
        if validations is None and (reports / "validation_results.json").is_file():
            validations = [TaskValidationSummary.model_validate(x) for x in json.loads((reports / "validation_results.json").read_text(encoding="utf-8"))]

        now = datetime.now(timezone.utc)
        metrics = compute_pipeline_metrics(
            started_at=started_at or now,
            finished_at=now,
            total_candidates=len(proposals or []),
            novelty_assessments=assessments or [],
            packages=packages or [],
            validations=validations or [],
        )
        write_stage_reports(
            self.cfg.reports_path,
            self.cfg.metrics_path,
            analysis=analysis,
            proposals=proposals,
            assessments=assessments,
            selection=selection,
            packages=packages,
            validations=validations,
            metrics=metrics,
        )
        return metrics

    def run_all(
        self,
        *,
        dry_run: bool = False,
        run_harbor: bool = True,
        run_full_suite: bool = False,
        run_mutation: bool = True,
    ) -> PipelineMetrics:
        started_at = datetime.now(timezone.utc)
        analysis = self.stage_inspect()
        analysis, proposals, assessments, selection = self.stage_discover(analysis)
        packages = self.stage_generate(analysis, selection, dry_run=dry_run)
        validations: list[TaskValidationSummary] = []
        if not dry_run:
            validations = self.stage_validate(
                packages,
                run_harbor=run_harbor,
                run_full_suite=run_full_suite,
                run_mutation=run_mutation,
            )
        return self.stage_report(
            started_at=started_at,
            analysis=analysis,
            proposals=proposals,
            assessments=assessments,
            selection=selection,
            packages=packages,
            validations=validations,
        )
