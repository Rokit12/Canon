"""python -m canon.headless [--runs N]

One run prints the scoreboard. With --runs N (N > 1) it repeats the whole timeline N times from a clean
reset and prints each measure's mean, min and max, so live results are not a single sample.
Results go to docs/live/canon-runs-<date>.json.
"""
import argparse
import datetime as dt
import json
import statistics
import time as _time
from pathlib import Path

from .app import build

STEPS = ("codify", "session_claude", "session_cursor", "baseline", "review_pr")


def one(app) -> dict:
    app.reset(); app.tracer.reset()
    for s in STEPS:
        if s == "session_cursor" and app.meko.mode == "cloud":
            _time.sleep(15)  # hosted Meko's search index lag: let the last learnings become searchable
        out = app.run(s)
        print(s, out if out else "ok", flush=True)
    return {m["label"]: m["values"] for m in app.metrics() if "label" in m}


def aggregate(runs: list[dict]) -> dict:
    out = {}
    for label in runs[0]:
        out[label] = {}
        for col in runs[0][label]:
            xs = [r[label][col] for r in runs if isinstance(r.get(label, {}).get(col), (int, float))]
            if xs:
                out[label][col] = {"mean": round(statistics.mean(xs), 3), "min": min(xs), "max": max(xs), "n": len(xs)}
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=1)
    a = ap.parse_args()
    app = build()
    print("meko:", app.meko.mode, "| llm:", app.llm.label)
    runs = []
    for i in range(a.runs):
        if a.runs > 1:
            print(f"=== run {i + 1}/{a.runs}", flush=True)
        runs.append(one(app))
    if a.runs == 1:
        print(json.dumps(runs[0], indent=1))
    else:
        agg = aggregate(runs)
        for label, cols in agg.items():
            print(label, " | ".join(f"{c}: {v['mean']} ({v['min']}–{v['max']})" for c, v in cols.items()))
        out = Path("docs/live") / f"canon-runs-{dt.date.today()}-{app.meko.mode}.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps({"meko": app.meko.mode, "llm": app.llm.label, "runs": runs, "aggregate": agg}, indent=1))
        print("wrote", out)
