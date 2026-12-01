"""W13-L5 — hook policy: scope, budget and stop gate."""

from __future__ import annotations

from adf.cec.hooks import HookPolicy, post_tool_use, pre_tool_use, stop_gate


def policy(**overrides) -> HookPolicy:
    base = dict(
        active_task="TASK-1",
        allowed_files=("src/a.py", "tests/test_a.py"),
        changed_files=(),
        tests_run=True,
        evidence_valid=True,
        security_passed=True,
    )
    base.update(overrides)
    return HookPolicy(**base)


def test_allowed_write_and_complete_stop_gate():
    allowed, reason = pre_tool_use(policy(), "write", "src/a.py")
    assert allowed is True and reason == ""
    ok, reasons = stop_gate(policy())
    assert ok is True and reasons == ()


def test_post_tool_use_records_the_event():
    event = post_tool_use(policy(changed_files=("src/a.py",)), "write", "src/a.py")
    assert event["task"] == "TASK-1"
    assert event["changed_files"] == ["src/a.py"]


def test_negative_no_active_task_or_out_of_scope_file_is_blocked():
    assert pre_tool_use(policy(active_task=""), "write", "src/a.py")[0] is False
    allowed, reason = pre_tool_use(policy(), "write", "docs/readme.md")
    assert allowed is False and "not allowed" in reason


def test_negative_file_budget_is_enforced():
    allowed, reason = pre_tool_use(
        policy(
            allowed_files=tuple(f"src/f{i}.py" for i in range(5)) + ("src/new.py",),
            changed_files=tuple(f"src/f{i}.py" for i in range(5)),
        ),
        "write",
        "src/new.py",
    )
    assert allowed is False
    assert "budget" in reason


def test_negative_stop_gate_blocks_unverified_work():
    ok, reasons = stop_gate(policy(tests_run=False, evidence_valid=False))
    assert ok is False
    assert any("tests" in reason for reason in reasons)
    assert any("evidence" in reason for reason in reasons)
