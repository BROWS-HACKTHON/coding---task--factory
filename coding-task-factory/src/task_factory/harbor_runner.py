"""Stage 8b: Execute Harbor 0.25.x NOP and Oracle validations inside Docker."""

from __future__ import annotations

import json
import subprocess
import time
from pathlib import Path
from typing import Literal

from task_factory.models import HarborTrialSummary


def _extract_reward_from_output_dir(out_dir: Path) -> tuple[float | None, str | None]:
    """Locate reward.txt or result.json produced by `harbor run`."""
    reward_files = sorted(out_dir.rglob("reward.txt"), key=lambda p: p.stat().st_mtime, reverse=True)
    for rf in reward_files:
        txt = rf.read_text(encoding="utf-8").strip()
        if txt:
            try:
                val = float(txt)
                # trial_dir is parent of verifier/
                trial_dir = rf.parent.parent if rf.parent.name == "verifier" else rf.parent
                return val, str(trial_dir)
            except ValueError:
                pass

    result_files = sorted(out_dir.rglob("result.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    for rj in result_files:
        try:
            data = json.loads(rj.read_text(encoding="utf-8"))
        except Exception:
            continue
        verifier_res = data.get("verifier_result") or {}
        rewards = verifier_res.get("rewards") or {}
        if isinstance(rewards, dict) and "reward" in rewards:
            return float(rewards["reward"]), str(rj.parent)

    return None, None


def run_harbor_validation(
    task_dir: Path,
    task_id: str,
    agent: Literal["nop", "oracle"],
    output_root: Path,
    logs_dir: Path,
    *,
    harbor_bin: str = "harbor",
    timeout_sec: int = 900,
) -> HarborTrialSummary:
    """Run `harbor run -p <task_dir> -a <agent> -k 1 -o <out_dir> --no-delete -y`."""
    out_dir = (output_root / task_id / agent).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    log_dir = logs_dir / task_id
    log_dir.mkdir(parents=True, exist_ok=True)

    cmd = [
        harbor_bin,
        "run",
        "-p",
        str(task_dir.resolve()),
        "-a",
        agent,
        "-k",
        "1",
        "-o",
        str(out_dir),
        "--no-delete",
        "-y",
    ]

    start = time.monotonic()
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_sec,
            check=False,
        )
    except Exception as exc:
        return HarborTrialSummary(
            task_id=task_id,
            agent=agent,
            command=cmd,
            return_code=-1,
            reward=None,
            status="error",
            duration_sec=round(time.monotonic() - start, 2),
            output_dir=str(out_dir),
            error=str(exc),
        )

    duration = round(time.monotonic() - start, 2)
    (log_dir / f"harbor_{agent}.log").write_text(
        proc.stdout + "\n--- STDERR ---\n" + proc.stderr,
        encoding="utf-8",
    )

    reward, trial_dir = _extract_reward_from_output_dir(out_dir)
    expected = 0.0 if agent == "nop" else 1.0
    if reward is None:
        status: Literal["passed", "failed", "error", "skipped"] = "error"
        err = f"No finite reward emitted (exit_code={proc.returncode})."
    elif reward == expected:
        status = "passed"
        err = None
    else:
        status = "failed"
        err = f"Expected reward {expected}, got {reward}."

    return HarborTrialSummary(
        task_id=task_id,
        agent=agent,
        command=cmd,
        return_code=proc.returncode,
        reward=reward,
        status=status,
        duration_sec=duration,
        output_dir=str(out_dir),
        trial_dir=trial_dir,
        error=err,
    )
