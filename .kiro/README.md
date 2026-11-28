# .kiro — the spec-driven record of Séance

Kiroween requires this folder at the repository root, and it must not be listed in
`.gitignore`. It holds the specs the project was built from, in the order they were written,
and the custom agents that reviewed it.

## Specs

| file | what it fixed | status |
|---|---|---|
| `specs/01-problem.md` | the problem and what already exists | written first, still accurate |
| `specs/02-scope.md` | what the prototype must and must not do | honoured; the out-of-scope list was never crossed |
| `specs/03-rule-sweep-bos.md` | the trading rule in words, before any code | encoded in `skeletons/sweep_bos.json`, unchanged since |
| `specs/04-probe-variant.md` | generating the Pine probe instead of hand-editing it | **partly implemented**: the Pine data-fed probe (tasks in `specs/04-probe-variant-tasks.md`); the Python and MQL5 probes and the count verifier are not |

Specs 01-03 were written by hand before Kiro was installed. Spec 04 was written by Kiro's agent
after reading the whole repository, and its Pine part was implemented by Kiro on 27 Nov 2026.

## What Kiro's agent wrote

- 2 Nov 2026: `rules/expr.py`, `rules/model.py`, the 0.2.0 skeleton format, a first tree-driven
  version of the Python emitter, and spec 04 (seven working sessions).
- 27 Nov 2026: the term-scope fix in `rules/` with acceptance check G; then the Pine probe mode of
  `generators/emit_pine.py`, `verify/pine_expected.py`, the `build.sh` line and acceptance check H.
  Check H caught a mistake in Kiro's own first draft (entry levels taken from the chart instead of
  the replayed candle) before it was finished.

Everything else was written with a second AI assistant (Claude); the commit history keeps the
real authors. Hooks, steering, MCP and powers were not used.

## Custom agents

Three read-only reviewers (`agents/*.json`), each with `fs_read` only — no write tool, no
shell, so none of them could change what it was reviewing:

- **`seance-spec-auditor`** — architect and spec engineer; reviews the architecture and the
  specs and proposes one substantive change at a time.
- **`seance-qa`** — independent cross-platform QA; audits the code as someone who did not
  write it and owes its author no agreement.
- **`seance-ux`** — product reviewer; designs the shortest complete journey for a developer
  opening the repository for the first time.

The session logs show one of them, `seance-qa`, run against the repository (2 Nov 2026): it audited
event agreement by time and order, warm-up, and same-bar collisions across the three targets.
The other two are configured and validated; no logged run of them was kept.
