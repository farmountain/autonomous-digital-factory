import io
import json
import os
import runpy
import subprocess
import sys
import warnings
from pathlib import Path

import pytest

from adf.mcp import readonly_server as srv

ROOT = Path(__file__).resolve().parents[1]


def rpc_process(state_file: Path) -> subprocess.Popen:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(ROOT / "src")
    env["ADF_STATE_FILE"] = str(state_file)

    return subprocess.Popen(
        [sys.executable, "-m", "adf.mcp.readonly_server"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        env=env,
    )


def rpc(process: subprocess.Popen, request: dict) -> dict:
    process.stdin.write(json.dumps(request) + "\n")
    process.stdin.flush()
    return json.loads(process.stdout.readline())


def write_state(path: Path) -> None:
    path.write_text(
        json.dumps(
            {
                "tasks": {"ADF-W3-001": {"id": "ADF-W3-001", "status": "VERIFIED"}},
                "plans": {"PLAN-1": {"id": "PLAN-1"}},
                "artifacts": {},
                "executions": {
                    "exec-1": {"execution_id": "exec-1", "status": "VERIFIED"}
                },
                "evidence": [
                    {"evidence_id": "e1", "task_id": "ADF-W3-001", "status": "PASSED"}
                ],
            }
        )
    )


def test_initialize_reports_protocol_and_server(tmp_path: Path):
    state = tmp_path / "state.json"
    write_state(state)
    process = rpc_process(state)

    try:
        response = rpc(process, {"jsonrpc": "2.0", "id": 1, "method": "initialize"})
    finally:
        process.stdin.close()
        process.wait(timeout=10)

    assert response["result"]["protocolVersion"]
    assert response["result"]["serverInfo"]["name"] == "adf-readonly"


def test_tools_list_exposes_only_read_tools(tmp_path: Path):
    state = tmp_path / "state.json"
    write_state(state)
    process = rpc_process(state)

    try:
        response = rpc(process, {"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    finally:
        process.stdin.close()
        process.wait(timeout=10)

    names = {tool["name"] for tool in response["result"]["tools"]}

    assert names == {
        "adf_get_task",
        "adf_get_plan",
        "adf_get_artifact",
        "adf_get_evidence",
        "adf_get_execution_status",
    }
    for tool in response["result"]["tools"]:
        assert tool["inputSchema"]["additionalProperties"] is False


def test_get_task_returns_the_record(tmp_path: Path):
    state = tmp_path / "state.json"
    write_state(state)
    process = rpc_process(state)

    try:
        response = rpc(
            process,
            {
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {
                    "name": "adf_get_task",
                    "arguments": {"task_id": "ADF-W3-001"},
                },
            },
        )
    finally:
        process.stdin.close()
        process.wait(timeout=10)

    payload = json.loads(response["result"]["content"][0]["text"])
    assert payload["id"] == "ADF-W3-001"
    assert response["result"]["isError"] is False


def test_unknown_task_returns_an_error_result(tmp_path: Path):
    state = tmp_path / "state.json"
    write_state(state)
    process = rpc_process(state)

    try:
        response = rpc(
            process,
            {
                "jsonrpc": "2.0",
                "id": 4,
                "method": "tools/call",
                "params": {
                    "name": "adf_get_task",
                    "arguments": {"task_id": "NOPE"},
                },
            },
        )
    finally:
        process.stdin.close()
        process.wait(timeout=10)

    assert response["result"]["isError"] is True


def test_unknown_method_returns_jsonrpc_error(tmp_path: Path):
    state = tmp_path / "state.json"
    write_state(state)
    process = rpc_process(state)

    try:
        response = rpc(
            process,
            {"jsonrpc": "2.0", "id": 5, "method": "tools/write_something"},
        )
    finally:
        process.stdin.close()
        process.wait(timeout=10)

    assert response["error"]["code"] == -32601


def test_handle_initialize_in_process():
    response = srv.handle({"jsonrpc": "2.0", "id": 1, "method": "initialize"}, {})

    assert response["result"]["serverInfo"]["name"] == "adf-readonly"


def test_handle_tools_list_in_process():
    response = srv.handle({"jsonrpc": "2.0", "id": 2, "method": "tools/list"}, {})

    assert len(response["result"]["tools"]) == 5


def test_call_tool_unknown_name_is_an_error():
    result = srv.call_tool("adf_write_task", {}, {})

    assert result["isError"] is True
    assert "Unknown tool" in result["content"][0]["text"]


def test_call_tool_missing_record_is_an_error():
    result = srv.call_tool("adf_get_task", {"task_id": "NOPE"}, {"tasks": {}})

    assert result["isError"] is True
    assert "No task with id" in result["content"][0]["text"]


def test_call_tool_plan_artifact_and_execution():
    state = {
        "plans": {"P1": {"id": "P1"}},
        "artifacts": {"A1": {"id": "A1"}},
        "executions": {"E1": {"id": "E1"}},
    }

    assert srv.call_tool("adf_get_plan", {"plan_id": "P1"}, state)["isError"] is False
    assert (
        srv.call_tool("adf_get_artifact", {"artifact_id": "A1"}, state)["isError"]
        is False
    )
    assert (
        srv.call_tool("adf_get_execution_status", {"execution_id": "E1"}, state)[
            "isError"
        ]
        is False
    )


def test_call_tool_evidence_lists_records_for_a_task():
    state = {
        "evidence": [
            {"evidence_id": "e1", "task_id": "T1"},
            {"evidence_id": "e2", "task_id": "T2"},
        ]
    }

    result = srv.call_tool("adf_get_evidence", {"task_id": "T1"}, state)
    payload = json.loads(result["content"][0]["text"])

    assert [item["evidence_id"] for item in payload] == ["e1"]
    assert result["isError"] is False

    empty = srv.call_tool("adf_get_evidence", {"task_id": "NOPE"}, state)
    assert empty["isError"] is True


def test_handle_unknown_method_returns_error():
    response = srv.handle({"jsonrpc": "2.0", "id": 9, "method": "tools/write"}, {})

    assert response["error"]["code"] == -32601


def test_handle_notification_returns_none():
    assert (
        srv.handle({"jsonrpc": "2.0", "method": "notifications/initialized"}, {})
        is None
    )


def test_load_state_missing_and_invalid(tmp_path: Path):
    missing = tmp_path / "missing.json"
    assert srv.load_state(missing) == {}

    broken = tmp_path / "broken.json"
    broken.write_text("not json")
    assert srv.load_state(broken) == {}


def test_main_processes_lines_and_reports_parse_errors(
    tmp_path: Path, monkeypatch, capsys
):
    state = tmp_path / "state.json"
    write_state(state)
    monkeypatch.setenv("ADF_STATE_FILE", str(state))
    monkeypatch.setattr(
        "sys.stdin",
        io.StringIO('{"jsonrpc":"2.0","id":1,"method":"tools/list"}\n\nnot-json\n'),
    )

    assert srv.main() == 0

    lines = capsys.readouterr().out.strip().splitlines()
    assert len(lines) == 2
    assert json.loads(lines[1])["error"]["code"] == -32700


def test_handle_tools_call_in_process():
    state = {"tasks": {"T1": {"id": "T1"}}}

    response = srv.handle(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": "adf_get_task", "arguments": {"task_id": "T1"}},
        },
        state,
    )

    assert response["result"]["isError"] is False


def test_main_skips_notifications(tmp_path: Path, monkeypatch, capsys):
    monkeypatch.setenv("ADF_STATE_FILE", str(tmp_path / "none.json"))
    monkeypatch.setattr(
        "sys.stdin",
        io.StringIO('{"jsonrpc":"2.0","method":"notifications/initialized"}\n'),
    )

    assert srv.main() == 0
    assert capsys.readouterr().out == ""


def test_module_entrypoint_exits_zero(monkeypatch):
    monkeypatch.setattr("sys.stdin", io.StringIO(""))

    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        with pytest.raises(SystemExit) as excinfo:
            runpy.run_module("adf.mcp.readonly_server", run_name="__main__")

    assert excinfo.value.code == 0
