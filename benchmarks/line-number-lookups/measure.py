"""Run in a fresh Python process for each checkout; see README.md."""

import argparse
import contextlib
import cProfile
import hashlib
import io
import json
import pstats
import random
import re
import statistics
import sys
import time
import tracemalloc
from pathlib import Path

arg = argparse.ArgumentParser()
arg.add_argument("checkout", type=Path)
arg.add_argument("--profile", action="store_true")
arg.add_argument("--memory", action="store_true")
args = arg.parse_args()
source = args.checkout.resolve()
sys.path.insert(0, str(source))

import pyparsing as pp

assert Path(pp.__file__).resolve().parent.parent == source
with contextlib.redirect_stdout(io.StringIO()):
    from examples.lineno_example import create_token_object, data

annotated = pp.Regex(r"\S+").set_parse_action(create_token_object)[1, ...]
plain = pp.Regex(r"\S+")[1, ...]
text = (source / "CHANGES").read_text(encoding="utf-8").expandtabs()[:65536]
offsets = [m.start() for m in re.finditer(r"\S+", text)]
spaced = "Hello,\n" * 20000
cycle65 = [1024 * (i + 1) + 1 for i in range(65)] * 2
cycle128 = [1024 * (i + 1) + 1 for i in range(128)] * 2
clusters = [1024 * i + j for i in range(1, 65) for j in (1, 10)] * 2
documents = [str(i) + "Hello,\n" * 410 for i in range(65)] * 2
random_offsets = random.Random(42).sample(offsets, 256)
# Except for documents, all positions in one batch share an input.
checks = {
    "parse": (lambda: annotated.parse_string(text, parse_all=True), 1),
    "short": (lambda: annotated.parse_string(data, parse_all=True), 100),
    "plain": (lambda: plain.parse_string(text, parse_all=True), 1),
    "random": (lambda: [pp.lineno(i, text) for i in random_offsets], 3),
    "sparse": (lambda: [pp.lineno(i, text) for i in range(17, len(text), 1024)], 8),
    "repeat65": (lambda: [pp.lineno(i, spaced) for i in cycle65], 3),
    "repeat128": (lambda: [pp.lineno(i, spaced) for i in cycle128], 3),
    "keywords": (lambda: [pp.lineno(loc=i, strg=spaced) for i in cycle128], 3),
    "clusters": (lambda: [pp.lineno(i, spaced) for i in clusters], 3),
    "documents": (lambda: [pp.lineno(2050, s) for s in documents], 10),
    "near_end": (lambda: pp.lineno(len(text) - 1, text), 100),
    "same": (lambda: [pp.lineno(10250, text) for _ in range(4096)], 10),
}


def clear():
    pp.lineno.cache_clear()
    pp.col.cache_clear()
    pp.line.cache_clear()


def run(name):
    func, _ = checks[name]
    clear()
    answer = func()
    if name in {"parse", "short"}:
        return [
            (t.locn, t.token_string, t.source_line, t.line_no, t.col) for t in answer
        ]
    if name == "plain":
        return list(answer)
    return answer


if args.profile:
    clear()
    profile = cProfile.Profile()
    profile.runcall(checks["parse"][0])
    pstats.Stats(profile).strip_dirs().sort_stats("tottime").print_stats(12)
    print(pp.lineno.cache_info(), len(text), len(offsets))
elif args.memory:
    for case in checks:
        run(case)
        clear()
        tracemalloc.start()
        checks[case][0]()
        print(case, tracemalloc.get_traced_memory())
        tracemalloc.stop()
else:
    results = {}
    for case, (func, repeats) in checks.items():
        expected = run(case)
        digest = hashlib.sha256(json.dumps(expected).encode()).hexdigest()
        # Warm once more before timing. Exclude cache clearing and result checks.
        run(case)
        samples = []
        for _ in range(repeats):
            clear()
            start = time.perf_counter_ns()
            func()
            samples.append(time.perf_counter_ns() - start)
        results[case] = [statistics.median(samples) / 1e6, digest]
    print(json.dumps(results))
