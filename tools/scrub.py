#!/usr/bin/env python3
"""Replace private identifiers in text files and recordings.

    tools/scrub.py [--dry-run] PATH...

The terms come from .env (via lib/mapenv.py): MAP_SCRUB_USER,
MAP_SCRUB_ACCOUNT_ID, MAP_SCRUB_EMAIL, MAP_SCRUB_WORDS (comma separated) and
MAP_AWS_SSO_PROFILE. All are required. Matching is case-insensitive and the
longest term wins:

    /home/<user>  -> /home/user        <user>     -> user
    <sso profile> -> <aws-sso-profile> <word>     -> <org>
    <account id>  -> <aws-account-id>  <email>    -> <email>

Files that are not UTF-8 text, and *.clawrec recordings, are skipped and
listed. Recordings are handled by scrub_recording(src, dst).
One exception: the repository's own GitHub URL prefix
https://github.com/<user>/machines-at-play/ (used by the report's source
links) is kept as is; see allowed(). Any other use of <user> is replaced.
"""
import os
import re
import shutil
import sqlite3
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
import mapenv  # noqa: E402

TERM_KEYS = ["MAP_SCRUB_USER", "MAP_SCRUB_ACCOUNT_ID", "MAP_SCRUB_EMAIL", "MAP_SCRUB_WORDS", "MAP_AWS_SSO_PROFILE"]
PLACEHOLDER = re.compile(r"^<.*>$")


def load_terms(environ=None):
    """Return {key: value or list}; exit 2 if any term is empty or still a placeholder."""
    environ = os.environ if environ is None else environ
    mapenv.load(environ=environ)
    missing = [k for k in TERM_KEYS if not environ.get(k, "").strip() or PLACEHOLDER.match(environ[k].strip())]
    if missing:
        print(f"scrub: set {', '.join(missing)} in .env first", file=sys.stderr)
        sys.exit(2)
    words = [w.strip() for w in environ["MAP_SCRUB_WORDS"].split(",") if w.strip()]
    return {
        "user": environ["MAP_SCRUB_USER"].strip(),
        "account": environ["MAP_SCRUB_ACCOUNT_ID"].strip(),
        "email": environ["MAP_SCRUB_EMAIL"].strip(),
        "words": words,
        "profile": environ["MAP_AWS_SSO_PROFILE"].strip(),
    }


REPO_URL = "https://github.com/{user}/machines-at-play/"
PAGES_URL = "https://{user}.github.io/machines-at-play/"


def allowed(terms):
    """Exact strings that may contain private terms and are left alone (the repo's own GitHub and Pages URLs)."""
    return [REPO_URL.format(user=terms["user"]), PAGES_URL.format(user=terms["user"])]


def replacement_table(terms):
    """List of (search, replacement), longest search first."""
    table = {
        f"/home/{terms['user']}": "/home/user",
        terms["user"]: "user",
        terms["profile"]: "<aws-sso-profile>",
        terms["account"]: "<aws-account-id>",
        terms["email"]: "<email>",
    }
    for w in terms["words"]:
        table[w] = "<org>"
    return sorted(table.items(), key=lambda kv: -len(kv[0]))


class Scrubber:
    def __init__(self, terms):
        self.table = replacement_table(terms)
        self.lookup = {k.lower(): v for k, v in self.table}
        for a in allowed(terms):
            self.lookup[a.lower()] = None
        # allowed strings come first, so at any position they win over the terms inside them
        keys = allowed(terms) + [k for k, _ in self.table]
        self.rx = re.compile("|".join(re.escape(k) for k in keys), re.IGNORECASE)

    def text(self, s):
        return self.rx.sub(lambda m: self.lookup[m.group(0).lower()] or m.group(0), s)

    def file(self, path, dry_run=False):
        """Scrub one file in place. Returns 'changed', 'clean' or 'skipped'."""
        p = Path(path)
        if ".clawrec" in p.name:
            return "skipped"
        raw = p.read_bytes()
        if b"\0" in raw:
            return "skipped"
        try:
            s = raw.decode("utf-8")
        except UnicodeDecodeError:
            return "skipped"
        new = self.text(s)
        if new == s:
            return "clean"
        if not dry_run:
            mode = p.stat().st_mode
            p.write_bytes(new.encode("utf-8"))
            os.chmod(p, mode)
        return "changed"

    def recording(self, src, dst):
        """Copy a .clawrec (sqlite, maybe WAL) to dst with all TEXT columns scrubbed.
        The source is never opened directly: its files are copied to a temp dir first."""
        src, dst = Path(src), Path(dst)
        dst.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td) / "src.db"
            shutil.copyfile(src, tmp)
            wal = src.with_name(src.name + "-wal")
            if wal.exists():
                shutil.copyfile(wal, Path(td) / "src.db-wal")
            s = sqlite3.connect(str(tmp))
            if dst.exists():
                dst.unlink()
            d = sqlite3.connect(str(dst))
            s.backup(d)
            s.close()
        d.create_function("scrub", 1, lambda v: self.text(v) if isinstance(v, str) else v, deterministic=True)
        tables = [r[0] for r in d.execute("select name from sqlite_master where type='table'")]
        for t in tables:
            cols = [r[1] for r in d.execute(f'pragma table_info("{t}")') if (r[2] or "").upper() == "TEXT"]
            for c in cols:
                d.execute(f'update "{t}" set "{c}" = scrub("{c}") where "{c}" is not null and scrub("{c}") != "{c}"')
        d.commit()
        d.execute("pragma journal_mode=DELETE")
        d.execute("vacuum")
        d.close()
        for ext in ("-wal", "-shm"):
            q = dst.with_name(dst.name + ext)
            if q.exists():
                q.unlink()


def scrub_recording(src, dst, terms=None):
    Scrubber(terms or load_terms()).recording(src, dst)


def iter_files(paths):
    for p in map(Path, paths):
        if p.is_dir():
            for f in sorted(p.rglob("*")):
                if f.is_file() and not f.is_symlink():
                    yield f
        elif p.is_file():
            yield p


def main(argv):
    dry = False
    if argv and argv[0] == "--dry-run":
        dry, argv = True, argv[1:]
    if not argv or argv[0].startswith("-"):
        print(__doc__.strip(), file=sys.stderr)
        return 2
    sc = Scrubber(load_terms())
    counts = {"changed": 0, "clean": 0, "skipped": 0}
    for f in iter_files(argv):
        r = sc.file(f, dry_run=dry)
        counts[r] += 1
        if r == "changed":
            print(f"{'would scrub' if dry else 'scrubbed'}: {f}")
        elif r == "skipped":
            print(f"skipped (binary/recording): {f}")
    print(f"scrub: {counts['changed']} changed, {counts['clean']} clean, {counts['skipped']} skipped")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
