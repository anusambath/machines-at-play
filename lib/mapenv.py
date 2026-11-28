#!/usr/bin/env python3
"""Single config resolver for machines-at-play (stdlib only).

Resolution per key: a variable already set in the environment (even to an
empty string) beats the value in .env, which beats the default below.
Values may reference earlier keys or the environment as $VAR or ${VAR}.
.env is parsed, never sourced, so values may contain spaces.

    import mapenv; mapenv.load()          # fills os.environ
    python3 lib/mapenv.py --shell         # export lines for bash (lib/env.sh)
    python3 lib/mapenv.py --get KEY
    python3 lib/mapenv.py --dump

The .env path is <repo>/.env unless MAP_ENV_FILE is set.
"""
import os
import re
import shlex
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]

# (key, default) in resolution order; later defaults may reference earlier keys.
DEFAULTS = [
    # AWS / models
    ("MAP_AWS_SSO_PROFILE", ""),
    ("MAP_AWS_REGION", "us-east-1"),
    ("MAP_AWS_CREDS_CMD", "$HOME/.local/bin/clawblox-aws-creds"),
    ("MAP_AWS_EXE", "/mnt/c/Program Files/Amazon/AWSCLIV2/aws.exe"),
    ("MAP_BEDROCK_PROFILE", "clawblox-bedrock"),
    ("MP_MODEL", "us.anthropic.claude-opus-4-7"),
    ("MAP_HAIKU_MODEL", "us.anthropic.claude-haiku-4-5-20251001-v1:0"),
    ("AUTOTAG_MODEL", "us.anthropic.claude-opus-4-7"),
    ("MAP_PROXY_MODEL_NAME", "gpt-5.5"),
    ("MAP_PROXY_BEDROCK_MODEL", "bedrock/converse/us.openai.gpt-5.5"),
    # tools
    ("MAP_PYTHON", "${MAP_REPO}/.venv/bin/python"),
    ("CLAWBLOX_REAL", "$HOME/.local/bin/clawblox"),
    # two-agents
    ("DUO_RUNS_ROOT", "${MAP_REPO}/runs/two-agents"),
    ("DUO_BRANCH_SOURCE", "${DUO_RUNS_ROOT}/runs/session_10"),
    ("DUO_WORLD_PORT", "8080"),
    ("DUO_DASHBOARD_PORT", "9600"),
    ("DUO_DASHBOARD_TEST_PORT", "9601"),
    ("DUO_BRANCH_REPLAY_PORTS", "10.2-orin=9712,10.3-sable=9713,10.4-sable-gpt=9714"),
    ("DUO_LITELLM_VENV", "${MAP_REPO}/.venv-litellm"),
    ("DUO_LITELLM_PORT", "4000"),
    ("DUO_WINDOWS_SITE_DIR", ""),
    ("DUO_KEEP_AWAKE", "1"),
    # machine-playing
    ("MP_RUNS", "${MAP_REPO}/runs/machine-playing"),
    ("MP_WORLD_DIR", ""),
    ("MP_WINDOWS_COPY_DIR", ""),
    # scrub / scan terms (private; only in .env)
    ("MAP_SCRUB_USER", ""),
    ("MAP_SCRUB_ACCOUNT_ID", ""),
    ("MAP_SCRUB_EMAIL", ""),
    ("MAP_SCRUB_WORDS", ""),
]
DERIVED = {
    "DUO_HOME": "experiments/two-agents",
    "MP_HOME": "experiments/machine-playing",
}
EXPLICIT_VAR = "MAPENV_EXPLICIT"

_VAR = re.compile(r"\$(?:\{([A-Za-z_][A-Za-z0-9_]*)\}|([A-Za-z_][A-Za-z0-9_]*))")
_LINE = re.compile(r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*?)\s*$")


def parse_env_file(path):
    """Return an ordered dict of KEY -> raw value (unexpanded)."""
    out = {}
    p = Path(path)
    if not p.is_file():
        return out
    for line in p.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        m = _LINE.match(line)
        if not m:
            continue
        key, val = m.group(1), m.group(2)
        if len(val) >= 2 and val[0] == val[-1] and val[0] in "\"'":
            val = val[1:-1]
        else:
            val = re.sub(r"\s+#.*$", "", val)  # trailing comment on unquoted value
        out[key] = val
    return out


def _expand(val, resolved, environ):
    def sub(m):
        name = m.group(1) or m.group(2)
        if name in resolved:
            return resolved[name]
        return environ.get(name, "")
    return _VAR.sub(sub, val)


def resolve(repo=None, environ=None):
    """Compute the config without touching environ. Returns (values, explicit)."""
    environ = os.environ if environ is None else environ
    repo = Path(repo) if repo else REPO
    env_file = environ.get("MAP_ENV_FILE") or str(repo / ".env")
    dotenv = parse_env_file(env_file)
    keys = [k for k, _ in DEFAULTS] + [k for k in dotenv if k not in dict(DEFAULTS)]
    defaults = dict(DEFAULTS)
    inherited = EXPLICIT_VAR in environ
    explicit = {k for k in environ.get(EXPLICIT_VAR, "").split(",") if k}
    resolved = {"MAP_REPO": str(repo)}
    for k in keys:
        configured = _expand(dotenv.get(k, defaults.get(k, "")), resolved, environ)
        if k in environ:
            resolved[k] = environ[k]
            # First load: anything set in the environment is explicit. Later loads (child
            # processes) inherit that list, plus any key whose value was changed since.
            if not inherited or environ[k] != configured:
                explicit.add(k)
        else:
            resolved[k] = configured
    for k, rel in DERIVED.items():
        resolved[k] = str(repo / rel)
    return resolved, explicit


def load(repo=None, environ=None):
    """Resolve the config and export it into environ (default os.environ). Idempotent."""
    environ = os.environ if environ is None else environ
    values, explicit = resolve(repo, environ)
    for k, v in values.items():
        environ[k] = v
    environ[EXPLICIT_VAR] = ",".join(sorted(explicit))
    return values


def explicit(key, environ=None):
    """True if KEY was set in the real environment before the first load
    (carried to child processes through MAPENV_EXPLICIT)."""
    environ = os.environ if environ is None else environ
    if EXPLICIT_VAR not in environ:
        load(environ=environ)
    return key in environ[EXPLICIT_VAR].split(",")


def main(argv):
    if len(argv) >= 1 and argv[0] == "--shell":
        values, expl = resolve()
        for k, v in values.items():
            print(f"export {k}={shlex.quote(v)}")
        print(f"export {EXPLICIT_VAR}={shlex.quote(','.join(sorted(expl)))}")
        return 0
    if len(argv) == 2 and argv[0] == "--get":
        values, _ = resolve()
        if argv[1] not in values:
            print(f"mapenv: unknown key {argv[1]}", file=sys.stderr)
            return 2
        print(values[argv[1]])
        return 0
    if argv == ["--dump"]:
        values, _ = resolve()
        for k, v in values.items():
            print(f"{k}={v}")
        return 0
    print(__doc__.strip(), file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
