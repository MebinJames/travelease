"""
Demo data for TravelEase.

Two things live here so the app can be demonstrated without API keys and
without depending on what the real weather happens to be on demo day:

  1. DEMO_POIS          - a fixed set of real places in Kochi (Kerala), a mix of
                          outdoor and indoor stops. Coordinates are taken from
                          the places' Wikipedia pages.
  2. build_mock_forecast - a fake hourly forecast in the same shape that
                          GeoEngine.fetch_weather_forecast() returns, so the
                          weather-aware routing can be shown on purpose.

Nothing here is used unless the request asks for demo data / a mock weather
scenario (or the TRAVELEASE_DEMO / TRAVELEASE_MOCK_WEATHER env vars are set).
"""

import copy
import datetime

DEMO_DESTINATION = "Kochi"


def _poi(name, lat, lon, place_type, rating, vicinity, description):
    return {
        "name": name,
        "lat": lat,
        "lon": lon,
        "rating": rating,
        "user_ratings_total": 1000,
        "price_level": None,
        "vicinity": vicinity,
        "opening_hours": None,
        "photos": [],
        "tags": {
            "tourism": place_type,
            "google_type": place_type,
            "source": "demo_data",
            "description": description,
        },
    }


_DEMO_POIS = [
    # ---- Outdoor ----
    _poi("Cherai Beach", 10.14227, 76.178255, "beach", 4.4, "Vypin Island",
         "Long, quiet beach on Vypin Island with backwaters on the other side."),
    _poi("Mangalavanam Bird Sanctuary", 9.98886, 76.27282, "park", 4.1, "Ernakulam",
         "Small mangrove bird sanctuary in the middle of the city."),
    _poi("Marine Drive Walkway", 9.980, 76.275, "park", 4.4, "Ernakulam",
         "Waterfront promenade facing the backwaters, good for a sunset walk."),
    _poi("Subhash Bose Park", 9.9706, 76.2794, "park", 4.2, "Ernakulam",
         "Lakeside city park near Marine Drive."),
    _poi("Kochi Dutch Cemetery", 9.9642, 76.2383, "cemetery", 4.0, "Fort Kochi",
         "Open-air 18th-century Dutch cemetery near the beach."),
    # ---- Indoor ----
    _poi("St. Francis Church", 9.965945, 76.241102, "church", 4.5, "Fort Kochi",
         "One of the oldest European-built churches in India."),
    _poi("Santa Cruz Cathedral Basilica", 9.965, 76.243, "church", 4.6, "Fort Kochi",
         "Ornate Indo-Gothic basilica with painted ceilings."),
    _poi("Indo-Portuguese Museum", 9.9628806, 76.2400528, "museum", 4.2, "Fort Kochi",
         "Museum of Indo-Portuguese church art and heritage."),
    _poi("Mattancherry Palace", 9.958, 76.259, "museum", 4.3, "Mattancherry",
         "Dutch Palace with Kerala murals and royal exhibits."),
    _poi("Paradesi Synagogue", 9.95722, 76.25944, "synagogue", 4.5, "Jew Town, Mattancherry",
         "16th-century synagogue with hand-painted Chinese floor tiles."),
    _poi("Lulu Mall", 10.02556, 76.30778, "shopping_mall", 4.5, "Edappally",
         "Large shopping mall, a good rainy-day stop."),
]


def get_demo_pois():
    """Return a fresh copy of the demo POIs (the pipeline mutates them)."""
    return copy.deepcopy(_DEMO_POIS)


# ---------------------------------------------------------------------------
# Mock weather
# ---------------------------------------------------------------------------

CLEAR = (1, "Mainly clear", 5, 30.0)
RAIN = (63, "Moderate rain", 90, 25.0)
STORM = (95, "Thunderstorm", 95, 24.0)

MOCK_SCENARIOS = {
    "clear":           "Clear every day",
    "rain_day1":       "Rain all of Day 1, clear after",
    "rain_afternoons": "Clear mornings, thunderstorms from 1 PM every day",
}


def _slot_for(scenario, day_index, hour):
    if scenario == "rain_day1":
        return RAIN if day_index == 0 else CLEAR
    if scenario == "rain_afternoons":
        return STORM if hour >= 13 else CLEAR
    return CLEAR


def build_mock_forecast(scenario, days=7, bad_codes=frozenset({63, 95})):
    """
    Build a forecast dict with the same shape as GeoEngine.fetch_weather_forecast():
    {"current": {...}, "hourly": {"YYYY-MM-DDTHH:00": {...}}, "source": "..."}
    Day 1 of the trip is today, matching how the routing looks up slots.
    """
    if scenario not in MOCK_SCENARIOS:
        raise ValueError(f"Unknown weather scenario '{scenario}'. "
                         f"Choose one of: {', '.join(MOCK_SCENARIOS)}")
    today = datetime.date.today()
    hourly = {}
    for d in range(days):
        date = today + datetime.timedelta(days=d)
        for h in range(24):
            code, desc, precip, temp = _slot_for(scenario, d, h)
            hourly[f"{date.isoformat()}T{h:02d}:00"] = {
                "weathercode": code,
                "description": desc,
                "precip_prob": precip,
                "temperature": temp,
                "is_bad": code in bad_codes,
            }
    now_key = f"{today.isoformat()}T{datetime.datetime.now().hour:02d}:00"
    cur = hourly[now_key]
    return {
        "current": {
            "weathercode": cur["weathercode"],
            "description": cur["description"],
            "temperature": cur["temperature"],
            "is_bad": cur["is_bad"],
        },
        "hourly": hourly,
        "source": f"mock: {MOCK_SCENARIOS[scenario]}",
    }
