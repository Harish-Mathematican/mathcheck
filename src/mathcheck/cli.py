"""mathcheck REFERENCE ANSWER   -> prints a verdict and why; exit code 0 if equal.

mathcheck --demo               -> side by side with Math-Verify on tricky cases.
"""

from __future__ import annotations

import argparse
import json
import os
import sys

from . import __version__
from .core import check

DEMO = [
    ("3 hours", "180 minutes"),
    ("1 kg", "1 g"),
    ("0°C", "32°F"),
    ("0°C", "0°F"),
    ("$50", "50 cents"),
    ("π/4", "45°"),
    ("\\frac{1}{3}", "0.\\overline{3}"),
    ("\\frac{1}{7}", "0.142857"),
    ("(0, 1]", "0 < x \\le 1"),
    ("1000000", "1e6"),
    ("e^{i\\pi}", "-1"),
    ("C", "Option (C)"),
]


def _color(on: bool):
    def c(code: str, s: str) -> str:
        return f"\033[{code}m{s}\033[0m" if on else s

    return c


def _mv(g: str, p: str):
    try:
        from math_verify import parse, verify

        return bool(verify(parse(f"${g}$"), parse(f"${p}$")))
    except Exception:
        return None


def demo(c) -> int:
    rows = []
    for g, p in DEMO:
        r = check(g, p)
        rows.append((g, p, _mv(g, p), r))
    w1 = max(len(g) for g, *_ in rows)
    w2 = max(len(p) for _, p, *_ in rows)
    print(c("1", f"{'reference':<{w1}}  {'answer':<{w2}}  {'Math-Verify':<13}  {'mathcheck':<13}  why"))
    for g, p, mv, r in rows:
        right = r.equal
        mv_ok = mv == right
        mvs = "error" if mv is None else (("✓ " if mv_ok else "✗ ") + ("same" if mv else "different"))
        mvs = c("32" if mv_ok else "31;1", f"{mvs:<13}")
        ms = c("32;1", f"{'✓ ' + ('same' if right else 'different'):<13}")
        print(f"{g:<{w1}}  {p:<{w2}}  {mvs}  {ms}  {c('2', r.reason)}")
    print(c("2", "\n✗ = wrong verdict from Math-Verify 0.9 (default settings)"))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="mathcheck", description="Is this math answer right? Unit-aware, strict, explainable.")
    ap.add_argument("reference", nargs="?", help="the correct answer, e.g. '180 minutes'")
    ap.add_argument("answer", nargs="?", help="the model's answer, e.g. '3 hours'")
    ap.add_argument("--json", action="store_true", help="print JSON")
    ap.add_argument("--require-units", action="store_true", help="a bare number never matches a reference with units")
    ap.add_argument("--demo", action="store_true", help="show tricky cases side by side with Math-Verify")
    ap.add_argument("--version", action="version", version=f"mathcheck {__version__}")
    a = ap.parse_args(argv)
    c = _color(sys.stdout.isatty() and not os.environ.get("NO_COLOR"))
    if a.demo:
        return demo(c)
    if a.reference is None or a.answer is None:
        ap.print_help()
        return 2
    r = check(a.reference, a.answer, require_units=a.require_units)
    if a.json:
        print(json.dumps({"equal": r.equal, "reason": r.reason}))
    else:
        mark = c("32;1", "✓ equal") if r.equal else c("31;1", "✗ not equal")
        print(f"{mark}  {c('2', r.reason)}")
    return 0 if r.equal else 1


if __name__ == "__main__":
    sys.exit(main())
