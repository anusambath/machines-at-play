import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
TMP = tempfile.TemporaryDirectory()
os.environ["DUO_RUNS_ROOT"] = TMP.name  # dashboard reads it at import
sys.path.insert(0, str(REPO / "experiments" / "two-agents"))
import dashboard  # noqa: E402

ROOT = Path(TMP.name)
T0 = "2026-11-28T01:40:00Z"


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def jsonl(rows) -> str:
    return "".join(json.dumps(r) + "\n" for r in rows)


def agent(base: Path, label: str, content: list) -> None:
    a = base / "agents" / label
    write(a / "session.jsonl", jsonl([{"type": "assistant", "timestamp": T0, "message": {"content": content}}]))
    write(a / "workspace.events.jsonl", jsonl([{"wall_time": 100.0, "changes": [
        {"op": "upsert", "path": "shared/SHARED_MEMORY.md", "sha256": label * 4, "size": 3},
        {"op": "upsert", "path": "SOUL.md", "sha256": "s" + label, "size": 2}]}]))


def setUpModule():
    main = ROOT / "runs" / "session_01"
    write(main / "meta.json", json.dumps({"session": 1, "title": "Session 1/10", "state": "done"}))
    for a in ("eko", "nova"):
        agent(main, a, [{"type": "thinking", "thinking": f"{a} thinks"}])
    br = ROOT / "runs-branches" / "10.2-orin"
    write(br / "meta.json", json.dumps({"branch": "10.2-orin", "title": "Session 10.2 (Orin)", "state": "done",
                                        "players": {"eko": "Eko", "nova": "Nova", "orin": "Orin"}}))
    write(br / "recording.clawrec", "")
    for a in ("eko", "nova"):
        agent(br, a, [{"type": "text", "text": "hi"}])
    agent(br, "orin", [{"type": "redacted_thinking", "data": "xyz"}, {"type": "text", "text": "Hey"}])
    (ROOT / "runs-branches" / "replay-logs").mkdir()  # no meta.json: not a session
    dashboard.RUNS = ROOT / "runs"
    dashboard.BRANCHES = ROOT / "runs-branches"
    os.environ["DUO_BRANCH_REPLAY_PORTS"] = "10.2-orin=9722"


def tearDownModule():
    TMP.cleanup()


class DashboardTest(unittest.TestCase):
    def test_sessions_lists_main_and_branches(self):
        s = {x["id"]: x for x in dashboard.sessions()}
        self.assertEqual(list(s), ["1", "10.2-orin"])
        self.assertEqual((s["1"]["kind"], s["1"]["session"], s["1"]["replay_port"]), ("main", 1, 9701))
        self.assertEqual([p["id"] for p in s["1"]["players"]], ["eko", "nova"])
        b = s["10.2-orin"]
        self.assertEqual((b["kind"], b["replay_port"]), ("branch", 9722))
        self.assertNotIn("session", b)
        self.assertEqual(b["players"], [{"id": "eko", "name": "Eko"}, {"id": "nova", "name": "Nova"},
                                        {"id": "orin", "name": "Orin"}])

    def test_players(self):
        self.assertEqual(dashboard.players("1"), {"eko": "Eko", "nova": "Nova"})
        self.assertEqual(dashboard.players(1), {"eko": "Eko", "nova": "Nova"})
        self.assertEqual(list(dashboard.players("10.2-orin")), ["eko", "nova", "orin"])
        with self.assertRaises(dashboard.UnknownSession):
            dashboard.session_dir("../runs")

    def test_thinking_shows_encrypted_blocks(self):
        items = dashboard.thinking("10.2-orin", "orin")
        self.assertEqual([(i["kind"], i["text"]) for i in items], [("thinking", "(encrypted)"), ("text", "Hey")])
        self.assertEqual(dashboard.thinking("1", "eko")[0]["text"], "eko thinks")

    def test_shared_merges_every_player(self):
        f = dashboard.shared("10.2-orin", 200.0)["files"]
        self.assertEqual(list(f), ["shared/SHARED_MEMORY.md"])
        self.assertIn(f["shared/SHARED_MEMORY.md"]["owner"], {"eko", "nova", "orin"})
        self.assertEqual(dashboard.shared("10.2-orin", 50.0)["files"], {})
        self.assertEqual(list(dashboard.memory("10.2-orin", "orin", 200.0)["files"]), ["SOUL.md"])

    def test_add_tag_checks_participants(self):
        body = {"label": "Trefoil", "start_tick": 10, "end_tick": 20}
        with self.assertRaises(ValueError):
            dashboard.add_tag("10.2-orin", dict(body, participants=["eko", "sable"]))
        data = dashboard.add_tag("10.2-orin", dict(body, participants=["eko", "orin"]))
        occ = data["behaviors"][0]["occurrences"][0]
        self.assertEqual([p["label"] for p in occ["participants"]], ["Eko", "Orin"])


if __name__ == "__main__":
    unittest.main()
