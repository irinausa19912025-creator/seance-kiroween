# Séance — one rule, three hostile runtimes, one machine-checked equivalence report

**Séance is one application: a rule compiler and an equivalence checker for three runtimes
that cannot execute side by side.** The automated run compares the generated Python
reference, event by event, against the recorded event stream of the generated MQL5 expert;
the generated Pine logic is checked inside TradingView, on the same candles, by a count per
event type and two order-sensitive checksums.

A trading rule is written once, as data. Séance compiles it into a **Python reference**, an
**MQL5 expert** (the closed MetaTrader 5 environment) and a **TradingView Pine v6**
indicator (the closed TradingView environment), then runs the implementations over the same
candles and reports every disagreement, event by event, with the bar time. The three
generated files are the application's output, not three separate apps: they share no
runtime and no standard library, and there is no way to execute them side by side — only
their event streams can be compared, and Séance compares them by machine.

The point is not translation — translators already exist, and the honest ones say in their
own documentation that they cannot promise the translation behaves like the original. The
point is the report. On the two control sets shipped here, Python and MQL5 matched on all 618 and all 505
events; in TradingView the Pine probe reported the same counts and checksums.

Who needs this: anyone who ships the same trading rule on more than one platform. Indicator
vendors maintain an MT5 version and a TradingView version of one rule and have no way to
show a buyer that the two are the same tool; Séance turns that from a promise into a
machine-checked fact.

**Live demo:** <https://irinausa19912025-creator.github.io/seance-kiroween/docs/> — the
generators run in your browser; edit a predicate and watch all three targets change.

## Try it in 30 seconds

```bash
python3 verify/compare.py
```

```
SEANCE COMPARE  python reference vs mql5
  bars    2000  from synthetic_bars.tsv
  python  618 events
  mql5    618 events  from synthetic_mql5_events.tsv

VERDICT: AGREE - python and mql5 emit the same 618 events, in the same order, on the same bar times.
```

No install, no network, no API key: standard-library Python 3 only.

## Try to break it

Edit any predicate in `skeletons/sweep_bos.json` — or let the acceptance suite do the
sabotage for you:

```bash
python3 verify/acceptance.py
```

It mutates every one of the 7 predicates and fails unless each mutation changes the
behaviour and the generated code of all three targets. Echoing the rule into a comment
block does not count: comments are stripped before comparing.

## What is in the box

| | |
|---|---|
| `skeletons/sweep_bos.json` | the rule, as data: parameters, pool, detections, resolutions |
| `rules/expr.py` | the predicate language — tokenizer, parser, validator |
| `rules/model.py` | skeleton loader; every malformed field is named, never a bare `KeyError` |
| `generators/emit_*.py` | three emitters: Python, MQL5, Pine v6 |
| `verify/compare.py` | ordered event-stream comparison, event by event |
| `verify/acceptance.py` | eight checks (twelve results) that the skeleton really drives the generated code |
| `verify/pine_expected.py` | the counts and checksums the Pine probe must show in TradingView |
| `out/sweep_bos_probe.pine` | the generated Pine probe: the same event logic, fed the control candles |
| `verify/test_emit_equivalence.py` | 468 generated cases: the Python emitter against the parsed tree |
| `demo/` | two sets of 2,000 synthetic candles (ordinary and edge-case), the recorded MQL5 runs, and how to repeat them |

## The rule language

Deliberately small and closed: six comparisons, `and` / `or` / `not`, parentheses, integer
literals, declared parameters, and nine built-in terms. These are scoped: `open`, `high`, `low`,
`close` and declared parameters are available in every predicate; `pool_high` and `pool_low`
exist only in detections; `entry_high`, `entry_low` and `bars_since_entry` exist only in
resolutions. Anything else — an unknown name, a function call, a stray symbol, or a built-in
term used outside its scope — is refused with the offending text and its
character position. A predicate is never silently accepted as something it is not.

## How the equality is checked

Three independent harnesses, all standard library:

1. **`compare.py`** — the Python reference and the MQL5 expert over the same candles: the two
   event streams compared in order, not as summary counts. Sweeps that end without a
   resolution are reported separately, so the comparison cannot hide them.
2. **`acceptance.py`** — eight checks (twelve results), run against a throwaway copy of the repository:
   regression against a recorded baseline; the sweep lifecycle; that changing a predicate
   changes the behaviour *and* all three emitted targets; that an unsupported expression is
   refused; that a whitespace-only edit changes nothing (so the predicate is parsed, not
   pasted); and that **every** predicate reaches all three targets, with comments stripped
   before comparing, so a generator cannot pass by echoing the skeleton into a comment block.
   That check is the one that catches a rule frozen into the generator. Check G refuses a
   built-in term used outside its scope; check H keeps the Pine probe's event logic equal to
   the plain indicator's.
3. **`test_emit_equivalence.py`** — 468 cases, 37,908 evaluations, comparing the emitted
   Python code against the parsed expression tree (the MQL5 and Pine emitters are covered
   by the acceptance checks, not by this semantic test).

Current state, on the data shipped here:

```
compare.py                 AGREE      618 vs 618 events, 0 discrepancies   (demo/synthetic_bars.tsv)
compare.py                 AGREE      505 vs 505 events, 0 discrepancies   (demo/edge_bars.tsv)
acceptance.py              ACCEPTED   12/12 checks
pine probe in TradingView  MATCH      counts and both checksums, both control sets
test_emit_equivalence.py   PASS       468 cases, 37,908 evaluations, 0 disagreements
```

## What is proved, and what is not

**Proved.** For this rule, these parameters and these 2,000 candles, the generated Python and
MQL5 implementations emit the same events, in the same order, on the same bar times. Every
predicate in the skeleton demonstrably reaches all three generated targets.

**Recorded, not re-run on demand.** The MQL5 side. `demo/synthetic_mql5_events.tsv` is the
output of the generated expert compiled in MetaEditor (0 errors, 0 warnings) and run inside a
real MetaTrader 5 terminal over these candles. Repeating that step needs MetaTrader;
`demo/README.md` says exactly how.

**Checked in TradingView; the numbers are read off the chart by hand.** Pine. TradingView can
neither read nor write a file, so `out/sweep_bos_probe.pine` carries the control candles inside
the script and replays them, one per chart bar. Its event logic is the generated indicator's
own (acceptance check H); only the price source, the stop after the last control candle and
the label call differ. The probe shows a count per event type and two order- and bar-sensitive
checksums, and `verify/pine_expected.py` prints the same numbers from the Python reference.
On 27 November 2026 both control sets matched in TradingView:

| control set | SWEEP_HIGH | SWEEP_LOW | CANCEL | BOS | EXPIRE | checksum A | checksum B |
|---|---|---|---|---|---|---|---|
| `demo/synthetic_bars.tsv` | 176 | 133 | 197 | 110 | 2 | 198995 | 221650 |
| `demo/edge_bars.tsv` | 143 | 110 | 169 | 80 | 3 | 815587 | 130706 |

This is agreement of counts and checksums, not a listed event stream, and it is not re-run
automatically. Only the Pine part of
[`.kiro/specs/04-probe-variant.md`](.kiro/specs/04-probe-variant.md) is implemented; the Python
and MQL5 probes and the cross-target count verifier in that spec are **not implemented**.

**The edge-case set.** `demo/edge_bars.tsv` (from `demo/make_edge_bars.py`, fixed seed) exists to
hit branches the first set never reached: 28 candles that sweep both ends of the pool at once,
a pending setup replaced without a resolution, and expiries. MetaTrader 5 was run on it for real;
its recorded stream is `demo/edge_mql5_events.tsv`:
`python3 verify/compare.py demo/edge_bars.tsv demo/edge_mql5_events.tsv`.

**Pre-existing work.** The sweep → break-of-structure rule itself comes from the author's
published ChartZenFX indicators. Every line of code in this repository was written during
the hackathon submission period.

**Not claimed.** That any two implementations of any rule agree. That the rule is profitable —
the project measures agreement, not profit. The shipped candles are synthetic.

Earlier runs against market data (a broker feed and an exchange API) are not part of the
current tree, and nothing here depends on data a reader cannot regenerate. The first commit in
the history still contains a file of public exchange candles that later commits removed.

## Build

```bash
./build.sh skeletons/sweep_bos.json    # one skeleton -> three implementations
python3 verify/compare.py              # compare the event streams
python3 verify/acceptance.py           # eight checks on a throwaway copy
python3 verify/pine_expected.py demo/synthetic_bars.tsv   # what the Pine probe must show
```

## How it was built

With Kiro CLI and a second AI coding assistant; the history keeps each commit's real author.
Kiro's agent wrote the predicate language and its validator (`rules/expr.py`), the skeleton
loader (`rules/model.py`), the 0.2.0 skeleton format, a first tree-driven Python emitter,
spec 04, the term-scope fix with acceptance check G, and the Pine probe with
`verify/pine_expected.py` and check H. The MQL5 and Pine emitters in their current form,
acceptance checks A–F, the browser demo, the control data sets and this README were written
with Claude. Details: [`.kiro/README.md`](.kiro/README.md).

## Licence

MIT. See [LICENSE](LICENSE).
