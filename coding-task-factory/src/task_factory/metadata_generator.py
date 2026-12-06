"""Stage 6e: Generate Harbor 0.25.x compliant task.toml metadata."""

from __future__ import annotations

import json
from pathlib import Path

from jinja2 import Environment, FileSystemLoader

from task_factory.config import FactoryConfig
from task_factory.models import RepositoryAnalysis, SelectedTaskPlan


def generate_metadata(
    plan: SelectedTaskPlan,
    cfg: FactoryConfig,
    analysis: RepositoryAnalysis,
    templates_dir: Path,
    task_toml_path: Path,
) -> Path:
    """Render task.toml with full base_commit, license, repository URL, and Harbor settings."""
    prop = plan.proposal
    tags = [
        (analysis.repo.language or "python").lower(),
        analysis.repo.package_name or "click",
        "feature-development",
        prop.extension_point,
    ]
    env = Environment(loader=FileSystemLoader(str(templates_dir)), autoescape=False)
    tmpl = env.get_template("task.toml.tmpl")
    content = tmpl.render(
        schema_version=cfg.harbor.schema_version,
        task_id=plan.task_dir_name,
        feature_id=prop.feature_id,
        title=prop.title,
        difficulty=prop.difficulty,
        repository_url=analysis.repo.remote_url,
        base_commit=analysis.repo.base_commit,
        license=analysis.repo.license,
        tags_toml=json.dumps(tags),
        verifier_timeout_sec=cfg.harbor.verifier_timeout_sec,
        agent_timeout_sec=cfg.harbor.agent_timeout_sec,
        build_timeout_sec=cfg.harbor.build_timeout_sec,
        cpus=cfg.docker.cpus,
        memory_mb=cfg.docker.memory_mb,
        storage_mb=cfg.docker.storage_mb,
        network_mode=cfg.docker.network_mode,
    )
    task_toml_path.write_text(content.rstrip() + "\n", encoding="utf-8", newline="\n")
    return task_toml_path
