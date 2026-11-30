"""Two designs of every realistic fibre class (seed 21) -> data/realistic_smoke/specs.jsonl."""
import collections
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "dataset"))
import sampler  # noqa: E402
from realistic import FAMILIES  # noqa: E402

out = ROOT / "data" / "realistic_smoke" / "specs.jsonl"
out.parent.mkdir(parents=True, exist_ok=True)
count, picked, i = collections.Counter(), [], 0
while len(picked) < 2 * len(FAMILIES):
    d = sampler.sample(21, i)
    if count[d["family"]] < 2:
        count[d["family"]] += 1
        picked.append(d)
    i += 1
out.write_text("".join(json.dumps(d) + "\n" for d in picked))
print(f"{len(picked)} designs -> {out}")
