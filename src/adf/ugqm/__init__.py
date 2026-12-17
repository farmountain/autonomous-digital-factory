"""UGQM Minimal Engine — deterministic Goal qualification (UGC v0.1).

No LLM decision. Turns a raw goal into a frozen GoalContract or an explicit
FAIL / INCONCLUSIVE.
"""

from adf.ugqm.engine import qualify_goal

__all__ = ["qualify_goal"]
