import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "analysis"))
import citations  # noqa: E402

FILES = {
    "d/chat_s10.md": "# Session 10 chat (time from recording start)\n\n"
                     "- 01:28 **Nova**: Morning, Eko.\n"
                     "- 01:50 **Eko**: Idea: an ARCH. Two pillars\n"
                     "and a second line of the same message\n",
    "d/think_s10_nova.md": "### 000.2 min\nI should check my workspace.\n\n"
                           "> SAID (0.6): My obs.sh has a stale token.\n\n"
                           "### 012.4 min\nFirst paragraph.\nSecond paragraph about the arch.\n",
    "d/narrative_s10_eko.md": "[20:56:45] USER: Begin\n\n[20:57:22] THINK: The arch held\nstill thinking\n",
    "d/SEMANTIC_MEMORY.md": "# Memory\n\n- Don\u2019t retry a failed Place.\n",
}


class ResolveTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name)
        for rel, text in FILES.items():
            (self.repo / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.repo / rel).write_text(text, encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def test_chat_stamp_and_url(self):
        r = citations.resolve(self.repo, "d/chat_s10.md", "an  arch.")
        self.assertEqual(r["line"], 4)
        self.assertEqual(r["stamp"], "01:50")
        self.assertEqual(r["label"], "chat_s10.md \u00b7 01:50")
        self.assertEqual(r["url"], citations.GITHUB + "d/chat_s10.md?plain=1#L4")

    def test_chat_continuation_line_uses_message_time(self):
        self.assertEqual(citations.resolve(self.repo, "d/chat_s10.md", "second line")["stamp"], "01:50")

    def test_think_heading_and_said(self):
        self.assertEqual(citations.resolve(self.repo, "d/think_s10_nova.md", "about the arch")["stamp"], "min 12.4")
        self.assertEqual(citations.resolve(self.repo, "d/think_s10_nova.md", "stale token")["stamp"], "min 0.6")
        self.assertEqual(citations.resolve(self.repo, "d/think_s10_nova.md", "check my workspace")["stamp"], "min 0.2")

    def test_narrative(self):
        r = citations.resolve(self.repo, "d/narrative_s10_eko.md", "still thinking")
        self.assertEqual(r["stamp"], "20:57:22 UTC")

    def test_other_file_is_line_number(self):
        r = citations.resolve(self.repo, "d/SEMANTIC_MEMORY.md", "don't retry")
        self.assertEqual((r["line"], r["stamp"]), (3, "line 3"))

    def test_curly_quotes_in_needle(self):
        r = citations.resolve(self.repo, "d/SEMANTIC_MEMORY.md", "\u201cDon\u2019t retry\u201d"[1:-1])
        self.assertEqual(r["line"], 3)

    def test_missing_needle_raises(self):
        with self.assertRaises(LookupError):
            citations.resolve(self.repo, "d/chat_s10.md", "not in the file")
        with self.assertRaises(LookupError):
            citations.resolve(self.repo, "d/nope.md", "x")


if __name__ == "__main__":
    unittest.main()
