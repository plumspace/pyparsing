"""Check line numbers against the original prefix definition in one checkout."""
import random
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

root = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(root))

from pyparsing import lineno

rng = random.Random(127)
docs = [
    "",
    "\n",
    "a\r\nb\n" * 900,
    ("a" * 1023 + "\n\n") * 5,
    "🐝\n한글\r\n" * 1200,
    "\n" * 4096,
    "x" * 65536,
    "".join(rng.choices("abc\n\t", k=5000)),
]
offsets = [
    -10**30,
    -1024,
    -1,
    0,
    1,
    10**30,
    *(1024 * i + j for i in range(1, 6) for j in range(-6, 7)),
    *(rng.randrange(1024, 5120) for _ in range(500)),
]
cases = [(loc, text) for loc in offsets for text in docs]
cases.extend((len(text) + i, text) for text in docs for i in (-1, 0, 1))


def check(pair):
    pos, s = pair
    expected = 1 + s.count("\n", 0, pos)
    if lineno(pos, s) != expected:
        raise AssertionError((pos, len(s), expected))


for case in cases:
    check(case)
rng.shuffle(cases)
lineno.cache_clear()
with ThreadPoolExecutor(max_workers=4) as pool:
    list(pool.map(check, cases))
print(f"{len(cases)} checks in order and {len(cases)} shuffled across four threads")

text = "Hello,\n" * 20000
for n in (65, 128):
    positions = [1024 * (i + 1) + 1 for i in range(n)]
    lineno.cache_clear()
    for loc in positions * 2:
        check((loc, text))
    print(n, lineno.cache_info())
