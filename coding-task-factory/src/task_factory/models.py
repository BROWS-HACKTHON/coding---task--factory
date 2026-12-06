"""Pydantic data models shared across all pipeline stages."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class RepositoryInfo(BaseModel):
    """Metadata detected during Stage 1 repository ingestion."""

    local_path: str
    remote_url: str
    branch: str
    current_commit: str
    base_commit: str
    base_commit_verified: bool
    is_clean: bool
    language: str
    package_manager: str
    test_framework: str
    license: str
    python_requires: str | None = None
    package_name: str | None = None
    package_version: str | None = None


class SymbolSummary(BaseModel):
    """AST summary of a class or top-level function in the target repository."""

    name: str
    kind: Literal["class", "function", "async_function"]
    module: str
    lineno: int
    end_lineno: int
    methods: list[str] = Field(default_factory=list)
    parameters: list[str] = Field(default_factory=list)
    docstring: str | None = None


class ModuleSummary(BaseModel):
    """AST summary for one source file."""

    path: str
    module_name: str
    line_count: int
    imports: list[str] = Field(default_factory=list)
    symbols: list[SymbolSummary] = Field(default_factory=list)
    all_exports: list[str] = Field(default_factory=list)


class TestFileSummary(BaseModel):
    """AST summary for one existing test file."""

    path: str
    test_names: list[str] = Field(default_factory=list)
    test_count: int = 0


class RepositoryAnalysis(BaseModel):
    """Machine-readable Stage 2 repository analysis report."""

    repo: RepositoryInfo
    source_modules: list[ModuleSummary] = Field(default_factory=list)
    test_files: list[TestFileSummary] = Field(default_factory=list)
    extension_points: dict[str, list[str]] = Field(default_factory=dict)
    public_exports: list[str] = Field(default_factory=list)
    dependency_groups: dict[str, list[str]] = Field(default_factory=dict)
    changelog_headings: list[str] = Field(default_factory=list)
    doc_files: list[str] = Field(default_factory=list)
    example_files: list[str] = Field(default_factory=list)


class FeatureProposal(BaseModel):
    """Candidate feature proposal produced in Stage 3."""

    feature_id: str
    title: str
    slug: str
    extension_point: str
    problem_statement: str
    expected_behavior: str
    proposed_api: list[str]
    target_modules: list[str]
    relevant_existing_tests: list[str]
    acceptance_criteria: list[str]
    regression_risks: list[str]
    estimated_complexity: Literal["low", "medium", "high"]
    is_bug_fix: bool = False
    keywords: list[str] = Field(default_factory=list)
    novelty_notes: str = ""
    difficulty: Literal["easy", "medium", "hard"] = "medium"


class EvidenceHit(BaseModel):
    """A single file/line evidence match found during novelty checking."""

    file: str
    line: int
    snippet: str
    category: Literal["source", "tests", "docs", "examples", "changelog"]


class NoveltyAssessment(BaseModel):
    """Stage 4 novelty and quality check output for a candidate proposal."""

    feature_id: str
    passed: bool
    status: Literal[
        "novel",
        "rejected_bug_fix",
        "rejected_existing_feature",
        "rejected_duplicate",
        "rejected_untestable",
        "rejected_unsupported",
    ]
    rejection_reasons: list[str] = Field(default_factory=list)
    api_symbol_hits: list[str] = Field(default_factory=list)
    evidence_hits: list[EvidenceHit] = Field(default_factory=list)
    similarity_to_accepted: dict[str, float] = Field(default_factory=dict)
    uncertainty_note: str


class ScoreBreakdown(BaseModel):
    """7-dimension score breakdown for Stage 5 task selection."""

    feature_distinctness: float
    implementation_feasibility: float
    user_value: float
    testability: float
    repository_fit: float
    novelty_evidence: float
    regression_safety: float
    diversity_penalty: float = 0.0
    total_score: float = 0.0


class SelectedTaskPlan(BaseModel):
    """A candidate task ranked and optionally selected in Stage 5."""

    rank: int
    task_dir_name: str
    proposal: FeatureProposal
    novelty: NoveltyAssessment
    scores: ScoreBreakdown
    selected: bool
    decision_reason: str


class TaskSelectionReport(BaseModel):
    """Full Stage 5 selection report including selected and rejected candidates."""

    selected_count: int
    selected_tasks: list[SelectedTaskPlan]
    rejected_candidates: list[SelectedTaskPlan]


class GeneratedTaskPackage(BaseModel):
    """Metadata describing a generated task package on disk (Stage 6)."""

    task_id: str
    task_dir: str
    feature_id: str
    title: str
    base_commit: str
    instruction_file: str
    task_toml_file: str
    dockerfile_file: str
    reference_patch_file: str
    solve_script_file: str
    test_script_file: str
    feature_test_file: str
    fail_to_pass_file: str
    pass_to_pass_file: str
    fail_to_pass_count: int
    pass_to_pass_count: int


class RegressionCheckResult(BaseModel):
    """Stage 7 baseline vs reference-patch verification inside an isolated worktree."""

    task_id: str
    baseline_p2p_passed: int
    baseline_p2p_failed: int
    baseline_f2p_passed: int
    baseline_f2p_failed: int
    patch_applied_cleanly: bool
    oracle_f2p_passed: int
    oracle_f2p_failed: int
    oracle_p2p_passed: int
    oracle_p2p_failed: int
    full_suite_passed: int | None = None
    full_suite_failed: int | None = None
    mutation_caught: bool | None = None
    mutation_details: str | None = None
    exclusions: list[str] = Field(default_factory=list)
    passed: bool
    error: str | None = None


class HarborTrialSummary(BaseModel):
    """Stage 8 Harbor execution result for one agent run (nop or oracle)."""

    task_id: str
    agent: Literal["nop", "oracle"]
    command: list[str]
    return_code: int
    reward: float | None = None
    status: Literal["passed", "failed", "error", "skipped"]
    duration_sec: float = 0.0
    output_dir: str
    trial_dir: str | None = None
    error: str | None = None


class TaskValidationSummary(BaseModel):
    """Combined Stage 7 + Stage 8 validation summary for one task package."""

    task_id: str
    structure_valid: bool
    harbor_lint_clean: bool
    lint_findings: list[str] = Field(default_factory=list)
    regression: RegressionCheckResult | None = None
    harbor_nop: HarborTrialSummary | None = None
    harbor_oracle: HarborTrialSummary | None = None
    overall_valid: bool
    notes: list[str] = Field(default_factory=list)


class PipelineMetrics(BaseModel):
    """Runtime and aggregate metrics emitted in Stage 9."""

    started_at: str
    finished_at: str
    duration_sec: float
    total_candidates_discovered: int
    novelty_passed_count: int
    novelty_rejected_count: int
    tasks_generated: int
    tasks_validated_local: int
    harbor_nop_passed: int
    harbor_oracle_passed: int
    extra: dict[str, Any] = Field(default_factory=dict)
