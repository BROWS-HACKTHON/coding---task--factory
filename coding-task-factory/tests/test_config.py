"""Unit tests for task_factory.config."""

from __future__ import annotations

from pathlib import Path

from task_factory.config import load_config


def test_load_default_config() -> None:
    cfg = load_config()
    assert cfg.repository.base_commit == "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1"
    assert cfg.pipeline.target_task_count == 5
    assert cfg.docker.network_mode == "public"


def test_load_config_with_overrides(tmp_path: Path) -> None:
    yaml_file = tmp_path / "factory.yaml"
    yaml_file.write_text(
        "repository:\n  local_path: '/tmp/repo'\n  base_commit: 'abc123'\n",
        encoding="utf-8",
    )
    cfg = load_config(
        yaml_file,
        repo_override="C:/custom/path",
        output_override="custom_out",
        base_commit_override="def456",
    )
    assert cfg.repository.local_path == "C:/custom/path"
    assert cfg.repository.base_commit == "def456"
    assert cfg.pipeline.output_dir == "custom_out"
