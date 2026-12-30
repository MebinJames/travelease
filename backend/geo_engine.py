import requests
import numpy as np
import os
import time
from dotenv import load_dotenv

try:
    from sklearn.cluster import KMeans
except ImportError:
    KMeans = None

try:
    import googlemaps
    GOOGLEMAPS_AVAILABLE = True
except ImportError:
    GOOGLEMAPS_AVAILABLE = False
    print("[WARNING] googlemaps package not installed. Run: pip install googlemaps")

try:
    from ortools.constraint_solver import routing_enums_pb2
    from ortools.constraint_solver import pywrapcp
    ORTOOLS_AVAILABLE = True
except ImportError:
    ORTOOLS_AVAILABLE = False
    print("[WARNING] ortools not installed. Run: pip install ortools")

from llm_engine import LLMEngine

# Load .env — try root first, then current dir
load_dotenv(dotenv_path="../.env")
if not os.getenv("AMADEUS_CLIENT_ID"):
    load_dotenv()

# ---------------------------------------------------------------------------
# Vibe → Google Places API type mapping
# Each vibe maps to a list of Google place types, ordered by relevance.
# Full list of valid types: https://developers.google.com/maps/documentation/places/web-service/supported_types
# ---------------------------------------------------------------------------
VIBE_TO_PLACE_TYPES = {
    # Core
    "beach": ["beach", "spa", "campground"],
    "city": ["tourist_attraction", "shopping_mall", "restaurant", "bar"],
    "heritage": ["museum", "church", "hindu_temple", "mosque"],
    "nature": ["park", "zoo", "botanical_garden"],
    "mountain": ["hiking_area", "natural_feature"],
    "adventure": ["amusement_park", "stadium", "gym"],
    "tourist": ["tourist_attraction", "museum", "park"],

    # CLIP-expanded vibes
    "luxury": ["spa", "shopping_mall", "restaurant"],
    "romantic": ["restaurant", "park", "tourist_attraction"],
    "nightlife": ["bar", "night_club"],
    "shopping": ["shopping_mall", "store"],
    "food": ["restaurant", "cafe", "bakery"],

}

# Price level thresholds for budget prefiltering (Google returns 0–4)
BUDGET_PRICE_LEVELS = {
    "low":      1,   # free + inexpensive only
    "medium":   2,   # up to moderate
    "moderate": 2,
    "high":     4,   # everything
    "luxury":   4,
}

# ---------------------------------------------------------------------------
# Outdoor place types — these get auto-swapped when bad weather is detected.
# Indoor types are always safe to keep regardless of weather.
# ---------------------------------------------------------------------------
OUTDOOR_PLACE_TYPES = {
    "beach", "park", "campground", "natural_feature", "hiking_area",
    "rv_park", "botanical_garden", "stadium", "amusement_park", "zoo",
    "cemetery", "golf_course",
}

INDOOR_PLACE_TYPES = {
    "museum", "art_gallery", "aquarium", "shopping_mall", "restaurant",
    "bar", "night_club", "spa", "cafe", "movie_theater", "bowling_alley",
    "gym", "church", "hindu_temple", "mosque", "synagogue", "library",
    "city_hall", "university",
}

# WMO weather interpretation codes returned by Open-Meteo.
# Full table: https://open-meteo.com/en/docs#weathervariables
# Any code in this set is considered "bad weather" for outdoor activities.
BAD_WEATHER_CODES = {
    51, 53, 55,          # drizzle (light / moderate / dense)
    56, 57,              # freezing drizzle
    61, 63, 65,          # rain (slight / moderate / heavy)
    66, 67,              # freezing rain
    71, 73, 75, 77,      # snowfall / snow grains
    80, 81, 82,          # rain showers (slight / moderate / violent)
    85, 86,              # snow showers
    95,                  # thunderstorm
    96, 99,              # thunderstorm with hail
}

# Human-readable description for each WMO code (used in LLM prompt + frontend)
WMO_DESCRIPTIONS = {
    0: "Clear sky", 1: "Mainly clear", 2: "Partly cloudy", 3: "Overcast",
    45: "Fog", 48: "Icy fog",
    51: "Light drizzle", 53: "Moderate drizzle", 55: "Dense drizzle",
    56: "Light freezing drizzle", 57: "Heavy freezing drizzle",
    61: "Slight rain", 63: "Moderate rain", 65: "Heavy rain",
    66: "Light freezing rain", 67: "Heavy freezing rain",
    71: "Slight snowfall", 73: "Moderate snowfall", 75: "Heavy snowfall",
    77: "Snow grains",
    80: "Slight rain showers", 81: "Moderate rain showers", 82: "Violent rain showers",
    85: "Slight snow showers", 86: "Heavy snow showers",
    95: "Thunderstorm", 96: "Thunderstorm with hail", 99: "Thunderstorm with heavy hail",
}

# ---------------------------------------------------------------------------
# Base visit durations (minutes) by Google place type.
# These are real-world averages derived from typical tourist behaviour.
# Places not listed default to 60 minutes.
# ---------------------------------------------------------------------------
BASE_VISIT_DURATION = {
    # Major attractions — people spend a long time
    "museum":              120,
    "art_gallery":         90,
    "zoo":                 180,
    "aquarium":            120,
    "amusement_park":      240,
    "theme_park":          300,
    "stadium":             150,
    "university":          60,
    # Outdoor / nature
    "park":                90,
    "campground":          120,
    "natural_feature":     75,
    "hiking_area":         180,
    "rv_park":             60,
    "beach":               180,
    "botanical_garden":    90,
    # Religious / heritage
    "church":              45,
    "hindu_temple":        45,
    "mosque":              40,
    "synagogue":           40,
    "cemetery":            30,
    "city_hall":           30,
    "library":             60,
    # Shopping / urban
    "shopping_mall":       120,
    "tourist_attraction":  75,
    "spa":                 90,
    # Food & nightlife
    "restaurant":          60,
    "bar":                 75,
    "night_club":          120,
    "cafe":                40,
    # Fitness
    "gym":                 75,
    "bowling_alley":       90,
}

# ---------------------------------------------------------------------------
# Crowd multipliers by (place_category, day_of_week, hour_of_day).
#
# Structure:
#   CROWD_PROFILE[category] = {
#       "weekday": [multiplier_per_hour_0_to_23],
#       "weekend": [multiplier_per_hour_0_to_23],
#   }
#
# Multiplier > 1.0  → place is busy → visit takes longer
# Multiplier = 1.0  → normal crowd
# Multiplier < 1.0  → quiet → visit goes quicker
#
# These profiles are modelled on the typical Google "popular times" curves
# for each category.  day_of_week: 0=Monday … 6=Sunday
# ---------------------------------------------------------------------------
def _build_hourly_profile(peak_hours, peak_mult, off_mult=0.7):
    """Build a 24-element multiplier list with peaks at specified hours."""
    profile = [off_mult] * 24
    for h, m in peak_hours:
        profile[h] = m
        # Smooth adjacent hours
        if h > 0:
            profile[h - 1] = max(profile[h - 1], round((off_mult + m) / 2, 2))
        if h < 23:
            profile[h + 1] = max(profile[h + 1], round((off_mult + m) / 2, 2))
    return profile

CROWD_PROFILES = {
    "museum": {
        "weekday": _build_hourly_profile([(11, 1.4), (14, 1.6), (15, 1.5)], 1.6),
        "weekend": _build_hourly_profile([(11, 1.7), (13, 1.9), (15, 1.8)], 1.9),
    },
    "art_gallery": {
        "weekday": _build_hourly_profile([(11, 1.3), (14, 1.5)], 1.5),
        "weekend": _build_hourly_profile([(12, 1.6), (14, 1.8)], 1.8),
    },
    "park": {
        "weekday": _build_hourly_profile([(8, 1.2), (12, 1.3), (17, 1.4)], 1.4),
        "weekend": _build_hourly_profile([(10, 1.5), (13, 1.8), (16, 1.7)], 1.8),
    },
    "beach": {
        "weekday": _build_hourly_profile([(10, 1.3), (13, 1.5), (15, 1.6)], 1.6),
        "weekend": _build_hourly_profile([(10, 1.7), (13, 2.0), (15, 1.9)], 2.0),
    },
    "shopping_mall": {
        "weekday": _build_hourly_profile([(12, 1.3), (15, 1.4), (18, 1.5)], 1.5),
        "weekend": _build_hourly_profile([(13, 1.8), (15, 2.0), (17, 1.9)], 2.0),
    },
    "tourist_attraction": {
        "weekday": _build_hourly_profile([(10, 1.4), (13, 1.6), (15, 1.5)], 1.6),
        "weekend": _build_hourly_profile([(10, 1.8), (13, 2.1), (15, 2.0)], 2.1),
    },
    "zoo": {
        "weekday": _build_hourly_profile([(11, 1.4), (14, 1.6)], 1.6),
        "weekend": _build_hourly_profile([(11, 1.8), (13, 2.0), (15, 1.9)], 2.0),
    },
    "amusement_park": {
        "weekday": _build_hourly_profile([(11, 1.5), (14, 1.8), (16, 1.7)], 1.8),
        "weekend": _build_hourly_profile([(11, 1.9), (14, 2.2), (16, 2.1)], 2.2),
    },
    "restaurant": {
        "weekday": _build_hourly_profile([(12, 1.6), (13, 1.8), (19, 1.7)], 1.8),
        "weekend": _build_hourly_profile([(13, 1.9), (14, 2.0), (20, 1.8)], 2.0),
    },
    "church": {
        "weekday": _build_hourly_profile([(10, 1.2), (17, 1.1)], 1.2),
        "weekend": _build_hourly_profile([(9, 1.8), (10, 2.0), (11, 1.9)], 2.0),
    },
    "hindu_temple": {
        "weekday": _build_hourly_profile([(8, 1.4), (18, 1.5)], 1.5),
        "weekend": _build_hourly_profile([(8, 1.7), (10, 1.8), (18, 1.9)], 1.9),
    },
    "mosque": {
        "weekday": _build_hourly_profile([(12, 1.8), (13, 1.6)], 1.8),
        "weekend": _build_hourly_profile([(12, 2.0), (13, 1.8)], 2.0),
    },
    "night_club": {
        "weekday": _build_hourly_profile([(22, 1.5), (23, 1.7)], 1.7),
        "weekend": _build_hourly_profile([(22, 1.8), (23, 2.1)], 2.1),
    },
    "hiking_area": {
        "weekday": _build_hourly_profile([(8, 1.2), (10, 1.3)], 1.3),
        "weekend": _build_hourly_profile([(8, 1.5), (10, 1.7), (11, 1.6)], 1.7),
    },
}

# Default crowd profile for place types not explicitly listed above
_DEFAULT_CROWD_PROFILE = {
    "weekday": _build_hourly_profile([(11, 1.3), (14, 1.4)], 1.4),
    "weekend": _build_hourly_profile([(11, 1.5), (14, 1.7)], 1.7),
}


# Keywords used to give LLM-generated places (which have free-form tags and no
# Google type) a place type, so weather routing can tell outdoor from indoor.
_TYPE_KEYWORDS = [
    ("beach", "beach"), ("hiking", "hiking_area"), ("trek", "hiking_area"),
    ("waterfall", "natural_feature"), ("lake", "natural_feature"),
    ("viewpoint", "natural_feature"), ("peak", "natural_feature"),
    ("island", "natural_feature"), ("garden", "botanical_garden"),
    ("zoo", "zoo"), ("park", "park"), ("sanctuary", "park"),
    ("museum", "museum"), ("gallery", "art_gallery"), ("aquarium", "aquarium"),
    ("mall", "shopping_mall"), ("temple", "hindu_temple"), ("church", "church"),
    ("basilica", "church"), ("cathedral", "church"), ("mosque", "mosque"),
    ("synagogue", "synagogue"), ("palace", "museum"), ("cafe", "cafe"),
    ("restaurant", "restaurant"), ("bar", "bar"), ("spa", "spa"),
]


def normalize_pois(pois):
    """
    Make POIs from any source safe for the rest of the pipeline:
    numeric lat/lon (drop places without them), a tags dict, and a
    google_type for places that came from the LLM fallback.
    """
    clean = []
    for p in pois or []:
        if not isinstance(p, dict) or not p.get("name"):
            continue
        try:
            p["lat"] = float(p.get("lat"))
            p["lon"] = float(p.get("lon"))
        except (TypeError, ValueError):
            continue
        tags = p.get("tags")
        if not isinstance(tags, dict):
            tags = {}
            p["tags"] = tags
        if not tags.get("google_type"):
            text = " ".join(str(v) for v in [p.get("name", ""), *tags.values()]).lower()
            tags["google_type"] = next(
                (t for kw, t in _TYPE_KEYWORDS if kw in text), "tourist_attraction")
        if p.get("description") and not tags.get("description"):
            tags["description"] = p["description"]
        clean.append(p)
    return clean


class GeoEngine:
    def __init__(self):
        self.llm_engine = LLMEngine()

        # ── Google Places ────────────────────────────────────────────────────
        google_api_key = os.getenv("GOOGLE_PLACES_API_KEY")
        if GOOGLEMAPS_AVAILABLE and google_api_key:
            self.gmaps = googlemaps.Client(key=google_api_key)
            self.google_api_key = google_api_key
            print("[OK] Google Places client initialized")
        else:
            self.gmaps = None
            self.google_api_key = None
            if not google_api_key:
                print("[WARNING] GOOGLE_PLACES_API_KEY not set — falling back to LLM for POIs")

        # ── Amadeus ──────────────────────────────────────────────────────────
        self.amadeus_client_id     = os.getenv("AMADEUS_CLIENT_ID")
        self.amadeus_client_secret = os.getenv("AMADEUS_CLIENT_SECRET")
        self.amadeus_access_token  = None
        self.amadeus_token_expiry  = 0

        if self.amadeus_client_id and self.amadeus_client_secret:
            self._get_amadeus_token()
    def _build_vibe_weights(self, vibes_list):
        weights = {}
        total = len(vibes_list)

        for i, vibe in enumerate(vibes_list):
            weights[vibe] = (total - i) / total

        return weights

    # =========================================================================
    # PUBLIC: POI FETCHING
    # =========================================================================

    def fetch_pois(self, location_name, vibe="tourist"):
        """Single-vibe POI fetch — thin wrapper over fetch_pois_for_vibes."""
        return self.fetch_pois_for_vibes(location_name, [vibe])

    def fetch_pois_for_vibes(self, location_name, vibes_list):
        print(f"[POI] Fetching for '{location_name}' | vibes: {vibes_list}")

        vibe_weights = self._build_vibe_weights(vibes_list)

        # ---- Fetch ----
        if self.gmaps:
            pois = self._fetch_pois_google(location_name, vibes_list)
            if not pois:
                print("[POI] Google failed → fallback to LLM")
                pois = self.llm_engine.generate_places_for_mixed_vibes(location_name, vibes_list)
        else:
            pois = self.llm_engine.generate_places_for_mixed_vibes(location_name, vibes_list)

        pois = normalize_pois(pois)
        if not pois:
            return []

        # ---- Score POIs ----
        scored = []
        for poi in pois:
            place_type = poi.get("tags", {}).get("google_type", "")
            score = 0

            for vibe, types in VIBE_TO_PLACE_TYPES.items():
                if place_type in types:
                    score += vibe_weights.get(vibe, 0)

            rating = poi.get("rating") or 3.5
            score *= (rating / 5)

            poi["vibe_score"] = round(score, 3)
            scored.append(poi)

        scored.sort(key=lambda x: x["vibe_score"], reverse=True)

        # ---- Diversity filter ----
        final = []
        seen_types = {}

        for poi in scored:
            ptype = poi.get("tags", {}).get("google_type", "other")
            count = seen_types.get(ptype, 0)

            if count >= 3:
                continue

            seen_types[ptype] = count + 1
            final.append(poi)

            if len(final) >= 25:
                break

        print(f"[POI] Selected {len(final)} POIs after scoring + diversity")
        return final

    # =========================================================================
    # BUDGET PREFILTERING
    # =========================================================================

    def prefilter_by_price_level(self, pois, budget_str):
        """
        Fast pre-filter using Google's price_level field (0–4) before sending
        to the LLM budget filter.  POIs with no price_level data are kept.

        budget_str examples: "$500", "1000", "low", "moderate", "luxury"
        """
        if not budget_str:
            return pois

        budget_lower = budget_str.lower().strip()
        max_price_level = 4  # default: allow all

        # Keyword-based detection
        for keyword, level in BUDGET_PRICE_LEVELS.items():
            if keyword in budget_lower:
                max_price_level = level
                break
        else:
            # Try to parse a numeric amount
            digits = "".join(c for c in budget_str if c.isdigit() or c == ".")
            if digits:
                try:
                    amount = float(digits)
                    if amount < 200:
                        max_price_level = 1
                    elif amount < 600:
                        max_price_level = 2
                    elif amount < 1500:
                        max_price_level = 3
                    else:
                        max_price_level = 4
                except ValueError:
                    pass

        filtered = [
            p for p in pois
            if p.get("price_level") is None or p["price_level"] <= max_price_level
        ]
        print(f"[BUDGET] price_level ≤ {max_price_level} → kept {len(filtered)}/{len(pois)} POIs")
        return filtered

    # =========================================================================
    # PHOTO URLS
    # =========================================================================

    def get_photo_url(self, photo_reference, max_width=600):
        """
        Convert a Google Places photo_reference string to a usable image URL.
        Returns None if no API key or reference available.
        """
        if not photo_reference or not self.google_api_key:
            return None
        return (
            f"https://maps.googleapis.com/maps/api/place/photo"
            f"?maxwidth={max_width}"
            f"&photo_reference={photo_reference}"
            f"&key={self.google_api_key}"
        )

    def attach_photo_urls(self, itinerary):
        """
        Walk the full itinerary dict and replace raw photo_reference lists
        with a single photo_url string ready for <img src="...">.
        Call this in main.py before returning the response.
        """
        for day_pois in itinerary.values():
            for poi in day_pois:
                photos = poi.pop("photos", [])
                if photos:
                    ref = photos[0].get("photo_reference")
                    poi["photo_url"] = self.get_photo_url(ref)
                else:
                    poi["photo_url"] = None
        return itinerary

    # =========================================================================
    # WEATHER — Open-Meteo fetch + automatic outdoor→indoor swap
    # =========================================================================

    OPEN_METEO_URL = (
        "https://api.open-meteo.com/v1/forecast"
        "?latitude={lat}&longitude={lon}"
        "&hourly=weathercode,precipitation_probability,temperature_2m"
        "&current=weathercode,temperature_2m,precipitation"
        "&forecast_days={days}"
        "&timezone=auto"
    )

    def fetch_weather_forecast(self, lat, lon, days=7):
        """
        Fetch an hourly weather forecast from Open-Meteo (free, no key needed).

        Returns a dict:
        {
            "current": {
                "weathercode": 61,
                "description": "Moderate rain",
                "temperature":  22.4,
                "is_bad":       True,
            },
            "hourly": {
                "2025-06-10T09:00": {
                    "weathercode": 61,
                    "description": "Moderate rain",
                    "precip_prob":  80,
                    "temperature":  21.0,
                    "is_bad":       True,
                },
                ...
            }
        }

        Returns None if the request fails.
        """
        try:
            url = self.OPEN_METEO_URL.format(
                lat=round(lat, 4), lon=round(lon, 4), days=min(days, 16)
            )
            resp = requests.get(url, timeout=8)
            if resp.status_code != 200:
                print(f"[WEATHER] Open-Meteo HTTP {resp.status_code}")
                return None

            data = resp.json()

            # ── Current weather ──────────────────────────────────────────────
            cur  = data.get("current", {})
            code = cur.get("weathercode", 0)
            current = {
                "weathercode": code,
                "description": WMO_DESCRIPTIONS.get(code, "Unknown"),
                "temperature": cur.get("temperature_2m"),
                "is_bad":      code in BAD_WEATHER_CODES,
            }

            # ── Hourly weather — keyed by ISO datetime string ─────────────────
            hourly      = data.get("hourly", {})
            times       = hourly.get("time", [])
            codes       = hourly.get("weathercode", [])
            precip_prob = hourly.get("precipitation_probability", [])
            temps       = hourly.get("temperature_2m", [])

            hourly_map = {}
            for i, t in enumerate(times):
                wc = codes[i] if i < len(codes) else 0
                hourly_map[t] = {
                    "weathercode": wc,
                    "description": WMO_DESCRIPTIONS.get(wc, "Unknown"),
                    "precip_prob": precip_prob[i] if i < len(precip_prob) else 0,
                    "temperature": temps[i]       if i < len(temps)       else None,
                    "is_bad":      wc in BAD_WEATHER_CODES,
                }

            print(
                f"[WEATHER] Current: {current['description']} "
                f"{current['temperature']}°C | "
                f"{len(hourly_map)} hourly slots fetched"
            )
            return {"current": current, "hourly": hourly_map}

        except Exception as e:
            print(f"[WEATHER] Fetch failed: {e}")
            return None

    def apply_weather_aware_routing(
        self, itinerary, destination, lat, lon, trip_start_date=None,
        forecast=None,
    ):
        """
        Weather-aware rerouting.

        For every outdoor stop, look up the forecast at its planned arrival
        hour. When it lands in bad weather:

          1. RESCHEDULE first (keeps every place in the trip): swap the
             outdoor stop with an indoor stop from another day whose weather
             at that time is fine, then re-optimise both days' routes.
          2. REPLACE only if no dry slot exists anywhere in the trip: ask the
             LLM for one indoor alternative (needs a Gemini key).
          3. Otherwise keep the stop and flag it with a weather warning.

        `forecast` can be passed in (e.g. a mock scenario for demos);
        otherwise the live Open-Meteo forecast is fetched.

        Returns the itinerary plus a "_weather" key:
            {"current": {...}, "days": {"Day 1": {...}}, "changes": [...],
             "source": "open-meteo" | "mock: ..."}
        """
        days_needed = len(itinerary)
        if forecast is None:
            forecast = self.fetch_weather_forecast(lat, lon, days=max(days_needed + 1, 3))
            if forecast:
                forecast.setdefault("source", "Open-Meteo live forecast")

        if not forecast:
            print("[WEATHER] No forecast available — skipping weather step")
            return itinerary

        hourly  = forecast["hourly"]
        changes = []
        result  = {day: list(pois) for day, pois in itinerary.items()}

        def day_index(day_key):
            return int(day_key.split()[-1]) - 1          # "Day 1" → 0

        def slot_at(day_key, arrival_time):
            hour = int((arrival_time or "09:00").split(":")[0])
            key  = self._find_hourly_slot(hourly, day_index(day_key), hour)
            return hourly.get(key, {})

        def is_outdoor(poi):
            return poi.get("tags", {}).get("google_type", "") in OUTDOOR_PLACE_TYPES

        def conflicts(day_key):
            return [p for p in result[day_key]
                    if is_outdoor(p) and slot_at(day_key, p.get("arrival_time")).get("is_bad")]

        # ── 1a. Same day first: move outdoor stops into the day's dry hours ──
        #   e.g. storms from 1 PM → do the park in the morning and the
        #   museum in the afternoon. Swap an outdoor stop with an indoor stop
        #   of the same day whenever that lowers the day's weather clashes.
        for day_key in sorted(result, key=day_index):
            for _ in range(len(result[day_key]) ** 2):
                before = len(conflicts(day_key))
                if not before:
                    break
                improved = False
                for outdoor in conflicts(day_key):
                    order = result[day_key]
                    i = next(k for k, p in enumerate(order) if p is outdoor)
                    for j, other in enumerate(order):
                        if is_outdoor(other):
                            continue
                        trial = list(order)
                        trial[i], trial[j] = trial[j], trial[i]
                        old_times = [(p.get("arrival_time"), p.get("travel_time_min"),
                                      p.get("visit_duration_min")) for p in order]
                        result[day_key] = self.retime_in_order(trial)
                        if len(conflicts(day_key)) < before:
                            weather_desc = slot_at(day_key, other.get("arrival_time")).get(
                                "description", "Bad weather")
                            outdoor["weather_moved"] = True
                            outdoor["move_reason"] = (
                                f"Moved earlier/later in {day_key} to avoid "
                                f"{weather_desc.lower()}")
                            changes.append({
                                "type": "reordered",
                                "place": outdoor.get("name"),
                                "day": day_key,
                                "swapped_with": other.get("name"),
                                "reason": weather_desc,
                                "message": (f"On {day_key}, {outdoor.get('name')} now comes "
                                            f"at {outdoor.get('arrival_time')} and "
                                            f"{other.get('name')} at {other.get('arrival_time')}, "
                                            f"to stay out of the {weather_desc.lower()}."),
                            })
                            print(f"[WEATHER] {changes[-1]['message']}")
                            improved = True
                            break
                        # revert
                        for p, (at, tt, vd) in zip(order, old_times):
                            p["arrival_time"], p["travel_time_min"], p["visit_duration_min"] = at, tt, vd
                        result[day_key] = order
                    if improved:
                        break
                if not improved:
                    break

        # ── 1b. Then other days: move the stop to a day with dry weather ─────
        #   Prefer swapping it with an indoor stop from that day (both days
        #   keep the same number of stops); if that day has no indoor stop,
        #   move it there outright as long as the day still ends by 20:00.
        DAY_END_LIMIT = 20 * 60

        def day_end(pois):
            if not pois:
                return 0
            h, m = map(int, pois[-1].get("arrival_time", "09:00").split(":"))
            return h * 60 + m + int(pois[-1].get("visit_duration_min", 60))

        def centroid_dist(day_key, poi):
            pts = result[day_key]
            if not pts:
                return float("inf")
            clat = sum(p["lat"] for p in pts) / len(pts)
            clon = sum(p["lon"] for p in pts) / len(pts)
            return (clat - poi["lat"]) ** 2 + (clon - poi["lon"]) ** 2

        def try_move(day_a, outdoor):
            # Try the day whose places are nearest to this stop first.
            for day_b in sorted(result, key=lambda d: centroid_dist(d, outdoor)):
                if day_b == day_a:
                    continue
                candidates = [
                    p for p in result[day_b]
                    if not is_outdoor(p)
                    and not slot_at(day_b, p.get("arrival_time")).get("is_bad")
                ]
                # Closest indoor stop first, so each day's route changes least.
                candidates.sort(key=lambda p: (p["lat"] - outdoor["lat"]) ** 2
                                              + (p["lon"] - outdoor["lon"]) ** 2)
                options = [("swap", c) for c in candidates[:2]]
                if len(result[day_a]) > 1:
                    options.append(("move", None))
                for kind, indoor in options:
                    old_a, old_b = list(result[day_a]), list(result[day_b])
                    if kind == "swap":
                        new_a = self.optimize_route([indoor if p is outdoor else p for p in old_a])
                        new_b = self.optimize_route([outdoor if p is indoor else p for p in old_b])
                    else:
                        new_a = self.optimize_route([p for p in old_a if p is not outdoor])
                        new_b = self.optimize_route(old_b + [outdoor])
                    result[day_a], result[day_b] = new_a, new_b
                    ok = (not slot_at(day_b, outdoor.get("arrival_time")).get("is_bad")
                          and len(conflicts(day_b)) <= len([p for p in old_b if p in conflicts_before[day_b]])
                          and day_end(new_b) <= DAY_END_LIMIT)
                    if ok:
                        return day_b, kind, indoor
                    # undo (re-time the original orders)
                    result[day_a] = self.retime_in_order(old_a)
                    result[day_b] = self.retime_in_order(old_b)
            return None

        for _ in range(3 * max(1, sum(len(v) for v in result.values()))):
            conflicts_before = {d: conflicts(d) for d in result}
            done = None
            for day_a in sorted(result, key=day_index):
                for outdoor in conflicts_before[day_a]:
                    found = try_move(day_a, outdoor)
                    if found:
                        done = (day_a, outdoor, *found)
                        break
                if done:
                    break
            if not done:
                break
            day_a, outdoor, day_b, kind, indoor = done
            weather_desc = slot_at(day_a, "12:00").get("description", "Bad weather")
            outdoor["weather_moved"] = True
            outdoor["move_reason"] = (
                f"Moved from {day_a} to {day_b}: {weather_desc.lower()} forecast on {day_a}")
            msg = (f"{outdoor.get('name')} moved from {day_a} to {day_b} "
                   f"({weather_desc.lower()} on {day_a})")
            if kind == "swap":
                indoor["weather_moved"] = True
                indoor["move_reason"] = (
                    f"Moved from {day_b} to {day_a}: indoor stop swapped in for the "
                    f"{weather_desc.lower()}")
                msg += f"; {indoor.get('name')} moved to {day_a} instead."
            else:
                msg += "."
            changes.append({
                "type": "moved", "place": outdoor.get("name"),
                "from_day": day_a, "to_day": day_b,
                "swapped_with": indoor.get("name") if indoor else None,
                "reason": weather_desc, "message": msg,
            })
            print(f"[WEATHER] {msg}")

        # ── 2/3. Replace (LLM) or flag anything still clashing ───────────────
        for day_key in sorted(result, key=day_index):
            final = []
            for poi in result[day_key]:
                slot = slot_at(day_key, poi.get("arrival_time"))
                if is_outdoor(poi) and slot.get("is_bad"):
                    weather_desc = slot.get("description", "Bad weather")
                    replacement = self._get_indoor_replacement(poi, destination, weather_desc)
                    if replacement:
                        replacement["arrival_time"]       = poi.get("arrival_time")
                        replacement["travel_time_min"]    = poi.get("travel_time_min", 0)
                        replacement["visit_duration_min"] = poi.get("visit_duration_min", 60)
                        replacement["photo_url"]          = None
                        replacement["weather_swapped"]    = True
                        replacement["swap_reason"]        = (
                            f"{weather_desc} forecast: '{poi.get('name')}' "
                            f"replaced with an indoor activity")
                        replacement["original_place"]     = poi.get("name")
                        replacement["weather"] = self._poi_weather(slot)
                        changes.append({
                            "type": "replaced",
                            "place": poi.get("name"),
                            "replacement": replacement.get("name"),
                            "day": day_key,
                            "reason": weather_desc,
                            "message": (f"{poi.get('name')} replaced with "
                                        f"{replacement.get('name')} on {day_key} "
                                        f"({weather_desc.lower()}, no dry day to move it to)."),
                        })
                        final.append(replacement)
                        continue
                    poi["weather_warning"] = (
                        f"{weather_desc} expected; no dry slot found to move this stop")
                    changes.append({
                        "type": "warning",
                        "place": poi.get("name"),
                        "day": day_key,
                        "reason": weather_desc,
                        "message": (f"{poi.get('name')} on {day_key} is outdoors in "
                                    f"{weather_desc.lower()}; no dry slot to move it to."),
                    })
                poi["weather"] = self._poi_weather(slot)
                final.append(poi)
            result[day_key] = final

        # ── Day-level summary: dominant daytime condition (09:00–18:00) ──────
        day_weather = {}
        for day_key in result:
            codes = []
            for h in range(9, 19):
                k = self._find_hourly_slot(hourly, day_index(day_key), h)
                if k in hourly:
                    codes.append(hourly[k]["weathercode"])
            dominant = max(set(codes), key=codes.count) if codes else 0
            day_weather[day_key] = {
                "weathercode": dominant,
                "description": WMO_DESCRIPTIONS.get(dominant, "Unknown"),
                "is_bad":      dominant in BAD_WEATHER_CODES,
                "any_bad":     any(c in BAD_WEATHER_CODES for c in codes),
            }

        result["_weather"] = {
            "current": forecast["current"],
            "days":    day_weather,
            "changes": changes,
            "source":  forecast.get("source", "Open-Meteo live forecast"),
        }
        return result

    @staticmethod
    def _poi_weather(slot):
        return {
            "description": slot.get("description", ""),
            "temperature": slot.get("temperature"),
            "precip_prob": slot.get("precip_prob", 0),
            "is_bad":      slot.get("is_bad", False),
        }

    def _find_hourly_slot(self, hourly_map, day_offset, hour):
        """
        Find the closest hourly key in the Open-Meteo response for
        (today + day_offset) at the given hour.
        Open-Meteo keys look like '2025-06-10T09:00'.
        """
        import datetime
        target_date = datetime.date.today() + datetime.timedelta(days=day_offset)
        key = f"{target_date.isoformat()}T{hour:02d}:00"
        if key in hourly_map:
            return key
        # Fallback: return closest key for that day
        prefix = target_date.isoformat()
        candidates = [k for k in hourly_map if k.startswith(prefix)]
        if candidates:
            return min(candidates, key=lambda k: abs(int(k[11:13]) - hour))
        return key  # not found — caller handles missing gracefully

    def _get_indoor_replacement(self, outdoor_poi, destination, weather_desc):
        """
        Ask Gemini to suggest one indoor replacement for an outdoor POI
        given the current weather condition.

        Returns a POI dict compatible with the rest of the pipeline,
        or None if the LLM call fails.
        """
        prompt = f"""
The user is visiting {destination}.
The original planned place was "{outdoor_poi.get('name')}" (type: {outdoor_poi.get('tags', {}).get('google_type', 'outdoor')}).
Current weather condition: {weather_desc}.
This outdoor activity is not suitable due to the weather.

Suggest exactly ONE good indoor alternative in {destination} that:
- Is genuinely indoors (museum, art gallery, aquarium, shopping mall, restaurant, spa, cinema, etc.)
- Is nearby or in the same area of the city
- Fits a similar interest/vibe as the original place

Return ONLY a raw JSON object (no markdown, no code blocks) with these exact keys:
{{
  "name": "Place Name",
  "lat": 12.345,
  "lon": 67.890,
  "tags": {{"tourism": "museum", "google_type": "museum", "description": "Short reason why this is a good swap"}},
  "rating": 4.5,
  "vicinity": "Street / area name"
}}
"""
        try:
            text = self.llm_engine._generate_with_retry(prompt)
            if not text:
                return None
            import json
            clean = text.strip().replace("```json", "").replace("```", "").strip()
            replacement = json.loads(clean)
            print(f"[WEATHER] Indoor replacement found: {replacement.get('name')}")
            return replacement
        except Exception as e:
            print(f"[WEATHER] _get_indoor_replacement failed: {e}")
            return None

    # =========================================================================
    # CLUSTERING  (K-Means — unchanged from original)
    # =========================================================================

    def cluster_places(self, pois, n_days=3):
        """
        Cluster POIs geographically into n_days groups using K-Means.
        Falls back to simple array splitting when sklearn unavailable or
        there are fewer POIs than days.
        """
        if not pois:
            return {}

        if len(pois) < n_days or KMeans is None:
            chunks = np.array_split(pois, n_days)
            return {
                f"Day {i+1}": chunk.tolist()
                for i, chunk in enumerate(chunks)
                if len(chunk) > 0
            }

        coords = np.array([[p["lat"], p["lon"]] for p in pois])
        kmeans = KMeans(n_clusters=n_days, random_state=42, n_init="auto")
        kmeans.fit(coords)

        clusters = {f"Day {i+1}": [] for i in range(n_days)}
        for item, label in zip(pois, kmeans.labels_):
            clusters[f"Day {label + 1}"].append(item)

        return clusters

    # =========================================================================
    # ROUTE OPTIMISATION  (OSRM travel-time matrix + OR-Tools TSP solver)
    # =========================================================================

    # Public OSRM demo server — no key required.
    # For production swap to a self-hosted instance or the OSRM API service.
    OSRM_TABLE_URL = "http://router.project-osrm.org/table/v1/driving/{coords}"

    def _estimate_visit_duration(self, poi, arrival_time_minutes):
        """
        Estimate realistic visit duration (in minutes) for a POI based on:

          1. Base duration  — typical time for this place type
                             (e.g. museums = 120 min, cafés = 40 min)
          2. Crowd multiplier — derived from place type + day of week +
                               hour of day, modelled on Google popular-times
                               curves.  Busy places take longer to move
                               through, queue for, or simply enjoy.
          3. Rating bonus   — highly-rated places tend to make visitors
                               linger 5–15 % longer than average.

        Returns an integer number of minutes (clamped to 20–360).
        """
        # -- 1. Base duration by Google place type -----------------------
        place_type = poi.get("tags", {}).get("google_type", "")
        base = BASE_VISIT_DURATION.get(place_type, 60)

        # -- 2. Crowd multiplier -----------------------------------------
        # Convert arrival_time_minutes back to a clock hour
        hour        = (arrival_time_minutes % (24 * 60)) // 60
        python_dow  = time.localtime().tm_wday   # 0=Mon … 6=Sun
        is_weekend  = python_dow >= 5            # Sat or Sun

        profile = CROWD_PROFILES.get(place_type, _DEFAULT_CROWD_PROFILE)
        day_key = "weekend" if is_weekend else "weekday"
        crowd_mult = profile[day_key][hour]

        # -- 3. Rating bonus (0–5 stars → 0–15 % extra time) -------------
        rating       = poi.get("rating") or 3.5   # neutral default
        rating_bonus = 1.0 + max(0.0, (rating - 3.5) / 10)

        raw = base * crowd_mult * rating_bonus
        duration = int(round(raw))

        # Clamp to sensible range: at least 20 min, no more than 6 hours
        duration = max(20, min(360, duration))

        print(
            f"[DURATION] {poi.get('name', '?')!r:40s} | type={place_type:25s} "
            f"| base={base:3d} min | crowd×{crowd_mult:.2f} "
            f"| rating×{rating_bonus:.2f} → {duration} min"
        )
        return duration

    def optimize_route(self, day_pois):
        """
        Orders a day's POIs for the most time-efficient route.

        Pipeline:
          1. OSRM Table API  → real road travel-time matrix (seconds)
          2. OR-Tools        → proper TSP solver on that matrix
          3. Annotate each POI with arrival_time and travel_time_min
          4. Fallback        → greedy Haversine TSP if OSRM or OR-Tools
                               are unavailable / return an error

        Starts at 09:00. Visit duration is calculated dynamically per place.
        """
        if not day_pois:
            return []

        if len(day_pois) == 1:
            visit_mins = self._estimate_visit_duration(day_pois[0], 9 * 60)
            day_pois[0]["arrival_time"]       = "09:00"
            day_pois[0]["travel_time_min"]    = 0
            day_pois[0]["visit_duration_min"] = visit_mins
            return day_pois

        # -- helpers shared by both solver and fallback ------------------
        START_MINUTES = 9 * 60

        def parse_opening_hours(oh_str):
            try:
                if not oh_str or oh_str == "closed" or "-" not in oh_str:
                    return None
                s, e = oh_str.split("-")
                sh, sm = map(int, s.split(":"))
                eh, em = map(int, e.split(":"))
                return (sh * 60 + sm, eh * 60 + em)
            except Exception:
                return None

        def fmt_time(minutes):
            return f"{min(23, minutes // 60):02d}:{minutes % 60:02d}"

        # ── Step 1: fetch real travel-time matrix from OSRM ──────────────
        duration_matrix = self._fetch_osrm_matrix(day_pois)

        # ── Step 2: solve TSP with OR-Tools (if both are available) ──────
        if duration_matrix is not None and ORTOOLS_AVAILABLE:
            ordered_indices = self._solve_tsp_ortools(duration_matrix)
            if ordered_indices:
                print(f"[ROUTE] OR-Tools solved route: {ordered_indices}")
                return self._annotate_route(
                    day_pois, ordered_indices, duration_matrix,
                    START_MINUTES, fmt_time, parse_opening_hours
                )

        # ── Fallback: greedy nearest-neighbour with Haversine ────────────
        print("[ROUTE] Falling back to greedy Haversine TSP")
        return self._greedy_haversine_tsp(
            day_pois, START_MINUTES,
            fmt_time, parse_opening_hours
        )

    def retime_in_order(self, pois):
        """
        Recompute arrival times for a day's stops in the GIVEN order (no TSP
        re-ordering). Used by weather routing after swapping stop positions.
        """
        if not pois:
            return []

        def parse_opening_hours(oh_str):
            try:
                if not oh_str or oh_str == "closed" or "-" not in oh_str:
                    return None
                s, e = oh_str.split("-")
                sh, sm = map(int, s.split(":"))
                eh, em = map(int, e.split(":"))
                return (sh * 60 + sm, eh * 60 + em)
            except Exception:
                return None

        def fmt_time(minutes):
            return f"{min(23, minutes // 60):02d}:{minutes % 60:02d}"

        matrix = self._fetch_osrm_matrix(pois) if len(pois) > 1 else None
        if matrix is None:
            n = len(pois)
            matrix = np.zeros((n, n), dtype=int)
            for i in range(n):
                for j in range(n):
                    if i != j:
                        lat1, lon1 = np.radians(pois[i]["lat"]), np.radians(pois[i]["lon"])
                        lat2, lon2 = np.radians(pois[j]["lat"]), np.radians(pois[j]["lon"])
                        a = (np.sin((lat2 - lat1) / 2) ** 2
                             + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2)
                        km = 6371 * 2 * np.arcsin(np.sqrt(a))
                        matrix[i][j] = int(km / (5 if km <= 1.5 else 25) * 60)
        return self._annotate_route(pois, list(range(len(pois))), matrix,
                                    9 * 60, fmt_time, parse_opening_hours)

    def _fetch_osrm_matrix(self, pois):
        """
        Call the OSRM Table API to get a real road-based duration matrix.

        Returns an N×N numpy array of travel times in MINUTES,
        or None if the request fails.

        OSRM coordinate format: lon,lat  (note: lon first)
        """
        try:
            coord_str = ";".join(
                f"{p['lon']},{p['lat']}" for p in pois
            )
            # Weather rerouting re-solves the same days several times, so cache
            # matrices instead of calling the public OSRM server again.
            if not hasattr(self, "_osrm_cache"):
                self._osrm_cache = {}
            if coord_str in self._osrm_cache:
                return self._osrm_cache[coord_str]
            url      = self.OSRM_TABLE_URL.format(coords=coord_str)
            response = requests.get(url, timeout=10)

            if response.status_code != 200:
                print(f"[OSRM] HTTP {response.status_code} — skipping")
                return None

            data = response.json()
            if data.get("code") != "Ok":
                print(f"[OSRM] API error: {data.get('code')} — skipping")
                return None

            # OSRM returns durations in seconds → convert to minutes
            # (None → nan). Replace unreachable pairs with a large penalty
            # BEFORE casting to int, otherwise nan becomes a huge negative cost.
            raw = np.array(
                [[np.nan if v is None else v for v in row] for row in data["durations"]],
                dtype=float)
            raw = np.where(np.isfinite(raw), raw, 9999 * 60)
            matrix = np.ceil(raw / 60).astype(int)
            print(f"[OSRM] Travel-time matrix fetched ({len(pois)}×{len(pois)})")
            self._osrm_cache[coord_str] = matrix
            return matrix

        except requests.exceptions.Timeout:
            print("[OSRM] Request timed out — skipping")
            return None
        except Exception as e:
            print(f"[OSRM] Error fetching matrix: {e}")
            return None

    def _solve_tsp_ortools(self, duration_matrix):
        """
        Solve the Travelling Salesman Problem using Google OR-Tools.

        Takes an N×N integer matrix of travel times (minutes).
        Returns an ordered list of indices representing the optimal visit order,
        starting from node 0.
        Returns None if no solution is found.
        """
        n = len(duration_matrix)
        if n <= 2:
            return list(range(n))

        # OR-Tools requires integer costs
        int_matrix = duration_matrix.tolist()

        # Create routing model: n locations, 1 vehicle, depot at index 0
        manager = pywrapcp.RoutingIndexManager(n, 1, 0)
        routing = pywrapcp.RoutingModel(manager)

        def travel_callback(from_index, to_index):
            from_node = manager.IndexToNode(from_index)
            to_node   = manager.IndexToNode(to_index)
            return int_matrix[from_node][to_node]

        transit_callback_index = routing.RegisterTransitCallback(travel_callback)
        routing.SetArcCostEvaluatorOfAllVehicles(transit_callback_index)

        # Search parameters — PATH_CHEAPEST_ARC gives fast, good solutions
        search_params = pywrapcp.DefaultRoutingSearchParameters()
        search_params.first_solution_strategy = (
            routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC
        )
        # Give OR-Tools up to 5 seconds to improve the solution
        search_params.local_search_metaheuristic = (
            routing_enums_pb2.LocalSearchMetaheuristic.GUIDED_LOCAL_SEARCH
        )
        # Day routes have only a handful of stops; 1 s is plenty and keeps the
        # weather rerouting (which re-solves routes several times) responsive.
        search_params.time_limit.seconds = 1

        solution = routing.SolveWithParameters(search_params)

        if not solution:
            print("[OR-Tools] No solution found")
            return None

        # Extract ordered node indices from the solution
        index   = routing.Start(0)
        ordered = []
        while not routing.IsEnd(index):
            ordered.append(manager.IndexToNode(index))
            index = solution.Value(routing.NextVar(index))

        return ordered

    def _annotate_route(self, pois, ordered_indices, duration_matrix,
                        start_minutes, fmt_time, parse_oh):
        """
        Given the OR-Tools ordered indices, annotate each POI with
        arrival_time, travel_time_min, and visit_duration_min.
        Visit duration is calculated dynamically per place using
        _estimate_visit_duration (type + crowd + rating).
        """
        route        = []
        current_time = start_minutes

        for pos, idx in enumerate(ordered_indices):
            poi = pois[idx]

            if pos == 0:
                travel_mins = 0
            else:
                prev_idx    = ordered_indices[pos - 1]
                travel_mins = int(duration_matrix[prev_idx][idx])

            arrival = current_time + travel_mins

            # Respect opening hours — wait if arriving before opening
            oh = parse_oh(poi.get("opening_hours"))
            if oh:
                open_t, _ = oh
                if arrival < open_t:
                    arrival = open_t

            # Dynamic visit duration for this specific POI + arrival time
            visit_mins = self._estimate_visit_duration(poi, arrival)

            poi["arrival_time"]       = fmt_time(arrival)
            poi["travel_time_min"]    = travel_mins
            poi["visit_duration_min"] = visit_mins
            route.append(poi)
            current_time = arrival + visit_mins

        return route

    def _greedy_haversine_tsp(self, day_pois, start_minutes,
                               fmt_time, parse_oh):
        """
        Fallback greedy nearest-neighbour TSP using Haversine distance.
        Used when OSRM is unreachable or OR-Tools is not installed.
        Uses dynamic visit duration via _estimate_visit_duration.
        """
        CLOSED_PENALTY = 1_000
        WALK_SPEED_KMH = 5
        CITY_DRIVE_KMH = 25

        def haversine_km(p1, p2):
            lat1, lon1 = np.radians(p1["lat"]), np.radians(p1["lon"])
            lat2, lon2 = np.radians(p2["lat"]), np.radians(p2["lon"])
            dlat, dlon = lat2 - lat1, lon2 - lon1
            a = np.sin(dlat / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin(dlon / 2) ** 2
            return 6371 * 2 * np.arcsin(np.sqrt(a))

        def travel_minutes(p1, p2):
            # Walk short hops; anything further is assumed to be a cab/drive
            # through city traffic (~25 km/h), not a multi-hour walk.
            km = haversine_km(p1, p2)
            speed = WALK_SPEED_KMH if km <= 1.5 else CITY_DRIVE_KMH
            return int((km / speed) * 60)

        unvisited    = day_pois[:]
        route        = []
        current_time = start_minutes

        # Start from highest-rated POI
        unvisited.sort(key=lambda p: p.get("rating") or 0, reverse=True)
        current_loc  = unvisited.pop(0)
        visit_mins   = self._estimate_visit_duration(current_loc, current_time)
        current_loc["arrival_time"]       = fmt_time(current_time)
        current_loc["travel_time_min"]    = 0
        current_loc["visit_duration_min"] = visit_mins
        route.append(current_loc)
        current_time += visit_mins

        while unvisited:
            best_next = None
            min_score = float("inf")
            best_meta = {}

            for candidate in unvisited:
                t_travel = travel_minutes(current_loc, candidate)
                arrival  = current_time + t_travel
                oh       = parse_oh(candidate.get("opening_hours"))
                is_open  = True

                if oh:
                    open_t, close_t = oh
                    if arrival < open_t:
                        arrival = open_t
                    elif arrival + self._estimate_visit_duration(candidate, arrival) > close_t:
                        is_open = False

                score = haversine_km(current_loc, candidate) + (
                    CLOSED_PENALTY if not is_open else 0
                )

                if score < min_score:
                    min_score = score
                    best_next = candidate
                    best_meta = {"arrival_ts": arrival, "travel_time_min": t_travel}

            if best_next:
                unvisited.remove(best_next)
                arrival    = best_meta["arrival_ts"]
                visit_mins = self._estimate_visit_duration(best_next, arrival)
                best_next["arrival_time"]       = fmt_time(arrival)
                best_next["travel_time_min"]    = best_meta["travel_time_min"]
                best_next["visit_duration_min"] = visit_mins
                route.append(best_next)
                current_time = arrival + visit_mins
                current_loc  = best_next
            else:
                break

        return route

    # =========================================================================
    # HOTELS  (Amadeus → Overpass → LLM — unchanged from original)
    # =========================================================================

    def fetch_hotels(self, location_name, lat=None, lon=None, radius_km=2):
        """
        Fetch nearby hotels with a three-tier fallback:
          1. Amadeus API  (best structured data)
          2. Overpass / OpenStreetMap  (open data)
          3. Gemini LLM  (last resort)
        """
        try:
            if self._ensure_amadeus_token() and lat and lon:
                hotels = self._fetch_hotels_amadeus(lat, lon, radius_km)
                if hotels:
                    print(f"[HOTELS] {len(hotels)} via Amadeus")
                    return hotels

            print("[HOTELS] Amadeus unavailable — trying Overpass...")
            hotels = self._fetch_hotels_overpass(location_name, lat, lon, radius_km)
            if hotels:
                print(f"[HOTELS] {len(hotels)} via Overpass")
                return hotels

            print("[HOTELS] No Overpass results — generating via LLM...")
            hotels = self.llm_engine.generate_hotels(location_name, lat, lon)
            if hotels:
                print(f"[HOTELS] {len(hotels)} via LLM")
                return hotels

            return []
        except Exception as e:
            print(f"[ERROR] fetch_hotels: {e}")
            return []

    # =========================================================================
    # PRIVATE: GOOGLE PLACES HELPERS
    # =========================================================================

    def _geocode_destination(self, location_name):
        """Convert a city/place name → (lat, lon) via Google Geocoding API."""
        try:
            results = self.gmaps.geocode(location_name)
            if results:
                loc = results[0]["geometry"]["location"]
                print(f"[GEOCODE] '{location_name}' → ({loc['lat']:.4f}, {loc['lng']:.4f})")
                return loc["lat"], loc["lng"]
        except Exception as e:
            print(f"[ERROR] Geocoding '{location_name}': {e}")
        return None, None

    def _fetch_pois_google(self, location_name, vibes_list):
        """
        Orchestrates the full Google Places POI fetch:
          1. Geocode destination
          2. Nearby Search for each vibe's place types
          3. Deduplicate + rank by popularity
          4. Enrich top 10 with Place Details (hours, website, phone)
          5. Tag each POI with its primary vibe
        """
        lat, lon = self._geocode_destination(location_name)
        if lat is None:
            print(f"[ERROR] Could not geocode '{location_name}'")
            return []

        # Build a deduplicated list of place types across all vibes
        all_types = []
        for vibe in vibes_list:
            for t in VIBE_TO_PLACE_TYPES.get(vibe.lower(), ["tourist_attraction"]):
                if t not in all_types:
                    all_types.append(t)

        pois = self._nearby_search(lat, lon, all_types, radius=12000, max_results=25)
        print(f"[PLACES] Nearby Search returned {len(pois)} POIs")

        if not pois:
            return []

        # Enrich top 10 with detailed info (costs quota, so cap at 10)
        for i in range(min(10, len(pois))):
            pois[i] = self._enrich_with_details(pois[i])
            time.sleep(0.05)  # gentle rate-limit pause

        # Tag primary vibe
        for poi in pois:
            poi["primary_vibe"] = self._infer_primary_vibe(
                poi["tags"].get("google_type", ""), vibes_list
            )

        return pois

    def _nearby_search(self, lat, lon, place_types, radius=12000, max_results=25):
        """
        Run Places Nearby Search for each type, merge results, deduplicate,
        and sort by a popularity score (rating × capped review count).
        """
        all_places = []
        seen_ids   = set()

        for place_type in place_types:
            try:
                response = self.gmaps.places_nearby(
                    location=(lat, lon),
                    radius=radius,
                    type=place_type,
                    rank_by="prominence",
                )
                for place in response.get("results", []):
                    pid = place.get("place_id")
                    if not pid or pid in seen_ids:
                        continue
                    seen_ids.add(pid)

                    loc = place["geometry"]["location"]
                    poi = {
                        "name":                place.get("name"),
                        "lat":                 loc["lat"],
                        "lon":                 loc["lng"],
                        "place_id":            pid,
                        "rating":              place.get("rating"),
                        "user_ratings_total":  place.get("user_ratings_total", 0),
                        "price_level":         place.get("price_level"),      # 0–4 or None
                        "vicinity":            place.get("vicinity", ""),
                        "opening_hours":       self._parse_open_now(place),
                        "photos":              place.get("photos", []),
                        "tags": {
                            "tourism":      place_type,
                            "google_type":  place_type,
                            "source":       "google_places",
                        },
                    }
                    all_places.append(poi)

            except Exception as e:
                print(f"[ERROR] Nearby Search ({place_type}): {e}")

        # Sort by popularity score: rating × min(reviews, 500) — rewards quality + volume
        all_places.sort(
            key=lambda p: (p.get("rating") or 0) * min(p.get("user_ratings_total") or 0, 500),
            reverse=True,
        )
        return all_places[:max_results]

    def _enrich_with_details(self, poi):
        """
        Fetch additional fields for a POI using the Place Details API:
          - Proper opening hours (today's window for TSP)
          - Full weekly hours text
          - Website, phone
          - Editorial summary / description
        """
        if not poi.get("place_id"):
            return poi
        try:
            details = self.gmaps.place(
                place_id=poi["place_id"],
                fields=[
                    "opening_hours",
                    "website",
                    "formatted_phone_number",
                    "editorial_summary",
                    "price_level",
                ],
            )
            result = details.get("result", {})

            # Opening hours
            oh_data = result.get("opening_hours", {})
            if oh_data:
                poi["opening_hours"]      = self._extract_today_hours(oh_data)
                poi["opening_hours_text"] = oh_data.get("weekday_text", [])

            # Contact / meta
            if result.get("website"):
                poi["website"] = result["website"]
            if result.get("formatted_phone_number"):
                poi["phone"] = result["formatted_phone_number"]
            if result.get("price_level") is not None:
                poi["price_level"] = result["price_level"]

            # Editorial description
            summary = result.get("editorial_summary", {}).get("overview")
            if summary:
                poi["tags"]["description"] = summary

        except Exception as e:
            print(f"[WARNING] Place Details failed for '{poi.get('name')}': {e}")

        return poi

    def _extract_today_hours(self, opening_hours_data):
        """
        Extract today's opening window from a Google opening_hours object
        and return it as 'HH:MM-HH:MM' so the TSP optimizer can use it.
        """
        try:
            periods     = opening_hours_data.get("periods", [])
            python_day  = time.localtime().tm_wday   # 0=Mon … 6=Sun
            google_day  = (python_day + 1) % 7       # Google: 0=Sun … 6=Sat

            for period in periods:
                if period.get("open", {}).get("day") == google_day:
                    open_t  = period["open"]["time"]                      # e.g. "0900"
                    close_t = period.get("close", {}).get("time", "2359")
                    return f"{open_t[:2]}:{open_t[2:]}-{close_t[:2]}:{close_t[2:]}"
        except Exception:
            pass
        return None

    def _parse_open_now(self, place):
        """
        Quick open_now check from the Nearby Search result.
        Returns 'closed' string so the TSP can skip/penalise it.
        """
        if place.get("opening_hours", {}).get("open_now") is False:
            return "closed"
        return None

    def _infer_primary_vibe(self, google_type, vibes_list):
        """Map a Google place type back to the closest detected vibe."""
        for vibe in vibes_list:
            if google_type in VIBE_TO_PLACE_TYPES.get(vibe.lower(), []):
                return vibe
        return vibes_list[0] if vibes_list else "tourist"

    # =========================================================================
    # PRIVATE: AMADEUS HELPERS  (unchanged from original)
    # =========================================================================

    def _get_amadeus_token(self):
        try:
            response = requests.post(
                "https://test.api.amadeus.com/v1/security/oauth2/token",
                data={
                    "client_id":     self.amadeus_client_id,
                    "client_secret": self.amadeus_client_secret,
                    "grant_type":    "client_credentials",
                },
            )
            if response.status_code == 200:
                data = response.json()
                self.amadeus_access_token = data.get("access_token")
                self.amadeus_token_expiry = time.time() + data.get("expires_in", 1800)
                print("[OK] Amadeus token obtained")
                return True
            print(f"[ERROR] Amadeus token failed: {response.status_code}")
            return False
        except Exception as e:
            print(f"[ERROR] Amadeus auth: {e}")
            return False

    def _ensure_amadeus_token(self):
        if not self.amadeus_access_token or time.time() > self.amadeus_token_expiry:
            self._get_amadeus_token()
        return self.amadeus_access_token is not None

    def _fetch_hotels_amadeus(self, lat, lon, radius_km=2):
        try:
            response = requests.get(
                "https://test.api.amadeus.com/v1/reference-data/locations/hotels/by-geocode",
                headers={"Authorization": f"Bearer {self.amadeus_access_token}"},
                params={
                    "latitude":   lat,
                    "longitude":  lon,
                    "radius":     radius_km,
                    "radiusUnit": "KM",
                    "pageLimit":  10,
                },
            )
            if response.status_code != 200:
                print(f"[ERROR] Amadeus hotels: {response.status_code}")
                return []
            return [
                {
                    "name":      h.get("name"),
                    "lat":       float(h.get("geoCode", {}).get("latitude",  lat)),
                    "lon":       float(h.get("geoCode", {}).get("longitude", lon)),
                    "type":      "hotel",
                    "hotel_id":  h.get("id"),
                    "iata_code": h.get("iataCode"),
                    "tags":      {"source": "amadeus"},
                }
                for h in response.json().get("data", [])
            ]
        except Exception as e:
            print(f"[ERROR] _fetch_hotels_amadeus: {e}")
            return []

    def _fetch_hotels_overpass(self, location_name, lat=None, lon=None, radius_km=2):
        try:
            overpass_url = "http://overpass-api.de/api/interpreter"
            if lat is not None and lon is not None:
                bbox = radius_km / 111
                query = f"""
                [out:json];
                (
                  node["tourism"="hotel"]({lat-bbox},{lon-bbox},{lat+bbox},{lon+bbox});
                  node["tourism"="guest_house"]({lat-bbox},{lon-bbox},{lat+bbox},{lon+bbox});
                  node["amenity"="hostel"]({lat-bbox},{lon-bbox},{lat+bbox},{lon+bbox});
                );
                out center 15;
                """
            else:
                query = f"""
                [out:json];
                area[name="{location_name}"]->.searchArea;
                (
                  node["tourism"="hotel"](area.searchArea);
                  node["tourism"="guest_house"](area.searchArea);
                  node["amenity"="hostel"](area.searchArea);
                );
                out center 15;
                """
            print(f"[HOTELS] Querying Overpass for hotels near '{location_name}'...")
            response = requests.get(overpass_url, params={"data": query}, timeout=15)
            if response.status_code != 200:
                print(f"[ERROR] Overpass: {response.status_code}")
                return []

            hotels = []
            for el in response.json().get("elements", []):
                h_lat  = el.get("lat") or el.get("center", {}).get("lat")
                h_lon  = el.get("lon") or el.get("center", {}).get("lon")
                h_name = el.get("tags", {}).get("name")
                if h_lat and h_lon and h_name:
                    h_type = el["tags"].get("tourism") or el["tags"].get("amenity", "hotel")
                    hotels.append({
                        "name":    h_name,
                        "lat":     h_lat,
                        "lon":     h_lon,
                        "type":    h_type,
                        "stars":   el["tags"].get("stars"),
                        "website": el["tags"].get("website"),
                        "phone":   el["tags"].get("phone"),
                        "tags":    el.get("tags", {}),
                    })
            return hotels
        except Exception as e:
            print(f"[ERROR] _fetch_hotels_overpass: {e}")
            return []