import pytest

from mathcheck import check, extract_answer, is_equal, math_reward

EQUAL = [
    ("180 minutes", "3 hours"),
    ("180 \\text{ minutes}", "3 \\text{ hours}"),
    ("2 km", "2000 m"),
    ("60 km/h", "1 km/min"),
    ("12 \\text{ cm}^2", "1200 \\text{ mm}^2"),
    ("500 mL", "0.5 L"),
    ("25^\\circ C", "77^\\circ F"),
    ("\\$0.50", "50 cents"),
    ("\\frac{\\pi}{4}", "45^\\circ"),
    ("90^\\circ", "\\frac{\\pi}{2}"),
    ("0.5^\\circ", "30'"),
    ("\\frac{1}{3}", "0.\\overline{3}"),
    ("\\frac{3}{4}", "75\\%"),
    ("(0, 1]", "0 < x \\le 1"),
    ("(0, 1]", "x \\in (0, 1]"),
    ("(-\\infty, -1) \\cup (1, \\infty)", "|x| > 1"),
    ("\\{1, 2, 3\\}", "\\{x \\in \\mathbb{Z} : 1 \\le x \\le 3\\}"),
    ("\\emptyset", "\\text{no solution}"),
    ("1000000", "1e6"),
    ("1000", "1,000"),
    ("500000", "500 thousand"),
    ("e^{i\\pi}", "-1"),
    ("2i", "2j"),
    ("\\binom{6}{3}", "C(6,3)"),
    ("C", "Option (C)"),
    ("\\boxed{\\frac{1}{2}}", "0.5"),
    ("x^2 + 2x + 1", "(x+1)^2"),
    ("12 apples", "12"),
]

NOT_EQUAL = [
    ("1 kg", "1 g"),
    ("5 m", "5 cm"),
    ("0^\\circ C", "0^\\circ F"),
    ("12 \\text{ cm}^2", "12 \\text{ cm}"),
    ("\\$50", "50 \\text{ cents}"),
    ("1 rad", "1^\\circ"),
    ("12 apples", "12 oranges"),
    ("3 hours", "3 minutes"),
    ("\\frac{1}{7}", "0.142857"),
    ("\\frac{1}{3}", "0.33"),
    ("\\sqrt{2}", "1.414"),
    ("(0, 1)", "[0, 1]"),
    ("x > 0", "x \\ge 0"),
    ("2", "3"),
    ("2i", "2"),
    ("x^2", "x^3"),
    ("A", "B"),
    ("1000", "100"),
]


@pytest.mark.parametrize("ref,ans", EQUAL)
def test_equal(ref, ans):
    r = check(ref, ans)
    assert r.equal, r.reason


@pytest.mark.parametrize("ref,ans", NOT_EQUAL)
def test_not_equal(ref, ans):
    r = check(ref, ans)
    assert not r.equal, r.reason


def test_symmetric_on_examples():
    for ref, ans in EQUAL[:12]:
        assert is_equal(ans, ref), (ans, ref)


def test_require_units():
    assert is_equal("3 hours", "3")
    assert not is_equal("3 hours", "3", require_units=True)


def test_reason_is_human():
    assert check("180 minutes", "3 hours").reason == "3 hours = 180 minutes (unit conversion)"


def test_extract_answer():
    assert extract_answer("so x = 2, hence \\boxed{\\frac{1}{2}}.") == "\\frac{1}{2}"
    assert extract_answer("blah\n#### 42") == "42"
    assert extract_answer("The answer is 3 hours.") == "3 hours"
    assert extract_answer("we get 3 then 7") == "7"
    assert extract_answer("\\boxed{\\frac{a}{b}} and \\boxed{x^{2}}") == "x^{2}"


def test_math_reward_trl_shapes():
    comps = ["... \\boxed{180 \\text{ minutes}}", [{"role": "assistant", "content": "Answer: 1 g"}]]
    assert math_reward(comps, answer=["3 hours", "1 kg"]) == [1.0, 0.0]


def test_math_reward_needs_reference():
    with pytest.raises(ValueError):
        math_reward(["1"])
