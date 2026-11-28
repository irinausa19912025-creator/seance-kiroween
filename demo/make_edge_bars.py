#!/usr/bin/env python3
"""Deterministic synthetic candles that exercise the edge cases of sweep_bos.

Same file format as demo/make_bars.py. Besides the ordinary random walk, every
few dozen bars it injects (a) an outside bar that takes out both ends of the
20-bar pool and closes back inside - a double-sided sweep - and (b) quiet
stretches so that pending setups reach the expiry window. Standard library only.

    python3 make_edge_bars.py [out.tsv] [bars] [seed]
"""
import sys, random, datetime
out   = sys.argv[1] if len(sys.argv) > 1 else "edge_bars.tsv"
nbars = int(sys.argv[2]) if len(sys.argv) > 2 else 2000
seed  = int(sys.argv[3]) if len(sys.argv) > 3 else 20261127
rnd = random.Random(seed)
t = datetime.datetime(2024, 1, 1, 0, 0, tzinfo=datetime.timezone.utc)
price = 1.10000
rows = []; hist = []
quiet = 0
for i in range(nbars):
    o = price
    if quiet > 0:                       # quiet stretch: tiny bars, lets a setup expire
        quiet -= 1
        c = round(o + rnd.gauss(0, 0.00004), 5)
        h = round(max(o, c) + abs(rnd.gauss(0, 0.00003)), 5)
        l = round(min(o, c) - abs(rnd.gauss(0, 0.00003)), 5)
    elif i > 40 and i % 61 == 0:        # outside bar: sweeps both ends, closes inside
        ph = max(x[0] for x in hist[-20:]); pl = min(x[1] for x in hist[-20:])
        h = round(ph + 0.00030 + abs(rnd.gauss(0, 0.00020)), 5)
        l = round(pl - 0.00030 - abs(rnd.gauss(0, 0.00020)), 5)
        c = round(min(max(o + rnd.gauss(0, 0.00020), pl), ph), 5)
    else:
        step = rnd.gauss(0, 0.00060)
        c = round(o + step, 5)
        h = round(max(o, c) + abs(rnd.gauss(0, 0.00045)), 5)
        l = round(min(o, c) - abs(rnd.gauss(0, 0.00045)), 5)
        if i % 97 == 50: quiet = 16
    rows.append((t.strftime("%Y.%m.%d %H:%M"), o, h, l, c, 500 + int(abs(c - o) * 2_000_000)))
    hist.append((h, l)); price = c; t += datetime.timedelta(hours=1)
with open(out, "w") as f:
    f.write("time\topen\thigh\tlow\tclose\ttick_volume\n")
    for r in rows: f.write("%s\t%.5f\t%.5f\t%.5f\t%.5f\t%d\n" % r)
print(f"written {out}: {len(rows)} bars, seed {seed}")
