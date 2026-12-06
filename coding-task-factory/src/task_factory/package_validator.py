"""Stage 8a: Static package integrity, Harbor schema, and lint verification."""

from __future__ import annotations

import json
import subprocess
import tomllib
from pathlib import Path

from task_factory.commit_manager import isolated_snapshot
from task_factory.models import GeneratedTaskPackage


def validate_package_structure(
    pkg: GeneratedTaskPackage,
    *,
    expected_base_commit: str,
    source_repo: Path | None = None,
    worktree_base: Path | None = None,
) -> tuple[bool, bool, list[str], list[str]]:
    """Validate required files, task.toml metadata, no leakage, git apply --check, and harbor lint.

    Returns (structure_valid, harbor_lint_clean, lint_findings, notes).
    """
    notes: list[str] = []
    task_dir = Path(pkg.task_dir)
    required_files = [
        task_dir / "instruction.md",
        task_dir / "task.toml",
        task_dir / "environment" / "Dockerfile",
        task_dir / "solution" / "reference.patch",
        task_dir / "solution" / "solve.sh",
        task_dir / "tests" / "test_feature.py",
        task_dir / "tests" / "fail_to_pass.json",
        task_dir / "tests" / "pass_to_pass.json",
        task_dir / "tests" / "test.sh",
        task_dir / "tests" / "run_verifier.py",
    ]

    missing = [str(p.relative_to(task_dir)) for p in required_files if not p.is_file()]
    if missing:
        notes.append(f"Missing required files: {missing}")

    # Check instruction.md does not leak patch markers or hidden test file names
    instr_text = (task_dir / "instruction.md").read_text(encoding="utf-8") if (task_dir / "instruction.md").is_file() else ""
    if "diff --git" in instr_text or "reference.patch" in instr_text or "test_feature.py" in instr_text:
        notes.append("instruction.md contains solution or test leakage markers.")

    # Parse task.toml and verify metadata
    toml_path = task_dir / "task.toml"
    if toml_path.is_file():
        data = tomllib.loads(toml_path.read_text(encoding="utf-8"))
        meta = data.get("metadata", {})
        if meta.get("base_commit") != expected_base_commit:
            notes.append(
                f"task.toml metadata.base_commit={meta.get('base_commit')!r} != {expected_base_commit!r}"
            )
        if not meta.get("repository_url"):
            notes.append("task.toml missing metadata.repository_url")
        if not meta.get("license"):
            notes.append("task.toml missing metadata.license")

        try:
            from harbor.models.task.config import TaskConfig

            TaskConfig.model_validate(data)
        except ImportError:
            pass
        except Exception as exc:
            notes.append(f"Harbor TaskConfig validation failed: {exc}")

    # Validate JSON files
    for jf in (task_dir / "tests" / "fail_to_pass.json", task_dir / "tests" / "pass_to_pass.json"):
        if jf.is_file():
            try:
                parsed = json.loads(jf.read_text(encoding="utf-8"))
                if not isinstance(parsed, list) or not parsed:
                    notes.append(f"{jf.name} must be a non-empty JSON list.")
            except Exception as exc:
                notes.append(f"Invalid JSON in {jf.name}: {exc}")

    # Verify LF line endings on shell scripts
    for sh in (task_dir / "solution" / "solve.sh", task_dir / "tests" / "test.sh"):
        if sh.is_file() and b"\r\n" in sh.read_bytes():
            notes.append(f"{sh.name} contains CRLF line endings.")

    # Verify git apply --check on clean snapshot if repo provided
    if source_repo is not None and worktree_base is not None:
        snap_dir = worktree_base / f"chk_{pkg.task_id}"
        with isolated_snapshot(source_repo, snap_dir, expected_base_commit, keep=False) as snap:
            proc = subprocess.run(
                ["git", "-C", str(snap), "apply", "--check", str(task_dir / "solution" / "reference.patch")],
                capture_output=True,
                text=True,
                check=False,
            )
            if proc.returncode != 0:
                notes.append(f"reference.patch failed git apply --check: {proc.stderr.strip()}")

    # Run Harbor lint checks (without failing on expected shared-verifier mode)
    lint_findings: list[str] = []
    harbor_lint_clean = True
    try:
        from harbor.lint.models import DEFAULT_RULES, LintRule
        from harbor.lint.task import lint_task

        findings = lint_task(task_dir, selected_rules=DEFAULT_RULES)
        for f in findings:
            msg = f"{f.rule}: {f.message}"
            lint_findings.append(msg)
            if f.rule != LintRule.SHARED_VERIFIER:
                harbor_lint_clean = False
    except ImportError:
        lint_findings.append("harbor package not importable; skipped lint_task")
    except Exception as exc:
        harbor_lint_clean = False
        lint_findings.append(f"harbor lint error: {exc}")

    structure_valid = len(notes) == 0
    return structure_valid, harbor_lint_clean, lint_findings, notes
