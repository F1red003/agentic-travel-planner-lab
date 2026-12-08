"""Launch all five mandatory MCP servers over streamable-http in one terminal."""

from __future__ import annotations

import subprocess
import sys
import time

from config import MCP_SERVER_SPECS, is_port_open


def main() -> None:
    processes: list[tuple[str, int, subprocess.Popen[bytes]]] = []
    print("Starting all 5 MCP tool servers...")

    try:
        for name, spec in MCP_SERVER_SPECS.items():
            port = int(spec["port"])
            script = str(spec["script"])
            if is_port_open(port):
                print(f"  [already running] {name} on http://127.0.0.1:{port}/mcp")
                continue

            proc = subprocess.Popen(
                [sys.executable, script, "--transport", "streamable-http", "--port", str(port)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
            )
            processes.append((name, port, proc))

        deadline = time.monotonic() + 12.0
        while time.monotonic() < deadline:
            if all(is_port_open(port) for _, port, _ in processes):
                break
            time.sleep(0.2)

        for name, port, proc in processes:
            if proc.poll() is not None:
                err = proc.stderr.read().decode("utf-8", errors="replace") if proc.stderr else ""
                raise RuntimeError(f"{name} exited early (code {proc.returncode}): {err}")
            print(f"  [ready] {name} -> http://127.0.0.1:{port}/mcp")

        print("\nAll MCP servers are online. Press Ctrl+C to stop them.")
        while True:
            time.sleep(1.0)
            for name, port, proc in processes:
                if proc.poll() is not None:
                    raise RuntimeError(f"{name} on port {port} stopped unexpectedly.")
    except KeyboardInterrupt:
        print("\nShutting down MCP servers...")
    finally:
        for name, _, proc in processes:
            if proc.poll() is None:
                proc.terminate()
        for _, _, proc in processes:
            try:
                proc.wait(timeout=3.0)
            except subprocess.TimeoutExpired:
                proc.kill()


if __name__ == "__main__":
    main()
