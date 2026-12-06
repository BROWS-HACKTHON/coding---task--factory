"""Stage 9b: Generate machine-readable JSON and Markdown reports."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from task_factory.models import (
    FeatureProposal,
    GeneratedTaskPackage,
    NoveltyAssessment,
    PipelineMetrics,
    RepositoryAnalysis,
    TaskSelectionReport,
    TaskValidationSummary,
)


def _write_json(path: Path, payload: Any) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8", newline="\n")
    return path


def write_stage_reports(
    reports_dir: Path,
    metrics_dir: Path,
    *,
    analysis: RepositoryAnalysis | None = None,
    proposals: list[FeatureProposal] | None = None,
    assessments: list[NoveltyAssessment] | None = None,
    selection: TaskSelectionReport | None = None,
    packages: list[GeneratedTaskPackage] | None = None,
    validations: list[TaskValidationSummary] | None = None,
    metrics: PipelineMetrics | None = None,
) -> list[Path]:
    """Persist structured JSON reports and markdown summaries."""
    reports_dir.mkdir(parents=True, exist_ok=True)
    metrics_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []

    if analysis is not None:
        written.append(_write_json(reports_dir / "repo_analysis.json", analysis.model_dump(mode="json")))
    if proposals is not None:
        written.append(
            _write_json(
                reports_dir / "feature_discovery.json",
                [p.model_dump(mode="json") for p in proposals],
            )
        )
    if assessments is not None:
        written.append(
            _write_json(
                reports_dir / "novelty_assessment.json",
                [a.model_dump(mode="json") for a in assessments],
            )
        )
    if selection is not None:
        written.append(_write_json(reports_dir / "task_selection.json", selection.model_dump(mode="json")))
    if packages is not None:
        written.append(
            _write_json(
                reports_dir / "task_inventory.json",
                [p.model_dump(mode="json") for p in packages],
            )
        )
    if validations is not None:
        written.append(
            _write_json(
                reports_dir / "validation_results.json",
                [v.model_dump(mode="json") for v in validations],
            )
        )
    if metrics is not None:
        written.append(_write_json(metrics_dir / "pipeline_metrics.json", metrics.model_dump(mode="json")))

    if selection is not None:
        lines = [
            "# Feature Discovery & Portfolio Selection Report",
            "",
            f"- Selected tasks: **{selection.selected_count}**",
            f"- Rejected / filtered candidates: **{len(selection.rejected_candidates)}**",
            "",
            "## Selected Task Portfolio",
            "",
            "| Rank | Task ID | Feature | Extension Point | Score |",
            "|---:|---|---|---|---:|",
        ]
        for plan in selection.selected_tasks:
            lines.append(
                f"| {plan.rank} | `{plan.task_dir_name}` | {plan.proposal.title} | `{plan.proposal.extension_point}` | {plan.scores.total_score:.4f} |"
            )
        lines.extend(["", "## Filtered / Rejected Candidates", ""])
        for rej in selection.rejected_candidates:
            lines.append(
                f"- **{rej.proposal.feature_id}** ({rej.proposal.title}) — `{rej.novelty.status}`: {rej.decision_reason}"
            )
        md_path = reports_dir / "FEATURE_PORTFOLIO_REPORT.md"
        md_path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
        written.append(md_path)

    if validations is not None:
        lines = [
            "# Task Validation Report",
            "",
            "| Task ID | Structure | Base P2P | Base F2P | Oracle F2P | Oracle P2P | Mutation | Harbor NOP | Harbor Oracle | Overall |",
            "|---|---|---|---|---|---|---|---|---|---|",
        ]
        for v in validations:
            reg = v.regression
            b_p2p = f"{reg.baseline_p2p_passed}/{reg.baseline_p2p_passed + reg.baseline_p2p_failed}" if reg else "not run"
            b_f2p = f"{reg.baseline_f2p_passed}p/{reg.baseline_f2p_failed}f" if reg else "not run"
            o_f2p = f"{reg.oracle_f2p_passed}/{reg.oracle_f2p_passed + reg.oracle_f2p_failed}" if reg else "not run"
            o_p2p = f"{reg.oracle_p2p_passed}/{reg.oracle_p2p_passed + reg.oracle_p2p_failed}" if reg else "not run"
            mut = "caught" if (reg and reg.mutation_caught) else ("missed" if reg and reg.mutation_caught is False else "not run")
            nop = f"{v.harbor_nop.status} ({v.harbor_nop.reward})" if v.harbor_nop else "not run"
            ora = f"{v.harbor_oracle.status} ({v.harbor_oracle.reward})" if v.harbor_oracle else "not run"
            lines.append(
                f"| `{v.task_id}` | {v.structure_valid} | {b_p2p} | {b_f2p} | {o_f2p} | {o_p2p} | {mut} | {nop} | {ora} | {v.overall_valid} |"
            )
        val_md = reports_dir / "VALIDATION_SUMMARY.md"
        val_md.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
        written.append(val_md)

    if analysis is not None and metrics is not None:
        comp_lines = [
            "# Coding Task Factory Completion Report",
            "",
            f"- Repository: `{analysis.repo.package_name}` (`{analysis.repo.remote_url}`)",
            f"- Base Commit: `{analysis.repo.base_commit}`",
            f"- License: `{analysis.repo.license}`",
            f"- Candidates Discovered: {metrics.total_candidates_discovered}",
            f"- Novelty Passed / Rejected: {metrics.novelty_passed_count} / {metrics.novelty_rejected_count}",
            f"- Tasks Generated: {metrics.tasks_generated}",
            f"- Locally Validated (Baseline + Oracle + Mutation): {metrics.tasks_validated_local}",
            f"- Harbor NOP Passed (reward=0.0): {metrics.harbor_nop_passed}",
            f"- Harbor Oracle Passed (reward=1.0): {metrics.harbor_oracle_passed}",
            f"- Total Duration (s): {metrics.duration_sec}",
        ]
        comp_md = reports_dir / "COMPLETION_REPORT.md"
        comp_md.write_text("\n".join(comp_lines) + "\n", encoding="utf-8", newline="\n")
        written.append(comp_md)

    return written
