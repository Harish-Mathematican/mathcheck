"""The checker: is a model's math answer the same as the reference answer?

Order of checks, most specific first:

1. normalize both sides (LaTeX noise, words like "million", vector notation, ...)
2. multiple-choice letters               "C" vs "Option (C)"
3. quantities with units                 "3 hours" vs "180 minutes", "1 kg" vs "1 g"
4. sets, intervals and inequalities      "(0, 1]" vs "0 < x \\le 1"
5. plain numbers, compared exactly        "1/3" vs "0.\\overline{3}", "1/7" vs "0.142857"
6. everything else goes to Math-Verify   algebra, tuples, matrices, equations
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional

import sympy

from .units import TEMPS, Quantity, parse_unit, to_kelvin

__all__ = ["Result", "check", "is_equal"]


@dataclass(frozen=True)
class Result:
    """Verdict plus a one-line human reason. `bool(result)` is the verdict."""

    equal: bool
    reason: str

    def __bool__(self) -> bool:
        return self.equal


# --------------------------------------------------------------------------- #
# 1. normalization
# --------------------------------------------------------------------------- #

_WORD_NUM = {"thousand": 3, "million": 6, "billion": 9, "trillion": 12}
_TEXT = r"\\(?:text|mathrm|textrm|textnormal|operatorname|mbox)"


def _strip_boxed(s: str) -> str:
    m = re.fullmatch(r"\\(?:boxed|fbox)\{(.*)\}", s, flags=re.S)
    return m.group(1).strip() if m else s


def normalize(s: str) -> str:
    s = str(s).strip()
    # outer math delimiters: $...$, $$...$$, \( \), \[ \]
    for a, b in (("$$", "$$"), ("\\(", "\\)"), ("\\[", "\\]")):
        if s.startswith(a) and s.endswith(b) and len(s) > len(a) + len(b):
            s = s[len(a) : -len(b)].strip()
    if s.startswith("$") and s.endswith("$") and not s.endswith("\\$") and len(s) > 1:
        s = s[1:-1].strip()
    s = _strip_boxed(s)
    s = re.sub(r"\\(?:left|right|displaystyle|,|;|!|quad)(?![A-Za-z])", lambda m: " " if m.group(0) in ("\\,", "\\;") else "", s)
    s = s.replace("\\dfrac", "\\frac").replace("\\tfrac", "\\frac")
    s = s.replace("\\varnothing", "\\emptyset").replace("\\o ", "\\emptyset ")
    s = s.replace("\\degree", "^\\circ").replace("^{\\circ}", "^\\circ").replace("^\\circ", "^\\circ")
    s = s.replace("°", "^\\circ").replace("π", "\\pi ").replace("²", "^2").replace("³", "^3")
    s = re.sub(r"\\log_\{?e\}?", r"\\ln", s)
    s = re.sub(r"\\(?:mathrm|text)\{i\}", "i", s)
    s = s.strip().rstrip(".").strip()
    s = re.sub(r"^[a-z]\s*\\in\s*(?=[\(\[\]]|\\\{|\\mathbb|\\emptyset)", "", s)  # "x \in (0, 1]"

    low = re.sub(rf"{_TEXT}\{{([^{{}}]*)\}}", r"\1", s).strip().lower()
    if low in ("infinity", "inf", "+infinity", "+\\infty"):
        return "\\infty"
    if low in ("no solution", "no solutions", "none", "no real solutions", "empty set", "the empty set"):
        return "\\emptyset"
    if low in ("all real numbers", "all reals", "\\mathbb{r}", "every real number"):
        return "\\mathbb{R}"

    # thousands separators: 1,000,000  1 000  1\,000  1{,}000
    t = re.sub(r"\{,\}", ",", s)
    if re.fullmatch(r"[-+]?\d{1,3}(?:(?:,|\s)\d{3})+(?:\.\d+)?", t):
        s = re.sub(r"[,\s]", "", t)
    # "1 million", "500 \text{ thousand}"
    s = re.sub(
        rf"(\d+(?:\.\d+)?)\s*(?:{_TEXT}\{{\s*)?(thousand|million|billion|trillion)(?:\s*\}})?",
        lambda m: f"{m.group(1)} \\times 10^{{{_WORD_NUM[m.group(2)]}}}",
        s,
    )
    # percentages: 75\%, 37.5%, 40 percent
    m = re.fullmatch(r"([-+]?\d+(?:\.\d+)?)\s*(?:\\?%|\s*percent)", s)
    if m:
        s = f"\\frac{{{m.group(1)}}}{{100}}"
    # e-notation: 6.02e23, 1E-5
    s = re.sub(r"(?<![\w\\])(\d+(?:\.\d+)?)[eE]([+-]?\d+)(?![\w])", r"\1 \\times 10^{\2}", s)
    # complex j (engineering) -> i, only when no other letters around
    if re.fullmatch(r"[\d\s.+\-]*\d\s*j|j", s):
        s = s.replace("j", "i")
    # French interval brackets ]a, b[
    m = re.fullmatch(r"([\]\[])\s*([^\[\]]+?)\s*,\s*([^\[\]]+?)\s*([\]\[])", s)
    if m and (m.group(1) == "]" or m.group(4) == "["):
        lo = "(" if m.group(1) == "]" else "["
        hi = ")" if m.group(4) == "[" else "]"
        s = f"{lo}{m.group(2)}, {m.group(3)}{hi}"
    # vectors: <a, b>, column pmatrix -> tuple
    s = re.sub(r"\\langle\s*(.*?)\s*\\rangle", r"(\1)", s)
    m = re.fullmatch(r"\\begin\{[pbv]?matrix\}(.*)\\end\{[pbv]?matrix\}", s, flags=re.S)
    if m and "&" not in m.group(1):
        rows = [r.strip() for r in m.group(1).split("\\\\") if r.strip()]
        if len(rows) > 1:
            s = "(" + ", ".join(rows) + ")"
    # combinatorics: C(6,3), {}^{6}C_{3}, 6C3, P(5,2)
    s = re.sub(r"(?<![A-Za-z\\])C\(\s*(\d+)\s*,\s*(\d+)\s*\)", r"\\binom{\1}{\2}", s)
    s = re.sub(r"(?:\{\})?\^\{?(\d+)\}?\s*C_\{?(\d+)\}?", r"\\binom{\1}{\2}", s)
    s = re.sub(r"^(\d+)\s*C\s*(\d+)$", r"\\binom{\1}{\2}", s)
    s = re.sub(
        r"(?<![A-Za-z\\])P\(\s*(\d+)\s*,\s*(\d+)\s*\)",
        lambda m: str(sympy.ff(int(m.group(1)), int(m.group(2)))),
        s,
    )
    return s.strip()


# --------------------------------------------------------------------------- #
# numbers
# --------------------------------------------------------------------------- #

_I = sympy.Symbol("i")


def _repeating(s: str) -> Optional[sympy.Rational]:
    m = re.fullmatch(r"([-+]?)(\d*)\.(\d*)\\overline\{(\d+)\}", s) or re.fullmatch(
        r"([-+]?)(\d*)\.(\d*)\((\d+)\)", s
    )
    if not m:
        return None
    sign, whole, fixed, rep = m.groups()
    whole = int(whole or 0)
    x = sympy.Rational(int(fixed or 0), 10 ** len(fixed)) if fixed else sympy.Integer(0)
    x += sympy.Rational(int(rep), (10 ** len(rep) - 1) * 10 ** len(fixed))
    x += whole
    return -x if sign == "-" else x


def _latex(s: str):
    from latex2sympy2_extended import latex2sympy

    return latex2sympy(s)


def to_number(s: str) -> Optional[sympy.Expr]:
    """An exact SymPy number for `s`, or None. Decimals become exact rationals."""
    s = s.strip()
    if not s:
        return None
    r = _repeating(s)
    if r is not None:
        return r
    if re.fullmatch(r"[-+]?\d+(?:\.\d+)?", s):
        return sympy.Rational(s)
    if re.fullmatch(r"[-+]?\d+/\d+", s):
        return sympy.Rational(s)
    try:
        e = _latex(s)
    except Exception:
        return None
    if not isinstance(e, sympy.Expr):
        return None
    e = e.subs(_I, sympy.I)
    if e.free_symbols:
        return None
    if e.has(sympy.Float):
        e = e.xreplace({f: sympy.Rational(str(f)) for f in e.atoms(sympy.Float)})
    return e if e.is_number else None


def same_number(a: sympy.Expr, b: sympy.Expr) -> bool:
    try:
        if a == b:
            return True
        d = sympy.N(a - b, 50)
        scale = max(1, abs(sympy.N(a, 50)), abs(sympy.N(b, 50)))
        return bool(abs(d) < sympy.Float("1e-40") * scale)
    except Exception:
        return False


def _close(a: sympy.Expr, b: sympy.Expr, rel: float = 1e-4) -> bool:
    try:
        return abs(complex(sympy.N(a - b))) <= rel * max(1.0, abs(complex(sympy.N(a))))
    except Exception:
        return False


def _fmt(x) -> str:
    try:
        return str(sympy.nsimplify(x)) if isinstance(x, sympy.Basic) else str(x)
    except Exception:
        return str(x)


# --------------------------------------------------------------------------- #
# 2. multiple choice
# --------------------------------------------------------------------------- #


def _choice(s: str) -> Optional[str]:
    s = re.sub(rf"{_TEXT}\{{([^{{}}]*)\}}", r"\1", s).strip()
    m = re.fullmatch(
        r"(?:(?:the\s+)?(?:answer|option|choice)(?:\s+is)?\s*[:\s]\s*)?\(?([A-E])\)?[.:]?",
        s,
        flags=re.I,
    )
    return m.group(1).upper() if m else None


# --------------------------------------------------------------------------- #
# 3. quantities with units
# --------------------------------------------------------------------------- #

_DEG = r"\^\\circ"


def quantity(s: str) -> Optional[Quantity]:
    """'180 \\text{ minutes}' -> Quantity(180, 'minutes', T, 10800)."""
    s = s.strip()
    q = _quantity(s)
    if q is not None:
        shown = re.sub(rf"{_TEXT}\{{\s*([^{{}}]*?)\s*\}}", r" \1", s).replace("^\\circ", "°").replace("\\$", "$")
        q.shown = re.sub(r"\s+", " ", shown).replace(" °", "°").replace("° ", "°").strip()
    return q


def _quantity(s: str) -> Optional[Quantity]:
    # money prefix: \$50, $50
    m = re.fullmatch(r"\\?\$\s*(.+)", s)
    if m:
        v = to_number(m.group(1))
        if v is not None:
            return Quantity(v, "dollars", (0, 0, 0, 0, 1), v)
    # temperature: 25^\circ C, 25^\circ\text{C}
    m = re.fullmatch(rf"(.+?)\s*{_DEG}\s*(?:{_TEXT}\{{\s*([A-Za-z]+)\s*\}}|([A-Za-z]+))", s)
    if m:
        scale = TEMPS.get(m.group(2) or m.group(3)) or TEMPS.get((m.group(2) or m.group(3) or "").lower())
        v = to_number(m.group(1))
        if scale and v is not None:
            return Quantity(v, f"°{scale}", None, to_kelvin(v, scale))
    # angles: 45^\circ, 0.5^\circ, 30', 1^\circ 30'
    m = re.fullmatch(rf"(.+?)\s*{_DEG}(?:\s*(\d+(?:\.\d+)?)\s*')?", s)
    if m:
        v = to_number(m.group(1))
        if v is not None:
            if m.group(2):
                v = v + sympy.Rational(m.group(2)) / 60
            return Quantity(v, "°", (0, 0, 0, 1, 0), v * sympy.pi / 180)
    m = re.fullmatch(r"(\d+(?:\.\d+)?)\s*(?:'|\\prime|\^\{?\\prime\}?)", s)
    if m:
        v = sympy.Rational(m.group(1))
        return Quantity(v / 60, "°", (0, 0, 0, 1, 0), v * sympy.pi / 10800)
    # explicit text units: 3 \text{ hours}, 12 \text{ cm}^2, 2 \text{ km}/\text{h}
    m = re.search(rf"{_TEXT}\{{", s)
    if m and m.start() > 0:
        num, tail = s[: m.start()], s[m.start() :]
        unit = re.sub(rf"{_TEXT}\{{([^{{}}]*)\}}", r"\1", tail)
        unit = re.sub(r"\s+", " ", unit.replace("\\,", " ")).strip()
        return _make(num, unit)
    # bare units: 5 cm, 3 hours, 60 km/h, 12 apples
    m = re.fullmatch(r"([-+]?\d+(?:\.\d+)?(?:/\d+)?)\s*([A-Za-z][A-Za-z/^{}\d\s*]*)", s)
    if m:
        return _make(m.group(1), m.group(2).strip())
    return None


def _make(num: str, unit: str) -> Optional[Quantity]:
    v = to_number(num.strip())
    if v is None or not unit:
        return None
    if unit in TEMPS and len(unit) > 1:
        return Quantity(v, f"°{TEMPS[unit]}", None, to_kelvin(v, TEMPS[unit]))
    dim, factor = parse_unit(unit)
    if dim is None:
        # an unknown label such as "apples": only words of 3+ letters count,
        # so that "2i" or "3x" are not mistaken for units
        if not re.fullmatch(r"[A-Za-z][A-Za-z ]{2,}", unit):
            return None
        return Quantity(v, unit.lower(), None, None)
    return Quantity(v, unit, dim, v * factor)


def _singular(u: str) -> str:
    return u[:-1] if u.endswith("s") and len(u) > 3 else u


def _compare_quantities(qg: Optional[Quantity], qp: Optional[Quantity], g: str, p: str, require_units: bool) -> Result:
    if qg and qp:
        g_temp, p_temp = qg.unit.startswith("°") and qg.dim is None, qp.unit.startswith("°") and qp.dim is None
        if g_temp or p_temp:
            if not (g_temp and p_temp):
                return Result(False, f"{qp.describe()} is not a temperature like {qg.describe()}")
            ok = same_number(qg.si, qp.si)
            return Result(ok, f"{qp.describe()} {'=' if ok else '≠'} {qg.describe()} (temperature conversion)")
        if qg.dim is None or qp.dim is None:
            if qg.dim is None and qp.dim is None and _singular(qg.unit) == _singular(qp.unit):
                ok = same_number(qg.value, qp.value)
                return Result(ok, f"{'same' if ok else 'different'} amount of {qg.unit}")
            return Result(False, f"different units: '{qp.unit}' vs '{qg.unit}'")
        if qg.dim != qp.dim:
            return Result(False, f"incompatible units: {qp.unit} vs {qg.unit}")
        ok = same_number(qg.si, qp.si)
        if ok:
            how = "identical" if qg.describe() == qp.describe() else "unit conversion"
            return Result(True, f"{qp.describe()} = {qg.describe()} ({how})")
        return Result(False, f"{qp.describe()} ≠ {qg.describe()}")

    # exactly one side has a unit
    q, other, side = (qg, p, "reference") if qg else (qp, g, "answer")
    v = to_number(other)
    if v is None:
        return Result(False, f"only the {side} has a unit ({q.unit})")
    if q.dim == (0, 0, 0, 1, 0):  # an angle vs a bare number: radians or degrees
        if same_number(v, q.si):
            return Result(True, f"{q.describe()} = {_fmt(v).replace('pi', 'π')} rad")
        if q.unit == "°" and same_number(v, q.value):
            return Result(True, f"{_fmt(v)} = {q.describe()} (degree sign omitted)")
        return Result(False, f"{_fmt(v)} is not {q.describe()} in degrees or radians")
    if require_units and qg is not None:
        return Result(False, f"unit missing (expected {qg.unit})")
    if q.dim is None and q.si is not None:  # temperature
        ok = same_number(v, q.value)
    else:
        ok = same_number(v, q.value)
    return Result(ok, f"{'number matches' if ok else 'number differs'}, unit omitted ({q.unit})")


# --------------------------------------------------------------------------- #
# 4. sets, intervals, inequalities
# --------------------------------------------------------------------------- #

_SET_HINT = re.compile(r"\\le|\\ge|\\leq|\\geq|<|>|\\ne|\\cup|\\cap|\\emptyset|\\mathbb|\\mid|\\infty|\\{|\]|\[")


def to_set(s: str):
    if s == "\\emptyset":
        return sympy.S.EmptySet
    if s == "\\mathbb{R}":
        return sympy.S.Reals
    m = re.fullmatch(r"\\\{\s*([a-z])\s*(?:\\in\s*\\mathbb\{([RZN])\})?\s*(?:\\mid|:|\|)\s*(.+?)\s*\\\}", s)
    if m:
        base = to_set(m.group(3))
        if base is None:
            return None
        dom = {"Z": sympy.S.Integers, "N": sympy.S.Naturals0, "R": sympy.S.Reals, None: sympy.S.Reals}[m.group(2)]
        out = sympy.Intersection(base, dom)
        if isinstance(out, sympy.Range) and out.is_finite_set:
            out = sympy.FiniteSet(*list(out))
        return out
    try:
        e = _latex(s)
    except Exception:
        return None
    if isinstance(e, sympy.Set):
        return e
    if isinstance(e, (sympy.core.relational.Relational, sympy.And, sympy.Or)):
        syms = e.free_symbols
        if len(syms) != 1:
            return None
        try:
            return e.as_set()
        except Exception:
            return None
    return None


def _fmt_set(x) -> str:
    if x == sympy.S.EmptySet:
        return "∅"
    if x == sympy.S.Reals:
        return "ℝ"
    if isinstance(x, sympy.Interval):
        lo = "(" if x.left_open else "["
        hi = ")" if x.right_open else "]"
        f = lambda v: "-∞" if v == -sympy.oo else "∞" if v == sympy.oo else str(v)
        return f"{lo}{f(x.start)}, {f(x.end)}{hi}"
    if isinstance(x, sympy.Union):
        return " ∪ ".join(_fmt_set(a) for a in x.args)
    if isinstance(x, sympy.FiniteSet):
        return "{" + ", ".join(str(a) for a in sorted(x.args, key=str)) + "}"
    return str(x)


def _set_equal(a, b) -> bool:
    try:
        if a == b:
            return True
        return bool(sympy.SymmetricDifference(a, b).is_empty) or sympy.simplify(sympy.Complement(a, b)) == sympy.S.EmptySet and sympy.simplify(sympy.Complement(b, a)) == sympy.S.EmptySet
    except Exception:
        return False


# --------------------------------------------------------------------------- #
# 6. Math-Verify fallback
# --------------------------------------------------------------------------- #


def _math_verify(g: str, p: str) -> bool:
    from math_verify import parse, verify

    try:
        return bool(verify(parse(f"${g}$"), parse(f"${p}$"), float_rounding=10, timeout_seconds=5))
    except Exception:
        return False


# --------------------------------------------------------------------------- #
# public API
# --------------------------------------------------------------------------- #


def check(reference: str, answer: str, *, require_units: bool = False) -> Result:
    """Compare a model `answer` with the `reference` answer.

    >>> check("180 minutes", "3 hours")
    Result(equal=True, reason='3 hours = 180 minutes (unit conversion)')
    >>> bool(check("1 kg", "1 g"))
    False

    require_units: if True, a bare number never matches a reference with a unit.
    """
    g, p = normalize(reference), normalize(answer)
    if not p:
        return Result(False, "empty answer")
    if g == p:
        return Result(True, "identical after normalization")

    cg = _choice(g)
    if cg and len(re.sub(rf"{_TEXT}\{{([^{{}}]*)\}}", r"\1", g).strip("() ")) == 1:
        cp = _choice(p)
        return Result(cg == cp, f"choice {cp or p!r} {'=' if cg == cp else '≠'} {cg}")

    qg, qp = quantity(g), quantity(p)
    if qg or qp:
        return _compare_quantities(qg, qp, g, p, require_units)

    if _SET_HINT.search(g) or _SET_HINT.search(p):
        sg, sp = to_set(g), to_set(p)
        if sg is not None and sp is not None:
            ok = _set_equal(sg, sp)
            return Result(ok, f"{'same' if ok else 'different'} set: {_fmt_set(sp)} {'=' if ok else '≠'} {_fmt_set(sg)}")

    ng, np_ = to_number(g), to_number(p)
    if ng is not None and np_ is not None:
        if same_number(ng, np_):
            return Result(True, f"same number ({_fmt(ng)})")
        if re.search(r"\d\.\d", p) and _close(ng, np_):
            return Result(False, f"{p} is {g} rounded, not exact")
        return Result(False, f"{_fmt(np_)} ≠ {_fmt(ng)}")

    if _math_verify(g, p):
        return Result(True, "symbolically equal")
    return Result(False, "not equivalent")


def is_equal(reference: str, answer: str, **kw) -> bool:
    """`check(...)` as a plain bool."""
    return bool(check(reference, answer, **kw))
