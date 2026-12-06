"""Stage 6d: Generate reproducible Harbor Docker environment files."""

from __future__ import annotations

from pathlib import Path

from jinja2 import Environment, FileSystemLoader

from task_factory.config import FactoryConfig
from task_factory.models import RepositoryAnalysis


def generate_environment(
    cfg: FactoryConfig,
    analysis: RepositoryAnalysis,
    templates_dir: Path,
    env_dir: Path,
) -> Path:
    """Render environment/Dockerfile pinned to base_commit and exact tool versions."""
    env_dir.mkdir(parents=True, exist_ok=True)
    env = Environment(loader=FileSystemLoader(str(templates_dir)), autoescape=False)
    tmpl = env.get_template("Dockerfile.tmpl")
    content = tmpl.render(
        base_image=cfg.docker.base_image,
        repository_url=analysis.repo.remote_url,
        base_commit=analysis.repo.base_commit,
        flit_core_version=cfg.docker.flit_core_version,
        pytest_version=cfg.docker.pytest_version,
    )
    dockerfile_path = env_dir / "Dockerfile"
    dockerfile_path.write_text(content.rstrip() + "\n", encoding="utf-8", newline="\n")
    return dockerfile_path
