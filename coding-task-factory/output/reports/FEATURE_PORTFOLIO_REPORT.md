# Feature Discovery & Portfolio Selection Report

- Selected tasks: **5**
- Rejected / filtered candidates: **6**

## Selected Task Portfolio

| Rank | Task ID | Feature | Extension Point | Score |
|---:|---|---|---|---:|
| 1 | `task_01_lifecycle_hooks` | Command Lifecycle Hooks | `lifecycle_execution` | 0.9396 |
| 2 | `task_02_retry_prompts` | Retry-Limited Interactive Prompts | `interactive_prompting` | 0.9396 |
| 3 | `task_03_option_constraints` | Declarative Option Constraints | `parameter_validation` | 0.9316 |
| 4 | `task_04_config_integration` | Configuration-File Integration | `context_defaults` | 0.9180 |
| 5 | `task_05_command_aliases` | Built-in Command Aliases | `command_dispatch` | 0.8996 |

## Filtered / Rejected Candidates

- **feat-fix-prompt-ansi** (Fix ANSI stripping crash in prompt) — `rejected_bug_fix`: Proposal is framed as a bug fix rather than a new feature or behavior extension.
- **feat-duration-param-type** (Duration Parameter Type) — `rejected_duplicate`: Too similar to previously accepted proposal(s): ['feat-json-param-type'] (similarity >= 0.42).
- **feat-url-param-type** (URL Parameter Type) — `rejected_duplicate`: Too similar to previously accepted proposal(s): ['feat-json-param-type'] (similarity >= 0.42).
- **feat-vague-smart-ui** (Intelligent Adaptive Terminal UX) — `rejected_untestable`: Proposal lacks concrete proposed API signatures or deterministic acceptance criteria.
- **feat-aliased-group-prefix** (Command Prefix Matching Subclass) — `novel`: Not selected in top 5 (score=0.5592, penalty=0.25 for repeated extension_point=command_dispatch).
- **feat-json-param-type** (JSON Parameter Type) — `novel`: Not selected in top 5 (score=0.7412, penalty=0.0 for repeated extension_point=param_types).
