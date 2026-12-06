"""Shared fixtures for coding-task-factory unit tests."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest


@pytest.fixture()
def sample_repo(tmp_path: Path) -> tuple[Path, str]:
    """Create a tiny valid Git repository mimicking Click's layout."""
    repo = tmp_path / "mini_click"
    (repo / "src" / "click").mkdir(parents=True)
    (repo / "tests").mkdir(parents=True)
    (repo / "docs").mkdir(parents=True)
    (repo / "examples" / "aliases").mkdir(parents=True)

    (repo / "pyproject.toml").write_text(
        '[project]\nname = "click"\nversion = "8.5.1"\nlicense = "BSD-3-Clause"\nrequires-python = ">=3.10"\n',
        encoding="utf-8",
    )
    (repo / "CHANGES.md").write_text("## Version 8.5.1\n\n- Initial release.\n", encoding="utf-8")
    (repo / "src" / "click" / "__init__.py").write_text(
        "from .core import Command as Command\nfrom .core import Group as Group\nfrom .core import Option as Option\nfrom .core import Context as Context\nfrom .termui import prompt as prompt\nfrom .termui import confirm as confirm\n",
        encoding="utf-8",
    )
    (repo / "src" / "click" / "core.py").write_text(
        "class Context:\n    pass\nclass Command:\n    def __init__(self, name):\n        self.name = name\nclass Group(Command):\n    pass\nclass Parameter:\n    pass\nclass Option(Parameter):\n    pass\n",
        encoding="utf-8",
    )
    (repo / "src" / "click" / "termui.py").write_text(
        "def prompt(text):\n    return text\ndef confirm(text):\n    return True\n",
        encoding="utf-8",
    )
    (repo / "src" / "click" / "types.py").write_text(
        "class ParamType:\n    pass\n",
        encoding="utf-8",
    )
    (repo / "tests" / "test_commands.py").write_text(
        "def test_basic():\n    assert True\n",
        encoding="utf-8",
    )
    (repo / "examples" / "aliases" / "aliases.py").write_text(
        "class AliasedGroup:\n    pass\n",
        encoding="utf-8",
    )

    subprocess.run(["git", "init"], cwd=repo, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=repo, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "Test"], cwd=repo, check=True, capture_output=True)
    subprocess.run(["git", "remote", "add", "origin", "https://github.com/pallets/click.git"], cwd=repo, check=True, capture_output=True)
    subprocess.run(["git", "add", "."], cwd=repo, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", "init"], cwd=repo, check=True, capture_output=True)
    sha = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=repo, check=True, capture_output=True, text=True
    ).stdout.strip()
    return repo, sha
