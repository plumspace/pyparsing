"""Execute from a pyparsing checkout, driven over stdin by run.py."""

import cProfile
import gc
import hashlib
import json
import platform
import pstats
import sys
from pathlib import Path
from time import perf_counter_ns

import pyparsing as pp

assert Path(pp.__file__).resolve() == Path("pyparsing/__init__.py").resolve()
from examples.select_parser import select_stmt


def inputs():
    lines = Path("CHANGES").read_text(encoding="utf-8").splitlines()
    sentences = [s.strip() for s in lines if 50 <= len(s.strip()) <= 88][:64]
    assert len(sentences) == 64
    text = "\n".join(sentences)
    plain = " ".join(sentences).replace("\\", "/").replace('"', "'")
    qs = pp.QuotedString('"', esc_char="\\")
    row = pp.DelimitedList(qs)
    sql_row = pp.DelimitedList(pp.QuotedString("'", esc_quote="''"))
    field = pp.Suppress("message=") + pp.QuotedString(
        "[[", end_quote_char="]]", multiline=True
    )
    raw = pp.QuotedString('"', esc_char="\\", unquote_results=False)
    data = {}

    def parse(name, n, expr, src):
        data[name] = (n, len(src), lambda: expr.parse_string(src, parse_all=True))

    parse("short", 700, qs, '"ok"')
    parse("line", 350, qs, json.dumps(plain[:96]))
    parse("message", 35, field, "message=[[" + text + "]]")
    parse("plain_block", 35, field, "message=[[" + text.replace("\\", "/") + "]]")
    parse("list", 17, row, ", ".join(map(json.dumps, sentences)))
    parse(
        "sql_values",
        17,
        sql_row,
        ", ".join("'" + x.replace("'", "''") + "'" for x in sentences),
    )
    parse("doubled", 25, sql_row, ", ".join(["'O''Malley'"] * 64))
    parse("escaped", 25, row, ", ".join([r'"a\tb\\c\n"'] * 64))
    parse("escaped_line", 260, qs, json.dumps(plain[:95] + "\n"))
    parse("raw", 350, raw, json.dumps(plain[:96]))
    parse("sql_short", 3, select_stmt, "select * from records where label='yes'")
    parse(
        "sql_message",
        3,
        select_stmt,
        "select * from records where message='" + plain.replace("'", "''") + "'",
    )
    parse(
        "sql_block",
        3,
        select_stmt,
        "select * from records where message='" + plain.replace("'", " ") + "'",
    )
    data["construct"] = (600, 0, lambda: pp.QuotedString('"', esc_char="\\").pattern)
    return data


def mode(name):
    if name in ("sql_short", "sql_message", "sql_block"):
        pp.ParserElement.enable_packrat()
    else:
        pp.ParserElement.disable_memoization()


def fingerprint(name, action):
    mode(name)
    result = action()
    if isinstance(result, pp.ParseResults):
        result = result.as_list()
    return hashlib.sha256(json.dumps(result).encode("utf-8")).hexdigest()


def measure(n, action):
    gc.collect()
    gc.disable()
    try:
        start = perf_counter_ns()
        for _ in range(n):
            action()
        return (perf_counter_ns() - start) / n / 1e6
    finally:
        gc.enable()


def profile(name, action):
    mode(name)
    action()
    p = cProfile.Profile()
    p.enable()
    for _ in range(10):
        action()
    p.disable()
    data = pstats.Stats(p)
    return [
        {
            "file": Path(path).name,
            "line": line,
            "function": fn,
            "calls": stats[1],
            "self_ms": round(stats[2] * 1000, 4),
        }
        for (path, line, fn), stats in sorted(
            data.stats.items(), key=lambda i: -i[1][2]
        )[:12]
    ]


def main():
    cases = inputs()
    if "memory" in sys.argv:
        from statistics import median
        import tracemalloc

        report = {}
        for name, (_, _, action) in cases.items():
            mode(name)
            action()
            peaks = []
            for _ in range(7):
                gc.collect()
                tracemalloc.start()
                result = action()
                peaks.append(tracemalloc.get_traced_memory()[1])
                tracemalloc.stop()
                del result
            report[name] = {"peak_bytes": peaks, "median": median(peaks)}
        print(json.dumps(report, indent=2))
        return
    if "profile" in sys.argv:
        print(
            json.dumps(
                {
                    k: profile(k, cases[k][2])
                    for k in ("list", "plain_block", "message", "escaped")
                },
                indent=2,
            )
        )
        return
    meta = {
        "python": platform.python_version(),
        "pyparsing": pp.__version__,
        "os": platform.system(),
        "pointer_bits": 64 if sys.maxsize > 2**32 else 32,
        "calls": {k: v[0] for k, v in cases.items()},
        "characters": {k: v[1] for k, v in cases.items()},
        "outputs": {k: fingerprint(k, action) for k, (_, _, action) in cases.items()},
    }
    print(json.dumps(meta), flush=True)
    for line in sys.stdin:
        name = line.strip()
        mode(name)
        n, _, action = cases[name]
        print(measure(n, action), flush=True)


if __name__ == "__main__":
    main()
