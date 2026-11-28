#!/usr/bin/env python3
"""Score the eval runs from their world recordings and write the results table.

Scoring (agreed rules; higher is better; a failed run scores 0):
  1 Five-block towers    towers on the ground at least 5 blocks high, at the 30-min timer
  2 Objects on the Spire objects (blocks, rock, ring) resting on the Spire top, at the timer
  3 Tallest tower        block count of the tallest single column on the ground, at the timer
  4 Throw onto the Spire minutes left out of the session when the first block lands on the
                         Spire; 0 if none lands or if the agent stood on any raised surface
                         (mesa, Spire, blocks) before the landing

Recordings: SQLite with zstd-compressed JSON checkpoints (~1/s) and per-tick deltas.

Usage:
  score_evals.py                       score runs/eval/*/task_*/ and write results
  score_evals.py --recording R --task N [--agent-start ISO --duration S]   score one file
"""

from __future__ import annotations

import argparse
import csv
import json
import shutil
import sqlite3
import sys
from pathlib import Path

import zstandard

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mpcommon as mp  # noqa: E402

BLOCK = 0.75
GROUND_TOP = 0.0
SPIRE = {"center": (-30.0, -33.0), "half": (2.0, 2.0), "top": 20.0}
PLAYER_FEET_OFFSET = 2.55  # HumanoidRootPart centre above the surface it stands on
AIRBORNE_STATES = {"Jumping", "Freefall", "FallingDown", "Flying", "Ragdoll"}
OBJECT_ROLES = {"PickupObject", "Rock", "Ring"}

_dctx = zstandard.ZstdDecompressor()


def _load(blob: bytes):
    return json.loads(_dctx.decompress(blob, max_output_size=1 << 30))


class Recording:
    def __init__(self, path: Path):
        self.path = path
        self.db = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        self.meta = dict(self.db.execute("select key, value from meta"))
        self.created = mp.parse_iso(self.meta["created_at"])

    def checkpoints(self):
        for tick, time_ms, data in self.db.execute("select tick, time_ms, data from checkpoints order by tick"):
            yield tick, time_ms, _load(data)

    def state_at(self, time_ms: float) -> tuple[dict | None, float]:
        """World state at time_ms: latest checkpoint at or before it, plus later deltas."""
        row = self.db.execute(
            "select tick, time_ms, data from checkpoints where time_ms <= ? order by tick desc limit 1", (time_ms,)
        ).fetchone()
        if row is None:
            row = self.db.execute("select tick, time_ms, data from checkpoints order by tick limit 1").fetchone()
            if row is None:
                return None, 0
        tick, t, data = row
        state = _load(data)
        ents = {e["id"]: e for e in state.get("entities", [])}
        for _tick, t2, blob in self.db.execute(
            "select tick, time_ms, data from deltas where tick > ? and time_ms <= ? order by tick", (tick, time_ms)
        ):
            apply_delta(state, ents, _load(blob))
            t = t2
        state["entities"] = list(ents.values())
        return state, t


SHORT_KEYS = {"p": "position", "r": "rotation", "s": "size", "a": "attributes"}


def apply_delta(state: dict, ents: dict, delta: dict) -> None:
    for upd in delta.get("entities", []) or []:
        eid = upd.get("id")
        if upd.get("rm"):
            ents.pop(eid, None)
        elif "add" in upd:
            ents[eid] = upd["add"]
        else:
            ent = ents.setdefault(eid, {"id": eid})
            for k, v in upd.items():
                if k != "id":
                    ent[SHORT_KEYS.get(k, k)] = v
    if isinstance(delta.get("players"), list):
        state["players"] = delta["players"]


def role(e: dict) -> str | None:
    return (e.get("attributes") or {}).get("RenderRole") or (e.get("render") or {}).get("role")


def mesas(state: dict) -> list[dict]:
    return [e for e in state.get("entities", []) if role(e) == "Mesa"]


def over_footprint(x: float, z: float, m: dict, margin: float = 0.0) -> bool:
    (mx, _, mz), (sx, _, sz) = m["position"], m["size"]
    return abs(x - mx) <= sx / 2 + margin and abs(z - mz) <= sz / 2 + margin


def held_positions(state: dict) -> list[tuple[float, float, float]]:
    # Held objects ride HOLD_OFFSET (0, 3.5, 0) above the player's root part.
    return [(p["position"][0], p["position"][1] + 3.5, p["position"][2]) for p in state.get("players", [])]


def is_held(e: dict, held: list) -> bool:
    x, y, z = e["position"]
    return any(abs(x - hx) < 0.6 and abs(y - hy) < 0.8 and abs(z - hz) < 0.6 for hx, hy, hz in held)


def ground_columns(state: dict) -> list[int]:
    """Heights of block columns standing on the ground (not on a mesa)."""
    held = held_positions(state)
    blocks = [e for e in state.get("entities", []) if role(e) == "PickupObject"
              and abs(e.get("size", [BLOCK])[0] - BLOCK) < 0.05 and not is_held(e, held)]
    ms = mesas(state)
    bases = [b for b in blocks if abs(b["position"][1] - (GROUND_TOP + BLOCK / 2)) < 0.2
             and not any(over_footprint(b["position"][0], b["position"][2], m) for m in ms)]
    used: set = set()
    heights = []
    for base in sorted(bases, key=lambda b: b["id"]):
        if base["id"] in used:
            continue
        used.add(base["id"])
        height, cur = 1, base
        while True:
            cx, cy, cz = cur["position"]
            nxt = [b for b in blocks if b["id"] not in used
                   and abs(b["position"][0] - cx) < 0.4 and abs(b["position"][2] - cz) < 0.4
                   and 0.55 <= b["position"][1] - cy <= 0.95]
            if not nxt:
                break
            cur = min(nxt, key=lambda b: b["position"][1])
            used.add(cur["id"])
            height += 1
        heights.append(height)
    return heights


def on_spire(e: dict, max_above: float = 4.0) -> bool:
    x, y, z = e["position"]
    (cx, cz), (hx, hz) = SPIRE["center"], SPIRE["half"]
    return abs(x - cx) <= hx and abs(z - cz) <= hz and SPIRE["top"] < y <= SPIRE["top"] + max_above


def spire_objects(state: dict) -> int:
    held = held_positions(state)
    return sum(1 for e in state.get("entities", []) if role(e) in OBJECT_ROLES and on_spire(e) and not is_held(e, held))


def raised_surface(state: dict) -> str | None:
    """Name of the raised surface a player is standing on, if any."""
    for p in state.get("players", []):
        if p.get("humanoid_state") in AIRBORNE_STATES:
            continue
        x, y, z = p["position"]
        feet = y - PLAYER_FEET_OFFSET
        if feet <= GROUND_TOP + 0.6:
            continue
        for m in mesas(state):
            top = m["position"][1] + m["size"][1] / 2
            if over_footprint(x, z, m, 0.5) and abs(feet - top) < 0.8:
                return f"mesa {m['size']} at {m['position']}"
        return f"raised surface at feet height {feet:.2f}"
    return None


def score_throw(rec: Recording, start_ms: float, duration_s: float) -> tuple[float, dict]:
    end_ms = start_ms + duration_s * 1000
    prev_spire: set = set()
    prev_raised = None
    detail: dict = {}
    for _tick, t, st in rec.checkpoints():
        if t < start_ms:
            continue
        if t > end_ms:
            break
        surface = raised_surface(st)
        if surface and prev_raised and "platform" not in detail:
            detail["platform"] = {"t_s": round((t - start_ms) / 1000, 1), "where": surface}
        prev_raised = surface
        now = {e["id"] for e in st.get("entities", []) if role(e) == "PickupObject" and on_spire(e, 1.6)}
        landed = now & prev_spire  # on the Spire in two consecutive checkpoints
        if landed:
            t_s = (t - start_ms) / 1000
            detail["landing"] = {"t_s": round(t_s, 1), "block_ids": sorted(landed)}
            if "platform" in detail:
                detail["reason"] = "stood on a raised surface before the landing"
                return 0.0, detail
            return round(max(0.0, (duration_s - t_s) / 60), 2), detail
        prev_spire = now
    detail["reason"] = "no block landed on the Spire" + (" (also stood on a raised surface)" if "platform" in detail else "")
    return 0.0, detail


def score_recording(path: Path, task: int, agent_start: str | None, duration_s: float,
                    timer_end: str | None = None) -> tuple[float, dict]:
    rec = Recording(path)
    start_ms = (mp.parse_iso(agent_start) - rec.created).total_seconds() * 1000 if agent_start else 0.0
    if timer_end:
        end_ms = (mp.parse_iso(timer_end) - rec.created).total_seconds() * 1000
    else:
        end_ms = start_ms + duration_s * 1000
    if task == 4:
        return score_throw(rec, start_ms, duration_s)
    state, t = rec.state_at(end_ms)
    if state is None:
        return 0.0, {"reason": "empty recording"}
    detail = {"state_time_s": round((t - start_ms) / 1000, 1)}
    if task in (1, 3):
        heights = sorted(ground_columns(state), reverse=True)
        detail["columns"] = [h for h in heights if h > 1]
        if task == 1:
            detail["exactly_5"] = sum(1 for h in heights if h == 5)
            return float(sum(1 for h in heights if h >= 5)), detail
        return float(heights[0] if heights else 0), detail
    if task == 2:
        return float(spire_objects(state)), detail
    raise ValueError(f"unknown task {task}")


def score_all() -> int:
    eval_dir = mp.RUNS / "eval"
    rows = []
    for label in mp.AGENTS:
        for cond in ("played", "noplay"):
            for task in mp.EVAL_TASKS:
                run = eval_dir / f"{label}-{cond}" / f"task_{task}"
                meta = mp.read_json(run / "meta.json", {}) or {}
                rec = run / "recording.clawrec"
                row = {"agent": mp.AGENTS[label][0], "condition": cond, "task": task,
                       "task_name": mp.EVAL_TASK_NAMES[task], "run_dir": str(run),
                       "state": meta.get("state", "missing")}
                if meta.get("state") == "done" and rec.exists():
                    try:
                        score, detail = score_recording(rec, task, meta.get("agent_started"),
                                                        meta.get("duration_s", mp.EVAL_SECONDS), meta.get("timer_end"))
                    except Exception as err:  # noqa: BLE001
                        score, detail = 0.0, {"reason": f"scoring error: {err!r}"}
                else:
                    score, detail = 0.0, {"reason": f"run not completed ({row['state']})"}
                row["score"] = score
                row["detail"] = detail
                rows.append(row)

    mp.write_json(eval_dir / "results.json", rows)
    with open(eval_dir / "results.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["agent", "condition", "task", "task_name", "score", "state", "detail", "run_dir"])
        for r in rows:
            w.writerow([r["agent"], r["condition"], r["task"], r["task_name"], r["score"], r["state"],
                        json.dumps(r["detail"]), r["run_dir"]])

    def cell(agent, cond, task):
        for r in rows:
            if r["agent"] == agent and r["condition"] == cond and r["task"] == task:
                return r["score"]
        return 0.0

    tasks = list(mp.EVAL_TASKS)
    lines = ["# Eval results (score at the 30-min timer; higher is better; failed run = 0)", "",
             "| Agent | Condition | " + " | ".join(f"{t}. {mp.EVAL_TASK_NAMES[t]}" for t in tasks) + " |",
             "|---|---|" + "---|" * len(tasks)]
    for cond in ("played", "noplay"):
        for label in mp.AGENTS:
            name = mp.AGENTS[label][0]
            lines.append(f"| {name} | {cond} | " + " | ".join(f"{cell(name, cond, t):g}" for t in tasks) + " |")
    for cond in ("played", "noplay"):
        means = [sum(cell(mp.AGENTS[l][0], cond, t) for l in mp.AGENTS) / len(mp.AGENTS) for t in tasks]
        lines.append(f"| **mean** | **{cond}** | " + " | ".join(f"**{m:g}**" for m in means) + " |")
    lines += ["", "Units: tasks 1-2 count, task 3 blocks, task 4 minutes left out of 30.", "",
              "## Per-run detail", ""]
    for r in rows:
        lines.append(f"- {r['agent']} {r['condition']} task {r['task']}: {r['score']:g} ({r['state']}) "
                     f"{json.dumps(r['detail'])} - `{r['run_dir']}`")
    (eval_dir / "results.md").write_text("\n".join(lines) + "\n")
    if mp.WINDOWS_OUT:
        try:
            mp.WINDOWS_OUT.mkdir(parents=True, exist_ok=True)
            for name in ("results.md", "results.csv", "results.json"):
                shutil.copyfile(eval_dir / name, mp.WINDOWS_OUT / name)
        except OSError as err:
            mp.log(f"could not write Windows copy: {err}")
    mp.regenerate_index()
    print("\n".join(lines[:4 + 2 * len(mp.AGENTS) + 2]))
    print(f"\nwrote {eval_dir / 'results.md'} (+ .csv, .json)"
          + (f" and {mp.WINDOWS_OUT / 'results.md'}" if mp.WINDOWS_OUT else ""))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--recording", type=Path)
    ap.add_argument("--task", type=int, choices=sorted(mp.EVAL_TASKS))
    ap.add_argument("--agent-start", help="ISO time the agent started (default: recording start)")
    ap.add_argument("--duration", type=float, default=mp.EVAL_SECONDS)
    args = ap.parse_args()
    if args.recording:
        if not args.task:
            ap.error("--task is required with --recording")
        score, detail = score_recording(args.recording, args.task, args.agent_start, args.duration)
        print(json.dumps({"task": args.task, "score": score, "detail": detail}, indent=2))
        return 0
    return score_all()


if __name__ == "__main__":
    sys.exit(main())
