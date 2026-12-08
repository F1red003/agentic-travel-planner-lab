"""Headless Streamlit AppTest UI verification."""

from __future__ import annotations

import os
import unittest
from pathlib import Path
from unittest.mock import patch

from google.genai.errors import APIError
from streamlit.testing.v1 import AppTest

from travel_agent import CriticVerdict, ToolCallRecord, TravelPlanResult

APP_PATH = str(Path(__file__).resolve().parent.parent / "app.py")


class TestTravelPlannerApp(unittest.TestCase):
    def test_initial_load_missing_key_and_sidebar_controls(self) -> None:
        with patch.dict(os.environ, {}, clear=False):
            with patch("config.get_google_api_key", return_value=None):
                at = AppTest.from_file(APP_PATH, default_timeout=15).run()
                self.assertFalse(at.exception)
                self.assertTrue(any("GOOGLE_API_KEY" in w.value for w in at.sidebar.warning))

                at.toggle(key="enforce_budget").set_value(True).run()
                self.assertFalse(at.exception)
                self.assertEqual(at.number_input(key="max_budget").value, 900.0)

    def test_submitting_trip_with_mocked_agent_renders_steps_and_plan(self) -> None:
        fake_result = TravelPlanResult(
            final_plan="### 5-Day Barcelona Plan\n\nEstimated total: 680.00 EUR.",
            tool_calls=[
                ToolCallRecord(
                    round_num=1,
                    server_name="travel-search-mcp",
                    tool_name="search_destination",
                    args={"destination": "Barcelona"},
                    output='{"count": 8}',
                    duration_ms=42,
                ),
                ToolCallRecord(
                    round_num=1,
                    server_name="finance-mcp",
                    tool_name="estimate_budget",
                    args={"destination": "Barcelona", "days": 5},
                    output='{"total_usd": 740.0}',
                    duration_ms=28,
                ),
            ],
            critic_reviews=[
                CriticVerdict(
                    approved=True,
                    budget_within_limit=True,
                    estimated_total_in_currency=680.0,
                    currency="EUR",
                    weather_aligned=True,
                    issues=[],
                    revision_instructions="",
                    summary="Plan fits budget and seasonal weather.",
                )
            ],
            revisions_used=0,
            transport_mode="stdio",
            connected_servers=["travel-search-mcp", "finance-mcp"],
            elapsed_seconds=1.2,
            model_name="gemini-4-hydrogen",
        )

        def fake_plan_trip_sync(**kwargs):
            on_event = kwargs.get("on_event")
            if on_event:
                on_event({"type": "mcp_ready", "transport": "stdio", "tool_count": 7})
                on_event(
                    {
                        "type": "tool_end",
                        "round": 1,
                        "record": fake_result.tool_calls[0],
                    }
                )
                on_event(
                    {
                        "type": "critic_end",
                        "round": 1,
                        "verdict": fake_result.critic_reviews[0],
                    }
                )
            return fake_result

        with patch("config.get_google_api_key", return_value="test-key-not-used"):
            with patch("travel_agent.plan_trip_sync", side_effect=fake_plan_trip_sync):
                at = AppTest.from_file(APP_PATH, default_timeout=15).run()
                self.assertFalse(at.exception)
                at.chat_input[0].set_value("Plan a 5-day trip to Barcelona").run()
                self.assertFalse(at.exception)
                rendered = "\n".join(m.value for m in at.markdown)
                self.assertIn("5-Day Barcelona Plan", rendered)
                self.assertIn("680.00 EUR", rendered)

    def test_persistent_gemini_503_shows_retry_guidance(self) -> None:
        error = APIError(
            503,
            {"status": "UNAVAILABLE", "message": "Service temporarily unavailable"},
        )
        with patch("config.get_google_api_key", return_value="test-key-not-used"):
            with patch("travel_agent.plan_trip_sync", side_effect=error):
                at = AppTest.from_file(APP_PATH, default_timeout=15).run()
                at.chat_input[0].set_value("Plan a trip to Barcelona").run()

        self.assertFalse(at.exception)
        errors = "\n".join(element.value for element in at.error)
        self.assertIn("Google Gemini is temporarily unavailable (HTTP 503)", errors)
        self.assertIn("at most 2 times (one retry)", errors)
        self.assertIn("no model was changed", errors)


if __name__ == "__main__":
    unittest.main()
