#!/usr/bin/env python3
"""Expected Pine probe numbers, computed from the Python reference.

    python3 verify/pine_expected.py <bars.tsv> [skeleton.json]

Prints the count per event type and the two order- and bar-sensitive checksums
the generated Pine probe (out/sweep_bos_probe.pine) shows in its table:

    A = (A*31  + code*7    + bar_index)    % 1000003
    B = (B*131 + code*1009 + bar_index*17) % 999983

code is the 1-based position of the event name in the order the skeleton
declares them (detections, then resolutions).  bar_index is the 0-based position
of the candle in the bars file.  The Python reference is generated in memory
from the skeleton by generators/emit_python.py.  Standard library only.
"""
import sys, pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from rules.model import load
from generators import emit_python
from generators.emit_pine import event_order, load_bars


def expected(bars_path, skel_path):
    skel = load(skel_path)
    bars = load_bars(bars_path)
    ns = {}
    exec(compile(emit_python.generate(skel, pathlib.Path(skel_path).name),
                 "<ref>", "exec"), ns)
    events = ns["run"](bars)
    index = {}
    for i, b in enumerate(bars):
        index.setdefault(b[0], i)
    names = event_order(skel)
    counts = {n: 0 for n in names}
    a = b = 0
    for t, name in events:
        code, i = names.index(name) + 1, index[t]
        counts[name] += 1
        a = (a * 31 + code * 7 + i) % 1000003
        b = (b * 131 + code * 1009 + i * 17) % 999983
    return skel, len(bars), counts, a, b


def main(argv):
    if not 2 <= len(argv) <= 3:
        print(__doc__)
        return 2
    skel, n, counts, a, b = expected(argv[1], argv[2] if len(argv) == 3
                                     else ROOT / "skeletons" / "sweep_bos.json")
    # detections first, then the remaining events alphabetically
    det = [d.event for d in skel.detections]
    shown = list(dict.fromkeys(det)) + sorted(e for e in counts if e not in det)
    for name in shown:
        print(f"{name} {counts[name]}")
    print(f"checksum A {a}")
    print(f"checksum B {b}")
    print(f"bars {n}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
