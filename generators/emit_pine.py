"""Emit a Pine v6 implementation from a parsed Seance skeleton.

Nothing in this module contains the rule's conditions as literal text: the
detections, the resolutions, their order, the event names, the side each one
applies to and the declared policies are all read from the skeleton, so editing
the skeleton changes the generated script.  The state machine around them is
fixed and matches the Python and MQL5 emitters: one pending observation at a
time; on each confirmed bar the pending observation is tested for resolution
before a new detection is considered; the pool is the extreme of the previous
``pool_len`` closed bars and detection only starts once that many bars exist.
"""
import os
import pathlib
import sys

_REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _REPO not in sys.path:
    sys.path.insert(0, _REPO)

from rules.model import load
from rules import expr


# ── expression rendering ─────────────────────────────────────────────────── #

def _var_name(key: str) -> str:
    """Pine variable name for a parameter key: pool_len -> poolLen."""
    head, *rest = key.split("_")
    return head + "".join(part.capitalize() for part in rest)


def _emit(node, vm: dict) -> str:
    """Render an expr AST node as a Pine expression.

    Every non-leaf node is parenthesised.  Pine's precedence is not the rule
    language's in every case, and an expression that reads differently after
    emission is a different rule; full parenthesisation removes the question.
    The output still depends only on the tree, so a whitespace-only edit to the
    skeleton produces byte-identical source.
    """
    if isinstance(node, expr.Lit):
        return str(node.value)
    if isinstance(node, expr.Var):
        return vm[node.name]
    if isinstance(node, expr.Cmp):
        return f"({_emit(node.left, vm)} {node.op} {_emit(node.right, vm)})"
    if isinstance(node, expr.Not):
        return f"(not {_emit(node.operand, vm)})"
    if isinstance(node, expr.And):
        return f"({_emit(node.left, vm)} and {_emit(node.right, vm)})"
    if isinstance(node, expr.Or):
        return f"({_emit(node.left, vm)} or {_emit(node.right, vm)})"
    raise TypeError(f"cannot emit AST node {node!r}")


_PLAIN_PX = {"open": "open", "high": "high", "low": "low", "close": "close"}
_PROBE_PX = {"open": "cOpen", "high": "cHigh", "low": "cLow", "close": "cClose"}


def event_order(skel) -> list:
    """Event names in the order the skeleton declares them (detections, then
    resolutions), each once.  The 1-based position is the probe's event code."""
    names = []
    for e in [d.event for d in skel.detections] + [r.event for r in skel.resolutions]:
        if e not in names:
            names.append(e)
    return names


def load_bars(path):
    """Read a bars TSV (time, open, high, low, close, ...); skip a header row."""
    bars = []
    for line in pathlib.Path(path).read_text().splitlines():
        f = line.split("\t")
        if len(f) < 5:
            continue
        try:
            bars.append((f[0], float(f[1]), float(f[2]), float(f[3]), float(f[4])))
        except ValueError:
            continue                      # header row
    return bars


def _varmap(skel, ctx: str, px: dict = None) -> dict:
    """Identifier -> Pine expression, for "detection" or "resolution".

    ``px`` renames the four price terms; the probe uses it to read the replayed
    candle instead of the chart bar.  Nothing else about the map differs.
    """
    vm = dict(px or _PLAIN_PX)
    if ctx == "detection":
        vm["pool_high"] = "ph"
        vm["pool_low"] = "pl"
    else:
        vm["entry_high"] = "sHi"
        vm["entry_low"] = "sLo"
        vm["bars_since_entry"] = "(bar_index - sBar)"
    for key in skel.params:
        vm[key] = _var_name(key)
    return vm


_COLORS = ("color.orange", "color.blue", "color.teal", "color.gray",
           "color.purple", "color.maroon", "color.olive", "color.navy")


# ── skeleton -> source ───────────────────────────────────────────────────── #

def generate(skel, skel_filename: str, probe_bars=None) -> str:
    """Return the full Pine v6 source for a Skeleton.

    With ``probe_bars`` (a bars TSV path) return the data-fed probe instead."""
    if skel.detection_conflict != "skip_both":
        raise NotImplementedError(
            f"detection_conflict {skel.detection_conflict!r} is not supported "
            "by the Pine emitter (only 'skip_both')")
    if skel.collision_policy != "overwrite":
        raise NotImplementedError(
            f"collision_policy {skel.collision_policy!r} is not supported "
            "by the Pine emitter (only 'overwrite')")

    if probe_bars is not None:
        return _generate_probe(skel, skel_filename, probe_bars)

    L = _head(skel, skel_filename, probe=False)
    L.extend(_F_MARK_PLAIN)
    L.extend(_logic_block(skel, _PLAIN_PX, ""))
    return "\n".join(L) + "\n"


def _head(skel, skel_filename, probe):
    """Everything above the event logic, up to the plain f_mark definition."""
    L = []
    L.append(f"// generated from {skel_filename} by Seance - do not edit by hand")
    L.append(f"// skeleton: {skel.name} ({skel.id} v{skel.version})")
    L.append(f"// closed_candles_only: {str(skel.closed_candles_only).lower()}")
    L.append(f"// detection_conflict: {skel.detection_conflict}")
    L.append(f"// collision_policy: {skel.collision_policy}")
    L.append("//@version=6")
    L.append(f'indicator("{skel.name}", overlay = true, max_labels_count = 500)')
    L.append("")
    for key, p in skel.params.items():
        mn = f", minval = {p.min}" if p.min is not None else ""
        L.append(f'{_var_name(key)} = input.int({p.default}, "{p.title}"{mn})')
    L.append("")
    L.append("var int   side = 0")
    L.append("var int   sBar = 0")
    L.append("var float sHi  = na")
    L.append("var float sLo  = na")
    L.append("")
    return L


def _plain_fmark(skel):
    # one colour per distinct event name, assigned in order of appearance
    names = []
    for d in skel.detections:
        if d.event not in names:
            names.append(d.event)
    for r in skel.resolutions:
        if r.event not in names:
            names.append(r.event)
    colour = {n: _COLORS[i % len(_COLORS)] for i, n in enumerate(names)}
    return colour


def _logic_block(skel, px, guard_extra):
    """The event logic: pool, resolution, detection.  ONE code path for both
    the plain indicator and the probe; only ``px`` (which series the four price
    terms read) and ``guard_extra`` (probe: stop after the last control candle)
    differ."""
    pool_var = _var_name(skel.pool.lookback_param)
    dvm = _varmap(skel, "detection", px)
    rvm = _varmap(skel, "resolution", px)
    sides = sorted({d.side for d in skel.detections})
    code = {side: i + 1 for i, side in enumerate(sides)}
    colour = _plain_fmark(skel)

    L = []
    L.append(f"ph = ta.highest({px['high']}[1], {pool_var})")
    L.append(f"pl = ta.lowest({px['low']}[1],  {pool_var})")
    L.append("")
    guard = "barstate.isconfirmed" if skel.closed_candles_only else "true"
    L.append(f"if {guard}{guard_extra}")
    # ── resolution, in skeleton order, first match wins ──────────────────── #
    L.append("    if side != 0")
    for si, side in enumerate(sides):
        applicable = [r for r in skel.resolutions
                      if r.target == side or r.target == "any"]
        kw = "if" if si == 0 else "else if"
        L.append(f"        {kw} side == {code[side]}")
        if not applicable:
            L.append("            na")
            continue
        for j, r in enumerate(applicable):
            k2 = "if" if j == 0 else "else if"
            L.append(f"            {k2} {_emit(r.when, rvm)}")
            L.append(f'                f_mark("{r.event}", color.new({colour[r.event]}, 20))')
            L.append("                side := 0")

    # ── detection, once the pool has enough closed bars ──────────────────── #
    L.append(f"    if bar_index >= {pool_var}")
    flags = []
    for i, d in enumerate(skel.detections):
        flags.append(f"_d{i}")
        L.append(f"        bool _d{i} = {_emit(d.when, dvm)}")
    count = " + ".join(f"({f} ? 1 : 0)" for f in flags) or "0"
    L.append(f"        int _n = {count}")
    L.append("        if _n == 1")
    for i, d in enumerate(skel.detections):
        kw = "if" if i == 0 else "else if"
        L.append(f"            {kw} {flags[i]}")
        L.append(f'                f_mark("{d.event}", color.new({colour[d.event]}, 20))')
        L.append(f"                side := {code[d.side]}")
        L.append("                sBar := bar_index")
        L.append(f"                sHi  := {px['high']}")
        L.append(f"                sLo  := {px['low']}")
    return L



_F_MARK_PLAIN = [
    "f_mark(string txt, color col) =>",
    "    label.new(bar_index, na, txt, xloc = xloc.bar_index, yloc = yloc.belowbar,",
    "              style = label.style_label_up, color = col,",
    "              textcolor = color.white, size = size.tiny)",
    "",
]

_CHUNK = 200          # values per data function; keeps every Pine block small


def _generate_probe(skel, skel_filename, bars_path):
    """Pine probe: same event logic, candles replayed from integer arrays."""
    bars = load_bars(bars_path)
    if not bars:
        raise ValueError(f"no bars in {bars_path}")
    n = len(bars)
    names = event_order(skel)
    k = len(names)

    L = _head(skel, skel_filename, probe=True)
    L[0] = f"// generated from {skel_filename} by Seance - PROBE variant, do not edit by hand"
    L[6] = f'indicator("{skel.name} - probe", overlay = true, max_labels_count = 500)'
    L.insert(5, f"// probe: {n} control candles from {pathlib.Path(bars_path).name}, "
                "prices x 100000, one candle per chart bar")

    # control candles: one small function per chunk, joined on the first bar
    series = (("open", 1), ("high", 2), ("low", 3), ("close", 4))
    for nm, col in series:
        for c0 in range(0, n, _CHUNK):
            vals = ", ".join(str(round(b[col] * 100000)) for b in bars[c0:c0 + _CHUNK])
            L.append(f"f_{nm}{c0 // _CHUNK}() =>")
            L.append(f"    array.from({vals})")
    L.append("")
    for nm, _ in series:
        L.append(f"var int[] d_{nm} = array.new_int(0)")
    L.append("if barstate.isfirst")
    for nm, _ in series:
        for c0 in range(0, n, _CHUNK):
            L.append(f"    array.concat(d_{nm}, f_{nm}{c0 // _CHUNK}())")
    L.append("")
    L.append(f"nCtl = {n}")
    for nm, _ in series:
        L.append(f"{_PROBE_PX[nm]} = array.get(d_{nm}, math.min(bar_index, nCtl - 1)) / 100000.0")
    L.append("")

    # probe f_mark: count per event and two order-sensitive checksums
    nm_list = ", ".join(f'"{x}"' for x in names)
    L.append(f"var string[] evNames = array.from({nm_list})")
    L.append(f"var int[] acc = array.new_int({k + 2}, 0)")
    L.append("")
    L.append("f_mark(string txt, color col) =>")
    L.append("    int code = array.indexof(evNames, txt) + 1")
    L.append("    array.set(acc, code - 1, array.get(acc, code - 1) + 1)")
    L.append(f"    array.set(acc, {k}, (array.get(acc, {k}) * 31 + code * 7 + bar_index) % 1000003)")
    L.append(f"    array.set(acc, {k + 1}, (array.get(acc, {k + 1}) * 131 + code * 1009 + bar_index * 17) % 999983)")
    L.append("    true")
    L.append("")

    L.extend(_logic_block(skel, _PROBE_PX, " and bar_index < nCtl"))

    L.append("")
    L.append(f"var table t = table.new(position.top_right, 2, {k + 4}, border_width = 1)")
    L.append("if barstate.islast")
    L.append('    table.cell(t, 0, 0, "SEANCE PINE PROBE", bgcolor = color.navy, text_color = color.white)')
    L.append('    table.cell(t, 1, 0, str.tostring(nCtl) + " control candles", bgcolor = color.navy, text_color = color.white)')
    for i, x in enumerate(names):
        L.append(f'    table.cell(t, 0, {i + 1}, "{x}"), table.cell(t, 1, {i + 1}, str.tostring(array.get(acc, {i})))')
    L.append(f'    table.cell(t, 0, {k + 1}, "checksum A"), table.cell(t, 1, {k + 1}, str.tostring(array.get(acc, {k})))')
    L.append(f'    table.cell(t, 0, {k + 2}, "checksum B"), table.cell(t, 1, {k + 2}, str.tostring(array.get(acc, {k + 1})))')
    L.append(f'    table.cell(t, 0, {k + 3}, "chart bars"), table.cell(t, 1, {k + 3}, str.tostring(bar_index + 1) + (bar_index + 1 < nCtl ? " TOO FEW" : ""))')
    return "\n".join(L) + "\n"


def main(skel_path, out_path, probe_bars=None):
    skel = load(skel_path)
    src = generate(skel, pathlib.Path(skel_path).name, probe_bars)
    pathlib.Path(out_path).write_text(src)
    print("written", out_path)


if __name__ == "__main__":
    if len(sys.argv) == 5 and sys.argv[3] == "--probe":
        main(sys.argv[1], sys.argv[2], sys.argv[4])
    elif len(sys.argv) == 3:
        main(sys.argv[1], sys.argv[2])
    else:
        sys.exit("usage: emit_pine.py <skeleton> <out.pine> [--probe <bars.tsv>]")
