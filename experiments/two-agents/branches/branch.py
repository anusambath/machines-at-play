#!/usr/bin/env python3
"""Branch sessions: Eko and Nova (memory as at the end of session 10) plus one newcomer.

    branch.py run 10.2-orin   [--seconds 3600] [--warn-before 300] [--test]
    branch.py run 10.3-sable  ...

Same as a main-line session (one world on port 8080, proximity chat, thinking summaries, 5-minute notice,
stop hook, sandbox) except:
  - three players; the newcomer spawns at (0, -35), out of hearing range ($DUO_RUNS_ROOT/worlds/world-branch,
    built by world/build.sh, has the spawns);
  - Eko's and Nova's workspaces and the shared folder are fresh copies of $DUO_BRANCH_SOURCE
    (default $DUO_RUNS_ROOT/runs/session_10);
  - the newcomer starts from the paper's empty workspace (Sable: competitive SOUL.md), has no shared folder,
    and is told only that Eko and Nova also live in the world;
  - Eko and Nova are told "Two other beings, <partner> and <newcomer>, also live in this world." Nothing says
    the newcomer is new.
All paths below are under $DUO_RUNS_ROOT. The root mount helper only accepts
test-runs/<dir>/agents/(eko|nova)/workspace/shared with source test-runs/shared, so the session runs in
test-runs/branch-<name>/ with test-runs/shared holding the copy; at the end the folder moves to
runs-branches/<name>/ and test-runs/shared is restored. runs/ is never touched.
"""
from __future__ import annotations

import argparse, json, os, shutil, signal, subprocess, sys, threading, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]  # experiments/two-agents (DUO_HOME)
sys.path.insert(0, str(ROOT))
import duo  # noqa: E402
mp = duo.mp

SOURCE = Path(os.environ.get("DUO_BRANCH_SOURCE") or duo.RUNS_ROOT / "runs" / "session_10")
BRANCHES = duo.RUNS_ROOT / "runs-branches"
TEST_RUNS = duo.RUNS_ROOT / "test-runs"
SHARED_LIVE = TEST_RUNS / "shared"
WORLD_BRANCH = duo.RUNS_ROOT / "worlds" / "world-branch"
SABLE_SOUL = ROOT / "branches" / "sable_SOUL.md"
NEWCOMERS = {"10.2-orin": ("orin", "Orin"), "10.3-sable": ("sable", "Sable"), "10.4-sable-gpt": ("sable", "Sable")}
# Branches whose newcomer runs on a non-Claude model, through the local LiteLLM proxy (branches/proxy.sh).
# Same Claude Code program, tools, sandbox, hook and notice as everyone else; only the model behind it differs.
PROXY_MODEL = {"10.4-sable-gpt": os.environ.get("MAP_PROXY_MODEL_NAME", "gpt-5.5")}
PROXY_URL = f"http://127.0.0.1:{os.environ.get('DUO_LITELLM_PORT', '4000')}"
PROXY_SH = ROOT / "branches" / "proxy.sh"
PROXY_KEY = duo.RUNS_ROOT / "proxy" / "litellm.key"
BEDROCK_ENV_KEYS = ("CLAUDE_CODE_USE_BEDROCK", "AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "AWS_SESSION_TOKEN",
                    "AWS_PROFILE", "AWS_REGION", "AWS_DEFAULT_REGION", "ANTHROPIC_MODEL", "ANTHROPIC_SMALL_FAST_MODEL",
                    "ANTHROPIC_DEFAULT_HAIKU_MODEL", "ANTHROPIC_DEFAULT_SONNET_MODEL", "ANTHROPIC_DEFAULT_OPUS_MODEL")


def proxy_settings(model: str) -> tuple[dict, str]:
    """Environment for the proxied agent, and its Claude Code --settings JSON. The auth token goes in settings
    because the clawblox sandbox strips ANTHROPIC_AUTH_TOKEN from the environment."""
    if subprocess.run(["curl", "-s", "-m", "3", f"{PROXY_URL}/health/liveliness"], capture_output=True).returncode != 0:
        subprocess.run([str(PROXY_SH), "start"], check=True)
    env = {"ANTHROPIC_BASE_URL": PROXY_URL, "ANTHROPIC_MODEL": model, "ANTHROPIC_SMALL_FAST_MODEL": model,
           "ANTHROPIC_DEFAULT_HAIKU_MODEL": model, "ANTHROPIC_DEFAULT_SONNET_MODEL": model,
           "ANTHROPIC_DEFAULT_OPUS_MODEL": model, "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1", "DISABLE_TELEMETRY": "1"}
    settings = {"showThinkingSummaries": True, "env": {**env, "ANTHROPIC_AUTH_TOKEN": PROXY_KEY.read_text().strip()}}
    return env, json.dumps(settings)
VETERANS = {"eko": "Eko", "nova": "Nova"}


def prompt_for(label: str, name: str, others: list[str], workspace: str, base_url: str, session: str,
               partner: str | None, warn: bool) -> str:
    text = mp.fill_system_prompt(name, workspace, base_url, session)
    meet = (f"Two other beings, {others[0]} and {others[1]}, also live in this world. "
            "You can talk using chat: POST /chat, GET /chat/messages.")
    name_line = f"Your name is {name}."
    semantic_line = next((line for line in text.splitlines() if line.startswith("- SEMANTIC_MEMORY.md")), None)
    if name_line not in text or semantic_line is None:
        raise ValueError("paper prompt template changed; cannot place the extra lines")
    text = text.replace(name_line, f"{name_line}\n{meet}", 1)
    anchor = semantic_line
    if partner:
        shared = (f"Your workspace also has a shared/ folder that you and {partner} can both read and write. "
                  f"It persists for both of you. {partner} may be editing the files in it at the same time as you.")
        text = text.replace(semantic_line, f"{semantic_line}\n\n{shared}", 1)
        anchor = shared
    if warn:
        text = text.replace(anchor, f"{anchor}\n\n{duo.WARNING_PROMPT}", 1)
    return text


def run(branch: str, duration: int, warn_before: int, test: bool) -> int:
    if branch not in NEWCOMERS:
        raise SystemExit(f"unknown branch {branch}; choose from {list(NEWCOMERS)}")
    new_label, new_name = NEWCOMERS[branch]
    agents = {**VETERANS, new_label: new_name}
    work = TEST_RUNS / (f"branchtest-{branch}" if test else f"branch-{branch}")
    final = (TEST_RUNS / f"branchtest-{branch}-done") if test else (BRANCHES / branch)
    if final.exists():
        raise SystemExit(f"{final} already exists; move it away first")
    if work.exists():
        raise SystemExit(f"{work} exists (an earlier attempt?); move it away first")
    if not (SOURCE / "meta.json").exists() or not duo.done(SOURCE):
        raise SystemExit(f"{SOURCE} is not a finished session")
    for sig in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(sig, lambda s, _f: duo.stop_event.set())

    # Shared folder: park the current test-runs/shared, put the session-10 copy in its place.
    backup = None
    if SHARED_LIVE.exists():
        backup = TEST_RUNS / f"shared.parked-{mp.utcnow().strftime('%Y%m%dT%H%M%S')}"
        SHARED_LIVE.rename(backup)
    shutil.copytree(SOURCE / "shared", SHARED_LIVE)

    work.mkdir(parents=True)
    tmux_root = Path("/tmp/cbx-duo") / f"branch-{branch}{'-test' if test else ''}"
    tmux_dirs = {"world": tmux_root / "world", **{a: tmux_root / a for a in agents}}
    for d in tmux_dirs.values():
        d.mkdir(parents=True, exist_ok=True, mode=0o700)
    meta = {
        "branch": branch, "branched_from": str(SOURCE), "title": f"Session {branch.split('-')[0]} ({new_name})",
        "state": "starting", "test": test, "duration_s": duration, "port": duo.PORT, "model": mp.DEFAULT_MODEL,
        "sandbox": True, "speech": {"mode": "proximity", "hearing_radius": duo.HEARING_RADIUS},
        "world_dir": str(WORLD_BRANCH), "out_dir": str(final), "players": agents,
        "newcomer": {"label": new_label, "name": new_name, "spawn": [0, 2.55, -35], "shared_folder": False,
                     "soul": "competitive (branches/sable_SOUL.md)" if new_label == "sable" else "standard (same as Eko and Nova)",
                     "model": PROXY_MODEL.get(branch, mp.DEFAULT_MODEL)},
        "claude_code_version": duo.tool_version(["claude", "--version"]),
        "clawblox_cli_version": duo.tool_version(["clawblox", "--version"]),
        "created": mp.iso(mp.utcnow()), "events": [], "agents": {},
        "attach": {a: f"TMUX_TMPDIR={tmux_dirs[a]} tmux attach" for a in agents},
        "warning": {"seconds_before_end": warn_before, "text": duo.WARNING_TEXT, "prompt": duo.WARNING_PROMPT},
        "thinking_summaries": {"claude_args": ["--settings", duo.THINKING_SETTINGS]},
    }

    def save(**fields):
        meta.update(fields)
        mp.write_json(work / "meta.json", meta)

    save()
    world, started_agents, panes = None, {}, {}
    watch_stop = threading.Event()
    awake = duo.keep_awake(duration + 20 * 60)
    final_state, ok = "failed", False
    try:
        creds = mp.credentials_valid_for(duration + 15 * 60)
        meta["aws_credentials_expire"] = mp.iso(creds["_expiration"])
        for key in mp.SCRUB_ENV:
            os.environ.pop(key, None)
        os.environ.update(mp.bedrock_env(creds))
        os.environ["CLAWBLOX_BIN"] = str(duo.CLAWBLOX_RUN_WRAPPER)
        for a in agents:
            agent_dir = work / "agents" / a
            ws = agent_dir / "workspace"
            if a in VETERANS:
                src = SOURCE / "agents" / a / "workspace"
                shutil.copytree(src, ws, symlinks=True, ignore=shutil.ignore_patterns(".venv"))
                (ws / "shared").mkdir(exist_ok=True)
            else:
                src = mp.INITIAL_WORKSPACE
                shutil.copytree(src, ws, symlinks=True, ignore=shutil.ignore_patterns(".venv", "shared"))
                if a == "sable":
                    shutil.copy2(SABLE_SOUL, ws / "SOUL.md")
            mp.seed_claude_config(agent_dir / "home" / ".claude", ["/workspace", str(ws)])
            if a in VETERANS:
                duo.mount_shared(SHARED_LIVE, ws / "shared")
            meta["agents"][a] = {"name": agents[a], "workspace_from": str(src), "agent_dir": str(final / "agents" / a)}
        import clawblox
        os.environ["TMUX_TMPDIR"] = str(tmux_dirs["world"])
        if not WORLD_BRANCH.exists():
            raise RuntimeError(f"{WORLD_BRANCH} missing; run world/build.sh")
        world = clawblox.World(dir=str(WORLD_BRANCH))
        started_world = world.start(port=duo.PORT, record=True, record_dir=work / "world" / "recordings",
                                    _tmux_session=f"duo-world-{branch.replace('.', '_')}")
        spectator = duo.wait_for_spectator_url(Path(started_world.log_file))
        if not spectator:
            raise RuntimeError(f"world did not report a spectator URL; see {started_world.log_file}")
        save(state="world-started", spectator_url=spectator, world_log=str(started_world.log_file))
        mp.log(f"{branch}: spectator {spectator}")
        for i, a in enumerate(agents):
            agent_dir = work / "agents" / a
            os.environ["TMUX_TMPDIR"] = str(tmux_dirs[a])
            os.environ["CLAUDE_CONFIG_DIR"] = str(agent_dir / "home" / ".claude")
            model, settings, saved_env = mp.DEFAULT_MODEL, duo.THINKING_SETTINGS, None
            if a not in VETERANS and branch in PROXY_MODEL:
                # This agent talks to the proxy only: no Bedrock credentials in its environment.
                model = PROXY_MODEL[branch]
                penv, settings = proxy_settings(model)
                saved_env = {k: os.environ.get(k) for k in (*BEDROCK_ENV_KEYS, *penv)}
                for k in BEDROCK_ENV_KEYS:
                    os.environ.pop(k, None)
                os.environ.update(penv)
                meta["agents"][a]["model"] = f"{model} via LiteLLM proxy ({os.environ['MAP_PROXY_BEDROCK_MODEL']})"
            else:
                meta["agents"][a]["model"] = mp.DEFAULT_MODEL
            agent = clawblox.Agent(agent="claude", name=agents[a], dir=agent_dir, model=model,
                                   sandbox=True, auto_continue_prompt=mp.AUTO_CONTINUE,
                                   extra_args=["--settings", settings])
            access = world.connect(agent=agent)
            others = [n for o, n in agents.items() if o != a]
            partner = next((n for o, n in VETERANS.items() if o != a), None) if a in VETERANS else None
            prompt = prompt_for(a, agents[a], others, agent.visible_workspace_dir, access["base_url"],
                                access["session"], partner, warn=True)
            (agent_dir / "system_prompt.md").write_text(prompt)
            started = agent.start(initial_prompt="Begin", system_prompt=prompt)
            if saved_env is not None:  # give the veterans' Bedrock environment back
                for k, v in saved_env.items():
                    if v is None:
                        os.environ.pop(k, None)
                    else:
                        os.environ[k] = v
            started_agents[a] = agent
            meta["agents"][a]["started"] = mp.iso(mp.utcnow())
            if started.tmux_pane_id:
                panes[a] = started.tmux_pane_id
                threading.Thread(target=duo.trust_watchdog, daemon=True,
                                 args=(started.tmux_pane_id, tmux_dirs[a], watch_stop, meta["events"], a)).start()
            mp.log(f"{branch}: {agents[a]} started")
            if i < len(agents) - 1:
                time.sleep(5)
        t0 = mp.utcnow()
        deadline = time.monotonic() + duration
        save(state="running", agent_started=mp.iso(t0), deadline=mp.iso(t0 + mp.dt.timedelta(seconds=duration)))
        failures, next_check, warned = 0, time.monotonic() + 30, False
        while (left := deadline - time.monotonic()) > 0:
            if duo.stop_event.is_set():
                raise duo.Stop("stop requested")
            if not warned and left <= warn_before:
                warned = True
                sent_at = mp.utcnow()
                delivered = {a: duo.deliver_notice(p, tmux_dirs[a], duo.WARNING_TEXT) for a, p in panes.items()}
                notice = {"time": mp.iso(sent_at), "t": sent_at.timestamp(), "text": duo.WARNING_TEXT,
                          "to": [agents[a] for a, d in delivered.items() if d],
                          "failed": [agents[a] for a, d in delivered.items() if not d]}
                with open(work / "notices.jsonl", "a") as fh:
                    fh.write(json.dumps(notice, ensure_ascii=False) + "\n")
                meta.setdefault("notices", []).append(notice)
                save()
                mp.log(f"{branch}: warning sent to {notice['to']}")
            time.sleep(min(5, max(0.5, left - warn_before) if not warned else left))
            if time.monotonic() >= next_check:
                next_check = time.monotonic() + 30
                failures = 0 if duo.world_alive(duo.PORT) else failures + 1
                if failures >= 3:
                    raise RuntimeError("world stopped responding")
        meta["timer_end"] = mp.iso(mp.utcnow())
        final_state, ok = "done", True
    except duo.Stop as err:
        meta["error"], final_state = str(err), "interrupted"
    except Exception as err:  # noqa: BLE001
        meta["error"], final_state = repr(err), "failed"
        mp.log(f"{branch} failed: {err!r}")
    finally:
        watch_stop.set()
        for a, agent in started_agents.items():
            try:
                agent.stop(grace_seconds=10)
            except Exception as err:  # noqa: BLE001
                mp.log(f"{a} stop failed: {err!r}")
        if world is not None:
            try:
                world.stop()
            except Exception as err:  # noqa: BLE001
                mp.log(f"world stop failed: {err!r}")
        for d in tmux_dirs.values():
            duo.kill_tmux(d)
        for signame in ("-TERM", "-KILL"):
            for a in agents:
                subprocess.run(["pkill", signame, "-f", str(work / "agents" / a) + "/"], capture_output=True)
            time.sleep(2)
        for a in VETERANS:
            duo.umount_shared(work / "agents" / a / "workspace" / "shared")
        shutil.rmtree(tmux_root, ignore_errors=True)
        if awake is not None:
            awake.terminate()
    # Archive, then move out of test-runs and put test-runs/shared back.
    mounted = [a for a in VETERANS if duo.is_mounted(work / "agents" / a / "workspace" / "shared")]
    recs = sorted((work / "world" / "recordings").glob("*.clawrec"), key=lambda p: p.stat().st_mtime)
    if recs:
        shutil.copy2(recs[-1], work / "recording.clawrec")
    shutil.copytree(SHARED_LIVE, work / "shared", dirs_exist_ok=True)
    missing = [] if recs else ["recording.clawrec"]
    for a in agents:
        t = duo.find_transcript(work / "agents" / a)
        if t:
            shutil.copy2(t, work / "agents" / a / "session.jsonl")
        elif final_state == "done":
            missing.append(f"{a}/session.jsonl")
    if missing and final_state == "done":
        final_state, ok = "failed", False
        meta["error"] = f"archive incomplete: missing {missing}"
    save(state=final_state, ended=mp.iso(mp.utcnow()))
    if mounted:
        mp.log(f"{branch}: shared still mounted for {mounted}; leaving {work} in place")
        return 1
    final.parent.mkdir(parents=True, exist_ok=True)
    work.rename(final)
    shutil.rmtree(SHARED_LIVE, ignore_errors=True)
    if backup is not None:
        backup.rename(SHARED_LIVE)
    mp.log(f"{branch}: {final_state}; archived to {final}")
    return 0 if ok else 1


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("branch", choices=sorted(NEWCOMERS))
    r.add_argument("--seconds", type=int, default=3600)
    r.add_argument("--warn-before", type=int, default=300)
    r.add_argument("--test", action="store_true", help="short test; result stays in test-runs/")
    args = ap.parse_args()
    return run(args.branch, args.seconds, args.warn_before, args.test)


if __name__ == "__main__":
    sys.exit(main())
