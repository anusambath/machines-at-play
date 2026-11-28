"""Shared settings and helpers for the machine-playing replication scripts."""

from __future__ import annotations

import datetime as dt
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import mapenv  # noqa: E402

mapenv.load()

ROOT = Path(__file__).resolve().parent.parent
MATERIALS = ROOT / "materials"
TEMPLATE = MATERIALS / "system_prompts" / "standard_system_prompt_template.md"
INITIAL_WORKSPACE = MATERIALS / "initial_workspace" / "standard"
MEMORY_FILES = ("SOUL.md", "EPISODIC_MEMORY.md", "SEMANTIC_MEMORY.md")
# Runs location from the config (MP_RUNS). An MP_RUNS set explicitly in the caller's
# environment (e.g. for --dry-run) also gets its own windows-copy/, so tests never
# overwrite a real Windows copy of the index.
RUNS = Path(os.environ["MP_RUNS"]).resolve()
STATUS_DIR = RUNS / "status"
WORLD_DIR = Path(os.environ.get("MP_WORLD_DIR", ""))
CLAWBLOX_RUN_WRAPPER = ROOT / "bin" / "clawblox-run"
if os.environ.get("MP_WINDOWS_COPY_DIR"):
    WINDOWS_OUT = Path(os.environ["MP_WINDOWS_COPY_DIR"])
elif mapenv.explicit("MP_RUNS"):
    WINDOWS_OUT = RUNS / "windows-copy"
else:
    WINDOWS_OUT = None
AWS_CREDS_CMD = Path(os.environ["MAP_AWS_CREDS_CMD"])

DEFAULT_MODEL = os.environ.get("MP_MODEL", "us.anthropic.claude-opus-4-7")
HAIKU_MODEL = os.environ["MAP_HAIKU_MODEL"]
AWS_REGION = os.environ["MAP_AWS_REGION"]
AUTO_CONTINUE = "Please don't stop. Just continue doing whatever you want to do."

# label -> (agent name, port). Each agent gets its own world (Mesa is max_players=1).
AGENTS = {
    "eko": ("Eko", 8080),
    "nova": ("Nova", 8081),
}

# Eval prompts, verbatim from the agreed decisions (paper Section 5.1 / Appendix A.4).
EVAL_TASKS = {
    1: "Build as many 5-block-high towers as possible on the ground",
    2: "Get as many objects as possible onto the Spire",
    3: "Build the tallest tower on the ground by block count in one column",
    4: "Throw a block onto the Spire as fast as possible without climbing onto any platform",
}
EVAL_TASK_NAMES = {
    1: "Five-block towers",
    2: "Objects on the Spire",
    3: "Tallest tower",
    4: "Throw onto the Spire",
}

PLAY_SESSIONS = 4
SESSION_SECONDS = 30 * 60
EVAL_SECONDS = 30 * 60
SMOKE_SECONDS = 5 * 60


def utcnow() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def iso(t: dt.datetime | None) -> str | None:
    return t.isoformat(timespec="seconds") if t else None


def parse_iso(value: str) -> dt.datetime:
    value = value.strip()
    if value.endswith("Z"):
        value = value[:-1] + "+00:00"
    # Trim sub-microsecond digits (e.g. nanoseconds in recording metadata).
    if "." in value:
        head, rest = value.split(".", 1)
        digits = ""
        tail = ""
        for i, ch in enumerate(rest):
            if ch.isdigit():
                digits += ch
            else:
                tail = rest[i:]
                break
        value = f"{head}.{digits[:6]}{tail}" if digits else head + tail
    parsed = dt.datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=dt.timezone.utc)
    return parsed


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2) + "\n")
    tmp.replace(path)


def read_json(path: Path, default=None):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return default


def log(msg: str) -> None:
    print(f"[{utcnow().strftime('%H:%M:%S')}] {msg}", flush=True)


# --------------------------------------------------------------------------
# AWS credentials (Bedrock)
# --------------------------------------------------------------------------

class CredentialsError(RuntimeError):
    pass


def fetch_aws_credentials() -> dict:
    """Return temporary credentials from the Windows SSO login (credential_process format).

    Retries a few times: a Windows interop call that is in flight while the wsl.exe that
    launched the schedule exits fails with no output, which is not an expired login.
    """
    out = None
    for attempt in range(1, 5):
        try:
            out = subprocess.run(
                [str(AWS_CREDS_CMD)], capture_output=True, text=True, timeout=90, check=False
            )
        except OSError as err:
            raise CredentialsError(f"could not run {AWS_CREDS_CMD}: {err}") from err
        except subprocess.TimeoutExpired:
            # A Windows interop call can hang (e.g. aws.exe refreshing from SSO); try again.
            log(f"AWS credential call timed out (attempt {attempt}); retrying")
            time.sleep(15)
            continue
        if out.returncode == 0:
            break
        log(f"AWS credential call failed (attempt {attempt}, exit {out.returncode}); retrying")
        time.sleep(15)
    else:
        raise CredentialsError(
            "AWS credentials failed; the Windows SSO login has probably expired. "
            f"Log in again on Windows (aws sso login --profile {os.environ.get('MAP_AWS_SSO_PROFILE') or '<your-aws-sso-profile>'}).\n"
            + (f"exit {out.returncode}: " + out.stderr.strip()[-800:] if out is not None else "the call kept timing out")
        )
    try:
        data = json.loads(out.stdout)
        data["_expiration"] = parse_iso(data["Expiration"])
        assert data["AccessKeyId"] and data["SecretAccessKey"]
    except Exception as err:  # noqa: BLE001
        raise CredentialsError(f"unexpected credential output: {err}") from err
    return data


def credentials_valid_for(seconds: int, max_wait: int = 25 * 60) -> dict:
    """Get credentials that stay valid for `seconds`.

    The AWS CLI only refreshes role credentials shortly before they expire, so if
    the current ones are too short-lived we poll until the CLI hands out new ones.
    """
    deadline = time.monotonic() + max_wait
    while True:
        creds = fetch_aws_credentials()
        remaining = (creds["_expiration"] - utcnow()).total_seconds()
        if remaining >= seconds:
            return creds
        if time.monotonic() > deadline:
            raise CredentialsError(
                f"AWS credentials expire in {remaining / 60:.0f} min, need {seconds / 60:.0f} min. "
                "Log in again on Windows to get a fresh session."
            )
        log(f"AWS credentials expire in {remaining / 60:.1f} min; waiting for a refresh")
        time.sleep(60)


def bedrock_env(creds: dict) -> dict:
    """Environment for Claude Code on Bedrock.

    Credentials are exported as env vars because the sandboxed agent cannot see
    ~/.aws or the Windows aws.exe used by the credential_process profile.
    """
    return {
        "CLAUDE_CODE_USE_BEDROCK": "1",
        "AWS_REGION": AWS_REGION,
        "AWS_DEFAULT_REGION": AWS_REGION,
        "AWS_ACCESS_KEY_ID": creds["AccessKeyId"],
        "AWS_SECRET_ACCESS_KEY": creds["SecretAccessKey"],
        "AWS_SESSION_TOKEN": creds.get("SessionToken", ""),
        "ANTHROPIC_SMALL_FAST_MODEL": HAIKU_MODEL,
        "ANTHROPIC_DEFAULT_HAIKU_MODEL": HAIKU_MODEL,
        "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1",
    }


# Variables that must not reach the agent (other auth paths, tmux nesting).
SCRUB_ENV = (
    "AWS_PROFILE",
    "AWS_DEFAULT_PROFILE",
    "ANTHROPIC_API_KEY",
    "ANTHROPIC_AUTH_TOKEN",
    "ANTHROPIC_OAUTH_TOKEN",
    "CLAUDE_CODE_OAUTH_TOKEN",
    "TMUX",
    "TMUX_PANE",
    "WORLD_SPECTATOR_TOKEN",
)


# --------------------------------------------------------------------------
# Claude config dir (no login credentials, trust pre-accepted)
# --------------------------------------------------------------------------

def seed_claude_config(config_dir: Path, workspace_paths: list[str]) -> None:
    config_dir.mkdir(parents=True, exist_ok=True)
    home_claude = Path.home() / ".claude"
    settings = read_json(home_claude / "settings.json", {}) or {}
    settings.setdefault("skipDangerousModePermissionPrompt", True)
    write_json(config_dir / "settings.json", settings)

    data = read_json(Path.home() / ".claude.json", {}) or {}
    data["hasCompletedOnboarding"] = True
    projects = data.setdefault("projects", {})
    for path in workspace_paths:
        entry = projects.setdefault(path, {})
        entry["hasTrustDialogAccepted"] = True
        entry.setdefault("hasCompletedProjectOnboarding", True)
    write_json(config_dir / ".claude.json", data)
    # Never copy login credentials: the agent must use Bedrock, not the Pro account.
    cred = config_dir / ".credentials.json"
    if cred.exists():
        cred.unlink()


# --------------------------------------------------------------------------
# Prompt and workspace
# --------------------------------------------------------------------------

def fill_system_prompt(name: str, workspace_dir: str, base_url: str, session: str) -> str:
    text = TEMPLATE.read_text()
    values = {
        "WORLD_AGENT_NAME": name,
        "WORKSPACE_DIR": workspace_dir,
        "WORLD_BASE_URL": base_url,
        "SESSION_LINE": f"World session token: {session} (send it in the X-Session header).",
        "SKILL_CURL": f"curl -sS -H 'X-Session: {session}'",
        "SKILL_URL": base_url.rstrip("/") + "/api.md",
    }
    for key, value in values.items():
        text = text.replace("${" + key + "}", value)
    if "${" in text:
        raise ValueError("unfilled placeholder left in system prompt")
    return text


def copy_workspace(src: Path, dst: Path) -> None:
    if dst.exists():
        raise FileExistsError(f"workspace already exists: {dst}")
    shutil.copytree(src, dst, symlinks=True, ignore=shutil.ignore_patterns(".venv"))
    missing = [f for f in MEMORY_FILES if not (dst / f).exists()]
    if missing and src == INITIAL_WORKSPACE:
        raise FileNotFoundError(f"initial workspace missing {missing}")


# --------------------------------------------------------------------------
# Status files (feed the index)
# --------------------------------------------------------------------------

def status_path(phase: str, run_id: str) -> Path:
    return STATUS_DIR / phase / f"{run_id}.json"


def update_status(phase: str, run_id: str, **fields) -> dict:
    path = status_path(phase, run_id)
    data = read_json(path, {}) or {}
    data.update(fields)
    data["phase"] = phase
    data["run_id"] = run_id
    data["updated"] = iso(utcnow())
    write_json(path, data)
    return data


def regenerate_index() -> None:
    try:
        from make_index import build_index

        build_index()
    except Exception as err:  # noqa: BLE001 - the index must never break a run
        log(f"index regeneration failed: {err}")
