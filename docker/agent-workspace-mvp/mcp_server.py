"""Narrow stdio MCP server for the local Agent Workspace MVP.

Browser actions deliberately do not live here: Hermes already exposes its
native Camofox backend for them.  This server only manages the local Docker
workspace and returns the noVNC URL for user takeover.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

WORKSPACE_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")
ROOT = Path(__file__).resolve().parent
LAUNCHER = ROOT / "workspace-mvp.ps1"


def _validate_workspace_id(workspace_id: str) -> str:
    if not isinstance(workspace_id, str) or not WORKSPACE_ID_RE.fullmatch(workspace_id):
        raise ValueError("workspace_id must match ^[a-z0-9][a-z0-9_-]{0,63}$")
    return workspace_id


def _run_launcher(action: str, workspace_id: str) -> str:
    """Run only a fixed launcher action; never invoke a shell string."""
    _validate_workspace_id(workspace_id)
    if action not in {"start", "stop", "info"}:
        raise ValueError(f"unsupported workspace action: {action}")
    completed = subprocess.run(
        [
            "powershell.exe",
            "-NoProfile",
            "-NonInteractive",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(LAUNCHER),
            "-Action",
            action,
            "-WorkspaceId",
            workspace_id,
        ],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
        timeout=45,
    )
    if completed.returncode:
        detail = (completed.stderr or completed.stdout or "workspace command failed").strip()
        raise RuntimeError(detail[-2000:])
    return completed.stdout.strip()


def _info(workspace_id: str) -> dict[str, Any]:
    raw = _run_launcher("info", workspace_id)
    try:
        return json.loads(raw)
    except json.JSONDecodeError as exc:
        raise RuntimeError("workspace launcher did not return valid status JSON") from exc


def workspace_status(workspace_id: str = "default") -> str:
    """Get safe status and local URLs for an agent workspace."""
    return json.dumps(_info(workspace_id), ensure_ascii=False)


def workspace_start(workspace_id: str = "default") -> str:
    """Start an existing isolated workspace; its volumes and browser identity persist."""
    _run_launcher("start", workspace_id)
    return json.dumps(_info(workspace_id), ensure_ascii=False)


def workspace_stop(workspace_id: str = "default") -> str:
    """Stop the workspace container without deleting its browser or work volumes."""
    _run_launcher("stop", workspace_id)
    return json.dumps(_info(workspace_id), ensure_ascii=False)


def workspace_open_viewer(workspace_id: str = "default") -> str:
    """Return the local noVNC URL so the user can watch or take over the browser."""
    info = _info(workspace_id)
    if not info["running"]:
        raise RuntimeError("workspace is stopped; call workspace_start first")
    return json.dumps(
        {
            "workspace_id": info["workspace_id"],
            "viewer_url": info["viewer_url"],
            "message": "Open this URL locally to watch or control the browser through noVNC. It connects automatically.",
        },
        ensure_ascii=False,
    )


def create_mcp_server() -> Any:
    """Build an MCP server compatible with the Hermes-pinned MCP 2.x SDK."""
    try:
        from mcp.server import MCPServer
    except ImportError as exc:
        raise RuntimeError("Install Hermes with the mcp extra before starting this server") from exc

    server = MCPServer(
        "agent-workspace",
        instructions=(
            "Manage only the local Docker Agent Workspace. Use Hermes native "
            "browser tools for web actions. workspace_open_viewer returns the "
            "noVNC URL for the user to observe or take control."
        ),
    )
    for tool in (workspace_status, workspace_start, workspace_stop, workspace_open_viewer):
        server.tool()(tool)
    return server


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--self-check", action="store_true", help="Validate launcher access without opening MCP stdio")
    args = parser.parse_args()
    if args.self_check:
        print(workspace_status())
        return 0
    create_mcp_server().run()
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"agent-workspace MCP error: {exc}", file=sys.stderr)
        raise SystemExit(1)
