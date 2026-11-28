import json, os, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "lib"))
import mapenv  # noqa: E402
mapenv.load()
p = pathlib.Path(os.environ["MP_RUNS"]) / "eval" / "results.json"
for r in json.load(open(p)):
    d = json.dumps(r["detail"])
    print(f'{r["agent"]:5} {r["condition"]:7} t{r["task"]} score={r["score"]:<6} {d[:600]}')
