from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path
from typing import Any


PLUGIN_NAME = "bnsh-windows-agent"
MARKETPLACE_NAME = "bnsh-local"
PERSONAL_PLUGIN_RELATIVE = Path(".codex") / "plugins" / PLUGIN_NAME
MARKETPLACE_RELATIVE = Path(".agents") / "plugins" / "marketplace.json"


def _atomic_json_write(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def install_plugin(repo_root: Path, home: Path | None = None) -> Path:
    home = home or Path.home()
    source = repo_root / "plugins" / PLUGIN_NAME
    manifest = source / "plugin.json"
    mcp_config = source / "mcp.json"
    if not manifest.is_file() or not mcp_config.is_file():
        raise FileNotFoundError("BNSh ChatGPT Desktop plugin package is incomplete")

    # Parse both package manifests before copying anything.
    json.loads(manifest.read_text(encoding="utf-8"))
    json.loads(mcp_config.read_text(encoding="utf-8"))

    plugin_destination = home / PERSONAL_PLUGIN_RELATIVE
    plugin_destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(source, plugin_destination, dirs_exist_ok=True)

    marketplace_path = home / MARKETPLACE_RELATIVE
    if marketplace_path.exists():
        marketplace = json.loads(marketplace_path.read_text(encoding="utf-8"))
        if not isinstance(marketplace, dict):
            raise ValueError("Personal plugin marketplace must contain a JSON object")
    else:
        marketplace = {
            "name": MARKETPLACE_NAME,
            "interface": {"displayName": "BNSh Local"},
            "plugins": [],
        }

    plugins = marketplace.setdefault("plugins", [])
    if not isinstance(plugins, list):
        raise ValueError("Personal marketplace plugins field must be a list")

    entry = {
        "name": PLUGIN_NAME,
        "source": {
            "source": "local",
            "path": "./.codex/plugins/bnsh-windows-agent",
        },
        "policy": {
            "installation": "AVAILABLE",
            "authentication": "ON_INSTALL",
        },
        "category": "Productivity",
    }
    marketplace["plugins"] = [
        item for item in plugins
        if not (isinstance(item, dict) and item.get("name") == PLUGIN_NAME)
    ] + [entry]
    marketplace.setdefault("name", MARKETPLACE_NAME)
    marketplace.setdefault("interface", {"displayName": "BNSh Local"})
    _atomic_json_write(marketplace_path, marketplace)
    return plugin_destination


def uninstall_plugin(home: Path | None = None) -> None:
    home = home or Path.home()
    marketplace_path = home / MARKETPLACE_RELATIVE
    if marketplace_path.exists():
        marketplace = json.loads(marketplace_path.read_text(encoding="utf-8"))
        if isinstance(marketplace, dict) and isinstance(marketplace.get("plugins"), list):
            marketplace["plugins"] = [
                item for item in marketplace["plugins"]
                if not (isinstance(item, dict) and item.get("name") == PLUGIN_NAME)
            ]
            _atomic_json_write(marketplace_path, marketplace)

    plugin_destination = home / PERSONAL_PLUGIN_RELATIVE
    if plugin_destination.exists():
        shutil.rmtree(plugin_destination)


def main() -> int:
    parser = argparse.ArgumentParser(description="Register or remove the BNSh ChatGPT Desktop local plugin")
    subparsers = parser.add_subparsers(dest="command", required=True)
    install_parser = subparsers.add_parser("install")
    install_parser.add_argument("--repo-root", type=Path, required=True)
    subparsers.add_parser("uninstall")
    args = parser.parse_args()

    if args.command == "install":
        destination = install_plugin(args.repo_root.resolve())
        print(f"BNSh ChatGPT Desktop plugin registered at {destination}")
    else:
        uninstall_plugin()
        print("BNSh ChatGPT Desktop plugin removed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
