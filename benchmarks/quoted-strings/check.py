"""Emit a digest of returned positions, tokens and errors from a local checkout."""

from collections import Counter
from itertools import product
from pathlib import Path
import hashlib
import json
import random

import pyparsing as pp

assert Path(pp.__file__).resolve() == Path("pyparsing/__init__.py").resolve()


class Custom(pp.QuotedString):
    ws_map = {**pp.QuotedString.ws_map, "~n": "\n", "$t": "\t"}


def inputs(left, right, esc_quote, rng):
    atoms = [
        "a",
        " ",
        "한글",
        "réel",
        "📖",
        "\n",
        "\r",
        "~n",
        "$t",
        "!!",
        r"\t",
        r"\n",
        r"\r",
        r"\f",
        r"\101",
        r"\x20",
        r"\u2665",
        r"\0",
        r"\\",
        "!n",
        "!€",
        "\\",
        esc_quote,
        right[0],
        left,
        "1",
        "x",
        "?",
    ]
    for value in ["", "hello", "문장" * 100, "a\nb", *atoms]:
        yield left + value + right
    for _ in range(42):
        yield left + "".join(rng.choices(atoms, k=rng.randrange(1, 16))) + right
    yield left + "no closing delimiter"
    yield "ordinary text"


def main():
    totals = Counter()
    digest = hashlib.sha256()
    rng = random.Random(117)
    delimiters = [
        ("'", "'", "''"),
        ('"', '"', '""'),
        ("[[", "]]", "]]]]"),
        ("«", "»", "!!"),
        ("<", ">", "&gt;"),
        ("{", "}", "}}"),
    ]
    options = list(product((False, True), repeat=4))
    for cls, (left, right, esc_quote), esc_char in product(
        (pp.QuotedString, Custom), delimiters, (None, "\\", "!", "§")
    ):
        strings = list(inputs(left, right, esc_quote, rng))
        for ws, unquote, multiline, double in options:
            q = cls(
                left,
                end_quote_char=right,
                esc_char=esc_char,
                esc_quote=esc_quote if double else None,
                multiline=multiline,
                convert_whitespace_escapes=ws,
                unquote_results=unquote,
            )
            for s in strings:
                try:
                    end, value = q.parseImpl("prefix " + s + " tail", 7)
                except pp.ParseException as err:
                    row = ("failure", err.loc, err.msg)
                else:
                    row = ("match", end, value)
                totals[row[0]] += 1
                digest.update(json.dumps(row, ensure_ascii=True).encode("ascii"))
                digest.update(b"\n")
    print(
        json.dumps(
            dict(counts=totals, total=sum(totals.values()), sha256=digest.hexdigest()),
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
