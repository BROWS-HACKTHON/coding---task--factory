"""Stage 2: AST-based repository inspection and extension-point mapping."""

from __future__ import annotations

import ast
import re
import tomllib
from pathlib import Path

from task_factory.models import (
    ModuleSummary,
    RepositoryAnalysis,
    RepositoryInfo,
    SymbolSummary,
    TestFileSummary,
)


def _extract_all_exports(tree: ast.Module) -> list[str]:
    exports: list[str] = []
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == "__all__":
                    if isinstance(node.value, (ast.List, ast.Tuple)):
                        for elt in node.value.elts:
                            if isinstance(elt, ast.Constant) and isinstance(elt.value, str):
                                exports.append(elt.value)
    return exports


def _analyze_python_file(path: Path, rel_path: str, module_name: str) -> ModuleSummary:
    text = path.read_text(encoding="utf-8", errors="replace")
    tree = ast.parse(text, filename=rel_path)

    imports: list[str] = []
    symbols: list[SymbolSummary] = []

    for node in tree.body:
        if isinstance(node, ast.Import):
            imports.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imports.append(node.module)
        elif isinstance(node, ast.ClassDef):
            methods = [
                n.name
                for n in node.body
                if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
            ]
            symbols.append(
                SymbolSummary(
                    name=node.name,
                    kind="class",
                    module=module_name,
                    lineno=node.lineno,
                    end_lineno=node.end_lineno or node.lineno,
                    methods=methods,
                    docstring=(ast.get_docstring(node) or "").splitlines()[0]
                    if ast.get_docstring(node)
                    else None,
                )
            )
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            params = [a.arg for a in node.args.posonlyargs + node.args.args + node.args.kwonlyargs]
            symbols.append(
                SymbolSummary(
                    name=node.name,
                    kind="async_function" if isinstance(node, ast.AsyncFunctionDef) else "function",
                    module=module_name,
                    lineno=node.lineno,
                    end_lineno=node.end_lineno or node.lineno,
                    parameters=params,
                    docstring=(ast.get_docstring(node) or "").splitlines()[0]
                    if ast.get_docstring(node)
                    else None,
                )
            )

    return ModuleSummary(
        path=rel_path,
        module_name=module_name,
        line_count=len(text.splitlines()),
        imports=sorted(set(imports)),
        symbols=symbols,
        all_exports=_extract_all_exports(tree),
    )


def _analyze_test_file(path: Path, rel_path: str) -> TestFileSummary:
    text = path.read_text(encoding="utf-8", errors="replace")
    tree = ast.parse(text, filename=rel_path)
    test_names: list[str] = []

    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test_"):
            test_names.append(node.name)
        elif isinstance(node, ast.ClassDef) and node.name.startswith("Test"):
            for child in node.body:
                if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)) and child.name.startswith("test_"):
                    test_names.append(f"{node.name}::{child.name}")

    return TestFileSummary(path=rel_path, test_names=test_names, test_count=len(test_names))


def _identify_extension_points(modules: list[ModuleSummary]) -> dict[str, list[str]]:
    points: dict[str, list[str]] = {
        "command_dispatch": [],
        "parameter_validation": [],
        "interactive_prompting": [],
        "context_defaults": [],
        "lifecycle_execution": [],
        "param_types": [],
        "help_formatting": [],
        "shell_completion": [],
    }
    for mod in modules:
        for sym in mod.symbols:
            if sym.name in {"Command", "Group", "CommandCollection"}:
                points["command_dispatch"].append(f"{mod.module_name}.{sym.name}")
                points["lifecycle_execution"].append(f"{mod.module_name}.{sym.name}")
            if sym.name in {"Parameter", "Option", "Argument"}:
                points["parameter_validation"].append(f"{mod.module_name}.{sym.name}")
            if sym.name in {"prompt", "confirm"}:
                points["interactive_prompting"].append(f"{mod.module_name}.{sym.name}")
            if sym.name in {"Context"}:
                points["context_defaults"].append(f"{mod.module_name}.{sym.name}")
            if sym.name in {"ParamType", "Choice", "Path", "File", "IntRange", "FloatRange"}:
                points["param_types"].append(f"{mod.module_name}.{sym.name}")
            if sym.name in {"HelpFormatter", "wrap_text", "join_options"}:
                points["help_formatting"].append(f"{mod.module_name}.{sym.name}")
            if sym.name in {"ShellComplete", "CompletionItem", "PowerShellComplete"}:
                points["shell_completion"].append(f"{mod.module_name}.{sym.name}")
    return {k: sorted(set(v)) for k, v in points.items() if v}


def analyze_repository(repo_info: RepositoryInfo, snapshot_path: Path | None = None) -> RepositoryAnalysis:
    """Inspect source modules, tests, pyproject, docs, and changelog."""
    root = snapshot_path or Path(repo_info.local_path)
    src_root = root / "src" if (root / "src").is_dir() else root

    source_modules: list[ModuleSummary] = []
    for py_file in sorted(src_root.rglob("*.py")):
        rel = py_file.relative_to(root).as_posix()
        mod_rel = py_file.relative_to(src_root).with_suffix("")
        mod_name = ".".join(p for p in mod_rel.parts if p != "__init__")
        source_modules.append(_analyze_python_file(py_file, rel, mod_name))

    test_files: list[TestFileSummary] = []
    tests_dir = root / "tests"
    if tests_dir.is_dir():
        for py_file in sorted(tests_dir.rglob("*.py")):
            if py_file.name.startswith("test_"):
                rel = py_file.relative_to(root).as_posix()
                test_files.append(_analyze_test_file(py_file, rel))

    dep_groups: dict[str, list[str]] = {}
    pyproject_path = root / "pyproject.toml"
    if pyproject_path.exists():
        pyproject = tomllib.loads(pyproject_path.read_text(encoding="utf-8"))
        raw_groups = pyproject.get("dependency-groups", {})
        dep_groups = {str(k): [str(x) for x in v] for k, v in raw_groups.items() if isinstance(v, list)}

    changelog_headings: list[str] = []
    changes_path = root / "CHANGES.md"
    if changes_path.exists():
        for line in changes_path.read_text(encoding="utf-8", errors="replace").splitlines():
            if re.match(r"^#{1,3}\s+", line):
                changelog_headings.append(line.strip())

    doc_files: list[str] = []
    docs_dir = root / "docs"
    if docs_dir.is_dir():
        doc_files = sorted(p.relative_to(root).as_posix() for p in docs_dir.rglob("*.md"))

    example_files: list[str] = []
    examples_dir = root / "examples"
    if examples_dir.is_dir():
        example_files = sorted(p.relative_to(root).as_posix() for p in examples_dir.rglob("*.py"))

    public_exports: list[str] = []
    init_file = src_root / "click" / "__init__.py"
    if init_file.exists():
        tree = ast.parse(init_file.read_text(encoding="utf-8"))
        for node in tree.body:
            if isinstance(node, ast.ImportFrom):
                for alias in node.names:
                    public_exports.append(alias.asname or alias.name)

    return RepositoryAnalysis(
        repo=repo_info,
        source_modules=source_modules,
        test_files=test_files,
        extension_points=_identify_extension_points(source_modules),
        public_exports=sorted(set(public_exports)),
        dependency_groups=dep_groups,
        changelog_headings=changelog_headings[:25],
        doc_files=doc_files,
        example_files=example_files,
    )
