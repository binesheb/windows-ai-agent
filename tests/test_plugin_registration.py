from __future__ import annotations

import json
from pathlib import Path

from tools.manage_plugin import install_plugin, uninstall_plugin


REPO_ROOT = Path(__file__).resolve().parents[1]


def test_plugin_manifests_are_valid_and_use_local_stdio():
    plugin_root = REPO_ROOT / "plugins" / "bnsh-windows-agent"
    manifest = json.loads((plugin_root / "plugin.json").read_text(encoding="utf-8"))
    mcp_config = json.loads((plugin_root / "mcp.json").read_text(encoding="utf-8"))

    assert manifest["name"] == "bnsh-windows-agent"
    assert manifest["extensions"]["com.openai"]["onboardingSkill"] == "./skills/development/SKILL.md"
    server = mcp_config["mcpServers"]["bnsh-windows-agent"]
    assert server["type"] == "stdio"
    assert server["command"] == "powershell.exe"
    assert "${PLUGIN_ROOT}" in server["args"][-1]


def test_install_plugin_preserves_existing_marketplace_entries(tmp_path):
    repo_root = tmp_path / "repo"
    plugin_source = repo_root / "plugins" / "bnsh-windows-agent"
    plugin_source.mkdir(parents=True)
    (plugin_source / "plugin.json").write_text('{"name":"bnsh-windows-agent"}', encoding="utf-8")
    (plugin_source / "mcp.json").write_text('{"mcpServers":{}}', encoding="utf-8")

    home = tmp_path / "home"
    marketplace_path = home / ".agents" / "plugins" / "marketplace.json"
    marketplace_path.parent.mkdir(parents=True)
    marketplace_path.write_text(
        json.dumps({
            "name": "existing-marketplace",
            "interface": {"displayName": "Existing"},
            "plugins": [{
                "name": "keep-this",
                "source": {"source": "local", "path": "./.codex/plugins/keep-this"},
                "policy": {"installation": "AVAILABLE", "authentication": "ON_INSTALL"},
                "category": "Productivity",
            }],
        }),
        encoding="utf-8",
    )

    destination = install_plugin(repo_root, home)
    marketplace = json.loads(marketplace_path.read_text(encoding="utf-8"))

    assert destination.is_dir()
    assert {item["name"] for item in marketplace["plugins"]} == {
        "keep-this", "bnsh-windows-agent"
    }
    bnsh = next(item for item in marketplace["plugins"] if item["name"] == "bnsh-windows-agent")
    assert bnsh["source"]["path"] == "./.codex/plugins/bnsh-windows-agent"


def test_uninstall_plugin_removes_only_bnsh_entry(tmp_path):
    home = tmp_path / "home"
    plugin_destination = home / ".codex" / "plugins" / "bnsh-windows-agent"
    plugin_destination.mkdir(parents=True)
    (plugin_destination / "plugin.json").write_text("{}", encoding="utf-8")
    marketplace_path = home / ".agents" / "plugins" / "marketplace.json"
    marketplace_path.parent.mkdir(parents=True)
    marketplace_path.write_text(
        json.dumps({
            "name": "existing-marketplace",
            "plugins": [
                {"name": "bnsh-windows-agent"},
                {"name": "keep-this"},
            ],
        }),
        encoding="utf-8",
    )

    uninstall_plugin(home)
    marketplace = json.loads(marketplace_path.read_text(encoding="utf-8"))

    assert not plugin_destination.exists()
    assert [item["name"] for item in marketplace["plugins"]] == ["keep-this"]


def test_repo_marketplace_points_to_bundled_plugin():
    marketplace = json.loads(
        (REPO_ROOT / ".agents" / "plugins" / "marketplace.json").read_text(encoding="utf-8")
    )
    entry = next(item for item in marketplace["plugins"] if item["name"] == "bnsh-windows-agent")
    assert entry["source"]["source"] == "local"
    assert entry["source"]["path"] == "./plugins/bnsh-windows-agent"
    assert entry["policy"]["installation"] == "AVAILABLE"
