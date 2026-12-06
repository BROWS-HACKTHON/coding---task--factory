"""Stage 6a: Generate instruction.md without leaking solution patches or test code."""

from __future__ import annotations

from pathlib import Path

from jinja2 import Environment, FileSystemLoader

from task_factory.feature_blueprints import BLUEPRINTS
from task_factory.models import RepositoryAnalysis, SelectedTaskPlan


def generate_instruction(
    plan: SelectedTaskPlan,
    analysis: RepositoryAnalysis,
    templates_dir: Path,
    dest_path: Path,
) -> Path:
    """Render instruction.md for a selected task plan."""
    prop = plan.proposal
    bp = BLUEPRINTS.get(prop.feature_id)
    details = bp.instruction_details if bp else (
        f"## Expected Behavior\n\n{prop.expected_behavior}\n\n"
        "## Acceptance Criteria\n\n" + "\n".join(f"- {c}" for c in prop.acceptance_criteria)
    )

    env = Environment(loader=FileSystemLoader(str(templates_dir)), autoescape=False)
    tmpl = env.get_template("instruction.md.tmpl")
    content = tmpl.render(
        title=prop.title,
        package_name=analysis.repo.package_name or "target",
        repository_url=analysis.repo.remote_url,
        base_commit=analysis.repo.base_commit,
        license=analysis.repo.license,
        language=analysis.repo.language,
        test_framework=analysis.repo.test_framework,
        problem_statement=prop.problem_statement,
        instruction_details=details,
    )
    dest_path.write_text(content.rstrip() + "\n", encoding="utf-8", newline="\n")
    return dest_path
