"""python -m canon.headless"""
import json

import time as _time

from .app import build

if __name__ == "__main__":
    app = build()
    print("meko:", app.meko.mode, "| llm:", app.llm.label)
    app.reset(); app.tracer.reset()
    for s in ("codify", "session_claude", "session_cursor", "baseline", "review_pr"):
        if s == "session_cursor" and app.meko.mode == "cloud":
            _time.sleep(15)  # hosted Meko's search index lag: let the last learnings become searchable
        out = app.run(s)
        print(s, out if out else "ok", flush=True)
    print(json.dumps({m["label"]: m["values"] for m in app.metrics() if "label" in m}, indent=1))
