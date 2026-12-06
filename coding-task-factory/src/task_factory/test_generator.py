"""Stage 6b: Generate feature tests, fail_to_pass.json, pass_to_pass.json, and verifier scripts."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from task_factory.feature_blueprints import BLUEPRINTS
from task_factory.models import RepositoryAnalysis, SelectedTaskPlan


def generate_tests(
    plan: SelectedTaskPlan,
    analysis: RepositoryAnalysis,
    templates_dir: Path,
    tests_dir: Path,
) -> tuple[Path, Path, Path, Path, int, int]:
    """Generate tests/test_feature.py, fail_to_pass.json, pass_to_pass.json, test.sh, run_verifier.py."""
    tests_dir.mkdir(parents=True, exist_ok=True)
    prop = plan.proposal
    bp = BLUEPRINTS[prop.feature_id]

    feature_test_path = tests_dir / "test_feature.py"
    feature_test_path.write_text(bp.feature_tests, encoding="utf-8", newline="\n")

    # Select only regression test files verified in RepositoryAnalysis
    known_test_paths = {tf.path for tf in analysis.test_files}
    p2p_files = [p for p in bp.regression_test_files if p in known_test_paths]
    if not p2p_files:
        p2p_files = [p for p in prop.relevant_existing_tests if p in known_test_paths]

    f2p_path = tests_dir / "fail_to_pass.json"
    f2p_path.write_text(json.dumps(bp.test_node_ids, indent=2) + "\n", encoding="utf-8", newline="\n")

    p2p_path = tests_dir / "pass_to_pass.json"
    p2p_path.write_text(json.dumps(p2p_files, indent=2) + "\n", encoding="utf-8", newline="\n")

    shutil.copyfile(templates_dir / "run_verifier.py.tmpl", tests_dir / "run_verifier.py")
    test_sh_path = tests_dir / "test.sh"
    test_sh_text = (templates_dir / "test.sh.tmpl").read_text(encoding="utf-8")
    test_sh_path.write_text(test_sh_text, encoding="utf-8", newline="\n")

    return (
        feature_test_path,
        f2p_path,
        p2p_path,
        test_sh_path,
        len(bp.test_node_ids),
        len(p2p_files),
    )
