<h1 align="center">mathcheck</h1>

<p align="center"><b>Is the model's math answer right? A strict, unit-aware answer checker and RL reward for LLMs, and it tells you <i>why</i>.</b></p>

<p align="center">
  <a href="https://pypi.org/project/mathcheck/"><img src="https://img.shields.io/pypi/v/mathcheck" alt="PyPI"></a>
  <a href="https://github.com/Harish-Mathematican/mathcheck/actions"><img src="https://github.com/Harish-Mathematican/mathcheck/actions/workflows/tests.yml/badge.svg" alt="tests"></a>
  <img src="https://img.shields.io/badge/license-Apache--2.0-blue" alt="license">
</p>

<p align="center"><img src="assets/hero.png" alt="mathcheck vs Math-Verify on tricky answers" width="900"></p>

```bash
pip install mathcheck
mathcheck "3 hours" "180 minutes"   # ✓ equal  180 minutes = 3 hours (unit conversion)
mathcheck "1 kg" "1 g"              # ✗ not equal  1 g ≠ 1 kg
mathcheck --demo                    # the table above
```

## Why

Every math benchmark and every RL-with-verifiable-rewards run (GRPO, DeepSeek-R1 style) has a small function that decides whether the model's answer is right. If that function says `1 kg = 1 g`, your benchmark score is inflated. If it says `3 hours ≠ 180 minutes`, your model is punished for a correct answer. In RL, the policy learns whatever the checker rewards.

The most robust open checker, [Math-Verify](https://github.com/huggingface/Math-Verify), is excellent at algebra and LaTeX. By design it strips units and rounds decimals, which is the right call for leaderboard scoring and the wrong one for a reward. `mathcheck` keeps Math-Verify for symbolic math and adds the strict layers on top.

## Python

```python
from mathcheck import check, is_equal

check("180 minutes", "3 hours")
# Result(equal=True, reason='3 hours = 180 minutes (unit conversion)')

is_equal("\\frac{1}{7}", "0.142857")   # False: rounded, not exact
is_equal("(0, 1]", "0 < x \\le 1")     # True: same set
is_equal("3 hours", "3")               # True: unit omitted (strict: require_units=True)
```

## As a GRPO reward (TRL)

```python
from mathcheck import math_reward
from trl import GRPOTrainer

trainer = GRPOTrainer(model="Qwen/Qwen2.5-0.5B-Instruct",
                      reward_funcs=[math_reward],      # 1.0 if the final answer matches
                      train_dataset=ds)                # needs an "answer" column
```

`math_reward` pulls the final answer from each completion (last `\boxed{}`, then `Answer: ...` / `#### ...`, then the last number) and accepts plain strings or chat messages. Full script: [examples/grpo_trl.py](examples/grpo_trl.py).

## What it understands

| | example | verdict |
|---|---|---|
| unit conversion | `3 hours` vs `180 minutes`, `60 km/h` vs `1 km/min`, `500 mL` vs `0.5 L` | same |
| wrong units | `1 kg` vs `1 g`, `12 cm²` vs `12 cm`, `$50` vs `50 cents` | different |
| temperature | `25°C` vs `77°F` | same |
| angles | `π/4` vs `45°`, `0.5°` vs `30'`, `1 rad` vs `1°` | same, same, different |
| exact numbers | `1/3` vs `0.\overline{3}`, `3/4` vs `75%`, `1/7` vs `0.142857` | same, same, different |
| big numbers | `1000000` vs `1e6` vs `1 million` vs `1,000,000` | same |
| sets and inequalities | `(0, 1]` vs `0 < x \le 1`, `\|x\| > 1` vs `(-∞,-1)∪(1,∞)` | same |
| complex numbers | `e^{iπ}` vs `-1`, `2i` vs `2j` | same |
| multiple choice | `C` vs `Option (C)` | same |
| everything else | algebra, tuples, matrices, equations (via Math-Verify) | |

## How good is it?

Scored with [mathcheck-bench](https://github.com/Harish-Mathematican/mathcheck-bench), a labeled suite of tricky answer pairs:

| checker | hand-written (301) | all 1,076 cases | false accepts | ms/case |
|---|---|---|---|---|
| **mathcheck 0.1** | **97.0%** | **99.2%** | **0** | 9 |
| Math-Verify 0.9 (default) | 74.4% | 82.9% | 32 | 6 |

```bash
pip install mathcheck mathcheck-bench
mathcheck-bench run --checker mathcheck:bench_checker --source all
```

Honest caveat: mathcheck was built while looking at this suite, so these numbers are an upper bound. The next milestone is a held-out test on real model outputs. Please [open an issue](https://github.com/Harish-Mathematican/mathcheck/issues/new) with any pair it gets wrong; each one becomes a test.

Known gaps: `x^2 + C` vs `x^2 + K` (renamed constants), `I` as the identity matrix, `\ln(ab)` vs `\ln a + \ln b`.

## Contributing

The best contribution is a pair it gets wrong. Add it to `tests/test_check.py` (`EQUAL` or `NOT_EQUAL`), make it pass, open a PR. New units are one line in `src/mathcheck/units.py`.

## Credits

Built on [Math-Verify](https://github.com/huggingface/Math-Verify) and [SymPy](https://www.sympy.org). Apache-2.0.
