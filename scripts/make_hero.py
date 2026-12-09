"""Render assets/hero.svg: Math-Verify vs mathcheck on tricky answers. Needs `pip install rich`."""

import sys
from pathlib import Path

from rich.console import Console
from rich.table import Table
from rich.text import Text

from mathcheck import check
from mathcheck.cli import DEMO, _mv

out = Path(sys.argv[1] if len(sys.argv) > 1 else "assets/hero.svg")
console = Console(record=True, width=112)
t = Table(title="Is the model's answer right?  (tricky cases where Math-Verify slips)", title_style="bold", header_style="bold", box=None, padding=(0, 2))
t.add_column("reference")
t.add_column("model answer")
t.add_column("Math-Verify")
t.add_column("mathcheck")
t.add_column("why", style="dim")
for g, p in DEMO:
    r = check(g, p)
    mv = _mv(g, p)
    ok = mv == r.equal
    verdict = lambda b: "same" if b else "different"
    t.add_row(
        g, p,
        Text(("✓ " if ok else "✗ ") + verdict(mv), style="green" if ok else "bold red"),
        Text("✓ " + verdict(r.equal), style="bold green"),
        r.reason,
    )
console.print(t)
console.print(Text("✗ = wrong verdict from Math-Verify 0.9 (default settings).  pip install mathcheck", style="dim"))
console.save_svg(str(out), title="mathcheck --demo")
print("wrote", out)
