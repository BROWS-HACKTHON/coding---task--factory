<#
.SYNOPSIS
    Create the clean submission archive C:\Users\Ellur Gowrav\coding-task-factory-submission.zip.
#>
param(
    [string]$OutputZip = "C:\Users\Ellur Gowrav\coding-task-factory-submission.zip"
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot

python -c @"
import os, pathlib, zipfile

root = pathlib.Path(r'$ProjectRoot')
out_zip = pathlib.Path(r'$OutputZip')
if out_zip.exists():
    out_zip.unlink()

exclude_dirs = {'__pycache__', '.pytest_cache', '.venv', 'worktrees', 'harbor_trials', '.git'}

with zipfile.ZipFile(out_zip, 'w', compression=zipfile.ZIP_DEFLATED) as zf:
    for p in sorted(root.rglob('*')):
        if not p.is_file():
            continue
        rel = p.relative_to(root)
        if any(part in exclude_dirs or part.endswith('.egg-info') for part in rel.parts):
            continue
        if p.suffix in {'.pyc', '.pyo'}:
            continue
        zf.write(p, arcname=str(pathlib.Path('coding-task-factory') / rel))

print(f'Created {out_zip} ({out_zip.stat().st_size} bytes)')
"@
