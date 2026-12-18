"""Read-only job monitor. No annotations, prompts or reasoning traces are read."""
from collections import Counter
from pathlib import Path
from datetime import datetime, timezone
import json, sys

base = Path(__file__).resolve().parent
out = base / (sys.argv[1] if len(sys.argv) > 1 else "run_smoke")
data = json.loads((out/"manifest.json").read_text())
results = [json.loads(p.read_text()) for p in sorted((out/"samples").glob("*/terminal.json"))]
results.sort(key=lambda r:r["ended_at_utc"])
stages = [a for r in results for a in r["actual_completion_attempts"]]
print(datetime.now(timezone.utc).isoformat(), len(results), "/", len(data["samples"]), "terminal")
print(dict(Counter(r["status"] for r in results)))
print("generations",len(stages),"finish",dict(Counter(a.get("finish_reason") for a in stages)),
      "active minutes",round(sum(r["elapsed_seconds"] for r in results)/60,1))
if results:
    print("last",results[-1]["sample_id"],results[-1]["status"],results[-1]["ended_at_utc"])
for d in (out/"samples").glob("*"):
    if not (d/"terminal.json").is_file():
        print("working on",d.name,[p.parent.name for p in d.glob("*/attempt.json")])
