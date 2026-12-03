import contextlib
import importlib.util
import io
import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tools"))
sys.path.insert(0, str(REPO / "lib"))
import scrub  # noqa: E402

FAKE = {
    "MAP_SCRUB_USER": "zqxuser",
    "MAP_SCRUB_ACCOUNT_ID": "999988887777",
    "MAP_SCRUB_EMAIL": "zqx@example.org",
    "MAP_SCRUB_WORDS": "acmeco,globex",
    "MAP_AWS_SSO_PROFILE": "acmeco-training.globex-x",
}


def fake_env(tmp):
    env = dict(os.environ)
    env.pop("MAPENV_EXPLICIT", None)
    env.update(FAKE)
    env["MAP_ENV_FILE"] = str(Path(tmp) / "none.env")
    return env


class ScrubTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name)
        self.env = fake_env(self.tmp.name)
        self.sc = scrub.Scrubber(scrub.load_terms(environ=dict(self.env)))

    def tearDown(self):
        self.tmp.cleanup()

    def test_text(self):
        s = ("cd /home/zqxuser/x; ZQXUSER; aws sso login --profile acmeco-training.globex-x; "
             "AcmeCo and GLOBEX; acct 999988887777; mail zqx@example.org")
        out = self.sc.text(s)
        self.assertEqual(out, "cd /home/user/x; user; aws sso login --profile <aws-sso-profile>; "
                              "<org> and <org>; acct <aws-account-id>; mail <email>")

    def test_repo_url_allowlist(self):
        keep = "https://github.com/zqxuser/machines-at-play/blob/main/x.md?plain=1#L3"
        pages = "https://zqxuser.github.io/machines-at-play/two-agents/report2.html"
        self.assertEqual(self.sc.text(pages), pages)
        self.assertEqual(self.sc.text("https://zqxuser.github.io/other/"), "https://user.github.io/other/")
        s = f"{keep} /home/zqxuser/x https://github.com/zqxuser/other-repo/ github.com/zqxuser/machines-at-play/"
        self.assertEqual(self.sc.text(s), f"{keep} /home/user/x https://github.com/user/other-repo/ "
                                          "github.com/user/machines-at-play/")
        spec = importlib.util.spec_from_file_location("secret_scan", REPO / "tools" / "secret-scan.py")
        ss = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ss)
        pats = ss.build_patterns(scrub.load_terms(environ=dict(self.env)))
        self.assertEqual(ss.scan_bytes(keep.encode(), pats), {})
        for bad in ("/home/zqxuser/x", "https://github.com/zqxuser/other-repo/", "github.com/zqxuser/machines-at-play/",
                    "https://github.com/zqxuser/machines-at-play-fork/"):
            self.assertEqual(ss.scan_bytes(bad.encode(), pats), {"private:user": 1}, bad)

    def test_file_and_binary_skip(self):
        t = self.d / "a.json"
        t.write_text('{"dir": "/home/zqxuser/runs"}')
        b = self.d / "b.bin"
        b.write_bytes(b"\0\1zqxuser")
        self.assertEqual(self.sc.file(t), "changed")
        self.assertEqual(t.read_text(), '{"dir": "/home/user/runs"}')
        self.assertEqual(self.sc.file(b), "skipped")
        self.assertEqual(self.sc.file(t), "clean")

    def test_missing_terms_exit_2(self):
        env = dict(self.env, MAP_SCRUB_EMAIL="")
        with self.assertRaises(SystemExit) as cm, contextlib.redirect_stderr(io.StringIO()):
            scrub.load_terms(environ=env)
        self.assertEqual(cm.exception.code, 2)

    def test_recording(self):
        src = self.d / "recording.clawrec"
        c = sqlite3.connect(src)
        c.execute("pragma journal_mode=wal")
        c.execute("create table meta (key TEXT PRIMARY KEY, value TEXT)")
        c.execute("create table deltas (tick INTEGER, data BLOB)")
        c.execute("insert into meta values ('world_dir', '/home/zqxuser/w')")
        c.execute("insert into meta values ('note', ?)", ("x" * 5000 + " acmeco " + "y" * 5000,))
        c.execute("insert into deltas values (1, x'00010203')")
        c.commit()  # leave data in the WAL: do not close/checkpoint
        dst = self.d / "out" / "recording.clawrec"
        self.sc.recording(src, dst)
        c.close()
        d = sqlite3.connect(dst)
        self.assertEqual(d.execute("select value from meta where key='world_dir'").fetchone()[0], "/home/user/w")
        self.assertEqual(d.execute("pragma integrity_check").fetchone()[0], "ok")
        self.assertEqual(d.execute("pragma journal_mode").fetchone()[0], "delete")
        self.assertEqual(d.execute("select count(*) from deltas").fetchone()[0], 1)
        d.close()
        raw = dst.read_bytes().lower()
        self.assertNotIn(b"zqxuser", raw)
        self.assertNotIn(b"acmeco", raw)
        self.assertFalse(Path(str(dst) + "-wal").exists())

    def test_scanner(self):
        planted = self.d / "planted"
        planted.mkdir()
        key1 = "sk-local-" + "Ab3" * 6
        key2 = "AKIA" + "ABCDEFGHIJ234567"
        secret = "wJalrXUtnFEMI/K7MDENG/" + "bPxRfiCYEXAMPLEKEY"
        (planted / "creds").write_text(f"[x]\naws_secret_access_key = {secret}\n")
        (planted / "code.py").write_text('boto3.client(aws_secret_access_key=creds["SecretAccessKey"])\n')
        (planted / "start.sh").write_text(f"export KEY={key1}\n")
        (planted / "cfg").write_text(f"id={key2}\nuser zqxuser\n")
        (self.d / "clean.txt").write_text("nothing here\n")
        scan = [sys.executable, str(REPO / "tools" / "secret-scan.py")]
        r = subprocess.run(scan + ["--paths", str(planted)], env=self.env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)
        self.assertIn("litellm-local-key x1", r.stdout)
        self.assertIn("aws-access-key-id x1", r.stdout)
        self.assertIn("private:user x1", r.stdout)
        self.assertIn("creds: aws-secret-assignment x1", r.stdout)
        self.assertNotIn("code.py", r.stdout)
        for s in (key1, key2, secret, "zqxuser"):
            self.assertNotIn(s, r.stdout + r.stderr)
        r = subprocess.run(scan + ["--paths", str(self.d / "clean.txt")], env=self.env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0)
        z = self.d / "t.zip"
        with zipfile.ZipFile(z, "w") as zf:
            zf.writestr("a/start.sh", f"{key1}\n")
        r = subprocess.run(scan + ["--zip", str(z)], env=self.env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)
        self.assertNotIn(key1, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
