#!/usr/bin/env python3
"""Automatic behavior tags for two-agent sessions and three-player branches, written into the
session's recording.clawmeta.json next to (never over) the tags you add by hand.

    autotag.py session N [--test] [--rules-only | --model-only]   tag one finished session
    autotag.py branch NAME [--test]   rule tags for runs-branches/NAME (players from its meta.json)
    autotag.py watch [--test]     tag each session as soon as it finishes (runs until the schedule ends)

Two sources, kept apart by attrs.source so they can be shown, hidden or deleted separately:
  auto-rule   rules applied to the recording (positions ~1/s, actions, chat). Free, repeatable.
  auto-model  a model (Bedrock) reads chat, both agents' episodic entries and messages, the
              agents' actions and the rule tags, and labels meaningful episodes. Its labels are
              interpretations; review them.
Re-running a source replaces that source's tags only.
"""
from __future__ import annotations

import argparse
import fcntl
import itertools
import json
import math
import os
import re
import sys
import time
import traceback
from collections import defaultdict
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parents[1] / "lib"))
import mapenv  # noqa: E402

mapenv.load()
LIB = ROOT / "lib"
sys.path.insert(0, str(LIB))
import mpcommon as mp  # noqa: E402
import score_evals as se  # noqa: E402  (recording reader, mesas, block columns)

MODEL = os.environ.get("AUTOTAG_MODEL", "us.anthropic.claude-opus-4-7")
AGENT_NAMES = ("Eko", "Nova")
HEARING = 30.0
FEET = se.PLAYER_FEET_OFFSET
RULE_COLORS = {
    "together": "#5c6bc0", "side-by-side": "#7986cb", "talking": "#26a69a", "carrying": "#8d6e63",
    "throwing": "#ff7043", "high-ground": "#ab47bc", "tower": "#fdd835", "spire-objects": "#ec407a", "stuck": "#e53935",
}
MODEL_PALETTE = ["#4caf50", "#29b6f6", "#ffa726", "#ba68c8", "#26c6da", "#d4e157", "#ef5350", "#8d6e63",
                 "#78909c", "#ec407a", "#9ccc65", "#ffca28"]


# --------------------------------------------------------------------------
# Sidecar file (shared with the dashboard)
# --------------------------------------------------------------------------

@contextmanager
def sidecar_lock(out: Path):
    with open(out / "recording.clawmeta.lock", "a+") as fh:
        fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(fh.fileno(), fcntl.LOCK_UN)


def replace_source(out: Path, source: str, behaviors: list[dict]) -> None:
    path = out / "recording.clawmeta.json"
    with sidecar_lock(out):
        data = mp.read_json(path, None)
        if not isinstance(data, dict):
            data = {"schema_version": 1,
                    "recording": {"file": "recording.clawrec", "tick_rate": 0, "total_ticks": 0, "duration_ms": 0},
                    "behaviors": []}
        keep = [b for b in data.get("behaviors", []) if (b.get("attrs") or {}).get("source") != source]
        data["behaviors"] = keep + behaviors
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
        tmp.replace(path)


# --------------------------------------------------------------------------
# Recording → per-second timeline
# --------------------------------------------------------------------------

class Session:
    def __init__(self, out: Path):
        self.out = out
        self.rec = se.Recording(out / "recording.clawrec")
        # Players from meta.json ({label: Name}); main sessions fall back to Eko and Nova.
        listed = (mp.read_json(out / "meta.json", {}) or {}).get("players")
        self.names = tuple(str(v) for v in listed.values()) if isinstance(listed, dict) and listed else AGENT_NAMES
        db = self.rec.db
        self.first = db.execute("select min(tick) from checkpoints").fetchone()[0] or 0
        last = max(db.execute("select max(tick) from checkpoints").fetchone()[0] or 0,
                   db.execute("select max(tick) from deltas").fetchone()[0] or 0)
        self.last = last
        dur = float(self.rec.meta.get("duration_ms") or 0)
        self.rate = (last - self.first + 1) / dur * 1000 if dur else 60.0
        self.created = self.rec.created.timestamp()
        self.samples = []  # (tick, {name: player}, state)
        self.ids: dict[str, str] = {}
        for tick, _t, state in self.rec.checkpoints():
            players = {}
            for p in state.get("players") or []:
                name = str(p.get("name") or "")
                if name in self.names and p.get("position"):
                    players[name] = p
                    self.ids[str(p.get("id"))] = name
            self.samples.append((tick, players, state))
        self.inputs = []  # (tick, name, type, data)
        for tick, _t, agent_id, kind, data in db.execute(
                "select tick, time_ms, agent_id, input_type, data from inputs order by tick"):
            name = self.ids.get(str(agent_id))
            if name:
                try:
                    payload = json.loads(data) if data else {}
                except ValueError:
                    payload = {}
                self.inputs.append((tick, name, kind, payload))
        self.chat = []
        db.row_factory = None
        cols = [r[1] for r in db.execute("pragma table_info(chat_messages)")]
        for row in db.execute("select * from chat_messages order by tick"):
            r = dict(zip(cols, row))
            try:
                aud = json.loads(r.get("audibility") or "[]")
            except ValueError:
                aud = []
            sender = str(r.get("agent_name") or "?")
            heard = [e.get("agent_name") for e in aud if isinstance(e, dict) and e.get("heard")
                     and str(e.get("agent_name", "")).lower() != sender.lower()]
            self.chat.append({"tick": r.get("tick") or 0, "sender": sender, "content": r.get("content") or "", "heard": heard})
        # End-of-session warnings typed into both agents by the schedule (not world chat).
        self.notices = []
        try:
            for line in (out / "notices.jsonl").read_text().splitlines():
                n = json.loads(line)
                self.notices.append({"tick": self.tick_at(float(n["t"]) - self.created), "text": n["text"], "to": n.get("to") or []})
        except (OSError, ValueError, KeyError):
            pass

    def secs(self, tick: int) -> float:
        return (tick - self.first) / self.rate

    def tick_at(self, secs: float) -> int:
        return int(round(self.first + secs * self.rate))

    def clock(self, tick: int) -> str:
        s = max(0, int(self.secs(tick)))
        return f"{s // 60}:{s % 60:02d}"


def intervals(flags: list[tuple[int, bool]], rate: float, gap_s: float, min_s: float) -> list[tuple[int, int]]:
    """Runs of True in a (tick, flag) series, merging gaps up to gap_s; drop runs shorter than min_s."""
    runs, start, last_true = [], None, None
    for tick, on in flags:
        if on:
            if start is None:
                start = tick
            elif last_true is not None and (tick - last_true) / rate > gap_s:
                runs.append((start, last_true))
                start = tick
            last_true = tick
    if start is not None:
        runs.append((start, last_true))
    merged = []
    for a, b in runs:
        if merged and (a - merged[-1][1]) / rate <= gap_s:
            merged[-1] = (merged[-1][0], b)
        else:
            merged.append((a, b))
    return [(a, b) for a, b in merged if (b - a) / rate >= min_s]


def surface_name(x: float, z: float, feet: float, state: dict) -> str:
    for m in se.mesas(state):
        top = m["position"][1] + m["size"][1] / 2
        if se.over_footprint(x, z, m, 0.5) and abs(feet - top) < 0.8:
            mx, mz = m["position"][0], m["position"][2]
            if abs(mx + 30) < 0.5 and abs(mz + 33) < 0.5:
                return "the Spire"
            if abs(mx - 28) < 0.5 and abs(mz - 32) < 0.5:
                return "the Peak"
            return f"a mesa at ({mx:g}, {mz:g}), top {top:g}"
    return "blocks or an object"


# --------------------------------------------------------------------------
# Rule tags
# --------------------------------------------------------------------------

def occurrence(bid: str, n: int, a: int, b: int, who: list[str], note: str) -> dict:
    return {"id": f"{bid}-{n}", "start_tick": int(a), "end_tick": int(max(b, a + 1)),
            "participants": [{"kind": "agent", "id": w.lower(), "label": w} for w in who],
            "observations": [{"tick": int(a), "text": note}] if note else [], "attrs": {}}


def behavior(bid: str, label: str, desc: str, color: str, tags: list[str], occs: list[dict], source: str) -> dict:
    return {"id": bid, "label": label, "description": desc, "color": color, "tags": tags,
            "occurrences": occs, "attrs": {"source": source}}


def rule_tags(s: Session) -> list[dict]:
    out: list[dict] = []
    R = s.rate
    # Together (hearing range) and side by side, for every pair of players.
    for key, label, limit, gap, min_s in (("together", "Together (within hearing range)", HEARING, 10, 30),
                                          ("side-by-side", "Side by side (within 5 units)", 5.0, 5, 15)):
        spans = []
        for x, y in itertools.combinations(s.names, 2):
            both = [(t, ps) for t, ps, _ in s.samples if x in ps and y in ps]
            flags = [(t, math.dist(ps[x]["position"], ps[y]["position"]) <= limit) for t, ps in both]
            spans += [(a, b, [x, y]) for a, b in intervals(flags, R, gap, min_s)]
        spans.sort(key=lambda sp: sp[0])
        occs = [occurrence(f"auto-rule-{key}", i, a, b, who, f"{(b - a) / R / 60:.1f} min within {limit:g} units")
                for i, (a, b, who) in enumerate(spans, 1)]
        who_desc = "Both agents" if len(s.names) == 2 else "Two players"
        if occs:
            out.append(behavior(f"auto-rule-{key}", label, f"{who_desc} within {limit:g} units of each other.",
                                RULE_COLORS[key], ["auto", "proximity"], occs, "auto-rule"))

    # Talking: chat messages less than 60 s apart, at least 2 messages.
    occs, cluster = [], []
    for m in s.chat + [None]:
        if m is not None and (not cluster or s.secs(m["tick"]) - s.secs(cluster[-1]["tick"]) <= 60):
            cluster.append(m)
            continue
        if len(cluster) >= 2:
            who = sorted({c["sender"] for c in cluster if c["sender"] in s.names})
            heard = sum(1 for c in cluster if c["heard"])
            occs.append(occurrence("auto-rule-talking", len(occs) + 1, cluster[0]["tick"], cluster[-1]["tick"] + int(3 * R),
                                   who, f"{len(cluster)} messages, {heard} heard"))
        cluster = [m] if m is not None else []
    if occs:
        out.append(behavior("auto-rule-talking", "Talking (chat exchange)", "Chat messages less than 60 s apart.",
                            RULE_COLORS["talking"], ["auto", "chat"], occs, "auto-rule"))

    # Carrying and throwing, from actions.
    by_agent = defaultdict(list)
    for tick, name, kind, data in s.inputs:
        by_agent[name].append((tick, kind, data))
    carry_occs, throw_occs = [], []
    for name, acts in by_agent.items():
        spans, held_since, pickups = [], None, 0
        for tick, kind, _ in acts:
            if kind == "Pickup" and held_since is None:
                held_since, pickups = tick, pickups + 1
            elif kind in ("Place", "Throw") and held_since is not None:
                spans.append((held_since, tick))
                held_since = None
        if held_since is not None:
            spans.append((held_since, min(s.last, held_since + int(120 * R))))
        merged = []
        for a, b in spans:
            if merged and (a - merged[-1][1]) / R <= 20:
                merged[-1] = (merged[-1][0], b, merged[-1][2] + 1)
            else:
                merged.append((a, b, 1))
        for a, b, n in merged:
            carry_occs.append(occurrence("auto-rule-carrying", len(carry_occs) + 1, a, b, [name],
                                         f"{name}: {n} pickup{'s' if n > 1 else ''}"))
        throws = [t for t, kind, _ in acts if kind == "Throw"]
        groups = []
        for t in throws:
            if groups and (t - groups[-1][-1]) / R <= 30:
                groups[-1].append(t)
            else:
                groups.append([t])
        for g in groups:
            speeds = [d.get("speed") for tt, k, d in acts if k == "Throw" and tt in g and isinstance(d.get("speed"), (int, float))]
            sp = f", speed {min(speeds):g}–{max(speeds):g}" if speeds else ""
            throw_occs.append(occurrence("auto-rule-throwing", len(throw_occs) + 1, g[0], g[-1] + int(3 * R), [name],
                                         f"{name}: {len(g)} throw{'s' if len(g) > 1 else ''}{sp}"))
    carry_occs.sort(key=lambda o: o["start_tick"])
    throw_occs.sort(key=lambda o: o["start_tick"])
    if carry_occs:
        out.append(behavior("auto-rule-carrying", "Carrying an object", "From Pickup to the next Place or Throw.",
                            RULE_COLORS["carrying"], ["auto", "objects"], carry_occs, "auto-rule"))
    if throw_occs:
        out.append(behavior("auto-rule-throwing", "Throwing", "Throw actions less than 30 s apart.",
                            RULE_COLORS["throwing"], ["auto", "objects"], throw_occs, "auto-rule"))

    # High ground: standing (not airborne) with feet clearly above the ground.
    high_occs = []
    for name in s.names:
        series, where = [], {}
        for t, ps, state in s.samples:
            p = ps.get(name)
            on = False
            if p and p.get("humanoid_state") not in se.AIRBORNE_STATES:
                x, y, z = p["position"]
                feet = y - FEET
                if feet > se.GROUND_TOP + 0.8:
                    on = True
                    where[t] = (surface_name(x, z, feet, state), feet)
            series.append((t, on))
        for a, b in intervals(series, R, 5, 8):
            spots = [where[t] for t in where if a <= t <= b]
            names = sorted({w for w, _ in spots}, key=lambda w: (w != "the Spire", w != "the Peak", w))
            top = max(f for _, f in spots) if spots else 0
            high_occs.append(occurrence("auto-rule-high-ground", len(high_occs) + 1, a, b, [name],
                                        f"{name} on {', '.join(names[:3])}; highest feet {top:.1f}"))
    high_occs.sort(key=lambda o: o["start_tick"])
    if high_occs:
        out.append(behavior("auto-rule-high-ground", "On high ground", "Standing on a mesa, the Peak, the Spire or stacked blocks.",
                            RULE_COLORS["high-ground"], ["auto", "climbing"], high_occs, "auto-rule"))

    # Towers (3+ blocks in one ground column) and objects on the Spire.
    tower, spire, tallest, spire_max = [], [], {}, {}
    for t, _ps, state in s.samples[::2]:
        cols = se.ground_columns(state)
        h = max(cols) if cols else 0
        tower.append((t, h >= 3))
        tallest[t] = h
        n = se.spire_objects(state)
        spire.append((t, n > 0))
        spire_max[t] = n
    places = [(t, name) for t, name, kind, _ in s.inputs if kind == "Place"]
    for key, label, series, best, unit, desc, tags in (
            ("tower", "Tower standing (3+ blocks)", tower, tallest, "blocks tall", "A ground column of at least 3 blocks.", ["auto", "building"]),
            ("spire-objects", "Objects on the Spire", spire, spire_max, "objects", "At least one object resting on the Spire top.", ["auto", "spire"])):
        occs = []
        for a, b in intervals(series, R, 6, 6):
            peak = max(v for t, v in best.items() if a <= t <= b)
            who = sorted({n for t, n in places if a - 120 * R <= t <= b})
            occs.append(occurrence(f"auto-rule-{key}", len(occs) + 1, a, b, who, f"up to {peak} {unit}"))
        if occs:
            out.append(behavior(f"auto-rule-{key}", label, desc, RULE_COLORS[key], tags, occs, "auto-rule"))

    # Stuck: 3+ MoveTo in 20 s while moving less than 1.5 units.
    pos = {name: [(t, ps[name]["position"]) for t, ps, _ in s.samples if name in ps] for name in s.names}
    stuck_occs = []
    for name in s.names:
        moves = [t for t, n, kind, _ in s.inputs if n == name and kind == "MoveTo"]
        track = pos[name]
        flags = []
        for t, p in track:
            window = [m for m in moves if t - 20 * R <= m <= t]
            if len(window) < 3:
                flags.append((t, False))
                continue
            past = [q for tt, q in track if t - 20 * R <= tt <= t]
            flags.append((t, bool(past) and math.dist(past[0], p) < 1.5))
        for a, b in intervals(flags, R, 10, 10):
            stuck_occs.append(occurrence("auto-rule-stuck", len(stuck_occs) + 1, a - int(20 * R), b, [name],
                                         f"{name} kept sending MoveTo but barely moved"))
    stuck_occs.sort(key=lambda o: o["start_tick"])
    if stuck_occs:
        out.append(behavior("auto-rule-stuck", "Stuck", "Repeated MoveTo with almost no movement.",
                            RULE_COLORS["stuck"], ["auto", "difficulty"], stuck_occs, "auto-rule"))
    return out


# --------------------------------------------------------------------------
# Model tags
# --------------------------------------------------------------------------

def transcript_items(s: Session, label: str) -> list[tuple[float, str]]:
    path = s.out / "agents" / label / "session.jsonl"
    items = []
    if not path.exists():
        return items
    for line in path.read_text(errors="replace").splitlines():
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if row.get("type") != "assistant" or not row.get("timestamp"):
            continue
        t = mp.parse_iso(row["timestamp"]).timestamp() - s.created
        for c in (row.get("message") or {}).get("content") or []:
            if c.get("type") == "text" and c.get("text", "").strip():
                items.append((t, "says to itself: " + " ".join(c["text"].split())[:400]))
            elif c.get("type") == "tool_use" and c.get("name") in ("Write", "Edit") and \
                    str((c.get("input") or {}).get("file_path", "")).endswith((".md", ".jsonl")):
                items.append((t, f"edits {c['input'].get('file_path')}"))
    return items


def episodic(s: Session, label: str) -> list[tuple[float, str]]:
    path = s.out / "agents" / label / "workspace" / "EPISODIC_MEMORY.jsonl"
    out = []
    if path.exists():
        for line in path.read_text(errors="replace").splitlines():
            try:
                e = json.loads(line)
                t = mp.parse_iso(e.get("timestamp", "")).timestamp() - s.created
            except (ValueError, AttributeError):
                continue
            out.append((t, f"{e.get('summary', '')} — {e.get('detail', '')}"[:1500]))
    return out


def clock_s(sec: float) -> str:
    sec = max(0, int(sec))
    return f"{sec // 60}:{sec % 60:02d}"


def build_brief(s: Session, rules: list[dict]) -> str:
    lines = [f"Session length: {clock_s(s.secs(s.last))}. Times are minutes:seconds since the session started.", ""]
    lines.append("## Chat (proximity chat; 'unheard' means the other agent was out of range)")
    for m in s.chat:
        lines.append(f"[{s.clock(m['tick'])}] {m['sender']}{'' if m['heard'] else ' (unheard)'}: {' '.join(m['content'].split())[:300]}")
    for n in s.notices:
        lines.append(f"[{s.clock(n['tick'])}] SYSTEM NOTICE delivered to {' and '.join(n['to'])} (not chat): {n['text']}")
    for label, name in (("eko", "Eko"), ("nova", "Nova")):
        lines += ["", f"## {name}'s episodic memory entries (written by {name} after events)"]
        lines += [f"[{clock_s(t)}] {txt}" for t, txt in episodic(s, label)] or ["(none)"]
    for label, name in (("eko", "Eko"), ("nova", "Nova")):
        lines += ["", f"## {name}'s own messages and memory edits"]
        lines += [f"[{clock_s(t)}] {txt}" for t, txt in transcript_items(s, label)] or ["(none)"]
    lines += ["", "## Actions per minute (MoveTo, Pickup, Place, Throw, Jump)"]
    per_min = defaultdict(lambda: defaultdict(int))
    for tick, name, kind, _ in s.inputs:
        per_min[int(s.secs(tick) // 60)][(name, kind)] += 1
    for minute in sorted(per_min):
        parts = [f"{n} {k}×{c}" for (n, k), c in sorted(per_min[minute].items()) if k != "Stop"]
        lines.append(f"[{minute}:00] " + ", ".join(parts))
    lines += ["", "## Rule-based detections (mechanical; use as evidence)"]
    for b in rules:
        for o in b["occurrences"]:
            note = (o.get("observations") or [{}])[0].get("text", "")
            lines.append(f"[{s.clock(o['start_tick'])}–{s.clock(o['end_tick'])}] {b['label']}: {note}")
    shared = s.out / "shared" / "SHARED_MEMORY.md"
    if shared.exists():
        lines += ["", "## shared/SHARED_MEMORY.md at the end of the session", shared.read_text(errors="replace")[:5000]]
    return "\n".join(lines)


PROMPT = """You are annotating a recorded session of two AI agents, Eko and Nova, who live together on a small
island world (Mesa World: mesas, a tall Spire, the Peak, a dozen blocks, a ring and a rock that spawns blocks when
thrown hard). They can move, jump, pick up, place and throw objects, and talk over proximity chat. Nobody gave them
a task.

Label the meaningful episodes in this session the way an ethologist studying play would: games, races, contests,
building projects, experiments on the world's physics, exploration, teaching, cooperation, conflict, rituals or
monuments, moments of discovery, getting stuck and recovering. Prefer what the agents were doing together and why.
Use the evidence below; don't invent events. If an activity recurs, give each occurrence the same label.

Return only JSON: a list of 5 to 25 objects, each
  {"label": short name (e.g. "Race to the ring"), "start": "m:ss", "end": "m:ss",
   "participants": ["Eko"] or ["Nova"] or ["Eko","Nova"], "tags": 1-4 lowercase tags (e.g. "play", "cooperation",
   "building", "experiment", "competition", "exploration", "communication", "ritual", "discovery"),
   "note": one sentence on what happened}
Times must be within the session and start must be before end.

EVIDENCE
"""


def call_model(brief: str) -> str:
    import boto3

    creds = mp.credentials_valid_for(15 * 60)
    client = boto3.client("bedrock-runtime", region_name=mp.AWS_REGION,
                          aws_access_key_id=creds["AccessKeyId"], aws_secret_access_key=creds["SecretAccessKey"],
                          aws_session_token=creds.get("SessionToken"))
    resp = client.converse(modelId=MODEL, messages=[{"role": "user", "content": [{"text": PROMPT + brief}]}],
                           inferenceConfig={"maxTokens": 8000})
    usage = resp.get("usage", {})
    mp.log(f"model {MODEL}: {usage.get('inputTokens')} in, {usage.get('outputTokens')} out")
    return "".join(c.get("text", "") for c in resp["output"]["message"]["content"])


def parse_clock(v) -> float | None:
    m = re.fullmatch(r"\s*(\d+):(\d{1,2})(?::(\d{1,2}))?\s*", str(v))
    if not m:
        return None
    a, b, c = m.groups()
    return int(a) * 3600 + int(b) * 60 + int(c) if c is not None else int(a) * 60 + int(b)


def model_tags(s: Session, rules: list[dict]) -> tuple[list[dict], dict]:
    brief = build_brief(s, rules)
    raw = call_model(brief)
    text = re.sub(r"^```(?:json)?|```$", "", raw.strip(), flags=re.M).strip()
    start = text.find("[")
    items = json.loads(text[start: text.rfind("]") + 1])
    length = s.secs(s.last)
    groups: dict[str, dict] = {}
    for it in items:
        a, b = parse_clock(it.get("start")), parse_clock(it.get("end"))
        label = " ".join(str(it.get("label") or "").split())[:80]
        if a is None or b is None or not label:
            continue
        a, b = max(0, min(a, length)), max(0, min(b, length))
        if b <= a:
            b = min(length, a + 5)
        bid = "auto-model-" + (re.sub(r"[^a-z0-9]+", "-", label.lower()).strip("-")[:60] or "episode")
        g = groups.setdefault(bid, behavior(bid, label, "Labeled by a model from chat, transcripts, actions and rule tags.",
                                            MODEL_PALETTE[len(groups) % len(MODEL_PALETTE)], [], [], "auto-model"))
        for tag in it.get("tags") or []:
            tag = str(tag).strip().lower()
            if tag and tag not in g["tags"]:
                g["tags"].append(tag)
        who = [w for w in it.get("participants") or [] if w in s.names]
        g["occurrences"].append(occurrence(bid, len(g["occurrences"]) + 1, s.tick_at(a), s.tick_at(b), who,
                                           str(it.get("note") or "")[:400]))
    for g in groups.values():
        if "auto" not in g["tags"]:
            g["tags"].insert(0, "auto")
        g["occurrences"].sort(key=lambda o: o["start_tick"])
    return list(groups.values()), {"model": MODEL, "brief_chars": len(brief), "raw": raw}


# --------------------------------------------------------------------------
# Driver
# --------------------------------------------------------------------------

def tag_session(out: Path, rules_on: bool = True, model_on: bool = True) -> dict:
    status = {"session": out.name, "started": mp.iso(mp.utcnow())}
    s = Session(out)
    rules = rule_tags(s)
    if rules_on:
        replace_source(out, "auto-rule", rules)
        status["rules"] = {b["label"]: len(b["occurrences"]) for b in rules}
        mp.log(f"{out.name}: {sum(status['rules'].values())} rule tags")
    if model_on:
        try:
            tags, info = model_tags(s, rules)
            replace_source(out, "auto-model", tags)
            (out / "autotag-model.json").write_text(json.dumps(info, indent=2, ensure_ascii=False))
            status["model"] = {b["label"]: len(b["occurrences"]) for b in tags}
            mp.log(f"{out.name}: {sum(status['model'].values())} model tags")
        except Exception as err:  # noqa: BLE001 - keep the rule tags even if the model fails
            status["model_error"] = repr(err)
            mp.log(f"{out.name}: model tagging failed: {err!r}")
    status["finished"] = mp.iso(mp.utcnow())
    mp.write_json(out / "autotag.json", status)
    return status


def schedule_alive(runs: Path) -> bool:
    data = mp.read_json(runs / "schedule.json", {}) or {}
    try:
        os.kill(int(data.get("pid")), 0)
        return True
    except (TypeError, ValueError, ProcessLookupError, PermissionError):
        return False


def watch(runs: Path) -> None:
    mp.log(f"watching {runs}")
    while True:
        for out in sorted(runs.glob("session_[0-9][0-9]")):
            meta = mp.read_json(out / "meta.json", {}) or {}
            if meta.get("state") == "done" and (out / "recording.clawrec").exists() and not (out / "autotag.json").exists():
                try:
                    tag_session(out)
                except Exception:  # noqa: BLE001
                    mp.write_json(out / "autotag.json", {"error": traceback.format_exc()[-2000:]})
        pending = [o for o in runs.glob("session_[0-9][0-9]")
                   if (mp.read_json(o / "meta.json", {}) or {}).get("state") == "done" and not (o / "autotag.json").exists()]
        if not schedule_alive(runs) and not pending:
            mp.log("schedule finished and every finished session is tagged; exiting")
            return
        time.sleep(60)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["session", "branch", "watch"])
    ap.add_argument("n", nargs="?", help="session number, or branch name for 'branch'")
    ap.add_argument("--test", action="store_true")
    ap.add_argument("--rules-only", action="store_true")
    ap.add_argument("--model-only", action="store_true")
    args = ap.parse_args()
    runs = Path(os.environ["DUO_RUNS_ROOT"]) / ("test-runs" if args.test else "runs")
    if args.cmd == "watch":
        watch(runs)
        return 0
    if args.cmd == "branch":
        # Rules only: the model prompt describes the two-agent sessions.
        out = runs.parent / f"{runs.name}-branches" / str(args.n or "")
        if not args.n or "/" in args.n or not (out / "recording.clawrec").exists():
            ap.error(f"no branch recording at {out}")
        print(json.dumps(tag_session(out, True, False), indent=2))
        return 0
    if not args.n or not args.n.isdigit():
        ap.error("session needs a number")
    print(json.dumps(tag_session(runs / f"session_{int(args.n):02d}", not args.model_only, not args.rules_only), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
