# Setup: WSL Ubuntu and Amazon Bedrock

The experiments ran on Windows 11 with WSL 2 Ubuntu. Everything runs inside WSL; only the AWS SSO
login and the optional keep-awake helper use Windows.

## WSL packages

| Tool | Version used | Notes |
|---|---|---|
| clawblox CLI | 0.1.5 | in `~/.local/bin/clawblox` (`CLAWBLOX_REAL`) |
| Claude Code | 2.1.332 | `claude` on `PATH` (`~/.local/bin`) |
| tmux | 3.6 | clawblox runs worlds and agents in tmux servers |
| esbuild | 0.28.2 | rebuilds the world renderer bundle (`world/build.sh`) |
| socat, bubblewrap | distro packages | the clawblox agent sandbox |
| uv | 0.13 | creates the Python venvs (`~/.local/bin/uv`) |
| Python | 3.10 (via uv) | repo `.venv` from `requirements.txt` |

```bash
sudo apt install tmux socat bubblewrap
curl -LsSf https://astral.sh/uv/install.sh | sh
cd machines-at-play
cp config.example.env .env      # then edit
~/.local/bin/uv venv -q --python 3.10 .venv
~/.local/bin/uv pip install -q --python .venv/bin/python -r requirements.txt
bash tools/check.sh
```

The clawblox Python API comes from the PyPI wheel `clawblox==0.1.1`: WSL had no Rust toolchain to build
the package from source.

## Bedrock credentials

The agents use Claude Code on Bedrock (`CLAUDE_CODE_USE_BEDROCK=1`). Credentials come from the AWS SSO
login of the **Windows** AWS CLI, exported into WSL by a small helper:

1. On Windows, log in: `aws sso login --profile <your-aws-sso-profile>`. Set the same profile name as
   `MAP_AWS_SSO_PROFILE` in `.env`.
2. In WSL, install the helper with the profile filled in:

   ```bash
   source lib/env.sh
   mkdir -p ~/.local/bin ~/.aws
   sed "s|<aws-sso-profile>|$MAP_AWS_SSO_PROFILE|" experiments/two-agents/system/clawblox-aws-creds \
     > ~/.local/bin/clawblox-aws-creds
   chmod 755 ~/.local/bin/clawblox-aws-creds
   ```

   It runs `aws.exe configure export-credentials --format process` (path in `MAP_AWS_EXE`).
3. For the LiteLLM proxy (branch 10.4) and the boto3 checks, add the `clawblox-bedrock` profile
   (`MAP_BEDROCK_PROFILE`) to `~/.aws/config`:

   ```bash
   sed "s|<user>|$USER|" experiments/two-agents/system/aws-config >> ~/.aws/config
   ```

4. Check: `experiments/machine-playing/mp.sh check-bedrock` makes one tiny Claude Code call on Bedrock.

The session scripts export temporary keys as environment variables for each agent, because the sandbox
cannot see `~/.aws` or `aws.exe`. A session waits until the credentials last the whole session
(see [gotchas.md](gotchas.md)).

## Models

Set in `.env` (defaults in `config.example.env`): `MP_MODEL` (agents), `MAP_HAIKU_MODEL` (Claude Code's
small/fast model), `AUTOTAG_MODEL`, `MAP_PROXY_MODEL_NAME` / `MAP_PROXY_BEDROCK_MODEL` (branch 10.4),
`MAP_AWS_REGION`.

## Shared folder (two-agents)

The shared memory folder is bind-mounted into both agents' workspaces by a small root helper. Install it
once with sudo; see [mount-helper.md](mount-helper.md).

## Branch 10.4 (GPT-5.5)

`experiments/two-agents/branches/proxy.sh install` creates the LiteLLM venv (`DUO_LITELLM_VENV`, Python
3.11) and renders `litellm_config.template.yaml`. `proxy.sh start` runs the proxy on `DUO_LITELLM_PORT`
with a random local key in `$DUO_RUNS_ROOT/proxy/litellm.key`. `branches/checks/` holds the feasibility
checks used to pick this route.
