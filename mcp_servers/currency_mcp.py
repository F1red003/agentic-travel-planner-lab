"""MCP server: currency-mcp (Currency Converter)."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import httpx
from mcp.server import MCPServer

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mcp_servers._runner import run_mcp_server

server = MCPServer("currency-mcp")

# Units of currency per 1 USD (used as fast offline fallback)
_FALLBACK_PER_USD: dict[str, float] = {
    "USD": 1.0,
    "EUR": 0.92,
    "GBP": 0.79,
    "JPY": 152.0,
    "CAD": 1.38,
    "AUD": 1.53,
    "CHF": 0.88,
    "TRY": 34.5,
    "THB": 34.2,
    "MXN": 20.1,
    "INR": 84.5,
    "KRW": 1390.0,
    "SGD": 1.34,
    "AED": 3.67,
    "EGP": 49.5,
    "BRL": 5.8,
    "SEK": 10.8,
    "NOK": 11.0,
}


def _fetch_live_rate(src: str, dst: str) -> float | None:
    try:
        with httpx.Client(timeout=2.5, follow_redirects=True) as client:
            resp = client.get(
                "https://api.frankfurter.dev/v1/latest",
                params={"base": src, "symbols": dst},
            )
            resp.raise_for_status()
            rates = resp.json().get("rates", {})
            if dst in rates:
                return float(rates[dst])
    except Exception:
        return None
    return None


@server.tool()
def convert_currency(
    amount: float,
    from_currency: str = "USD",
    to_currency: str = "EUR",
) -> dict[str, Any]:
    """Convert an amount of money from one currency to another.

    Args:
        amount: Monetary amount to convert.
        from_currency: 3-letter ISO source currency code (e.g., "USD").
        to_currency: 3-letter ISO target currency code (e.g., "EUR", "GBP", "JPY").
    """
    src = from_currency.strip().upper()
    dst = to_currency.strip().upper()

    if src == dst:
        return {
            "amount": round(amount, 2),
            "from_currency": src,
            "to_currency": dst,
            "exchange_rate": 1.0,
            "converted_amount": round(amount, 2),
            "source": "identity",
        }

    live_rate = _fetch_live_rate(src, dst)
    if live_rate is not None:
        return {
            "amount": round(amount, 2),
            "from_currency": src,
            "to_currency": dst,
            "exchange_rate": round(live_rate, 6),
            "converted_amount": round(amount * live_rate, 2),
            "source": "frankfurter-ecb-live",
        }

    if src not in _FALLBACK_PER_USD or dst not in _FALLBACK_PER_USD:
        supported = ", ".join(sorted(_FALLBACK_PER_USD))
        raise ValueError(
            f"Unsupported offline currency code ({src} -> {dst}). Supported codes: {supported}"
        )

    rate = _FALLBACK_PER_USD[dst] / _FALLBACK_PER_USD[src]
    return {
        "amount": round(amount, 2),
        "from_currency": src,
        "to_currency": dst,
        "exchange_rate": round(rate, 6),
        "converted_amount": round(amount * rate, 2),
        "source": "reference_fallback_rates",
    }


if __name__ == "__main__":
    run_mcp_server(server, default_port=3334)
