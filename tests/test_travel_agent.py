"""Focused tests for Gemini retry configuration and service errors."""

from __future__ import annotations

import unittest

from google.genai.errors import APIError
from langchain_google_genai import ChatGoogleGenerativeAI

from travel_agent import GEMINI_MAX_ATTEMPTS, format_agent_error


class TestGeminiRetryPolicy(unittest.TestCase):
    def test_model_uses_two_total_attempts_without_making_a_request(self) -> None:
        llm = ChatGoogleGenerativeAI(
            model="gemini-4-hydrogen",
            google_api_key="test-key-not-used",
            retries=GEMINI_MAX_ATTEMPTS,
        )

        self.assertEqual(GEMINI_MAX_ATTEMPTS, 2)
        self.assertEqual(llm.max_retries, 2)

    def test_persistent_503_gets_actionable_message(self) -> None:
        error = APIError(
            503,
            {"status": "UNAVAILABLE", "message": "Service temporarily unavailable"},
        )

        message = format_agent_error(error)

        self.assertIn("HTTP 503", message)
        self.assertIn("at most 2 times (one retry)", message)
        self.assertIn("Wait a moment and try again", message)
        self.assertIn("no model was changed", message)
        self.assertNotIn("Service temporarily unavailable", message)

    def test_non_503_error_keeps_existing_detail(self) -> None:
        error = APIError(401, {"status": "UNAUTHENTICATED", "message": "Invalid key"})

        self.assertEqual(f"Agent error: {error}", format_agent_error(error))


if __name__ == "__main__":
    unittest.main()
