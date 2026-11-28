# Tasks: Pine data-fed probe (part of 04-probe-variant.md)

Scope: Pine only. Python and MQL5 probes and probe_compare.py are not in this task.

- [x] 1. `generators/emit_pine.py --probe <bars.tsv>`: event logic from the same
      code path as the plain indicator (`_logic_block`); only the price series,
      the stop after the last candle and `f_mark` differ. Data in 200-value
      functions, concatenated on the first bar.
- [x] 2. `verify/pine_expected.py`: counts and checksums A/B from the Python reference.
- [x] 3. `build.sh` writes `out/sweep_bos_probe.pine` for `demo/synthetic_bars.tsv`.
- [x] 4. Acceptance check H: probe logic block == plain block after the three substitutions.
- [x] 5. Status block at the top of `04-probe-variant.md`.
