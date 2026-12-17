"""AVP Minimal Five-Engine Independent Verification Gate.

Conjunctive: all five engines must PASS. Issues a VerificationReceipt only then.
Does not execute code; only judges evidence against the frozen GoalContract.
"""

from adf.avp.gate import run_avp_gate

__all__ = ["run_avp_gate"]
