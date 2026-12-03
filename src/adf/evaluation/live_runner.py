"""Live ADF-50 runner: Claude Code plans, ADF validates (W6-D2 extension).

Acceptance is deterministic and independent of the model: every criterion must be
covered, predecessor ids must exist, the graph must be acyclic, and each task
must carry an evidence requirement. A model claim is never the verdict.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from pathlib import Path

from adf.cec.live import ClaudeCodeClient, SessionError, provenance
from adf.evaluation.benchmark import Arm, BenchmarkTask, TaskOutcome


def extract_json(text: str) -> dict:
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("no JSON object in response")
    return json.loads(text[start : end + 1])


def validate_plan(task: BenchmarkTask, text: str) -> tuple[bool, str]:
    try:
        plan = extract_json(text)
    except (ValueError, json.JSONDecodeError) as error:
        return False, f"invalid-json: {error}"

    tasks = plan.get("tasks")
    if not isinstance(tasks, list) or not tasks:
        return False, "schema: tasks missing"

    ids: list[str] = []
    covered: set[int] = set()
    graph: dict[str, list[str]] = {}
    for item in tasks:
        if not isinstance(item, dict):
            return False, "schema: task is not an object"
        task_id = item.get("id")
        if not isinstance(task_id, str) or not task_id:
            return False, "schema: task id missing"
        if task_id in ids:
            return False, f"duplicate task id {task_id}"
        ids.append(task_id)
        predecessors = item.get("predecessors", [])
        if not isinstance(predecessors, list) or not all(
            isinstance(p, str) for p in predecessors
        ):
            return False, f"schema: predecessors invalid for {task_id}"
        graph[task_id] = predecessors
        indexes = item.get("acceptance_criteria", [])
        if not isinstance(indexes, list) or not all(
            isinstance(i, int) for i in indexes
        ):
            return False, f"schema: acceptance_criteria invalid for {task_id}"
        covered.update(indexes)
        if not item.get("evidence"):
            return False, f"missing evidence for {task_id}"

    for task_id, predecessors in graph.items():
        for predecessor in predecessors:
            if predecessor not in graph:
                return False, f"unknown predecessor {predecessor} for {task_id}"
            if predecessor == task_id:
                return False, f"self dependency {task_id}"

    state: dict[str, int] = {}

    def visit(node: str) -> bool:
        if state.get(node) == 1:
            return False
        if state.get(node) == 2:
            return True
        state[node] = 1
        for predecessor in graph[node]:
            if not visit(predecessor):
                return False
        state[node] = 2
        return True

    for node in graph:
        if not visit(node):
            return False, "dependency cycle"

    required = set(range(1, len(task.acceptance_criteria) + 1))
    if not required.issubset(covered):
        missing = sorted(required - covered)
        return False, f"acceptance criteria not covered: {missing}"
    return True, "accepted"


@dataclass
class LivePlanRunner:
    client: ClaudeCodeClient
    cwd: Path
    max_session_retries: int = 2
    records: list[dict] = field(default_factory=list)
    provenance: dict = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.provenance:
            self.provenance = provenance(self.cwd, self.client)

    def _prompt(self, task: BenchmarkTask) -> str:
        criteria = "\n".join(
            f"{index}. {criterion}"
            for index, criterion in enumerate(task.acceptance_criteria, 1)
        )
        return (
            "You are executing an ADF-50 planning task. "
            "Return only one JSON object, no prose.\n"
            f"Task: {task.task_id} ({task.category})\n"
            f"Goal: {task.goal}\n"
            f"Acceptance criteria:\n{criteria}\n"
            'Schema: {"tasks":[{"id":"T1","predecessors":[],'
            '"acceptance_criteria":[1,2],"evidence":"what proves it"}]}\n'
            f"Every criterion index 1..{len(task.acceptance_criteria)} must appear "
            "at least once, every predecessor must be a declared task id, and the "
            "graph must be acyclic."
        )

    def __call__(self, task: BenchmarkTask, arm: Arm) -> TaskOutcome:
        session = None
        attempts = 0
        last_error = ""
        while attempts <= self.max_session_retries and session is None:
            attempts += 1
            try:
                session = self.client.run(self._prompt(task), self.cwd, max_turns=1)
            except (SessionError, TimeoutError) as error:
                last_error = str(error)
                if attempts <= self.max_session_retries:
                    time.sleep(1.0)
        if session is None:
            self.records.append(
                {"task_id": task.task_id, "failure": last_error, "attempts": attempts}
            )
            return TaskOutcome(
                task.task_id, False, hard_gate_failed=True, failure_class="session"
            )

        accepted, reason = validate_plan(task, session.text)
        self.records.append(
            {
                "task_id": task.task_id,
                "accepted": accepted,
                "reason": reason,
                "session_id": session.session_id,
                "model": session.model,
                "cost_usd": session.cost_usd,
                "response_chars": len(session.text),
                "response": session.text,
                "attempts": attempts,
            }
        )
        return TaskOutcome(
            task.task_id,
            accepted,
            hard_gate_failed=not accepted
            and reason.startswith(("schema", "invalid-json")),
            cost_usd=session.cost_usd,
            failure_class="" if accepted else reason.split(":")[0],
        )
