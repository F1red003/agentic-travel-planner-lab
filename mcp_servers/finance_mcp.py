"""MCP server: finance-mcp (Budget Calculator)."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

from mcp.server import MCPServer

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mcp_servers._runner import run_mcp_server

server = MCPServer("finance-mcp")

# Cost multiplier relative to a baseline $150/day standard trip
_CITY_INDEX: dict[str, float] = {
    "barcelona": 1.05,
    "paris": 1.35,
    "tokyo": 1.25,
    "rome": 1.05,
    "london": 1.40,
    "new york": 1.65,
    "nyc": 1.65,
    "istanbul": 0.72,
    "lisbon": 0.90,
    "amsterdam": 1.30,
    "bangkok": 0.58,
    "cairo": 0.55,
    "dubai": 1.35,
}

_STYLE_DAILY_BASE_USD: dict[str, dict[str, float]] = {
    "budget": {
        "accommodation": 55.0,
        "food": 30.0,
        "transport": 10.0,
        "activities": 15.0,
    },
    "standard": {
        "accommodation": 125.0,
        "food": 55.0,
        "transport": 18.0,
        "activities": 30.0,
    },
    "luxury": {
        "accommodation": 320.0,
        "food": 130.0,
        "transport": 45.0,
        "activities": 75.0,
    },
}


@server.tool()
def estimate_budget(
    destination: str,
    days: int,
    travel_style: str = "standard",
    travelers: int = 1,
) -> dict[str, Any]:
    """Estimate total travel budget in USD with category breakdown.

    Args:
        destination: Target travel city.
        days: Number of days for the trip (must be >= 1).
        travel_style: One of "budget", "standard", or "luxury".
        travelers: Number of travelers (must be >= 1).
    """
    if days < 1:
        raise ValueError("days must be at least 1")
    if travelers < 1:
        raise ValueError("travelers must be at least 1")

    style_key = travel_style.strip().lower()
    if style_key not in _STYLE_DAILY_BASE_USD:
        style_key = "standard"

    city_key = destination.strip().lower()
    multiplier = _CITY_INDEX.get(city_key, 1.0)
    rates = _STYLE_DAILY_BASE_USD[style_key]

    # Shared room discount when 2+ travelers share accommodation
    room_factor = 1.0 if travelers == 1 else (0.65 * travelers)

    accommodation_usd = round(rates["accommodation"] * multiplier * days * room_factor, 2)
    food_usd = round(rates["food"] * multiplier * days * travelers, 2)
    transport_usd = round(rates["transport"] * multiplier * days * travelers, 2)
    activities_usd = round(rates["activities"] * multiplier * days * travelers, 2)
    total_usd = round(
        accommodation_usd + food_usd + transport_usd + activities_usd,
        2,
    )

    return {
        "destination": destination.strip(),
        "days": days,
        "travel_style": style_key,
        "travelers": travelers,
        "currency": "USD",
        "city_cost_multiplier": multiplier,
        "breakdown_usd": {
            "accommodation": accommodation_usd,
            "food": food_usd,
            "local_transport": transport_usd,
            "activities": activities_usd,
        },
        "daily_total_usd": round(total_usd / days, 2),
        "total_usd": total_usd,
        "cost_saving_options": [
            "Switch travel_style to 'budget' (hostels/guesthouses + street/market meals).",
            "Prioritize free walking tours, parks, and free museum days.",
            "Use multi-day public transit passes instead of taxis/rideshares.",
        ],
    }


if __name__ == "__main__":
    run_mcp_server(server, default_port=3332)
