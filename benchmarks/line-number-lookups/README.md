# Line numbers in a parse action

Attaching a line number, column and source line to 8,907 tokens took **134.05 → 42.27 ms** in CPython 3.11.9 and **156.70 → 42.60 ms** in 3.14.6. The patch reduced elapsed time in all 30 pairs. The small document showed little difference. Switching documents and using keyword arguments both exposed costs.

## What was measured

The [example](https://github.com/pyparsing/pyparsing/blob/0c614e2d8a1d0d15e7b88b577dc71d0280210b0e/examples/lineno_example.py#L38-L56) records source positions for each token. The main test uses its `create_token_object` parse action with a non-whitespace regex so punctuation in the first 65,536 characters of the tab-expanded project CHANGES file is consumed too. It times a complete `parse_string(..., parse_all=True)` and disposal of the result. Reading the input and loading the parser are outside the timer.

In a separate 3.11 profile, the base had 8,907 line-number cache misses and no hits. Counting newlines took 92 ms out of a profiled 213 ms. The patch still has 8,907 misses for the token positions, plus 8,786 internal hits on previous positions. A thread-local hint carries two integers. Line numbers still come from a lookup keyed by the full string. A cleared cache can require a prefix recount.

## Reproduce

Use a clean clone of this benchmark branch. The patch is the parent of the measurement commit. Run from this directory with Python pointing to the interpreter being tested. The scripts need only the standard library and the two checkouts. Choose a fresh CSV path each time.

```sh
git worktree add --detach ../../../pyparsing-base 0c614e2d8a1d0d15e7b88b577dc71d0280210b0e
git worktree add --detach ../../../pyparsing-patch e03715438dac2806655241463c5a2bd279adea32
python -I -B verify.py ../../../pyparsing-base
python -I -B verify.py ../../../pyparsing-patch
python -I -B run.py ../../../pyparsing-base ../../../pyparsing-patch results.csv --rounds 20
python -I -B measure.py ../../../pyparsing-base --profile
python -I -B measure.py ../../../pyparsing-patch --profile
python -I -B measure.py ../../../pyparsing-base --memory
python -I -B measure.py ../../../pyparsing-patch --memory
```

Windows 11 Pro x64, Ryzen 5 7600. Each pair uses two fresh processes, alternating which build runs first. Each case runs twice before timing. The three public LRUs are cleared before each timed sample. The position hint can persist within a worker. A CSV row is the median of the batch timings for that process. For a long parse there is one timed call per process. See [measure.py](measure.py) for repetition counts. The tables give medians across processes with median absolute deviations in parentheses. Negative change means less time.

- **parse / short / plain** use the annotated text, the short example and the same large regex parse without annotations. The plain control never calls `lineno`. Timing differences there indicate run-to-run variation.
- **random / sparse** query 256 shuffled offsets or one offset every 1,024 characters. **near_end / same** use one lookup or 4,096 identical lookups.
- **repeat65 / repeat128** traverse 65 or 128 spaced positions twice. **clusters** visits two positions in each of 64 blocks twice. These exposed eviction in an earlier fixed-block prototype. The measured patch reuses actual positions.
- **keywords** repeats the 128-position walk with keyword arguments. A positional internal lookup can miss the separate keyword cache key. **documents** visits the same offset in 65 distinct strings twice. Checking the hint adds work without a reusable prefix. On 3.11 the latter batch rose from about 50 to 63 microseconds.

## Measurements

[3.11 samples](py311.csv) · [3.14 samples](py314.csv)

### CPython 3.11 (20 pairs)

| Workload | Base, ms (MAD) | Patch, ms (MAD) | Time change | Faster pairs |
|---|---:|---:|---:|---:|
| parse | 134.04570 (4.86015) | 42.27160 (1.61910) | -68.5% | 20/20 |
| short | 0.07633 (0.00108) | 0.07530 (0.00107) | -1.3% | 11/20 |
| plain | 18.52300 (0.49925) | 17.79605 (0.26115) | -3.9% | 12/20 |
| random | 2.44675 (0.05870) | 1.79225 (0.07915) | -26.7% | 20/20 |
| sparse | 0.61575 (0.01053) | 0.04830 (0.00070) | -92.2% | 20/20 |
| repeat65 | 0.57060 (0.00310) | 0.04880 (0.00045) | -91.4% | 20/20 |
| repeat128 | 2.16490 (0.01110) | 0.09650 (0.00215) | -95.5% | 20/20 |
| keywords | 2.18620 (0.01845) | 2.42945 (0.03925) | +11.1% | 5/20 |
| clusters | 1.10475 (0.00290) | 0.07980 (0.00135) | -92.8% | 20/20 |
| documents | 0.05017 (0.00048) | 0.06323 (0.00105) | +26.0% | 3/20 |
| near_end | 0.01960 (0.00015) | 0.01980 (0.00010) | +1.0% | 5/20 |
| same | 0.23630 (0.00605) | 0.24080 (0.00615) | +1.9% | 9/20 |

### CPython 3.14 (10 pairs)

| Workload | Base, ms (MAD) | Patch, ms (MAD) | Time change | Faster pairs |
|---|---:|---:|---:|---:|
| parse | 156.69895 (1.82385) | 42.60375 (0.34765) | -72.8% | 10/10 |
| short | 0.07650 (0.00040) | 0.07787 (0.00060) | +1.8% | 1/10 |
| plain | 18.89045 (0.40885) | 19.02595 (0.27555) | +0.7% | 5/10 |
| random | 3.23145 (0.03600) | 2.31580 (0.01255) | -28.3% | 10/10 |
| sparse | 0.82040 (0.00223) | 0.05403 (0.00042) | -93.4% | 10/10 |
| repeat65 | 0.87625 (0.00430) | 0.05855 (0.00015) | -93.3% | 10/10 |
| repeat128 | 3.40370 (0.07155) | 0.11470 (0.00100) | -96.6% | 10/10 |
| keywords | 3.39170 (0.03275) | 3.64750 (0.01805) | +7.5% | 1/10 |
| clusters | 1.69515 (0.00560) | 0.08915 (0.00085) | -94.7% | 10/10 |
| documents | 0.06667 (0.00013) | 0.08095 (0.00020) | +21.4% | 1/10 |
| near_end | 0.02580 (0.00000) | 0.02600 (0.00000) | +0.8% | 2/10 |
| same | 0.26848 (0.01190) | 0.26110 (0.00357) | -2.7% | 7/10 |

## Checks and limits

All 720 rows have matching output digests within each workload across both builds and interpreters. For annotated parses the digest covers every token's offset, text, source line, line number and column. [verify.py](verify.py) also checks 4,592 positions in order and the same cases shuffled across four threads against direct counting.

Separate warmed `tracemalloc` runs showed peak traced allocations for the main parse of 3,165,800 → 3,165,836 bytes on 3.11 and 3,024,584 → 3,024,588 on 3.14. The keyword batch rose from 18,200 to 28,416 bytes on 3.11. These single observations exclude interpreter startup and do not establish total process memory use.

`pytest -q tests examples/tiny/tests` on CPython 3.11.9 passed 2,680 tests on the base and 2,681 with the patch, plus 3,162 subtests on each. The other interpreter was used for measurements and output checks. Results apply to these inputs and this machine.

OpenAI Codex implemented the patch, wrote and ran the experiments and prepared these notes.
