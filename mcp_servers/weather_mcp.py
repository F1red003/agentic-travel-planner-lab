"""MCP server: weather-mcp (Weather & Seasonal Forecast Tool)."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import httpx
from mcp.server import MCPServer

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mcp_servers._runner import run_mcp_server

server = MCPServer("weather-mcp")

_SEASONAL_CLIMATE: dict[str, dict[str, tuple[float, float, str, str]]] = {
    "barcelona": {
        "winter": (14.0, 6.0, "Partly cloudy and mild", "low"),
        "spring": (20.0, 12.0, "Mild and mostly sunny", "low"),
        "summer": (29.0, 21.0, "Warm and sunny Mediterranean weather", "low"),
        "autumn": (22.0, 14.0, "Pleasant with occasional coastal showers", "moderate"),
    },
    "paris": {
        "winter": (7.0, 2.0, "Chilly with light rain or overcast skies", "high"),
        "spring": (16.0, 8.0, "Mild with passing spring showers", "moderate"),
        "summer": (25.0, 15.0, "Warm and bright with long daylight", "low"),
        "autumn": (15.0, 9.0, "Crisp air and frequent light rain", "high"),
    },
    "tokyo": {
        "winter": (10.0, 2.0, "Crisp, sunny, and dry", "low"),
        "spring": (19.0, 10.0, "Mild with occasional spring rain", "moderate"),
        "summer": (30.0, 23.0, "Hot and humid with afternoon showers", "high"),
        "autumn": (21.0, 13.0, "Mild and clear", "low"),
    },
    "london": {
        "winter": (8.0, 3.0, "Cool, overcast, and rainy", "high"),
        "spring": (15.0, 7.0, "Cool with scattered showers", "moderate"),
        "summer": (22.0, 13.0, "Mild and changeable", "moderate"),
        "autumn": (14.0, 8.0, "Damp and breezy with frequent rain", "high"),
    },
    "rome": {
        "winter": (13.0, 4.0, "Cool with occasional winter rain", "moderate"),
        "spring": (20.0, 10.0, "Warm and pleasant", "low"),
        "summer": (31.0, 20.0, "Hot and sunny", "low"),
        "autumn": (22.0, 12.0, "Mild with brief autumn showers", "moderate"),
    },
}

_MONTH_TO_SEASON = {
    "dec": "winter",
    "jan": "winter",
    "feb": "winter",
    "mar": "spring",
    "apr": "spring",
    "may": "spring",
    "jun": "summer",
    "jul": "summer",
    "aug": "summer",
    "sep": "autumn",
    "oct": "autumn",
    "nov": "autumn",
}

_WMO_CODES: dict[int, tuple[str, str]] = {
    0: ("Clear sky", "low"),
    1: ("Mainly clear", "low"),
    2: ("Partly cloudy", "low"),
    3: ("Overcast", "moderate"),
    45: ("Foggy", "moderate"),
    51: ("Light drizzle", "moderate"),
    61: ("Light rain", "high"),
    63: ("Moderate rain", "high"),
    65: ("Heavy rain", "high"),
    80: ("Rain showers", "high"),
    95: ("Thunderstorms", "high"),
}


def _infer_season(text: str) -> str | None:
    lowered = text.lower()
    for season in ("winter", "spring", "summer", "autumn"):
        if season in lowered:
            return season
    if "fall" in lowered:
        return "autumn"
    for prefix, season in _MONTH_TO_SEASON.items():
        if prefix in lowered:
            return season
    return None


def _fetch_open_meteo(destination: str) -> dict[str, Any] | None:
    try:
        with httpx.Client(timeout=2.5) as client:
            geo = client.get(
                "https://geocoding-api.open-meteo.com/v1/search",
                params={"name": destination, "count": 1, "language": "en", "format": "json"},
            )
            geo.raise_for_status()
            results = geo.json().get("results") or []
            if not results:
                return None
            place = results[0]
            forecast = client.get(
                "https://api.open-meteo.com/v1/forecast",
                params={
                    "latitude": place["latitude"],
                    "longitude": place["longitude"],
                    "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max",
                    "forecast_days": 5,
                    "timezone": "auto",
                },
            )
            forecast.raise_for_status()
            daily = forecast.json().get("daily", {})
            codes = daily.get("weather_code") or [1]
            highs = daily.get("temperature_2m_max") or [20.0]
            lows = daily.get("temperature_2m_min") or [12.0]
            precip = daily.get("precipitation_probability_max") or [15]

            avg_high = round(sum(highs) / len(highs), 1)
            avg_low = round(sum(lows) / len(lows), 1)
            max_precip = max(precip)
            dominant_code = codes[0]
            condition, risk = _WMO_CODES.get(dominant_code, ("Mixed conditions", "moderate"))
            if max_precip >= 60:
                risk = "high"
            elif max_precip >= 35 and risk == "low":
                risk = "moderate"

            outdoor_ok = risk != "high" and 5.0 <= avg_high <= 36.0
            return {
                "destination": place.get("name", destination),
                "country": place.get("country", ""),
                "source": "open-meteo-live-5day",
                "condition": condition,
                "avg_high_c": avg_high,
                "avg_low_c": avg_low,
                "max_precipitation_probability_pct": max_precip,
                "precipitation_risk": risk,
                "outdoor_suitable": outdoor_ok,
                "recommendation": (
                    "Favorable for outdoor sightseeing and walking tours."
                    if outdoor_ok
                    else "High rain or extreme temperatures expected; prioritize indoor museums, covered markets, and keep outdoor stops flexible."
                ),
            }
    except Exception:
        return None


@server.tool()
def get_weather_forecast(
    destination: str,
    travel_dates_or_month: str = "",
) -> dict[str, Any]:
    """Get weather forecast or seasonal climate to adapt indoor vs. outdoor activities.

    Args:
        destination: Target city name.
        travel_dates_or_month: Optional month/season/date range (e.g., "December", "spring", "2026-07-10").
    """
    season = _infer_season(travel_dates_or_month)
    city_key = destination.strip().lower()

    # If the user explicitly asks for a distant season/month, seasonal data is more relevant
    if season and city_key in _SEASONAL_CLIMATE:
        high, low, condition, risk = _SEASONAL_CLIMATE[city_key][season]
        outdoor_ok = risk != "high"
        return {
            "destination": destination.strip(),
            "timeframe": travel_dates_or_month or season,
            "source": "seasonal_climate_profile",
            "condition": condition,
            "avg_high_c": high,
            "avg_low_c": low,
            "precipitation_risk": risk,
            "outdoor_suitable": outdoor_ok,
            "recommendation": (
                "Great conditions for outdoor landmarks, parks, and walking tours."
                if outdoor_ok
                else "Expect wet or chilly conditions; schedule indoor museums/markets and pack rain protection."
            ),
        }

    live = _fetch_open_meteo(destination)
    if live is not None:
        live["timeframe"] = travel_dates_or_month or "next 5 days"
        return live

    # Offline fallback
    fallback_season = season or "spring"
    if city_key in _SEASONAL_CLIMATE:
        high, low, condition, risk = _SEASONAL_CLIMATE[city_key][fallback_season]
    else:
        high, low, condition, risk = (20.0, 11.0, "Mild with light passing clouds", "moderate")

    outdoor_ok = risk != "high"
    return {
        "destination": destination.strip(),
        "timeframe": travel_dates_or_month or "typical conditions",
        "source": "seasonal_fallback",
        "condition": condition,
        "avg_high_c": high,
        "avg_low_c": low,
        "precipitation_risk": risk,
        "outdoor_suitable": outdoor_ok,
        "recommendation": (
            "Suitable for a balanced mix of outdoor sightseeing and indoor cultural stops."
            if outdoor_ok
            else "Plan indoor-focused days with flexible short outdoor breaks."
        ),
    }


if __name__ == "__main__":
    run_mcp_server(server, default_port=3333)
