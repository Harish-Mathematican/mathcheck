"""Pull the final answer out of a model's response, and score it as an RL reward.

`math_reward` has the signature TRL's GRPOTrainer expects, so it drops straight in:

    from mathcheck import math_reward
    trainer = GRPOTrainer(model=..., reward_funcs=[math_reward], train_dataset=ds)

The dataset needs an `answer` (or `solution`) column with the reference answer.
"""

from __future__ import annotations

import re
from typing import Any, List, Optional, Sequence

from .core import check


def _last_boxed(text: str) -> Optional[str]:
    i = max(text.rfind("\\boxed"), text.rfind("\\fbox"))
    if i < 0:
        return None
    j = text.find("{", i)
    if j < 0:
        return None
    depth = 0
    for k in range(j, len(text)):
        if text[k] == "{":
            depth += 1
        elif text[k] == "}":
            depth -= 1
            if depth == 0:
                return text[j + 1 : k].strip()
    return None


def extract_answer(text: str) -> Optional[str]:
    """Best guess at the final answer in a model response.

    Order: last \\boxed{...}; then "answer is X" / "Answer: X" / "#### X";
    then the last number in the text.
    """
    if text is None:
        return None
    boxed = _last_boxed(text)
    if boxed is not None:
        return boxed
    for pat in (
        r"####\s*(.+)",
        r"(?:final answer|answer)\s*(?:is|:)\s*[:]?\s*(.+)",
    ):
        found = re.findall(pat, text, flags=re.I)
        if found:
            ans = found[-1].strip().splitlines()[0].strip()
            return ans.rstrip(".").strip("* ").strip()
    nums = re.findall(r"-?\d[\d,]*(?:\.\d+)?(?:/\d+)?", text)
    return nums[-1] if nums else None


def _text(completion: Any) -> str:
    # TRL passes either strings or chat messages [{"role": ..., "content": ...}]
    if isinstance(completion, str):
        return completion
    if isinstance(completion, list) and completion and isinstance(completion[-1], dict):
        return str(completion[-1].get("content", ""))
    return str(completion)


def math_reward(
    completions: Sequence[Any],
    answer: Optional[Sequence[str]] = None,
    solution: Optional[Sequence[str]] = None,
    **kwargs: Any,
) -> List[float]:
    """1.0 when the extracted answer matches the reference, else 0.0."""
    refs = answer if answer is not None else solution
    if refs is None:
        raise ValueError("math_reward needs an 'answer' or 'solution' column in the dataset")
    out = []
    for comp, ref in zip(completions, refs):
        pred = extract_answer(_text(comp))
        ref_ans = extract_answer(ref) if "\\boxed" in str(ref) else str(ref)
        out.append(1.0 if pred is not None and check(ref_ans, pred) else 0.0)
    return out
