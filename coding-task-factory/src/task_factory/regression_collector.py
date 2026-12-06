"""Stage 7: Isolated baseline, oracle, full-suite, and mutation verification."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from task_factory.commit_manager import isolated_snapshot
from task_factory.feature_blueprints import BLUEPRINTS
from task_factory.models import GeneratedTaskPackage, RegressionCheckResult


def _parse_junit(xml_path: Path) -> tuple[int, int, int]:
    """Return (total, passed, failed_or_error) from a pytest JUnit XML file."""
    if not xml_path.exists():
        return 0, 0, 1
    root = ET.parse(xml_path).getroot()
    suites = [root] if root.tag == "testsuite" else list(root.findall("testsuite"))
    tests = sum(int(s.attrib.get("tests", 0)) for s in suites)
    failures = sum(int(s.attrib.get("failures", 0)) for s in suites)
    errors = sum(int(s.attrib.get("errors", 0)) for s in suites)
    skipped = sum(int(s.attrib.get("skipped", 0)) for s in suites)
    failed = failures + errors
    passed = max(0, tests - failed - skipped)
    return tests, passed, failed


def _run_pytest_on_snapshot(
    snapshot_dir: Path,
    targets: list[str],
    junit_xml: Path,
) -> tuple[int, int, int, str]:
    env = {
        **os.environ,
        "PYTHONPATH": str(snapshot_dir / "src"),
        "PYTHONDONTWRITEBYTECODE": "1",
    }
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", *targets, f"--junitxml={junit_xml}"],
        cwd=str(snapshot_dir),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    _, passed, failed = _parse_junit(junit_xml)
    return proc.returncode, passed, failed, proc.stdout + "\n" + proc.stderr


def verify_task_regression(
    pkg: GeneratedTaskPackage,
    source_repo: Path,
    worktree_base: Path,
    logs_dir: Path,
    *,
    run_full_suite: bool = False,
    run_mutation: bool = True,
) -> RegressionCheckResult:
    """Verify baseline failures/passes, clean patch application, oracle passes, and mutation catch."""
    task_logs = logs_dir / pkg.task_id
    task_logs.mkdir(parents=True, exist_ok=True)

    p2p_targets: list[str] = json.loads(Path(pkg.pass_to_pass_file).read_text(encoding="utf-8"))
    f2p_file = str(Path(pkg.feature_test_file).resolve())
    patch_file = Path(pkg.reference_patch_file).resolve()

    snap_dir = worktree_base / f"verify_{pkg.task_id}"
    with isolated_snapshot(source_repo, snap_dir, pkg.base_commit, keep=False) as snap:
        # 1. Baseline pass_to_pass
        rc_b_p2p, b_p2p_pass, b_p2p_fail, out_b_p2p = _run_pytest_on_snapshot(
            snap, p2p_targets, task_logs / "baseline_p2p.xml"
        )
        (task_logs / "baseline_p2p.log").write_text(out_b_p2p, encoding="utf-8")

        # 2. Baseline fail_to_pass (must fail!)
        rc_b_f2p, b_f2p_pass, b_f2p_fail, out_b_f2p = _run_pytest_on_snapshot(
            snap, [f2p_file], task_logs / "baseline_f2p.xml"
        )
        (task_logs / "baseline_f2p.log").write_text(out_b_f2p, encoding="utf-8")

        # 3. Apply reference.patch
        apply_proc = subprocess.run(
            ["git", "-C", str(snap), "apply", str(patch_file)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        patch_applied = apply_proc.returncode == 0
        if not patch_applied:
            return RegressionCheckResult(
                task_id=pkg.task_id,
                baseline_p2p_passed=b_p2p_pass,
                baseline_p2p_failed=b_p2p_fail,
                baseline_f2p_passed=b_f2p_pass,
                baseline_f2p_failed=b_f2p_fail,
                patch_applied_cleanly=False,
                oracle_f2p_passed=0,
                oracle_f2p_failed=0,
                oracle_p2p_passed=0,
                oracle_p2p_failed=0,
                passed=False,
                error=f"git apply failed: {apply_proc.stderr.strip()}",
            )

        # 4. Oracle fail_to_pass (must all pass!)
        rc_o_f2p, o_f2p_pass, o_f2p_fail, out_o_f2p = _run_pytest_on_snapshot(
            snap, [f2p_file], task_logs / "oracle_f2p.xml"
        )
        (task_logs / "oracle_f2p.log").write_text(out_o_f2p, encoding="utf-8")

        # 5. Oracle pass_to_pass (must all pass!)
        rc_o_p2p, o_p2p_pass, o_p2p_fail, out_o_p2p = _run_pytest_on_snapshot(
            snap, p2p_targets, task_logs / "oracle_p2p.xml"
        )
        (task_logs / "oracle_p2p.log").write_text(out_o_p2p, encoding="utf-8")

        full_pass: int | None = None
        full_fail: int | None = None
        if run_full_suite:
            rc_full, full_pass, full_fail, out_full = _run_pytest_on_snapshot(
                snap, ["tests"], task_logs / "oracle_full_suite.xml"
            )
            (task_logs / "oracle_full_suite.log").write_text(out_full, encoding="utf-8")

    # 6. Optional mutation testing on a fresh snapshot
    mutation_caught: bool | None = None
    mutation_details: str | None = None
    bp = BLUEPRINTS.get(pkg.feature_id)
    if run_mutation and bp is not None:
        mut_dir = worktree_base / f"mutant_{pkg.task_id}"
        with isolated_snapshot(source_repo, mut_dir, pkg.base_commit, keep=False) as mut_snap:
            bp.apply_mutant(mut_snap)
            rc_mut, mut_pass, mut_fail, out_mut = _run_pytest_on_snapshot(
                mut_snap, [f2p_file], task_logs / "mutant_f2p.xml"
            )
            (task_logs / "mutant_f2p.log").write_text(out_mut, encoding="utf-8")
            mutation_caught = rc_mut != 0 and mut_fail > 0
            mutation_details = f"{bp.mutant_description} (passed={mut_pass}, failed={mut_fail})"

    all_ok = (
        rc_b_p2p == 0
        and b_p2p_fail == 0
        and b_f2p_pass == 0
        and b_f2p_fail > 0
        and rc_b_f2p != 0
        and patch_applied
        and rc_o_f2p == 0
        and o_f2p_fail == 0
        and o_f2p_pass > 0
        and rc_o_p2p == 0
        and o_p2p_fail == 0
        and (full_fail is None or full_fail == 0)
        and (mutation_caught is None or mutation_caught)
    )

    return RegressionCheckResult(
        task_id=pkg.task_id,
        baseline_p2p_passed=b_p2p_pass,
        baseline_p2p_failed=b_p2p_fail,
        baseline_f2p_passed=b_f2p_pass,
        baseline_f2p_failed=b_f2p_fail,
        patch_applied_cleanly=patch_applied,
        oracle_f2p_passed=o_f2p_pass,
        oracle_f2p_failed=o_f2p_fail,
        oracle_p2p_passed=o_p2p_pass,
        oracle_p2p_failed=o_p2p_fail,
        full_suite_passed=full_pass,
        full_suite_failed=full_fail,
        mutation_caught=mutation_caught,
        mutation_details=mutation_details,
        exclusions=["Stress tests excluded by repository pyproject.toml addopts (-m 'not stress')."],
        passed=all_ok,
    )
