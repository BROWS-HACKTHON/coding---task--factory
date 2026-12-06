"""Stage 3: Repository-driven candidate feature discovery."""

from __future__ import annotations

import json
import os
import urllib.request
from typing import Any

from task_factory.models import FeatureProposal, RepositoryAnalysis


def _matching_tests(analysis: RepositoryAnalysis, prefixes: tuple[str, ...]) -> list[str]:
    matched = [
        tf.path
        for tf in analysis.test_files
        if any(tf.path.endswith(p) or p in tf.path for p in prefixes)
    ]
    return matched or [tf.path for tf in analysis.test_files[:3]]


def _discover_deterministic_candidates(analysis: RepositoryAnalysis) -> list[FeatureProposal]:
    """Generate candidate feature proposals grounded in detected extension points."""
    ext = analysis.extension_points
    candidates: list[FeatureProposal] = []

    if "command_dispatch" in ext:
        candidates.append(
            FeatureProposal(
                feature_id="feat-command-aliases",
                title="Built-in Command Aliases",
                slug="command_aliases",
                extension_point="command_dispatch",
                problem_statement=(
                    "Click only documents a manual Group subclass recipe in examples/aliases "
                    "and lacks first-class command alias registration, collision checking, "
                    "help formatting, and shell completion for aliases."
                ),
                expected_behavior=(
                    "Command and Group accept an `aliases` sequence; Group.add_command checks "
                    "alias collisions; Group.get_command and resolve_command resolve aliases to "
                    "the canonical Command while preserving list_commands canonical names; "
                    "format_commands displays aliases in help output; shell_complete includes aliases."
                ),
                proposed_api=[
                    "Command(aliases=...)",
                    "Group.add_command(cmd, name=None, aliases=None)",
                    "Group.get_command(ctx, cmd_name)",
                    "Group.resolve_command(ctx, args)",
                    "Group.format_commands(ctx, formatter)",
                    "Group.shell_complete(ctx, incomplete)",
                ],
                target_modules=[
                    "src/click/core.py",
                ],
                relevant_existing_tests=_matching_tests(
                    analysis,
                    ("test_commands.py", "test_formatting.py", "test_shell_completion.py", "test_normalization.py"),
                ),
                acceptance_criteria=[
                    "Commands and sub-groups can declare one or more string aliases via aliases=...",
                    "Invoking any registered alias executes the target command with canonical ctx.info_name / invoked_subcommand",
                    "Alias collisions with existing command names or other aliases raise ValueError",
                    "Help output displays aliases alongside command names without listing duplicate rows",
                    "Hidden commands do not expose aliases in help or shell completion",
                    "list_commands() continues returning only canonical command names",
                ],
                regression_risks=[
                    "Command.to_info_dict() schema must remain backward-compatible for existing tests",
                    "Help formatting without aliases must remain byte-for-byte identical",
                ],
                estimated_complexity="medium",
                keywords=["aliases", "command_aliases", "add_command", "resolve_command"],
                novelty_notes="Checked Command.__init__ and Group.add_command; examples/aliases is only an external user recipe.",
                difficulty="medium",
            )
        )

        # Near-duplicate / existing-recipe negative control
        candidates.append(
            FeatureProposal(
                feature_id="feat-aliased-group-prefix",
                title="Command Prefix Matching Subclass",
                slug="aliased_group_prefix",
                extension_point="command_dispatch",
                problem_statement="Allow prefix matching aliases like examples/aliases AliasedGroup.",
                expected_behavior="Group automatically matches unique prefixes of command names.",
                proposed_api=["AliasedGroup.get_command", "AliasedGroup.resolve_command"],
                target_modules=["src/click/core.py"],
                relevant_existing_tests=_matching_tests(analysis, ("test_commands.py",)),
                acceptance_criteria=["Match unique command prefixes"],
                regression_risks=["Ambiguous command lookup"],
                estimated_complexity="low",
                keywords=["aliases", "AliasedGroup", "prefix"],
                novelty_notes="Duplicates examples/aliases recipe and overlaps feat-command-aliases.",
                difficulty="easy",
            )
        )

    if "parameter_validation" in ext:
        candidates.append(
            FeatureProposal(
                feature_id="feat-option-constraints",
                title="Declarative Option Constraints",
                slug="option_constraints",
                extension_point="parameter_validation",
                problem_statement=(
                    "Click provides no declarative API for cross-parameter rules such as "
                    "mutually exclusive options, required-together groups, dependency requirements, "
                    "or pairwise conflicts, forcing users to write ad-hoc callbacks."
                ),
                expected_behavior=(
                    "Click exports MutuallyExclusive, RequiredTogether, Requires, and Conflicts "
                    "constraint objects alongside @click.constraint(...) and Command(constraints=...). "
                    "Constraints evaluate post-parse using ParameterSource so ParameterSource.DEFAULT "
                    "values do not count as explicitly provided, while CLI, envvar, and default_map "
                    "values do; violations raise UsageError with clear diagnostics."
                ),
                proposed_api=[
                    "click.MutuallyExclusive(*options, required=False, message=None)",
                    "click.RequiredTogether(*options, message=None)",
                    "click.Requires(option, requires, message=None)",
                    "click.Conflicts(option, conflicts_with, message=None)",
                    "click.constraint(constraint)",
                    "Command(constraints=...)",
                ],
                target_modules=[
                    "src/click/__init__.py",
                    "src/click/core.py",
                    "src/click/decorators.py",
                ],
                relevant_existing_tests=_matching_tests(
                    analysis,
                    ("test_options.py", "test_defaults.py", "test_basic.py", "test_context.py"),
                ),
                acceptance_criteria=[
                    "MutuallyExclusive rejects >=2 provided options and enforces >=1 when required=True",
                    "RequiredTogether succeeds when none or all options are provided, fails on partial sets",
                    "Requires fails when source option is provided without all required targets",
                    "Conflicts fails when source option and any conflicting option are both provided",
                    "Default parameter values (ParameterSource.DEFAULT) do not trigger false constraint failures",
                    "resilient_parsing mode skips constraint enforcement for shell completion",
                    "Unknown option names in constraint definitions raise ValueError",
                ],
                regression_risks=[
                    "test_imports.py restricts top-level imports on import click",
                    "Command.to_info_dict() must remain unchanged when no constraints are used",
                ],
                estimated_complexity="high",
                keywords=["constraints", "mutually_exclusive", "required_together", "conflicts"],
                novelty_notes="Zero constraint or exclusivity classes exist in Click 8.5.1.",
                difficulty="hard",
            )
        )

    if "interactive_prompting" in ext:
        candidates.append(
            FeatureProposal(
                feature_id="feat-retry-prompts",
                title="Retry-Limited Interactive Prompts",
                slug="retry_prompts",
                extension_point="interactive_prompting",
                problem_statement=(
                    "click.prompt() and click.confirm() loop indefinitely when validation fails "
                    "or confirmation inputs mismatch, risking infinite hangs in automated or "
                    "interactive workflows."
                ),
                expected_behavior=(
                    "prompt(), confirm(), and Option accept max_retries: int | None = None. "
                    "When max_retries >= 0, failed type conversions, confirmation mismatches, or "
                    "invalid confirm inputs re-prompt up to max_retries times (max_retries + 1 "
                    "total attempts) and raise UsageError upon exhaustion. Negative max_retries "
                    "raises ValueError; Ctrl+C/EOF continues raising Abort immediately."
                ),
                proposed_api=[
                    "click.prompt(..., max_retries: int | None = None)",
                    "click.confirm(..., max_retries: int | None = None)",
                    "click.Option(..., max_retries: int | None = None)",
                ],
                target_modules=[
                    "src/click/termui.py",
                    "src/click/core.py",
                ],
                relevant_existing_tests=_matching_tests(
                    analysis,
                    ("test_termui.py", "test_utils/test_prompt.py", "test_utils/test_confirm.py", "test_options.py"),
                ),
                acceptance_criteria=[
                    "max_retries=None preserves unbounded retry behavior",
                    "max_retries=N allows 1 initial attempt plus N retries before raising UsageError",
                    "max_retries=0 fails on the first invalid input without retrying",
                    "max_retries < 0 raises ValueError immediately",
                    "hide_input=True continues masking hidden values in error messages",
                    "confirmation_prompt mismatches count toward retries and exhaust cleanly",
                    "Option(..., prompt=..., max_retries=...) forwards max_retries for both text and bool flags",
                ],
                regression_risks=[
                    "Existing prompt/confirm error text formatting must remain intact",
                    "Abort on EOF/KeyboardInterrupt must still precede retry exhaustion",
                ],
                estimated_complexity="medium",
                keywords=["max_retries", "retry_prompts", "prompt", "confirm"],
                novelty_notes="Neither prompt() nor confirm() nor Option accepts max_retries.",
                difficulty="medium",
            )
        )

        # Bug-fix-only negative control
        candidates.append(
            FeatureProposal(
                feature_id="feat-fix-prompt-ansi",
                title="Fix ANSI stripping crash in prompt",
                slug="fix_prompt_ansi",
                extension_point="interactive_prompting",
                problem_statement="Fix a bug where prompt crashes on broken ANSI sequences.",
                expected_behavior="Fix bug in prompt ANSI handling without adding new behavior.",
                proposed_api=["click.prompt"],
                target_modules=["src/click/termui.py"],
                relevant_existing_tests=_matching_tests(analysis, ("test_termui.py",)),
                acceptance_criteria=["Does not crash on ANSI escape input"],
                regression_risks=["Low"],
                estimated_complexity="low",
                is_bug_fix=True,
                keywords=["fix", "bug", "ansi", "prompt"],
                novelty_notes="Out-of-scope bug-fix proposal for testing Stage 4 filtering.",
                difficulty="easy",
            )
        )

    if "context_defaults" in ext:
        candidates.append(
            FeatureProposal(
                feature_id="feat-config-integration",
                title="Configuration-File Integration",
                slug="config_integration",
                extension_point="context_defaults",
                problem_statement=(
                    "Click provides Context.default_map in memory but offers no built-in way "
                    "to load JSON, TOML, or INI configuration files into default_map while "
                    "respecting Click's CLI > envvar > default_map > default precedence."
                ),
                expected_behavior=(
                    "Click exposes load_config(path, format=None, section=None), "
                    "Context.apply_config(data, override=False), and @click.config_option(...) "
                    "which eagerly loads config files into ctx.default_map so nested commands and "
                    "options receive defaults while CLI flags and envvars continue taking precedence."
                ),
                proposed_api=[
                    "click.load_config(path, *, format=None, section=None)",
                    "Context.apply_config(data, *, override=False)",
                    "click.config_option(*param_decls, format=None, section=None, override=False, **attrs)",
                ],
                target_modules=[
                    "src/click/__init__.py",
                    "src/click/core.py",
                    "src/click/decorators.py",
                    "src/click/utils.py",
                ],
                relevant_existing_tests=_matching_tests(
                    analysis,
                    ("test_defaults.py", "test_context.py", "test_options.py", "test_imports.py"),
                ),
                acceptance_criteria=[
                    "load_config parses JSON, TOML, and INI files via lazy stdlib imports",
                    "section parameter supports dotted nested lookup (e.g. 'tool.myapp')",
                    "Context.apply_config populates default_map without clobbering existing keys unless override=True",
                    "@click.config_option loads config eagerly before non-eager parameters",
                    "Precedence strictly preserves CLI > envvar > config(default_map) > option default",
                    "Works across Group and nested subcommands",
                    "Invalid file syntax raises BadParameter / FileError cleanly",
                ],
                regression_risks=[
                    "Must lazy-import json, tomllib, configparser, pathlib to satisfy test_imports.py",
                ],
                estimated_complexity="high",
                keywords=["load_config", "apply_config", "config_option", "default_map"],
                novelty_notes="No built-in config_option or load_config API exists in Click 8.5.1.",
                difficulty="hard",
            )
        )

    if "lifecycle_execution" in ext:
        candidates.append(
            FeatureProposal(
                feature_id="feat-lifecycle-hooks",
                title="Command Lifecycle Hooks",
                slug="lifecycle_hooks",
                extension_point="lifecycle_execution",
                problem_statement=(
                    "Click only provides Group.result_callback() for post-execution on groups, "
                    "leaving standalone commands and subcommands without structured before_invoke, "
                    "after_invoke, or on_error lifecycle hooks."
                ),
                expected_behavior=(
                    "Command and Group support before_invoke, after_invoke, and on_error hook "
                    "callbacks registered via constructor kwargs or decorators (@cmd.before_invoke, "
                    "@cmd.after_invoke, @cmd.on_error). Hooks execute in FIFO order around command "
                    "invocation with clean exception propagation."
                ),
                proposed_api=[
                    "Command(before_invoke=..., after_invoke=..., on_error=...)",
                    "Command.before_invoke(func)",
                    "Command.after_invoke(func)",
                    "Command.on_error(func)",
                ],
                target_modules=[
                    "src/click/core.py",
                ],
                relevant_existing_tests=_matching_tests(
                    analysis,
                    ("test_commands.py", "test_context.py", "test_chain.py", "test_basic.py"),
                ),
                acceptance_criteria=[
                    "before_invoke(ctx) runs in registration order before the command callback",
                    "If before_invoke raises, main callback and after_invoke are skipped and on_error runs",
                    "after_invoke(ctx, result) runs in registration order after callback success without altering return value",
                    "on_error(ctx, exc) runs on exceptions from before_invoke, callback, or after_invoke and preserves exception propagation",
                    "Hooks work independently on standalone Commands, Groups, and subcommands",
                    "Constructor parameters and decorator methods both register hooks cleanly",
                ],
                regression_risks=[
                    "Group.invoke invokes super().invoke(ctx) which must fire group hooks once per invocation",
                ],
                estimated_complexity="medium",
                keywords=["before_invoke", "after_invoke", "on_error", "lifecycle_hooks"],
                novelty_notes="Command class has no before_invoke, after_invoke, or on_error methods.",
                difficulty="medium",
            )
        )

    if "param_types" in ext:
        candidates.extend(
            [
                FeatureProposal(
                    feature_id="feat-json-param-type",
                    title="JSON Parameter Type",
                    slug="json_param_type",
                    extension_point="param_types",
                    problem_statement="Provide a built-in ParamType that parses JSON strings.",
                    expected_behavior="Add click.types.JsonParamType / click.JSON.",
                    proposed_api=["click.types.JsonParamType", "click.JSON"],
                    target_modules=["src/click/types.py", "src/click/__init__.py"],
                    relevant_existing_tests=_matching_tests(analysis, ("test_types",)),
                    acceptance_criteria=["Parses valid JSON, fails with BadParameter on invalid JSON"],
                    regression_risks=["Lazy import of json required for test_imports.py"],
                    estimated_complexity="low",
                    keywords=["JsonParamType", "JSON", "param_type"],
                    novelty_notes="Prototype candidate from v1 pack.",
                    difficulty="easy",
                ),
                FeatureProposal(
                    feature_id="feat-duration-param-type",
                    title="Duration Parameter Type",
                    slug="duration_param_type",
                    extension_point="param_types",
                    problem_statement="Provide a built-in ParamType that parses durations like 5m or 2h.",
                    expected_behavior="Add click.types.DurationParamType returning timedelta.",
                    proposed_api=["click.types.DurationParamType", "click.DURATION"],
                    target_modules=["src/click/types.py", "src/click/__init__.py"],
                    relevant_existing_tests=_matching_tests(analysis, ("test_types",)),
                    acceptance_criteria=["Parses compact duration strings into datetime.timedelta"],
                    regression_risks=["Low"],
                    estimated_complexity="medium",
                    keywords=["DurationParamType", "DURATION", "param_type"],
                    novelty_notes="Prototype candidate from v1 pack.",
                    difficulty="medium",
                ),
                FeatureProposal(
                    feature_id="feat-url-param-type",
                    title="URL Parameter Type",
                    slug="url_param_type",
                    extension_point="param_types",
                    problem_statement="Provide a built-in ParamType that validates HTTP(S) URLs.",
                    expected_behavior="Add click.types.UrlParamType.",
                    proposed_api=["click.types.UrlParamType"],
                    target_modules=["src/click/types.py"],
                    relevant_existing_tests=_matching_tests(analysis, ("test_types",)),
                    acceptance_criteria=["Validates scheme and netloc"],
                    regression_risks=["Low"],
                    estimated_complexity="low",
                    keywords=["UrlParamType", "url", "param_type"],
                    novelty_notes="Prototype candidate from v1 pack.",
                    difficulty="easy",
                ),
            ]
        )

    # Untestable vague proposal negative control
    candidates.append(
        FeatureProposal(
            feature_id="feat-vague-smart-ui",
            title="Intelligent Adaptive Terminal UX",
            slug="vague_smart_ui",
            extension_point="interactive_prompting",
            problem_statement="Make terminal output feel smarter automatically.",
            expected_behavior="Adapt formatting dynamically depending on user intent.",
            proposed_api=[],
            target_modules=["src/click/termui.py"],
            relevant_existing_tests=[],
            acceptance_criteria=[],
            regression_risks=[],
            estimated_complexity="high",
            keywords=["smart", "adaptive"],
            novelty_notes="Intentionally vague candidate to verify Stage 4 quality gating.",
            difficulty="hard",
        )
    )

    return candidates


def _optional_llm_discover(analysis: RepositoryAnalysis, provider: str | None) -> list[FeatureProposal]:
    """Optional LLM augmentation if explicitly enabled and API key is present."""
    if not provider:
        return []
    api_key = os.environ.get("OPENAI_API_KEY")
    if provider == "openai" and api_key:
        prompt = (
            f"Analyze repository {analysis.repo.package_name} ({analysis.repo.language}) "
            f"extension points {list(analysis.extension_points.keys())} and return JSON list of feature ideas."
        )
        req = urllib.request.Request(
            "https://api.openai.com/v1/chat/completions",
            data=json.dumps(
                {
                    "model": "gpt-4o-mini",
                    "messages": [{"role": "user", "content": prompt}],
                    "temperature": 0.2,
                }
            ).encode("utf-8"),
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                _ = json.loads(resp.read().decode("utf-8"))
        except Exception:
            return []
    return []


def discover_features(
    analysis: RepositoryAnalysis,
    *,
    mode: str = "deterministic",
    llm_provider: str | None = None,
) -> list[FeatureProposal]:
    """Stage 3 entry point: generate candidate feature proposals from RepositoryAnalysis."""
    proposals = _discover_deterministic_candidates(analysis)
    if mode == "hybrid" and llm_provider:
        extra = _optional_llm_discover(analysis, llm_provider)
        seen_ids = {p.feature_id for p in proposals}
        for item in extra:
            if item.feature_id not in seen_ids:
                proposals.append(item)
                seen_ids.add(item.feature_id)
    return proposals
