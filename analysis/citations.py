"""Find where a quoted phrase lives in a committed file, for the report's source links.

    resolve(repo, relpath, needle) -> {"line", "stamp", "url", "label"}

The match is the first line of repo/relpath that contains needle, ignoring case, treating straight
and curly quotes as equal and collapsing runs of whitespace. LookupError if nothing matches.
The stamp depends on the file kind:
    chat_*.md       mm:ss of the chat line (time from recording start)
    think_*.md      'min M.M' from the nearest preceding '### MMM.M min' or '> SAID (m.m)'
                    (minutes from the agent's transcript start)
    narrative_*.md  'HH:MM:SS UTC' from the nearest preceding '[HH:MM:SS]'
    anything else   'line N'
Stdlib only, so the tests can import it without a .env.
"""
import re
from pathlib import Path

GITHUB = "https://github.com/anusambath/machines-at-play/blob/main/"
QUOTES = str.maketrans({"\u2018": "'", "\u2019": "'", "\u201a": "'", "\u201b": "'", "\u2032": "'",
                        "\u201c": '"', "\u201d": '"', "\u201e": '"', "\u201f": '"', "\u2033": '"'})
CHAT = re.compile(r"^- (\d\d:\d\d) \*\*")
THINK = re.compile(r"^(?:### (\d+\.\d) min|> SAID \((\d+\.\d)\):)")
NARRATIVE = re.compile(r"^\[(\d\d:\d\d:\d\d)\]")


def norm(s):
    return re.sub(r"\s+", " ", s.translate(QUOTES)).strip().lower()


def _stamp(name, lines, i):
    """Stamp for the match on lines[i] (0-based), from that line or the nearest one above it."""
    for prefix, rx, fmt in (("chat_", CHAT, lambda m: m.group(1)),
                            ("think_", THINK, lambda m: f"min {float(m.group(1) or m.group(2)):.1f}"),
                            ("narrative_", NARRATIVE, lambda m: f"{m.group(1)} UTC")):
        if name.startswith(prefix) and name.endswith(".md"):
            for j in range(i, -1, -1):
                m = rx.match(lines[j])
                if m:
                    return fmt(m)
            break
    return f"line {i + 1}"


def resolve(repo, relpath, needle):
    relpath = relpath.strip().lstrip("/")
    want = norm(needle)
    if not want:
        raise LookupError(f"{relpath}: empty needle")
    path = Path(repo) / relpath
    if not path.is_file():
        raise LookupError(f"{relpath}: no such file")
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    for i, line in enumerate(lines):
        if want in norm(line):
            name = path.name
            stamp = _stamp(name, lines, i)
            return {"line": i + 1, "stamp": stamp, "url": f"{GITHUB}{relpath}?plain=1#L{i + 1}",
                    "label": f"{name} \u00b7 {stamp}"}
    raise LookupError(f"{relpath}: not found: {needle!r}")
