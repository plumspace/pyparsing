# How much does unquoting cost?

A quoted value goes through a regular expression to find its end. On pyparsing master the decoder then reads even ordinary text one character at a time. In ten parses of a 64-field list, the unquoting generator alone accounts for 47,320 calls in [the profile](py311/profile-base.json). [The patch](https://github.com/plumspace/pyparsing/commit/cfdb095b7307e2a29f83d66721e8dbd6e9c0c245) returns the slice immediately when no escape markers can occur. It keeps the original scanner and replacement order for everything else.

These are local results against [master at 0c614e2](https://github.com/pyparsing/pyparsing/commit/0c614e2d8a1d0d15e7b88b577dc71d0280210b0e). The 64-field list took 57.3% less time on CPython 3.11.9 and 58.2% less on 3.14.6. In [the repository's SELECT parser](https://github.com/pyparsing/pyparsing/blob/0c614e2d8a1d0d15e7b88b577dc71d0280210b0e/examples/select_parser.py), the long plain literal took 31.9% and 39.2% less time respectively. Both results depend on the mix of plain and escaped text.

## What changes the result?

* `list` uses the first 64 stripped lines of 50–88 characters from the checked-out CHANGES file, individually JSON-quoted and parsed with a DelimitedList of QuotedString elements. `sql_values` uses the same lines with SQL quoting. Neither case runs a whole SQL parser.
* `message` joins those lines inside a multiline field. `plain_block` changes the backslashes in the field to forward slashes. Both are 4,743 characters including the field name and delimiters. The plain case benefits the most. The original field still needs the scanner and the medians increased by 3.6% and 3.4%.
* `sql_short`, `sql_message` and `sql_block` parse complete SELECT statements with the example's packrat setting. The latter two use a long literal with doubled quotes or no escapes, respectively. No consistent improvement for the short query or for SQL containing escaped quotes.
* `short` and `line` contain two and 96 ordinary characters. `raw` keeps its quotes. `escaped_line` ends in an escaped newline. `doubled` and `escaped` are 64 small fields that all need decoding. The extra check can cost time on those inputs. `construct` times creating a parser with a warm regex cache.

## Measurement

Windows x64, AMD Ryzen 5 7600, pyparsing 3.3.5a1. Each Python release has its own results. Separate workers import the local source, verify the same results and alternate the order in every pair. Each workload gets two warmup pairs per run. The reverse runs also reverse workload order. Two runs used logical CPU 4 with 16 pairs each and two used CPU 10 with 24 pairs each. Each sample divides elapsed wall time by the call count in the JSON. All parses use `parse_all=True`. Construction and data generation are outside the timer apart from the construction control. Cyclic GC is collected before each batch and disabled during it. All measured samples are included.

Tables show the median and median absolute deviation in milliseconds per call across 80 pairs for each Python release. The time change compares pooled medians. A negative value means less elapsed time. The last column reports the four runs separately in file order. Controls and single runs can vary, especially the full SQL grammar. These timings exclude the independent profiles and memory checks.

## CPython 3.11.9

| Workload | Original ms | Patch ms | Time change | Faster pairs | Individual runs |
| --- | ---: | ---: | ---: | ---: | ---: |
| short | 0.01268 ± 0.00043 | 0.01207 ± 0.00039 | -4.8% | 63/80 | -0.9%, -4.2%, -4.9%, -6.3% |
| line | 0.03208 ± 0.00038 | 0.01428 ± 0.00025 | -55.5% | 80/80 | -58.2%, -55.5%, -55.7%, -54.8% |
| message | 0.93685 ± 0.04724 | 0.97066 ± 0.08264 | +3.6% | 48/80 | -8.6%, -1.3%, -6.3%, +12.4% |
| plain_block | 0.92547 ± 0.03411 | 0.08666 ± 0.00628 | -90.6% | 80/80 | -92.3%, -90.6%, -91.2%, -86.8% |
| list | 1.36267 ± 0.01366 | 0.58124 ± 0.01033 | -57.3% | 79/80 | -45.1%, -57.6%, -57.8%, -57.1% |
| sql_values | 1.32644 ± 0.01565 | 0.57015 ± 0.00806 | -57.0% | 80/80 | -56.7%, -56.6%, -57.6%, -56.5% |
| doubled | 0.50389 ± 0.00916 | 0.51346 ± 0.00710 | +1.9% | 22/80 | -6.7%, +2.3%, +1.4%, +2.1% |
| escaped | 0.46279 ± 0.00914 | 0.47114 ± 0.00939 | +1.8% | 17/80 | +8.1%, +2.0%, +2.2%, +1.2% |
| escaped_line | 0.03260 ± 0.00061 | 0.03266 ± 0.00059 | +0.2% | 41/80 | -0.6%, +0.6%, -0.8%, +1.3% |
| raw | 0.01361 ± 0.00020 | 0.01359 ± 0.00028 | -0.2% | 47/80 | -2.1%, -1.2%, -0.8%, -0.2% |
| sql_short | 8.79072 ± 0.21460 | 8.69152 ± 0.41622 | -1.1% | 48/80 | +31.2%, -1.5%, -4.4%, -0.7% |
| sql_message | 13.78948 ± 0.57007 | 13.46930 ± 0.36188 | -2.3% | 45/80 | -5.4%, +6.9%, -6.0%, +2.8% |
| sql_block | 14.20638 ± 1.01065 | 9.67112 ± 0.67090 | -31.9% | 79/80 | -36.9%, -34.1%, -36.7%, -28.5% |
| construct | 0.00563 ± 0.00004 | 0.00565 ± 0.00007 | +0.5% | 35/80 | +7.8%, -0.6%, +0.6%, -0.1% |

## CPython 3.14.6

| Workload | Original ms | Patch ms | Time change | Faster pairs | Individual runs |
| --- | ---: | ---: | ---: | ---: | ---: |
| short | 0.01362 ± 0.00027 | 0.01294 ± 0.00022 | -5.0% | 68/80 | -4.7%, -4.6%, -6.7%, -2.8% |
| line | 0.03561 ± 0.00083 | 0.01548 ± 0.00028 | -56.5% | 80/80 | -56.0%, -54.1%, -57.4%, -55.9% |
| message | 0.99698 ± 0.01680 | 1.03134 ± 0.04063 | +3.4% | 13/80 | +12.9%, +2.0%, +6.7%, +0.1% |
| plain_block | 1.04178 ± 0.04090 | 0.09756 ± 0.00781 | -90.6% | 80/80 | -84.2%, -91.2%, -91.4%, -90.3% |
| list | 1.51227 ± 0.02899 | 0.63168 ± 0.01181 | -58.2% | 80/80 | -57.6%, -57.2%, -59.2%, -58.2% |
| sql_values | 1.48517 ± 0.02770 | 0.62540 ± 0.01352 | -57.9% | 80/80 | -57.6%, -57.5%, -58.4%, -57.5% |
| doubled | 0.57029 ± 0.02286 | 0.57886 ± 0.02741 | +1.5% | 32/80 | -1.2%, +1.9%, +2.2%, +0.6% |
| escaped | 0.52339 ± 0.02362 | 0.52783 ± 0.02225 | +0.8% | 30/80 | -5.3%, -16.1%, -0.2%, +1.0% |
| escaped_line | 0.03578 ± 0.00080 | 0.03655 ± 0.00126 | +2.2% | 17/80 | +1.5%, +4.2%, +2.4%, +0.8% |
| raw | 0.01466 ± 0.00036 | 0.01463 ± 0.00025 | -0.2% | 35/80 | -2.5%, +1.1%, -3.1%, +2.3% |
| sql_short | 7.40965 ± 1.28715 | 7.76840 ± 1.06527 | +4.8% | 40/80 | -5.6%, +0.6%, +5.4%, -0.6% |
| sql_message | 12.64900 ± 1.18543 | 12.53292 ± 1.09320 | -0.9% | 42/80 | -2.6%, -1.2%, -1.1%, +3.9% |
| sql_block | 12.76050 ± 0.92862 | 7.76273 ± 0.71992 | -39.2% | 80/80 | -39.5%, -39.6%, -39.5%, -37.7% |
| construct | 0.00599 ± 0.00008 | 0.00608 ± 0.00009 | +1.5% | 32/80 | +1.0%, -7.0%, +2.7%, -0.9% |

## Correctness and allocation checks

* `pytest tests examples/tiny/tests` with CPython 3.11.9, pytest 9.2.0, Matplotlib 3.11.2, railroad-diagrams 3.0.1 and Jinja2 3.1.6 passed on both versions. Base had 2,680 tests and 3,162 subtests. Patch had 2,686 tests and 3,198 subtests.
* [check.py](check.py) compares by digest. The same [expected result](expected.json) was obtained for each checkout on each interpreter. The 58,368 records include 49,864 matched values with end positions and 8,504 parse errors with locations and messages. Inputs cover Unicode, different delimiters and escape characters, a custom whitespace map, multiline mode, conversion settings and unquoting on/off. Matching the current implementation does not establish that its existing escape semantics are ideal.
* [Peak traced allocations on 3.11](py311/memory-base.json) versus [the patch](py311/memory-patch.json) are medians of seven calls after warmup. The 64-field list went from 30,026 to 27,316 bytes. The plain multiline field stayed near 575 kB because matching the initial expression still costs memory. These are Python allocations, not process memory.

## Reproduce

This directory is on a separate branch so the scripts and raw samples stay out of the upstream change. From the root of a checkout of this evidence branch, run the following with Python 3.11 or 3.14 on PATH. The scripts use the standard library and the local source. Omit `--cpu` or choose available indices if needed.

```sh
bench="$PWD/benchmarks/quoted-strings"
git worktree add --detach ../qs-base 0c614e2d8a1d0d15e7b88b577dc71d0280210b0e
git worktree add --detach ../qs-patch cfdb095b7307e2a29f83d66721e8dbd6e9c0c245
mkdir -p "$bench/local"
python "$bench/run.py" ../qs-base ../qs-patch "$bench/local/forward.json" --rounds 16 --cpu 4
python "$bench/run.py" ../qs-base ../qs-patch "$bench/local/reverse.json" --rounds 16 --cpu 4 --reverse
python "$bench/run.py" ../qs-base ../qs-patch "$bench/local/repeat-reverse.json" --rounds 24 --cpu 10 --reverse
python "$bench/run.py" ../qs-base ../qs-patch "$bench/local/repeat-forward.json" --rounds 24 --cpu 10
python "$bench/summary.py" local
for tree in ../qs-base ../qs-patch
do
    (cd "$tree" && PYTHONPATH=. python "$bench/check.py")
    (cd "$tree" && PYTHONPATH=. python "$bench/bench.py" profile)
    (cd "$tree" && PYTHONPATH=. python "$bench/bench.py" memory)
done
```

Use `python benchmarks/quoted-strings/summary.py py311` or `py314` to regenerate either published table. Samples are in [py311](py311) and [py314](py314).

Prepared with OpenAI Codex assistance. The added scripts are available under the project's MIT license.
