"""Loopback-only control shell for the Hermes Agent Workspace MVP."""

from __future__ import annotations

import json
import os
import re
import socket
import subprocess
import sys
import time
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent
PUBLIC = ROOT / "shell-ui"
WORKSPACE_LAUNCHER = ROOT / "workspace-mvp.ps1"
HOST = "127.0.0.1"
PORT = 19080
DASHBOARD_PORT = 19119
WORKSPACE_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")


def _port_open(port: int) -> bool:
    try:
        with socket.create_connection((HOST, port), timeout=0.35):
            return True
    except OSError:
        return False


def _powershell(action: str, workspace_id: str = "default") -> str:
    if action not in {"start", "stop", "info"}:
        raise ValueError("unsupported workspace action")
    if not WORKSPACE_ID_RE.fullmatch(workspace_id):
        raise ValueError("invalid workspace id")
    completed = subprocess.run(
        [
            "powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
            "-File", str(WORKSPACE_LAUNCHER), "-Action", action,
            "-WorkspaceId", workspace_id,
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=50,
        check=False,
    )
    if completed.returncode:
        raise RuntimeError((completed.stderr or completed.stdout or "workspace command failed").strip()[-2000:])
    return completed.stdout.strip()


def _workspace_info() -> dict[str, Any]:
    return json.loads(_powershell("info"))


def _hermes_command() -> str:
    home = Path(os.environ.get("HERMES_HOME") or Path(os.environ.get("LOCALAPPDATA", "")) / "hermes")
    candidate = home / "hermes-agent" / "venv" / "Scripts" / "hermes.exe"
    return str(candidate) if candidate.is_file() else "hermes"


def _start_dashboard() -> bool:
    if _port_open(DASHBOARD_PORT):
        return False
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    subprocess.Popen(
        [_hermes_command(), "dashboard", "--host", HOST, "--port", str(DASHBOARD_PORT), "--no-open"],
        cwd=ROOT,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        stdin=subprocess.DEVNULL,
        creationflags=flags,
    )
    return True


class ShellHandler(SimpleHTTPRequestHandler):
    """Serve UI assets plus a deliberately narrow local control API."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, directory=str(PUBLIC), **kwargs)

    def log_message(self, format: str, *args: Any) -> None:
        return  # Browser polling must not fill the terminal running this server.

    def _json(self, status: HTTPStatus, body: dict[str, Any]) -> None:
        encoded = json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(encoded)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(encoded)

    def do_GET(self) -> None:  # noqa: N802
        path = urlparse(self.path).path
        if path == "/api/status":
            try:
                workspace = _workspace_info()
                self._json(HTTPStatus.OK, {
                    "workspace": workspace,
                    "dashboard": {
                        "running": _port_open(DASHBOARD_PORT),
                        "chat_url": f"http://{HOST}:{DASHBOARD_PORT}/chat",
                    },
                })
            except Exception as exc:
                self._json(HTTPStatus.SERVICE_UNAVAILABLE, {"error": str(exc)})
            return
        super().do_GET()

    def do_POST(self) -> None:  # noqa: N802
        path = urlparse(self.path).path
        try:
            if path == "/api/bootstrap":
                _powershell("start")
                dashboard_started = _start_dashboard()
                self._json(HTTPStatus.OK, {
                    "workspace": _workspace_info(),
                    "dashboard_started": dashboard_started,
                })
                return
            if path == "/api/workspace/start":
                _powershell("start")
                self._json(HTTPStatus.OK, {"workspace": _workspace_info()})
                return
            if path == "/api/workspace/stop":
                _powershell("stop")
                self._json(HTTPStatus.OK, {"workspace": _workspace_info()})
                return
            self._json(HTTPStatus.NOT_FOUND, {"error": "unknown endpoint"})
        except Exception as exc:
            self._json(HTTPStatus.BAD_GATEWAY, {"error": str(exc)})


def main() -> int:
    parser_port = int(os.environ.get("HERMES_WORKSPACE_SHELL_PORT", PORT))
    server = ThreadingHTTPServer((HOST, parser_port), ShellHandler)
    print(f"Agent Workspace Shell: http://{HOST}:{parser_port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
