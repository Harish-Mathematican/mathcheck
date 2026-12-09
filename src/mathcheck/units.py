"""Physical units: parse "number + unit" answers and convert them to SI.

Kept deliberately small: the units that show up in school and competition math
(length, mass, time, volume, area, speed, angles, temperature, money).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from fractions import Fraction
from typing import Dict, Optional, Tuple

import sympy

# dimension vector: (length, mass, time, angle, money)
Dim = Tuple[int, int, int, int, int]
L, M, T, A, C = (1, 0, 0, 0, 0), (0, 1, 0, 0, 0), (0, 0, 1, 0, 0), (0, 0, 0, 1, 0), (0, 0, 0, 0, 1)

_BASE: Dict[str, Tuple[Dim, sympy.Expr]] = {}


def _add(names: str, dim: Dim, factor) -> None:
    for n in names.split():
        _BASE[n] = (dim, sympy.nsimplify(factor))


# length (SI: metre)
_add("m meter meters metre metres", L, 1)
_add("cm centimeter centimeters centimetre centimetres", L, Fraction(1, 100))
_add("mm millimeter millimeters millimetre millimetres", L, Fraction(1, 1000))
_add("km kilometer kilometers kilometre kilometres", L, 1000)
_add("ft foot feet", L, Fraction(3048, 10000))
_add("inch inches", L, Fraction(254, 10000))
_add("yd yard yards", L, Fraction(9144, 10000))
_add("mi mile miles", L, Fraction(1609344, 1000))
# mass (SI: kilogram)
_add("kg kilogram kilograms", M, 1)
_add("g gram grams", M, Fraction(1, 1000))
_add("mg milligram milligrams", M, Fraction(1, 10**6))
_add("t tonne tonnes", M, 1000)
_add("lb lbs pound pounds", M, Fraction(45359237, 10**8))
_add("oz ounce ounces", M, Fraction(45359237, 16 * 10**8))
# time (SI: second)
_add("s sec secs second seconds", T, 1)
_add("min mins minute minutes", T, 60)
_add("h hr hrs hour hours", T, 3600)
_add("day days", T, 86400)
_add("week weeks", T, 604800)
# volume (SI: cubic metre)
_add("L l liter liters litre litres", (3, 0, 0, 0, 0), Fraction(1, 1000))
_add("mL ml milliliter milliliters millilitre millilitres", (3, 0, 0, 0, 0), Fraction(1, 10**6))
# speed shortcuts
_add("mph", (1, 0, -1, 0, 0), Fraction(1609344, 3600 * 1000))
_add("kph", (1, 0, -1, 0, 0), Fraction(1000, 3600))
# angles (SI: radian)
_add("rad rads radian radians", A, 1)
_add("deg degree degrees", A, sympy.pi / 180)
_add("arcmin", A, sympy.pi / 10800)
# money (base: dollar)
_add("dollar dollars usd USD", C, 1)
_add("cent cents", C, Fraction(1, 100))

TEMPS = {"C": "C", "F": "F", "K": "K", "celsius": "C", "fahrenheit": "F", "kelvin": "K"}


@dataclass
class Quantity:
    value: sympy.Expr  # the number as written
    unit: str  # the unit as written (normalized)
    dim: Optional[Dim]  # None for an unknown unit ("apples")
    si: Optional[sympy.Expr]  # value in SI base units, None if unknown
    shown: str = ""  # the answer as written, for messages

    def describe(self) -> str:
        if self.shown:
            return self.shown
        v = str(self.value)
        return f"{v}{self.unit}" if self.unit.startswith("°") else f"{v} {self.unit}".strip()


def _dim_mul(a: Dim, b: Dim, k: int = 1) -> Dim:
    return tuple(x + k * y for x, y in zip(a, b))  # type: ignore[return-value]


def parse_unit(text: str) -> Tuple[Optional[Dim], Optional[sympy.Expr]]:
    """'km/h' -> (L T^-1, 1000/3600). Unknown units return (None, None)."""
    text = text.strip()
    text = re.sub(r"\\(?:cdot|times)", "*", text)
    num, _, den = text.partition("/")
    dim: Dim = (0, 0, 0, 0, 0)
    factor = sympy.Integer(1)
    for part, sign in ((num, 1), (den, -1)):
        if not part.strip():
            continue
        for tok in re.split(r"[*\s]+", part.strip()):
            if not tok:
                continue
            m = re.fullmatch(r"([A-Za-z]+)(?:\^\{?(-?\d)\}?|([23]))?", tok)
            if not m:
                return None, None
            name, power = m.group(1), int(m.group(2) or m.group(3) or 1)
            if name not in _BASE:
                if name.lower() in _BASE and len(name) > 2:
                    name = name.lower()
                else:
                    return None, None
            d, f = _BASE[name]
            dim = _dim_mul(dim, d, sign * power)
            factor = factor * f ** (sign * power)
    return dim, factor


def to_kelvin(value: sympy.Expr, scale: str) -> sympy.Expr:
    if scale == "C":
        return value + sympy.Rational(27315, 100)
    if scale == "F":
        return (value - 32) * sympy.Rational(5, 9) + sympy.Rational(27315, 100)
    return value
