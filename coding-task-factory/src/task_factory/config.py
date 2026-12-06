"""Configuration loading and path resolution for the Coding Task Factory."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field


class RepositorySettings(BaseModel):
    local_path: str
    remote_url: str = "https://github.com/pallets/click"
    base_commit: str = "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1"
    branch: str = "hackathon-task-factory"
    license: str = "BSD-3-Clause"


class PipelineSettings(BaseModel):
    target_task_count: int = 5
    seed: int = 42
    mode: str = "deterministic"
    llm_provider: str | None = None
    worktree_base: str = "output/worktrees"
    generated_tasks_dir: str = "generated_tasks"
    output_dir: str = "output"


class DockerSettings(BaseModel):
    base_image: str = "python:3.13-slim@sha256:168d3a5d10f2152f8e8d77b6843ac82c22a846cfefeef7afdf9aa630404e82a7"
    pytest_version: str = "9.2.0"
    flit_core_version: str = "3.12.0"
    cpus: int = 2
    memory_mb: int = 4096
    storage_mb: int = 10240
    network_mode: str = "public"


class HarborSettings(BaseModel):
    schema_version: str = "1.4"
    verifier_timeout_sec: float = 300.0
    agent_timeout_sec: float = 1200.0
    build_timeout_sec: float = 900.0
    harbor_bin: str = "harbor"


class ScoringWeights(BaseModel):
    feature_distinctness: float = 0.22
    implementation_feasibility: float = 0.16
    user_value: float = 0.16
    testability: float = 0.16
    repository_fit: float = 0.14
    novelty_evidence: float = 0.10
    regression_safety: float = 0.06


class FactoryConfig(BaseModel):
    """Top-level factory configuration."""

    project_root: Path = Field(default_factory=lambda: Path.cwd())
    repository: RepositorySettings
    pipeline: PipelineSettings = Field(default_factory=PipelineSettings)
    docker: DockerSettings = Field(default_factory=DockerSettings)
    harbor: HarborSettings = Field(default_factory=HarborSettings)
    scoring_weights: ScoringWeights = Field(default_factory=ScoringWeights)

    def resolve_path(self, rel_or_abs: str | Path) -> Path:
        p = Path(rel_or_abs)
        return p if p.is_absolute() else (self.project_root / p).resolve()

    @property
    def generated_tasks_path(self) -> Path:
        return self.resolve_path(self.pipeline.generated_tasks_dir)

    @property
    def output_path(self) -> Path:
        return self.resolve_path(self.pipeline.output_dir)

    @property
    def reports_path(self) -> Path:
        return self.output_path / "reports"

    @property
    def logs_path(self) -> Path:
        return self.output_path / "logs"

    @property
    def metrics_path(self) -> Path:
        return self.output_path / "metrics"

    @property
    def worktree_base_path(self) -> Path:
        return self.resolve_path(self.pipeline.worktree_base)


def load_config(
    config_path: str | Path | None = None,
    *,
    repo_override: str | None = None,
    output_override: str | None = None,
    base_commit_override: str | None = None,
) -> FactoryConfig:
    """Load factory YAML configuration with optional CLI overrides."""
    if config_path is None:
        default_candidate = Path(__file__).resolve().parents[2] / "config" / "factory.yaml"
        config_path = default_candidate
    cfg_path = Path(config_path).resolve()
    raw: dict[str, Any] = {}
    if cfg_path.exists():
        raw = yaml.safe_load(cfg_path.read_text(encoding="utf-8")) or {}

    project_root = cfg_path.parent.parent if cfg_path.parent.name == "config" else cfg_path.parent
    raw["project_root"] = project_root

    if repo_override:
        raw.setdefault("repository", {})
        if repo_override.startswith(("http://", "https://", "git@")):
            raw["repository"]["remote_url"] = repo_override
        else:
            raw["repository"]["local_path"] = repo_override
    if base_commit_override:
        raw.setdefault("repository", {})["base_commit"] = base_commit_override
    if output_override:
        raw.setdefault("pipeline", {})["output_dir"] = output_override

    return FactoryConfig.model_validate(raw)
