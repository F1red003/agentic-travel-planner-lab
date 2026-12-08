"""MCP server: travel-search-mcp (Destination Search)."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

from mcp.server import MCPServer

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mcp_servers._runner import run_mcp_server

server = MCPServer("travel-search-mcp")

_DESTINATIONS: dict[str, list[dict[str, Any]]] = {
    "barcelona": [
        {
            "name": "Sagrada Familia",
            "category": "landmark",
            "indoor": True,
            "estimated_cost_usd": 30.0,
            "duration_hours": 2.0,
            "description": "Antoni Gaudi's iconic unfinished basilica with stained-glass interior.",
        },
        {
            "name": "Park Guell",
            "category": "nature",
            "indoor": False,
            "estimated_cost_usd": 12.0,
            "duration_hours": 2.0,
            "description": "Hilltop mosaic park with panoramic views over Barcelona.",
        },
        {
            "name": "Gothic Quarter (Barri Gotic)",
            "category": "neighborhood",
            "indoor": False,
            "estimated_cost_usd": 0.0,
            "duration_hours": 2.5,
            "description": "Medieval alleys, Barcelona Cathedral plaza, and historic squares.",
        },
        {
            "name": "Picasso Museum",
            "category": "museum",
            "indoor": True,
            "estimated_cost_usd": 16.0,
            "duration_hours": 1.5,
            "description": "Extensive early-career collection housed in five medieval palaces.",
        },
        {
            "name": "La Boqueria Market & Las Ramblas",
            "category": "food",
            "indoor": True,
            "estimated_cost_usd": 18.0,
            "duration_hours": 1.5,
            "description": "Covered food market known for tapas counters, fruit, and local seafood.",
        },
        {
            "name": "Barceloneta Beach & Waterfront Walk",
            "category": "nature",
            "indoor": False,
            "estimated_cost_usd": 0.0,
            "duration_hours": 2.0,
            "description": "Sandy Mediterranean shoreline promenade and seaside cafes.",
        },
        {
            "name": "Casa Batllo",
            "category": "landmark",
            "indoor": True,
            "estimated_cost_usd": 38.0,
            "duration_hours": 1.5,
            "description": "Renovated Modernisme townhouse with undulating facade and rooftop.",
        },
        {
            "name": "Montjuic Hill & Magic Fountain Area",
            "category": "neighborhood",
            "indoor": False,
            "estimated_cost_usd": 0.0,
            "duration_hours": 2.5,
            "description": "Parkland, castle viewpoints, and gardens overlooking the harbor.",
        },
    ],
    "paris": [
        {
            "name": "Louvre Museum",
            "category": "museum",
            "indoor": True,
            "estimated_cost_usd": 24.0,
            "duration_hours": 3.0,
            "description": "World-renowned art museum inside the historic Louvre palace.",
        },
        {
            "name": "Eiffel Tower & Champ de Mars",
            "category": "landmark",
            "indoor": False,
            "estimated_cost_usd": 32.0,
            "duration_hours": 2.0,
            "description": "Iconic iron lattice tower and surrounding riverside gardens.",
        },
        {
            "name": "Musee d'Orsay",
            "category": "museum",
            "indoor": True,
            "estimated_cost_usd": 18.0,
            "duration_hours": 2.0,
            "description": "Impressionist masterpieces inside a Beaux-Arts railway station.",
        },
        {
            "name": "Montmartre & Sacre-Coeur Walk",
            "category": "neighborhood",
            "indoor": False,
            "estimated_cost_usd": 0.0,
            "duration_hours": 2.5,
            "description": "Artistic hilltop village streets and free entry to Sacre-Coeur Basilica.",
        },
        {
            "name": "Seine Riverfront & Ile de la Cite",
            "category": "neighborhood",
            "indoor": False,
            "estimated_cost_usd": 0.0,
            "duration_hours": 2.0,
            "description": "Historic riverbanks, bookstalls, and Notre-Dame exterior views.",
        },
        {
            "name": "Le Marais Bistros & Covered Passages",
            "category": "food",
            "indoor": True,
            "estimated_cost_usd": 22.0,
            "duration_hours": 1.5,
            "description": "19th-century glass-roofed arcades, bakeries, and historic cafes.",
        },
    ],
    "tokyo": [
        {
            "name": "Senso-ji Temple & Nakamise Street",
            "category": "landmark",
            "indoor": False,
            "estimated_cost_usd": 0.0,
            "duration_hours": 2.0,
            "description": "Tokyo's oldest Buddhist temple with traditional snack stalls.",
        },
        {
            "name": "teamLab Planets / Borderless",
            "category": "museum",
            "indoor": True,
            "estimated_cost_usd": 32.0,
            "duration_hours": 2.0,
            "description": "Immersive digital art installation museum.",
        },
        {
            "name": "Meiji Jingu Shrine & Yoyogi Park",
            "category": "nature",
            "indoor": False,
            "estimated_cost_usd": 0.0,
            "duration_hours": 2.0,
            "description": "Forested Shinto shrine oasis near Harajuku.",
        },
        {
            "name": "Tsukiji Outer Market Food Tour",
            "category": "food",
            "indoor": True,
            "estimated_cost_usd": 25.0,
            "duration_hours": 2.0,
            "description": "Covered lanes of fresh seafood, tamagoyaki, and street bites.",
        },
        {
            "name": "Tokyo National Museum (Ueno)",
            "category": "museum",
            "indoor": True,
            "estimated_cost_usd": 8.0,
            "duration_hours": 2.5,
            "description": "Samurai armor, ukiyo-e prints, and classical Japanese art.",
        },
        {
            "name": "Shibuya Crossing & Akihabara Walk",
            "category": "neighborhood",
            "indoor": False,
            "estimated_cost_usd": 0.0,
            "duration_hours": 2.5,
            "description": "Vibrant neon districts, arcades, and department store food halls.",
        },
    ],
    "rome": [
        {
            "name": "Colosseum & Roman Forum",
            "category": "landmark",
            "indoor": False,
            "estimated_cost_usd": 22.0,
            "duration_hours": 3.0,
            "description": "Ancient amphitheater and ruins of imperial Rome.",
        },
        {
            "name": "Vatican Museums & Sistine Chapel",
            "category": "museum",
            "indoor": True,
            "estimated_cost_usd": 24.0,
            "duration_hours": 3.0,
            "description": "Renaissance galleries, Raphael Rooms, and Michelangelo's ceiling.",
        },
        {
            "name": "Pantheon & Piazza Navona",
            "category": "landmark",
            "indoor": True,
            "estimated_cost_usd": 6.0,
            "duration_hours": 1.5,
            "description": "Preserved Roman dome interior and baroque fountains nearby.",
        },
        {
            "name": "Trastevere Evening Food Walk",
            "category": "food",
            "indoor": False,
            "estimated_cost_usd": 20.0,
            "duration_hours": 2.0,
            "description": "Cobblestone trattorias, suppli, and gelato shops.",
        },
        {
            "name": "Borghese Gallery",
            "category": "museum",
            "indoor": True,
            "estimated_cost_usd": 18.0,
            "duration_hours": 2.0,
            "description": "Bernini sculptures and Caravaggio paintings in a historic villa.",
        },
    ],
    "london": [
        {
            "name": "British Museum",
            "category": "museum",
            "indoor": True,
            "estimated_cost_usd": 0.0,
            "duration_hours": 2.5,
            "description": "World history artifacts under the Great Court glass roof (free entry).",
        },
        {
            "name": "Tower of London",
            "category": "landmark",
            "indoor": True,
            "estimated_cost_usd": 42.0,
            "duration_hours": 2.5,
            "description": "Historic riverside fortress housing the Crown Jewels.",
        },
        {
            "name": "Borough Market",
            "category": "food",
            "indoor": True,
            "estimated_cost_usd": 18.0,
            "duration_hours": 1.5,
            "description": "Covered artisan food market near London Bridge.",
        },
        {
            "name": "Hyde Park & Kensington Gardens",
            "category": "nature",
            "indoor": False,
            "estimated_cost_usd": 0.0,
            "duration_hours": 2.0,
            "description": "Expansive royal parkland, Serpentine lake, and walking paths.",
        },
        {
            "name": "National Gallery & Trafalgar Square",
            "category": "museum",
            "indoor": True,
            "estimated_cost_usd": 0.0,
            "duration_hours": 2.0,
            "description": "European paintings from Van Gogh to Turner (free general admission).",
        },
    ],
    "new york": [
        {
            "name": "Metropolitan Museum of Art",
            "category": "museum",
            "indoor": True,
            "estimated_cost_usd": 30.0,
            "duration_hours": 3.0,
            "description": "Encyclopedic art collection beside Central Park.",
        },
        {
            "name": "Central Park & High Line Walk",
            "category": "nature",
            "indoor": False,
            "estimated_cost_usd": 0.0,
            "duration_hours": 2.5,
            "description": "Iconic urban green spaces and elevated rail-trail views.",
        },
        {
            "name": "Chelsea Market",
            "category": "food",
            "indoor": True,
            "estimated_cost_usd": 20.0,
            "duration_hours": 1.5,
            "description": "Indoor food hall in a former biscuit factory.",
        },
        {
            "name": "Staten Island Ferry & Brooklyn Bridge",
            "category": "landmark",
            "indoor": False,
            "estimated_cost_usd": 0.0,
            "duration_hours": 2.0,
            "description": "Free Statue of Liberty harbor views and iconic bridge walk.",
        },
    ],
    "istanbul": [
        {
            "name": "Hagia Sophia & Sultanahmet Square",
            "category": "landmark",
            "indoor": True,
            "estimated_cost_usd": 27.0,
            "duration_hours": 2.0,
            "description": "Monumental Byzantine-Ottoman landmark in the historic peninsula.",
        },
        {
            "name": "Grand Bazaar & Spice Bazaar",
            "category": "food",
            "indoor": True,
            "estimated_cost_usd": 10.0,
            "duration_hours": 2.0,
            "description": "Historic covered markets with Turkish tea, spices, and ceramics.",
        },
        {
            "name": "Bosphorus Public Ferry Ride",
            "category": "nature",
            "indoor": False,
            "estimated_cost_usd": 3.0,
            "duration_hours": 2.0,
            "description": "Scenic public commuter ferry linking European and Asian shores.",
        },
        {
            "name": "Basilica Cistern",
            "category": "museum",
            "indoor": True,
            "estimated_cost_usd": 25.0,
            "duration_hours": 1.0,
            "description": "Atmospheric 6th-century subterranean columned water reservoir.",
        },
    ],
    "lisbon": [
        {
            "name": "Alfama District & Miradouros",
            "category": "neighborhood",
            "indoor": False,
            "estimated_cost_usd": 0.0,
            "duration_hours": 2.5,
            "description": "Tiled hillsides, viewpoints, and historic tram routes.",
        },
        {
            "name": "Time Out Market (Mercado da Ribeira)",
            "category": "food",
            "indoor": True,
            "estimated_cost_usd": 18.0,
            "duration_hours": 1.5,
            "description": "Covered culinary hall featuring Portuguese chefs and pasteis de nata.",
        },
        {
            "name": "National Tile Museum (Museu do Azulejo)",
            "category": "museum",
            "indoor": True,
            "estimated_cost_usd": 9.0,
            "duration_hours": 1.5,
            "description": "Five centuries of decorative ceramic tilework inside a former convent.",
        },
        {
            "name": "Belem Waterfront & Monument Walk",
            "category": "landmark",
            "indoor": False,
            "estimated_cost_usd": 14.0,
            "duration_hours": 2.5,
            "description": "Riverfront promenade, Jeronimos Monastery, and Belem Tower.",
        },
    ],
    "bangkok": [
        {
            "name": "Grand Palace & Wat Pho",
            "category": "landmark",
            "indoor": False,
            "estimated_cost_usd": 22.0,
            "duration_hours": 3.0,
            "description": "Ornate royal complex and Temple of the Reclining Buddha.",
        },
        {
            "name": "Jim Thompson House Museum",
            "category": "museum",
            "indoor": True,
            "estimated_cost_usd": 7.0,
            "duration_hours": 1.5,
            "description": "Traditional teakwood compound and Thai silk heritage collection.",
        },
        {
            "name": "Chao Phraya Express Boat & Chinatown",
            "category": "food",
            "indoor": False,
            "estimated_cost_usd": 12.0,
            "duration_hours": 2.5,
            "description": "River boat transit followed by Yaowarat street food tasting.",
        },
        {
            "name": "Bangkok Art & Culture Centre (BACC)",
            "category": "museum",
            "indoor": True,
            "estimated_cost_usd": 0.0,
            "duration_hours": 1.5,
            "description": "Air-conditioned contemporary art galleries and design shops.",
        },
    ],
}

_ALIASES: dict[str, str] = {
    "nyc": "new york",
    "new york city": "new york",
    "bcn": "barcelona",
}


def _normalize_destination(destination: str) -> str:
    cleaned = destination.strip().lower()
    return _ALIASES.get(cleaned, cleaned)


def _fallback_attractions(destination: str) -> list[dict[str, Any]]:
    title = destination.strip().title() or "Destination"
    return [
        {
            "name": f"{title} Old Town / Historic Center Walk",
            "category": "neighborhood",
            "indoor": False,
            "estimated_cost_usd": 0.0,
            "duration_hours": 2.5,
            "description": f"Self-guided walking tour through {title}'s main squares and historic streets.",
        },
        {
            "name": f"{title} City History & Art Museum",
            "category": "museum",
            "indoor": True,
            "estimated_cost_usd": 15.0,
            "duration_hours": 2.0,
            "description": f"Indoor cultural museum highlighting {title}'s local history and art.",
        },
        {
            "name": f"{title} Central Market & Local Food Hall",
            "category": "food",
            "indoor": True,
            "estimated_cost_usd": 16.0,
            "duration_hours": 1.5,
            "description": f"Covered market ideal for sampling regional dishes in {title}.",
        },
        {
            "name": f"{title} Botanical Park & Scenic Viewpoint",
            "category": "nature",
            "indoor": False,
            "estimated_cost_usd": 0.0,
            "duration_hours": 2.0,
            "description": f"Free outdoor parklands and sunset viewpoints in {title}.",
        },
        {
            "name": f"{title} Iconic Landmark & Cultural District",
            "category": "landmark",
            "indoor": True,
            "estimated_cost_usd": 20.0,
            "duration_hours": 2.0,
            "description": f"Flagship heritage monument and nearby artisan shops in {title}.",
        },
    ]


@server.tool()
def search_destination(
    destination: str,
    category: str = "all",
    indoor_only: bool = False,
) -> dict[str, Any]:
    """Search attractions, landmarks, and activities for a travel destination.

    Args:
        destination: City or destination name (e.g., "Barcelona", "Tokyo").
        category: Optional filter ("all", "landmark", "museum", "neighborhood", "nature", "food").
        indoor_only: If True, return only indoor/weather-proof activities.
    """
    key = _normalize_destination(destination)
    source = "curated_catalog"
    items = _DESTINATIONS.get(key)
    if items is None:
        items = _fallback_attractions(destination)
        source = "general_guide"

    cat = category.strip().lower()
    filtered = [
        item
        for item in items
        if (cat in ("", "all") or item["category"] == cat)
        and (not indoor_only or item["indoor"])
    ]

    return {
        "destination": destination.strip(),
        "source": source,
        "count": len(filtered),
        "activities": filtered,
    }


@server.tool()
def list_supported_destinations() -> list[str]:
    """List destinations with detailed curated attraction catalogs."""
    return [name.title() for name in sorted(_DESTINATIONS)]


if __name__ == "__main__":
    run_mcp_server(server, default_port=3331)
