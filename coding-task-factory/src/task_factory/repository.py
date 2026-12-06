"""Stage 1: Repository ingestion, metadata detection, and toolchain inspection."""

from __future__ import annotations

import subprocess
import tomllib
from pathlib import Path

from task_factory.models import RepositoryInfo


class RepositoryError(RuntimeError):
    """Raised when repository ingestion or validation fails."""


def _run_git(repo_path: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", "-C", str(repo_path), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if proc.returncode != 0:
        raise RepositoryError(
            f"git {' '.join(args)} failed in {repo_path}: {proc.stderr.strip()}"
        )
    return proc.stdout.strip()


def _detect_language(repo_path: Path) -> str:
    if (repo_path / "pyproject.toml").exists() or list(repo_path.glob("*.py")) or (repo_path / "src").is_dir():
        if list((repo_path / "src").rglob("*.py")) if (repo_path / "src").is_dir() else list(repo_path.rglob("*.py")):
            return "Python"
    if (repo_path / "package.json").exists():
        return "TypeScript/JavaScript"
    if (repo_path / "CMakeLists.txt").exists():
        return "C++"
    return "Unknown"


def _detect_package_manager_and_tests(repo_path: Path, pyproject: dict) -> tuple[str, str]:
    build_backend = pyproject.get("build-system", {}).get("build-backend", "")
    if "flit" in build_backend:
        pkg_mgr = "pip/flit"
    elif (repo_path / "uv.lock").exists():
        pkg_mgr = "pip/uv"
    elif (repo_path / "pyproject.toml").exists():
        pkg_mgr = "pip"
    elif (repo_path / "pnpm-lock.yaml").exists():
        pkg_mgr = "pnpm"
    else:
        pkg_mgr = "unknown"

    pytest_cfg = pyproject.get("tool", {}).get("pytest", {})
    if pytest_cfg or (repo_path / "tests").is_dir():
        test_fw = "pytest"
    elif (repo_path / "vitest.config.ts").exists():
        test_fw = "vitest"
    elif (repo_path / "CMakeLists.txt").exists():
        test_fw = "ctest"
    else:
        test_fw = "unknown"

    return pkg_mgr, test_fw


def _extract_license(repo_path: Path, pyproject: dict) -> str:
    proj = pyproject.get("project", {})
    lic = proj.get("license")
    if isinstance(lic, str) and lic.strip():
        return lic.strip()
    if isinstance(lic, dict) and lic.get("text"):
        return str(lic["text"]).strip()
    for candidate in ("LICENSE.txt", "LICENSE", "LICENSE.md"):
        p = repo_path / candidate
        if p.exists():
            first_line = p.read_text(encoding="utf-8", errors="ignore").splitlines()[0]
            if "BSD" in first_line:
                return "BSD-3-Clause"
            return first_line.strip()
    return "Unknown"


def ingest_repository(
    local_path: str | Path,
    *,
    expected_base_commit: str | None = None,
    remote_url_fallback: str | None = None,
) -> RepositoryInfo:
    """Verify a local Git repository and extract Stage 1 metadata."""
    repo_path = Path(local_path).resolve()
    if not repo_path.is_dir():
        raise RepositoryError(f"Repository path does not exist: {repo_path}")
    if not (repo_path / ".git").exists():
        raise RepositoryError(f"Not a Git repository: {repo_path}")

    try:
        remote_url = _run_git(repo_path, "remote", "get-url", "origin")
    except RepositoryError:
        remote_url = remote_url_fallback or ""

    if remote_url.endswith(".git"):
        remote_url = remote_url[:-4]

    branch = _run_git(repo_path, "rev-parse", "--abbrev-ref", "HEAD")
    current_commit = _run_git(repo_path, "rev-parse", "HEAD")
    status_out = _run_git(repo_path, "status", "--porcelain")
    is_clean = status_out == ""

    target_commit = expected_base_commit or current_commit
    verify_proc = subprocess.run(
        ["git", "-C", str(repo_path), "cat-file", "-e", f"{target_commit}^{{commit}}"],
        capture_output=True,
        text=True,
        check=False,
    )
    base_commit_verified = verify_proc.returncode == 0
    if not base_commit_verified:
        raise RepositoryError(
            f"Requested base commit {target_commit!r} does not exist in {repo_path}."
        )

    full_base_commit = _run_git(repo_path, "rev-parse", target_commit)

    pyproject: dict = {}
    pyproject_path = repo_path / "pyproject.toml"
    if pyproject_path.exists():
        pyproject = tomllib.loads(pyproject_path.read_text(encoding="utf-8"))

    proj = pyproject.get("project", {})
    language = _detect_language(repo_path)
    pkg_mgr, test_fw = _detect_package_manager_and_tests(repo_path, pyproject)
    license_name = _extract_license(repo_path, pyproject)

    return RepositoryInfo(
        local_path=str(repo_path),
        remote_url=remote_url,
        branch=branch,
        current_commit=current_commit,
        base_commit=full_base_commit,
        base_commit_verified=base_commit_verified,
        is_clean=is_clean,
        language=language,
        package_manager=pkg_mgr,
        test_framework=test_fw,
        license=license_name,
        python_requires=proj.get("requires-python"),
        package_name=proj.get("name"),
        package_version=proj.get("version"),
    )
