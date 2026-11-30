#!/usr/bin/env python3
"""Scan files for secrets and private identifiers. Never prints matched text.

    tools/secret-scan.py --git            # every path in `git ls-files` (no unstaged edits allowed)
    tools/secret-scan.py --paths P...     # files or directories
    tools/secret-scan.py --zip Z...       # every member of each zip

Patterns: AWS access key ids, aws_secret_access_key assignments, LiteLLM
local keys, GitHub tokens, plus the private terms from .env (see
tools/scrub.py), matched case-insensitively. Prints `file: pattern xN` per hit
and exits 1 if anything matched, 2 on usage/config errors. The repo's own GitHub
URL prefix (scrub.allowed()) is not counted as a private-term hit.
"""
import re
import subprocess
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import scrub  # noqa: E402

STATIC = [
    ("aws-access-key-id", rb"A(?:K|S)IA[0-9A-Z]{16}"),
    # a literal secret value (credentials-file or code style); variable references like =creds[...] don't match
    ("aws-secret-assignment", rb"(?i:aws_secret_access_key)[\"']?\s*[=:]\s*[\"']?[A-Za-z0-9/+]{30,}"),
    ("aws-secret-env", rb"AWS_SECRET_ACCESS_KEY=[A-Za-z0-9/+]{20,}"),
    ("litellm-local-key", rb"sk-local-[A-Za-z0-9]{8,}"),
    ("github-token", rb"gh[opsu]_[A-Za-z0-9]{20,}"),
]


def build_patterns(terms):
    pats = [(n, re.compile(p)) for n, p in STATIC]
    priv = [("private:user", terms["user"]), ("private:account-id", terms["account"]),
            ("private:email", terms["email"]), ("private:sso-profile", terms["profile"])]
    priv += [(f"private:word{i + 1}", w) for i, w in enumerate(terms["words"])]
    for name, val in priv:
        pats.append((name, re.compile(re.escape(val.encode("utf-8")), re.IGNORECASE)))
    allow = re.compile(b"|".join(re.escape(a.encode("utf-8")) for a in scrub.allowed(terms)), re.IGNORECASE)
    pats.insert(0, ("", allow))
    return pats


def scan_bytes(data, pats):
    """Hits per pattern name. A leading ("", rx) entry is an allowlist, blanked out before matching."""
    hits = {}
    if pats and pats[0][0] == "":
        data = pats[0][1].sub(b" ", data)
        pats = pats[1:]
    for name, rx in pats:
        n = len(rx.findall(data))
        if n:
            hits[name] = n
    return hits


def report(label, hits):
    for name, n in sorted(hits.items()):
        print(f"{label}: {name} x{n}")


def iter_paths(paths):
    for p in map(Path, paths):
        if p.is_dir():
            for f in sorted(p.rglob("*")):
                if f.is_file() and not f.is_symlink():
                    yield f
        elif p.is_file():
            yield p
        else:
            print(f"secret-scan: missing {p}", file=sys.stderr)
            sys.exit(2)


def main(argv):
    if not argv or argv[0] not in ("--git", "--paths", "--zip"):
        print(__doc__.strip(), file=sys.stderr)
        return 2
    pats = build_patterns(scrub.load_terms())
    mode, args = argv[0], argv[1:]
    found = 0
    scanned = 0
    if mode == "--git":
        if subprocess.run(["git", "diff", "--quiet"]).returncode != 0:
            print("secret-scan: unstaged edits present; stage or revert them first", file=sys.stderr)
            return 2
        files = subprocess.run(["git", "ls-files", "-z"], capture_output=True, check=True).stdout.split(b"\0")
        for f in filter(None, files):
            p = Path(f.decode())
            if not p.is_file():
                continue
            scanned += 1
            hits = scan_bytes(p.read_bytes(), pats)
            if hits:
                found += 1
                report(str(p), hits)
    elif mode == "--paths":
        for p in iter_paths(args):
            scanned += 1
            hits = scan_bytes(p.read_bytes(), pats)
            if hits:
                found += 1
                report(str(p), hits)
    else:
        for z in args:
            with zipfile.ZipFile(z) as zf:
                for info in zf.infolist():
                    if info.is_dir():
                        continue
                    scanned += 1
                    with zf.open(info) as fh:
                        hits = scan_bytes(fh.read(), pats)
                    if hits:
                        found += 1
                        report(f"{z}!{info.filename}", hits)
            # also check member names
            hits = scan_bytes("\n".join(zipfile.ZipFile(z).namelist()).encode(), pats)
            if hits:
                found += 1
                report(f"{z} (member names)", hits)
    print(f"secret-scan: {scanned} files scanned, {found} with hits", file=sys.stderr)
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
