"""Stage 4: Repository novelty verification, bug-fix filtering, and deduplication."""

from __future__ import annotations

import re
from pathlib import Path

from task_factory.models import (
    EvidenceHit,
    FeatureProposal,
    NoveltyAssessment,
    RepositoryAnalysis,
)

_BUG_FIX_PATTERNS = re.compile(
    r"\b(fix(?:es|ed|ing)?|bug|regression|crash(?:es|ed)?|broken|hotfix)\b",
    re.IGNORECASE,
)


def _extract_symbol_tokens(proposed_api: list[str]) -> list[str]:
    tokens: list[str] = []
    for entry in proposed_api:
        # Grab identifiers like MutuallyExclusive, load_config, max_retries, aliases
        parts = re.findall(r"[A-Za-z_][A-Za-z0-9_]{2,}", entry)
        for part in parts:
            if part not in {
                "click",
                "src",
                "str",
                "int",
                "bool",
                "None",
                "ctx",
                "args",
                "cmd",
                "func",
                "path",
                "data",
                "options",
                "option",
                "message",
                "formatter",
                "incomplete",
                "cmd_name",
                "name",
                "attrs",
                "types",
                "Command",
                "Group",
                "Context",
                "Option",
                "prompt",
                "confirm",
            }:
                tokens.append(part)
    return sorted(set(tokens))


def _collect_ast_symbol_hits(analysis: RepositoryAnalysis, tokens: list[str]) -> list[str]:
    hits: list[str] = []
    known_symbols: set[str] = set(analysis.public_exports)
    for mod in analysis.source_modules:
        for sym in mod.symbols:
            known_symbols.add(sym.name)
            known_symbols.update(sym.methods)
            known_symbols.update(sym.parameters)
    for tok in tokens:
        if tok in known_symbols:
            hits.append(tok)
    return sorted(set(hits))


def _scan_repo_evidence(repo_root: Path, tokens: list[str], max_hits: int = 12) -> list[EvidenceHit]:
    if not tokens:
        return []
    pattern = re.compile(r"\b(" + "|".join(re.escape(t) for t in tokens) + r")\b")
    hits: list[EvidenceHit] = []

    scan_roots: list[tuple[str, Path]] = [
        ("source", repo_root / "src"),
        ("docs", repo_root / "docs"),
        ("examples", repo_root / "examples"),
        ("tests", repo_root / "tests"),
    ]
    for category, directory in scan_roots:
        if not directory.is_dir():
            continue
        for file_path in sorted(directory.rglob("*")):
            if not file_path.is_file() or file_path.suffix not in {".py", ".md"}:
                continue
            try:
                lines = file_path.read_text(encoding="utf-8", errors="ignore").splitlines()
            except OSError:
                continue
            for idx, line in enumerate(lines, start=1):
                if pattern.search(line):
                    hits.append(
                        EvidenceHit(
                            file=file_path.relative_to(repo_root).as_posix(),
                            line=idx,
                            snippet=line.strip()[:160],
                            category=category,  # type: ignore[arg-type]
                        )
                    )
                    if len(hits) >= max_hits:
                        return hits

    changes = repo_root / "CHANGES.md"
    if changes.is_file():
        for idx, line in enumerate(changes.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
            if pattern.search(line):
                hits.append(
                    EvidenceHit(
                        file="CHANGES.md",
                        line=idx,
                        snippet=line.strip()[:160],
                        category="changelog",
                    )
                )
                if len(hits) >= max_hits:
                    return hits
    return hits


def _proposal_token_set(proposal: FeatureProposal) -> set[str]:
    text = " ".join(
        [
            proposal.title,
            proposal.extension_point,
            proposal.problem_statement,
            proposal.expected_behavior,
            *proposal.proposed_api,
            *proposal.keywords,
        ]
    ).lower()
    return set(re.findall(r"[a-z0-9_]{3,}", text))


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def check_novelty(
    proposals: list[FeatureProposal],
    analysis: RepositoryAnalysis,
    *,
    snapshot_path: Path | None = None,
    duplicate_threshold: float = 0.42,
) -> list[NoveltyAssessment]:
    """Filter proposals for bug-fix scope, existing implementation, testability, and duplicates."""
    repo_root = snapshot_path or Path(analysis.repo.local_path)
    accepted_tokens: dict[str, set[str]] = {}
    assessments: list[NoveltyAssessment] = []

    for prop in proposals:
        tokens = _extract_symbol_tokens(prop.proposed_api)
        ast_hits = _collect_ast_symbol_hits(analysis, tokens)
        evidence = _scan_repo_evidence(repo_root, tokens or prop.keywords[:3])

        uncertainty = (
            f"Verified locally against pinned commit {analysis.repo.base_commit[:12]} "
            "via AST symbol inspection, docs, examples, tests, and CHANGES.md. "
            "Upstream PRs or external ecosystem plugins beyond this commit are not "
            "exhaustively verifiable offline."
        )

        # 1. Bug-fix rejection
        if prop.is_bug_fix or _BUG_FIX_PATTERNS.search(prop.title):
            assessments.append(
                NoveltyAssessment(
                    feature_id=prop.feature_id,
                    passed=False,
                    status="rejected_bug_fix",
                    rejection_reasons=[
                        "Proposal is framed as a bug fix rather than a new feature or behavior extension."
                    ],
                    api_symbol_hits=ast_hits,
                    evidence_hits=evidence,
                    uncertainty_note=uncertainty,
                )
            )
            continue

        # 2. Testability / specification completeness check
        if not prop.proposed_api or len(prop.acceptance_criteria) < 1:
            assessments.append(
                NoveltyAssessment(
                    feature_id=prop.feature_id,
                    passed=False,
                    status="rejected_untestable",
                    rejection_reasons=[
                        "Proposal lacks concrete proposed API signatures or deterministic acceptance criteria."
                    ],
                    api_symbol_hits=ast_hits,
                    evidence_hits=evidence,
                    uncertainty_note=uncertainty,
                )
            )
            continue

        # 3. Existing functionality / external-example-only duplicate check
        source_hits = [e for e in evidence if e.category == "source"]
        example_hits = [e for e in evidence if e.category == "examples"]
        if tokens and len(ast_hits) == len(tokens):
            assessments.append(
                NoveltyAssessment(
                    feature_id=prop.feature_id,
                    passed=False,
                    status="rejected_existing_feature",
                    rejection_reasons=[
                        f"All proposed API symbols already exist in source AST: {ast_hits}."
                    ],
                    api_symbol_hits=ast_hits,
                    evidence_hits=evidence,
                    uncertainty_note=uncertainty,
                )
            )
            continue

        if example_hits and not source_hits and "subclass" in prop.title.lower():
            assessments.append(
                NoveltyAssessment(
                    feature_id=prop.feature_id,
                    passed=False,
                    status="rejected_existing_feature",
                    rejection_reasons=[
                        f"Proposed subclass pattern already appears in repository examples ({example_hits[0].file})."
                    ],
                    api_symbol_hits=ast_hits,
                    evidence_hits=evidence,
                    uncertainty_note=uncertainty,
                )
            )
            continue

        # 4. Duplicate / near-rewording check against accepted proposals
        tok_set = _proposal_token_set(prop)
        similarities = {
            acc_id: round(_jaccard(tok_set, acc_toks), 3)
            for acc_id, acc_toks in accepted_tokens.items()
        }
        dup_matches = [aid for aid, sim in similarities.items() if sim >= duplicate_threshold]
        if dup_matches:
            assessments.append(
                NoveltyAssessment(
                    feature_id=prop.feature_id,
                    passed=False,
                    status="rejected_duplicate",
                    rejection_reasons=[
                        f"Too similar to previously accepted proposal(s): {dup_matches} "
                        f"(similarity >= {duplicate_threshold})."
                    ],
                    api_symbol_hits=ast_hits,
                    evidence_hits=evidence,
                    similarity_to_accepted=similarities,
                    uncertainty_note=uncertainty,
                )
            )
            continue

        accepted_tokens[prop.feature_id] = tok_set
        assessments.append(
            NoveltyAssessment(
                feature_id=prop.feature_id,
                passed=True,
                status="novel",
                rejection_reasons=[],
                api_symbol_hits=ast_hits,
                evidence_hits=evidence,
                similarity_to_accepted=similarities,
                uncertainty_note=uncertainty,
            )
        )

    return assessments
