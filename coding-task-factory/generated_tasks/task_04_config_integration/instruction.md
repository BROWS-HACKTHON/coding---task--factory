# Configuration-File Integration

## Repository Context
- Target Project: `click` (`https://github.com/pallets/click`)
- Base Commit: `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`
- License: `BSD-3-Clause`
- Language / Test Runner: `Python` / `pytest`

## Problem Statement
Click provides Context.default_map in memory but offers no built-in way to load JSON, TOML, or INI configuration files into default_map while respecting Click's CLI > envvar > default_map > default precedence.

## Feature Specification: Configuration-File Integration

Add built-in configuration-file loading and `default_map` integration to Click while preserving Click's existing parameter precedence contract.

### Required Public Behavior

1. **`click.load_config(path, *, format=None, section=None) -> dict[str, Any]`**:
   - Load configuration mappings from JSON (`.json`), TOML (`.toml`), or INI (`.ini`, `.cfg`) files.
   - Auto-detect format from the file extension when `format` is `None`; accept explicit `format` (`"json"`, `"toml"`, `"ini"`, case-insensitive).
   - If `section` is specified, extract that section/table, supporting dotted nested paths (e.g. `"tool.myapp"`) for JSON/TOML and section names for INI.
   - Raise `click.FileError` when the file does not exist, and `click.BadParameter` for unsupported formats, malformed file syntax, non-mapping roots, or missing requested sections.
   - Lazy-import optional/heavy stdlib modules (`json`, `tomllib`, `configparser`) inside functions so `import click` stays lightweight.

2. **`Context.apply_config(data, *, override=False) -> dict[str, Any]`**:
   - Merge a configuration mapping `data` into `ctx.default_map` (initializing `{}` if `ctx.default_map` is `None`).
   - Merge nested dictionaries recursively so subcommand defaults are preserved/combined.
   - When `override=False`, existing keys in `ctx.default_map` take precedence over keys in `data`. When `override=True`, keys in `data` overwrite matching keys in `ctx.default_map`.

3. **`@click.config_option(*param_decls, format=None, section=None, override=False, **attrs)`**:
   - Pre-configured eager option (defaulting to `"--config"`, `expose_value=False`, `is_eager=True`).
   - When a config file path is supplied, loads the file via `load_config` and applies it to `ctx.default_map` via `ctx.apply_config` before non-eager parameters are resolved.
   - If a default path is configured and the file does not exist (with `ParameterSource.DEFAULT` and `required=False`), skip cleanly without failing; an explicitly supplied nonexistent path must fail cleanly.
   - Parameter resolution precedence must strictly preserve: CLI argument/flag > environment variable > config file (`ParameterSource.DEFAULT_MAP`) > parameter `default`.
   - Subcommands in a `Group` must automatically receive nested sections from the loaded configuration.

## Implementation Constraints
- Modify the repository in `/app` starting cleanly from commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`.
- Preserve all existing public APIs, CLI behavior, `to_info_dict()` schemas, and light top-level import behavior (`tests/test_imports.py`).
- Ensure your implementation introduces no Python warnings under Click's strict `filterwarnings = ["error"]` pytest configuration.
- Do not modify existing Click regression tests merely to force passing behavior.
