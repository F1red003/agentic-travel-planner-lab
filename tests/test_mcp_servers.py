"""Unit and MCP integration tests for all five mandatory MCP servers."""

from __future__ import annotations

import asyncio
import json
import socket
import subprocess
import sys
import time
import unittest
import warnings

from langchain_core._api import LangChainBetaWarning

warnings.filterwarnings("ignore", category=LangChainBetaWarning)

from langchain.mcp import MCPAdapter  # noqa: E402

from config import build_mcp_config, load_environment  # noqa: E402
from mcp_servers.calculator_mcp import calculate, sum_expenses  # noqa: E402
from mcp_servers.currency_mcp import convert_currency  # noqa: E402
from mcp_servers.finance_mcp import estimate_budget  # noqa: E402
from mcp_servers.travel_search_mcp import (  # noqa: E402
    list_supported_destinations,
    search_destination,
)
from mcp_servers.weather_mcp import get_weather_forecast  # noqa: E402
from travel_agent import extract_text  # noqa: E402


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


class TestMCPToolLogic(unittest.TestCase):
    def test_destination_search_and_indoor_filter(self) -> None:
        all_items = search_destination("Barcelona")
        self.assertGreater(all_items["count"], 4)
        self.assertEqual(all_items["source"], "curated_catalog")

        indoor_items = search_destination("Barcelona", indoor_only=True)
        self.assertGreater(indoor_items["count"], 0)
        self.assertTrue(all(item["indoor"] for item in indoor_items["activities"]))

        fallback = search_destination("Reykjavik")
        self.assertEqual(fallback["source"], "general_guide")
        self.assertGreater(fallback["count"], 0)
        self.assertIn("Barcelona", list_supported_destinations())

    def test_finance_budget_styles(self) -> None:
        budget = estimate_budget("Barcelona", days=5, travel_style="budget")
        standard = estimate_budget("Barcelona", days=5, travel_style="standard")
        luxury = estimate_budget("Barcelona", days=5, travel_style="luxury")
        self.assertLess(budget["total_usd"], standard["total_usd"])
        self.assertLess(standard["total_usd"], luxury["total_usd"])
        with self.assertRaises(ValueError):
            estimate_budget("Barcelona", days=0)

    def test_weather_seasonal_and_fallback(self) -> None:
        nov_paris = get_weather_forecast("Paris", "November")
        self.assertEqual(nov_paris["precipitation_risk"], "high")
        self.assertFalse(nov_paris["outdoor_suitable"])

        summer_bcn = get_weather_forecast("Barcelona", "July")
        self.assertTrue(summer_bcn["outdoor_suitable"])

    def test_currency_converter(self) -> None:
        identity = convert_currency(100, "USD", "USD")
        self.assertEqual(identity["converted_amount"], 100.0)

        eur = convert_currency(100, "USD", "EUR")
        self.assertGreater(eur["converted_amount"], 50.0)
        self.assertEqual(eur["to_currency"], "EUR")

    def test_calculator_safe_eval_and_sum(self) -> None:
        res = calculate("(120 * 5) + 45.5")
        self.assertEqual(res["result"], 645.5)

        added = sum_expenses([120.0, 45.5, 30.25])
        self.assertEqual(added["total"], 195.75)

        with self.assertRaises(ValueError):
            calculate("__import__('os').system('echo hacked')")


class TestMCPProtocolIntegration(unittest.TestCase):
    def test_stdio_discovery_and_invocation_across_all_five_servers(self) -> None:
        async def run_check() -> None:
            cfg, mode = build_mcp_config("stdio")
            self.assertEqual(mode, "stdio")
            async with MCPAdapter(cfg) as adapter:
                tools = await adapter.list_tools()
                names = {tool.name for tool in tools}
                expected = {
                    "travel-search-mcp_search_destination",
                    "finance-mcp_estimate_budget",
                    "weather-mcp_get_weather_forecast",
                    "currency-mcp_convert_currency",
                    "calculator-mcp_calculate",
                }
                self.assertTrue(expected.issubset(names), f"Missing tools in {names}")

                calc_tool = next(t for t in tools if t.name == "calculator-mcp_calculate")
                raw = await calc_tool.ainvoke({"expression": "150 * 4 + 25"})
                parsed = json.loads(extract_text(raw))
                self.assertEqual(parsed["result"], 625)

                budget_tool = next(t for t in tools if t.name == "finance-mcp_estimate_budget")
                raw_b = await budget_tool.ainvoke(
                    {"destination": "Barcelona", "days": 5, "travel_style": "budget"}
                )
                parsed_b = json.loads(extract_text(raw_b))
                self.assertEqual(parsed_b["days"], 5)
                self.assertGreater(parsed_b["total_usd"], 0)

        asyncio.run(run_check())

    def test_streamable_http_server_connection(self) -> None:
        load_environment()
        port = _free_port()
        proc = subprocess.Popen(
            [
                sys.executable,
                "mcp_servers/calculator_mcp.py",
                "--transport",
                "streamable-http",
                "--port",
                str(port),
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
        )
        try:
            deadline = time.monotonic() + 10.0
            while time.monotonic() < deadline:
                try:
                    with socket.create_connection(("127.0.0.1", port), timeout=0.25):
                        break
                except OSError:
                    time.sleep(0.2)
            else:
                stderr = proc.stderr.read().decode("utf-8", errors="replace") if proc.stderr else ""
                self.fail(f"HTTP MCP server failed to bind port {port}: {stderr}")

            async def call_http() -> None:
                async with MCPAdapter(f"http://127.0.0.1:{port}/mcp") as adapter:
                    tools = await adapter.list_tools()
                    calc_tool = next(t for t in tools if t.name == "calculate")
                    raw = await calc_tool.ainvoke({"expression": "21 * 2"})
                    parsed = json.loads(extract_text(raw))
                    self.assertEqual(parsed["result"], 42)

            asyncio.run(call_http())
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=3.0)
            except subprocess.TimeoutExpired:
                proc.kill()


if __name__ == "__main__":
    unittest.main()
