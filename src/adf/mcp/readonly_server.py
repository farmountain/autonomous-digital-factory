"""Read-only MCP server over stdio (Week 3 section 9).

Implements the JSON-RPC subset Claude Code needs: initialize, tools/list and
tools/call. Every tool is read-only by construction; there is no write path.
State is read from a JSON file (ADF_STATE_FILE, default evidence/state.json).
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

PROTOCOL_VERSION = "2024-11-05"

TOOLS: list[dict[str, Any]] = [
    {
        "name": "adf_get_task",
        "description": "Read one ADF task by its identifier.",
        "inputSchema": {
            "type": "object",
            "properties": {"task_id": {"type": "string"}},
            "required": ["task_id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "adf_get_plan",
        "description": "Read one ADF plan by its identifier.",
        "inputSchema": {
            "type": "object",
            "properties": {"plan_id": {"type": "string"}},
            "required": ["plan_id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "adf_get_artifact",
        "description": "Read one ADF artifact by its identifier.",
        "inputSchema": {
            "type": "object",
            "properties": {"artifact_id": {"type": "string"}},
            "required": ["artifact_id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "adf_get_evidence",
        "description": "List evidence records for a task.",
        "inputSchema": {
            "type": "object",
            "properties": {"task_id": {"type": "string"}},
            "required": ["task_id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "adf_get_execution_status",
        "description": "Read the execution status of an execution id.",
        "inputSchema": {
            "type": "object",
            "properties": {"execution_id": {"type": "string"}},
            "required": ["execution_id"],
            "additionalProperties": False,
        },
    },
]

_KEY_BY_TOOL = {
    "adf_get_task": ("tasks", "task_id"),
    "adf_get_plan": ("plans", "plan_id"),
    "adf_get_artifact": ("artifacts", "artifact_id"),
    "adf_get_execution_status": ("executions", "execution_id"),
}


def load_state(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}

    try:
        return json.loads(path.read_text())
    except json.JSONDecodeError:
        return {}


def call_tool(name: str, arguments: dict[str, Any], state: dict[str, Any]) -> dict:
    if name == "adf_get_evidence":
        task_id = arguments.get("task_id", "")
        records = [
            item for item in state.get("evidence", []) if item.get("task_id") == task_id
        ]
        return {
            "content": [{"type": "text", "text": json.dumps(records)}],
            "isError": not bool(records),
        }

    mapping = _KEY_BY_TOOL.get(name)

    if mapping is None:
        return {
            "content": [{"type": "text", "text": f"Unknown tool: {name}"}],
            "isError": True,
        }

    key, id_field = mapping
    identifier = arguments.get(id_field, "")
    record = state.get(key, {}).get(identifier)

    if record is None:
        return {
            "content": [
                {"type": "text", "text": f"No {key[:-1]} with id {identifier!r}"}
            ],
            "isError": True,
        }

    return {
        "content": [{"type": "text", "text": json.dumps(record)}],
        "isError": False,
    }


def handle(request: dict[str, Any], state: dict[str, Any]) -> dict[str, Any] | None:
    method = request.get("method")
    request_id = request.get("id")

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": request_id,
            "result": {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "adf-readonly", "version": "0.1.0"},
            },
        }

    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": request_id, "result": {"tools": TOOLS}}

    if method == "tools/call":
        params = request.get("params", {})
        result = call_tool(
            params.get("name", ""), params.get("arguments", {}) or {}, state
        )
        return {"jsonrpc": "2.0", "id": request_id, "result": result}

    if request_id is None:
        return None

    return {
        "jsonrpc": "2.0",
        "id": request_id,
        "error": {"code": -32601, "message": f"Method not found: {method}"},
    }


def main() -> int:
    state_path = Path(os.environ.get("ADF_STATE_FILE", "evidence/state.json"))
    state = load_state(state_path)

    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue

        try:
            request = json.loads(line)
        except json.JSONDecodeError:
            response = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32700, "message": "Parse error"},
            }
        else:
            response = handle(request, state)

        if response is not None:
            sys.stdout.write(json.dumps(response) + "\n")
            sys.stdout.flush()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
