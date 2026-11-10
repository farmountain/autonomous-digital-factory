import json
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
CLAUDE_DIR = ROOT / ".claude"


def frontmatter(path: Path) -> dict:
    text = path.read_text()
    _, _, rest = text.partition("---")
    block, _, _ = rest.partition("---")
    return yaml.safe_load(block) or {}


def test_claude_md_carries_the_core_rules():
    # The full Week 3 expansion is staged at
    # docs/evidence/CLAUDE-md-proposed-week3.md: CLAUDE.md is a protected
    # agent-instruction file and the write needs explicit user approval.
    text = (ROOT / "CLAUDE.md").read_text()

    for phrase in (
        "No task can be accepted without evidence",
        "Tests must not be weakened",
        "Never expose secrets",
    ):
        assert phrase in text


def test_five_rules_exist():
    rules = sorted((CLAUDE_DIR / "rules").glob("*.md"))

    assert {path.name for path in rules} == {
        "architecture.md",
        "python.md",
        "testing.md",
        "security.md",
        "evidence.md",
    }


def test_four_skills_have_trigger_frontmatter():
    skills = sorted((CLAUDE_DIR / "skills").glob("*/SKILL.md"))

    assert len(skills) == 4

    for path in skills:
        meta = frontmatter(path)
        assert meta.get("name"), path
        assert len(meta.get("description", "")) > 20, path


def test_four_agents_exist_with_names():
    agents = sorted((CLAUDE_DIR / "agents").glob("*.md"))

    assert {path.stem for path in agents} == {
        "architect",
        "implementer",
        "test-engineer",
        "security-reviewer",
    }
    for path in agents:
        assert frontmatter(path).get("name"), path


def test_settings_deny_dangerous_paths_and_wire_the_guard():
    settings = json.loads((CLAUDE_DIR / "settings.json").read_text())

    deny = settings["permissions"]["deny"]
    assert "Read(./.env)" in deny
    assert any("production" in entry for entry in deny)

    pre_tool = settings["hooks"]["PreToolUse"][0]
    assert pre_tool["matcher"] == "Bash"
    assert "guard_command.py" in pre_tool["hooks"][0]["command"]


def test_mcp_config_is_read_only():
    config = json.loads((ROOT / ".mcp.json").read_text())
    server = config["mcpServers"]["adf-readonly"]

    assert server["env"]["ADF_MODE"] == "READ_ONLY"
    assert server["args"][-1] == "adf.mcp.readonly_server"


def test_mcp_registry_disables_production():
    registry_path = ROOT / "docs/architecture/mcp-registry.yaml"
    registry = yaml.safe_load(registry_path.read_text())

    assert registry["mcp_servers"]["production"]["enabled"] is False
    assert registry["mcp_servers"]["adf-readonly"]["trust_level"] == "L0"


def test_sandbox_drops_privileges_and_network():
    compose = yaml.safe_load((ROOT / "compose.yaml").read_text())
    service = compose["services"]["adf-verifier"]

    assert service["read_only"] is True
    assert service["network_mode"] == "none"
    assert "ALL" in service["cap_drop"]
    assert "no-new-privileges:true" in service["security_opt"]
