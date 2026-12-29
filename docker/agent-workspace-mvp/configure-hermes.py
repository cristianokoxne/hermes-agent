"""Install the local Hermes/Camofox and Agent Workspace MCP configuration."""

from __future__ import annotations

import argparse
import os
import re
import shutil
import tempfile
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parent
RUNTIME_ENV = ROOT / ".runtime" / "default.env"
MCP_SERVER = ROOT / "mcp_server.py"


def _hermes_home(raw: str | None) -> Path:
    if raw:
        return Path(raw).expanduser().resolve()
    configured = os.environ.get("HERMES_HOME")
    if configured:
        return Path(configured).expanduser().resolve()
    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:
        return (Path(local_app_data) / "hermes").resolve()
    return (Path.home() / ".hermes").resolve()


def _read_api_key() -> str:
    if not RUNTIME_ENV.is_file():
        raise RuntimeError("Workspace is not set up. Run workspace-mvp.ps1 setup first.")
    for line in RUNTIME_ENV.read_text(encoding="utf-8").splitlines():
        if line.startswith("CAMOFOX_API_KEY="):
            return line.partition("=")[2].strip()
    raise RuntimeError("Workspace API key is missing from .runtime/default.env.")


def _atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", delete=False, dir=path.parent, newline="\n") as handle:
        handle.write(text)
        temp_name = handle.name
    Path(temp_name).replace(path)


def _upsert_env(path: Path, values: dict[str, str]) -> None:
    lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    remaining = set(values)
    output: list[str] = []
    for line in lines:
        match = re.match(r"^([A-Za-z_][A-Za-z0-9_]*)=", line)
        if match and match.group(1) in values:
            key = match.group(1)
            output.append(f"{key}={values[key]}")
            remaining.discard(key)
        else:
            output.append(line)
    for key in sorted(remaining):
        output.append(f"{key}={values[key]}")
    _atomic_write(path, "\n".join(output).rstrip() + "\n")


def _load_config(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise RuntimeError("Hermes config.yaml must contain a mapping at its root.")
    return data


def configure(hermes_home: Path) -> None:
    python = hermes_home / "hermes-agent" / "venv" / "Scripts" / "python.exe"
    if not python.is_file():
        raise RuntimeError(f"Hermes Python runtime not found: {python}")
    api_key = _read_api_key()
    config_path = hermes_home / "config.yaml"
    env_path = hermes_home / ".env"
    config_backup = config_path.with_name("config.yaml.bak.agent-workspace-mvp")
    env_backup = env_path.with_name(".env.bak.agent-workspace-mvp")
    if config_path.exists() and not config_backup.exists():
        shutil.copy2(config_path, config_backup)
    if env_path.exists() and not env_backup.exists():
        shutil.copy2(env_path, env_backup)
    config = _load_config(config_path)
    browser = config.setdefault("browser", {})
    if not isinstance(browser, dict):
        raise RuntimeError("browser in config.yaml must be a mapping.")
    browser["cloud_provider"] = "camofox"
    camofox = browser.setdefault("camofox", {})
    if not isinstance(camofox, dict):
        raise RuntimeError("browser.camofox in config.yaml must be a mapping.")
    camofox["managed_persistence"] = True

    mcp_servers = config.setdefault("mcp_servers", {})
    if not isinstance(mcp_servers, dict):
        raise RuntimeError("mcp_servers in config.yaml must be a mapping.")
    mcp_servers["agent-workspace"] = {
        "command": str(python),
        "args": [str(MCP_SERVER)],
        "timeout": 45,
        "connect_timeout": 20,
    }
    _atomic_write(config_path, yaml.safe_dump(config, allow_unicode=True, sort_keys=False))
    _upsert_env(
        env_path,
        {
            "CAMOFOX_URL": "http://127.0.0.1:19377",
            "CAMOFOX_API_KEY": api_key,
        },
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--hermes-home", help="Override Hermes home (defaults to HERMES_HOME or LOCALAPPDATA/hermes)")
    args = parser.parse_args()
    home = _hermes_home(args.hermes_home)
    configure(home)
    print(f"Configured Hermes at {home}. Restart Hermes before using Camofox or the MCP server.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
