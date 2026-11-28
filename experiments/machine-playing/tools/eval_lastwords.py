import json, os, pathlib, sys
# Print the last few assistant text messages of an eval run's transcript.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "lib"))
import mapenv  # noqa: E402
mapenv.load()
base = pathlib.Path(os.environ["MP_RUNS"]) / "eval"
for run in sys.argv[1:]:
    print("=====", run)
    texts = []
    for line in open(base / run / "session.jsonl"):
        try:
            row = json.loads(line)
        except ValueError:
            continue
        msg = row.get("message") or {}
        if row.get("type") == "assistant" and isinstance(msg.get("content"), list):
            for c in msg["content"]:
                if c.get("type") == "text" and c["text"].strip():
                    texts.append(c["text"].strip().replace("\n", " "))
    for t in texts[-4:]:
        print("-", t[:400])
