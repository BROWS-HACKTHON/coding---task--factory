"""Harbor container verifier runner computing reward from pass_to_pass and fail_to_pass."""

from __future__ import annotations

import json
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


def _parse_junit(xml_path: Path) -> tuple[int, int, int, int]:
    if not xml_path.exists():
        return 0, 1, 0, 0
    root = ET.parse(xml_path).getroot()
    suites = [root] if root.tag == "testsuite" else list(root.findall("testsuite"))
    tests = sum(int(s.attrib.get("tests", 0)) for s in suites)
    failures = sum(int(s.attrib.get("failures", 0)) for s in suites)
    errors = sum(int(s.attrib.get("errors", 0)) for s in suites)
    skipped = sum(int(s.attrib.get("skipped", 0)) for s in suites)
    return tests, failures, errors, skipped


def main() -> int:
    logs_dir = Path("/logs/verifier")
    logs_dir.mkdir(parents=True, exist_ok=True)

    p2p_targets: list[str] = json.loads(Path("/tests/pass_to_pass.json").read_text(encoding="utf-8"))
    f2p_targets: list[str] = json.loads(Path("/tests/fail_to_pass.json").read_text(encoding="utf-8"))

    p2p_xml = logs_dir / "p2p.xml"
    f2p_xml = logs_dir / "f2p.xml"

    p2p_proc = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", *p2p_targets, f"--junitxml={p2p_xml}"],
        cwd="/app",
        capture_output=True,
        text=True,
    )
    print("=== PASS_TO_PASS OUTPUT ===")
    print(p2p_proc.stdout)
    if p2p_proc.stderr:
        print(p2p_proc.stderr, file=sys.stderr)

    f2p_proc = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "/tests/test_feature.py", f"--junitxml={f2p_xml}"],
        cwd="/app",
        capture_output=True,
        text=True,
    )
    print("=== FAIL_TO_PASS OUTPUT ===")
    print(f2p_proc.stdout)
    if f2p_proc.stderr:
        print(f2p_proc.stderr, file=sys.stderr)

    p2p_tests, p2p_fail, p2p_err, p2p_skip = _parse_junit(p2p_xml)
    f2p_tests, f2p_fail, f2p_err, f2p_skip = _parse_junit(f2p_xml)

    p2p_ok = p2p_proc.returncode == 0 and p2p_fail == 0 and p2p_err == 0 and p2p_tests > 0
    f2p_passed = max(0, f2p_tests - f2p_fail - f2p_err - f2p_skip)

    if not p2p_ok or f2p_tests == 0:
        reward = 0.0
    elif f2p_passed == f2p_tests and f2p_proc.returncode == 0:
        reward = 1.0
    else:
        reward = round(f2p_passed / f2p_tests, 4)

    (logs_dir / "reward.txt").write_text(f"{reward}\n", encoding="utf-8")
    (logs_dir / "metrics.json").write_text(
        json.dumps(
            {
                "reward": reward,
                "p2p_expected": len(p2p_targets),
                "p2p_tests": p2p_tests,
                "p2p_passed": max(0, p2p_tests - p2p_fail - p2p_err - p2p_skip),
                "p2p_failed": p2p_fail + p2p_err,
                "f2p_expected": len(f2p_targets),
                "f2p_tests": f2p_tests,
                "f2p_passed": f2p_passed,
                "f2p_failed": f2p_fail + f2p_err,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"Computed reward={reward}")
    return 0 if reward == 1.0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
