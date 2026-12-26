"""Summarize the four paired runs of one Python release."""

from pathlib import Path
from statistics import median
import json
import sys

root = Path(__file__).resolve().parent / sys.argv[1]
runs = [
    json.loads((root / name).read_text(encoding="utf-8-sig"))
    for name in [
        "forward.json",
        "reverse.json",
        "repeat-reverse.json",
        "repeat-forward.json",
    ]
]
assert all(r["environment"] == runs[0]["environment"] for r in runs)


def report(xs):
    m = median(xs)
    return f"{m:.5f} ± {median(abs(t-m) for t in xs):.5f}"


print(
    "| Workload | Original ms | Patch ms | Time change | Faster pairs | Individual runs |"
)
print("| --- | ---: | ---: | ---: | ---: | ---: |")
for k in runs[0]["ms"]:
    rows = [r["ms"][k] for r in runs]
    a, b = ([v for row in rows for v in row[version]] for version in ("base", "patch"))
    changes = ", ".join(
        f'{(median(row["patch"])/median(row["base"])-1)*100:+.1f}%' for row in rows
    )
    change = (median(b) / median(a) - 1) * 100
    wins = sum(x > y for x, y in zip(a, b, strict=True))
    print(
        f"| {k} | {report(a)} | {report(b)} | {change:+.1f}% | {wins}/{len(a)} | {changes} |"
    )
