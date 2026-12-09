"""mathcheck: is this math answer right? Unit-aware, strict about rounding, and it tells you why."""

from .core import Result, check, is_equal, normalize
from .reward import extract_answer, math_reward

__version__ = "0.1.0"
__all__ = ["Result", "check", "is_equal", "normalize", "extract_answer", "math_reward", "bench_checker"]


def bench_checker(reference: str, answer: str) -> bool:
    """Adapter for mathcheck-bench: `mathcheck-bench run --checker mathcheck:bench_checker`."""
    return is_equal(reference, answer)
