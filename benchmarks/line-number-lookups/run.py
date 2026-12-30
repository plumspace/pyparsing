"""Compare source checkouts in fresh processes with alternating order."""

import argparse
import csv
import json
import platform
import statistics
import subprocess
import sys
from pathlib import Path

p = argparse.ArgumentParser()
p.add_argument("base", type=Path)
p.add_argument("patch", type=Path)
p.add_argument("results", type=Path)
p.add_argument("--rounds", type=int, default=20)
args = p.parse_args()
root = Path(__file__).resolve().parent
print(platform.python_implementation(), platform.python_version(), platform.machine())
samples = {"base": {}, "patch": {}}
digests = {}
with args.results.open("x", newline="") as dst:
    w = csv.writer(dst, lineterminator="\n")
    w.writerow(["pair", "position", "build", "workload", "ms", "output_sha256"])
    for pair in range(args.rounds):
        items = [("base", args.base), ("patch", args.patch)]
        if pair % 2:
            items.reverse()
        for position, (name, checkout) in enumerate(items, 1):
            data = subprocess.check_output(
                [sys.executable, "-I", "-B", str(root / "measure.py"), str(checkout)]
            )
            for case, (ms, digest) in json.loads(data).items():
                if digests.setdefault(case, digest) != digest:
                    raise ValueError(f"Output changed in {case}")
                samples[name].setdefault(case, []).append(ms)
                w.writerow([pair + 1, position, name, case, ms, digest])
            dst.flush()
median = statistics.median
for case in samples["base"]:
    before, after = (samples[name][case] for name in ("base", "patch"))
    b, a = median(before), median(after)
    mad_b = median(abs(x - b) for x in before)
    mad_a = median(abs(x - a) for x in after)
    print(
        f"{case} {b:.6f} ({mad_b:.6f}) -> {a:.6f} ({mad_a:.6f}) ms"
        f" {100 * (a/b - 1):+.1f}%"
        f"  faster pairs {sum(v < u for u, v in zip(before, after))}/{args.rounds}"
    )
