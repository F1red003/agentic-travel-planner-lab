"""Shared CLI entrypoint helper for independent MCP tool servers."""

from __future__ import annotations

import argparse
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from mcp.server import MCPServer


def run_mcp_server(server: MCPServer, default_port: int) -> None:
    """Run an MCPServer over streamable-http or stdio based on CLI flags."""
    parser = argparse.ArgumentParser(description=f"Run {server.name} MCP server")
    parser.add_argument(
        "--transport",
        choices=("streamable-http", "stdio", "sse"),
        default="streamable-http",
        help="MCP transport protocol (default: streamable-http)",
    )
    parser.add_argument(
        "--host",
        default="127.0.0.1",
        help="Host interface for HTTP/SSE transports (default: 127.0.0.1)",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=default_port,
        help=f"Port for HTTP/SSE transports (default: {default_port})",
    )
    args = parser.parse_args()

    if args.transport == "stdio":
        server.run(transport="stdio")
    else:
        server.run(transport=args.transport, host=args.host, port=args.port)
