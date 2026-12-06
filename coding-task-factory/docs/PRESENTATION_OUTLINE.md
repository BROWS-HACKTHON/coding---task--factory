# Hackathon Presentation Outline

1. **Problem & Track 1 Objective**
   - Why benchmarks need an automated, repeatable Coding Task Factory rather than handcrafted tasks.
   - Target repository: `pallets/click` 8.5.1 (`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`).
2. **Pipeline Architecture (Stages 1–9)**
   - Isolated snapshot ingestion -> AST & extension-point analysis -> Feature discovery -> Novelty/quality filtering -> Diversity-aware selection -> Harbor 0.25.0 package synthesis -> Regression & mutation checks -> Docker NOP/Oracle grading -> Automated reporting.
3. **Novelty Filtering & Portfolio Diversity**
   - Rejecting Phase 1's 5 homogeneous `ParamType` tasks in favor of 5 distinct Click capabilities (`lifecycle_hooks`, `retry_prompts`, `option_constraints`, `config_integration`, `command_aliases`).
   - Explicit negative controls: bug-fix rejection, example-recipe duplicate rejection, untestable proposal rejection.
4. **Validation Matrix & Results**
   - Local isolated worktree verification across all 2,350 upstream Click tests + mutation testing.
   - Harbor 0.25.0 + Docker Desktop validation: NOP `0.0` vs Oracle `1.0` across all 5 tasks.
5. **Known Limitations & Future Extensions**
   - Offline novelty checks cannot inspect external PyPI plugins or post-cutoff upstream PRs without network access.
   - Extending deterministic blueprints to additional starter repositories (`zod`, `jsoncpp`).
