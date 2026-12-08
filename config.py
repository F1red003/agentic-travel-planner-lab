"""Shared configuration for the Agentic Travel Planning Assistant lab."""

from __future__ import annotations

import os
import socket
import sys
from pathlib import Path
from typing import Any, Literal

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
MCP_SERVERS_DIR = BASE_DIR / "mcp_servers"

DEFAULT_MODEL = "gemini-4-hydrogen"
AVAILABLE_MODELS = [
    "gemini-4-hydrogen",
    "gemini-3.8-flash",
]

MCP_SERVER_SPECS: dict[str, dict[str, Any]] = {
    "travel-search-mcp": {
        "script": MCP_SERVERS_DIR / "travel_search_mcp.py",
        "port": 3331,
        "purpose": "Attractions, landmarks, and indoor/outdoor activities",
    },
    "finance-mcp": {
        "script": MCP_SERVERS_DIR / "finance_mcp.py",
        "port": 3332,
        "purpose": "Itemized trip cost and budget estimation",
    },
    "weather-mcp": {
        "script": MCP_SERVERS_DIR / "weather_mcp.py",
        "port": 3333,
        "purpose": "Forecast or seasonal climate for activity adaptation",
    },
    "currency-mcp": {
        "script": MCP_SERVERS_DIR / "currency_mcp.py",
        "port": 3334,
        "purpose": "Currency conversion to the user's preferred currency",
    },
    "calculator-mcp": {
        "script": MCP_SERVERS_DIR / "calculator_mcp.py",
        "port": 3335,
        "purpose": "Exact arithmetic calculations during agent reasoning",
    },
}


def _ensure_loopback_no_proxy() -> None:
    """Ensure local loopback MCP servers bypass any outbound HTTP proxy."""
    for env_key in ("NO_PROXY", "no_proxy"):
        existing = os.environ.get(env_key, "")
        items = [part.strip() for part in existing.split(",") if part.strip()]
        for host in ("127.0.0.1", "localhost"):
            if host not in items:
                items.append(host)
        os.environ[env_key] = ",".join(items)


def load_environment() -> None:
    """Load environment variables from workspace .env and user home .env."""
    _ensure_loopback_no_proxy()
    load_dotenv(BASE_DIR / ".env", override=False)
    load_dotenv(Path.home() / ".env", override=False)


def get_google_api_key() -> str | None:
    """Return the configured Google AI Studio key if non-empty."""
    load_environment()
    key = (os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY") or "").strip()
    return key or None


def is_port_open(port: int, host: str = "127.0.0.1", timeout: float = 0.25) -> bool:
    """Check whether a local TCP port is accepting connections."""
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def get_server_statuses() -> dict[str, dict[str, Any]]:
    """Return port and reachability status for every mandatory MCP server."""
    statuses: dict[str, dict[str, Any]] = {}
    for name, spec in MCP_SERVER_SPECS.items():
        port = int(spec["port"])
        statuses[name] = {
            "port": port,
            "url": f"http://127.0.0.1:{port}/mcp",
            "script": str(spec["script"]),
            "purpose": spec["purpose"],
            "http_running": is_port_open(port),
        }
    return statuses


def build_mcp_config(
    transport_mode: Literal["auto", "http", "stdio"] = "auto",
) -> tuple[dict[str, Any], Literal["http", "stdio"]]:
    """Build a FastMCP MCPConfig dictionary for all five MCP servers.

    In ``auto`` mode, connects over HTTP if all five ports (3331-3335) are
    listening, and otherwise launches the five independent servers over stdio.
    """
    statuses = get_server_statuses()
    all_http_up = all(info["http_running"] for info in statuses.values())

    if transport_mode == "http" and not all_http_up:
        down = [name for name, info in statuses.items() if not info["http_running"]]
        raise RuntimeError(
            "HTTP transport selected, but these MCP servers are not running: "
            + ", ".join(down)
            + ". Run `.\\.venv\\Scripts\\python.exe run_servers.py` first or switch to Auto/stdio."
        )

    use_http = transport_mode == "http" or (transport_mode == "auto" and all_http_up)

    servers: dict[str, dict[str, Any]] = {}
    if use_http:
        for name, info in statuses.items():
            servers[name] = {
                "transport": "http",
                "url": info["url"],
            }
        return {"mcpServers": servers}, "http"

    for name, spec in MCP_SERVER_SPECS.items():
        servers[name] = {
            "transport": "stdio",
            "command": sys.executable,
            "args": [str(spec["script"]), "--transport", "stdio"],
            "cwd": str(BASE_DIR),
        }
    return {"mcpServers": servers}, "stdio"
