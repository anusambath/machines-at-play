"""Can the SSO role call non-Claude models through the standard Bedrock Converse API (SigV4)?
Tries a one-word prompt and a tool-use prompt per model; prints only short results."""
import os, sys, time
from pathlib import Path
import boto3
sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "lib"))
import mapenv  # noqa: E402
mapenv.load()
s = boto3.Session(profile_name=os.environ["MAP_BEDROCK_PROFILE"], region_name=os.environ["MAP_AWS_REGION"])
c = s.client("bedrock-runtime")
tool = {"toolSpec": {"name": "observe", "description": "Look at the world.",
                     "inputSchema": {"json": {"type": "object", "properties": {"what": {"type": "string"}}, "required": ["what"]}}}}
for m in sys.argv[1:]:
    t = time.time()
    try:
        r = c.converse(modelId=m, messages=[{"role": "user", "content": [{"text": "Reply with the single word: ready"}]}],
                       inferenceConfig={"maxTokens": 50})
        txt = "".join(b.get("text", "") for b in r["output"]["message"]["content"])
        print(f"{m}: OK text={txt.strip()[:40]!r} ({time.time()-t:.1f}s)")
        r = c.converse(modelId=m, messages=[{"role": "user", "content": [{"text": "Use the observe tool to look at the island."}]}],
                       toolConfig={"tools": [tool]}, inferenceConfig={"maxTokens": 200})
        kinds = [list(b.keys())[0] for b in r["output"]["message"]["content"]]
        print(f"   tool test: stop={r['stopReason']} blocks={kinds}")
    except Exception as e:  # noqa: BLE001
        print(f"{m}: FAIL {type(e).__name__}: {str(e)[:220]}")
