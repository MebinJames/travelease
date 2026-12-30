# TravelEase API

Base URL in development: `http://localhost:8000`. The frontend uses
`VITE_API_URL` instead if it is set. How planning works is in
[ARCHITECTURE.md](ARCHITECTURE.md).

- POST endpoints take **form data**, not JSON. Responses are JSON.
- There is no authentication.
- FastAPI serves interactive docs at `http://localhost:8000/docs`.

| Method | Path | Purpose |
|---|---|---|
| POST | `/generate_itinerary` | Plan a trip |
| GET | `/weather_scenarios` | List the weather options |
| POST | `/get_alternatives` | Suggest replacements for one place |
| POST | `/get_hotels` | Find hotels near a place |

## POST /generate_itinerary

| Field | Type | Required | Default | Notes |
|---|---|---|---|---|
| `destination` | text | Yes | | Required in demo mode too, but replaced with Kochi |
| `days` | integer | Yes | | 1 or more |
| `files` | images | No | none | Repeat the field for several photos |
| `people` | integer | No | 1 | Used for the Gemini budget estimate |
| `budget` | text | No | empty | `low`, `medium`, `moderate`, `high`, `luxury`, or an amount such as `$500` |
| `demo` | boolean | No | false | Uses the bundled Kochi places |
| `weather_scenario` | text | No | empty | `live`, `clear`, `rain_day1` or `rain_afternoons` |

An empty `weather_scenario` uses `TRAVELEASE_MOCK_WEATHER` if it is set, otherwise
the live forecast. Sending `live` always uses the live forecast.

### Example

Mac:

```bash
curl -X POST http://localhost:8000/generate_itinerary -F "destination=Kochi" -F "days=3" -F "demo=true" -F "weather_scenario=rain_day1"
```

Windows (PowerShell):

```powershell
curl.exe -X POST http://localhost:8000/generate_itinerary -F "destination=Kochi" -F "days=3" -F "demo=true" -F "weather_scenario=rain_day1"
```

To send a photo, add `-F "files=@beach.jpg"`.

### Response

Shortened, with illustrative values:

```json
{
  "destination": "Kochi",
  "vibes": ["tourist"],
  "itinerary": {
    "Day 1": [
      {
        "name": "Mattancherry Palace",
        "lat": 9.958,
        "lon": 76.259,
        "rating": 4.3,
        "arrival_time": "09:00",
        "travel_time_min": 0,
        "visit_duration_min": 120,
        "photo_url": null,
        "tags": { "google_type": "museum", "description": "..." },
        "weather": {
          "description": "Moderate rain",
          "temperature": 25.0,
          "precip_prob": 90,
          "is_bad": true
        }
      }
    ]
  },
  "weather": {
    "source": "mock: Rain all of Day 1, clear after",
    "current": { "weathercode": 63, "description": "Moderate rain", "temperature": 25.0, "is_bad": true },
    "days": {
      "Day 1": { "weathercode": 63, "description": "Moderate rain", "is_bad": true, "any_bad": true }
    },
    "changes": [
      { "type": "moved", "place": "...", "from_day": "Day 1", "to_day": "Day 3", "message": "..." }
    ]
  },
  "demo": true
}
```

- `itinerary` can have fewer days than requested if few places were found.
- `weather` is `null` if the forecast couldn't be fetched.
- `weather.days` summarises 09:00 to 18:00. `is_bad` describes the most common condition; `any_bad` means at least one bad hour.

**Fields that only some places have**

| Field | When |
|---|---|
| `estimated_cost` | Gemini's budget filter ran |
| `place_id`, `website`, `phone`, `opening_hours_text` | Google Places supplied them |
| `vibe_score` | Not in demo mode |
| `primary_vibe` | Found through Google Places, or suggested by Gemini |
| `weather_moved`, `move_reason` | Moved because of weather |
| `weather_swapped`, `swap_reason`, `original_place` | Replaced because of weather |
| `weather_warning` | Outdoors in bad weather with no better slot |

**Types in `weather.changes`**

| Type | Meaning | Extra fields |
|---|---|---|
| `reordered` | New time on the same day | `day`, `swapped_with` |
| `moved` | Moved to another day | `from_day`, `to_day`, `swapped_with` (can be `null`) |
| `replaced` | Replaced with an indoor place | `day`, `replacement` |
| `warning` | Kept, with a warning | `day` |

Every change also has `place`, `reason` and `message`. The UI shows `message`.

### Errors

Errors handled by the app return JSON with a `detail` message.

| Status | Cause |
|---|---|
| 400 | `days` is below 1, or `weather_scenario` is unknown |
| 422 | A required field is missing or has the wrong type (see below) |
| 503 | No places found, usually because API keys are missing |

The 422 handler in `main.py` also returns the submitted form as `body`. Form data
may not convert to JSON, in which case the client gets a 500 instead. This hasn't
been tested.

## GET /weather_scenarios

```json
{
  "scenarios": {
    "live": "Live forecast (Open-Meteo)",
    "clear": "Clear every day",
    "rain_day1": "Rain all of Day 1, clear after",
    "rain_afternoons": "Clear mornings, thunderstorms from 1 PM every day"
  }
}
```

The frontend has its own copy of this list (`WEATHER_OPTIONS` in `src/App.jsx`),
so a new scenario must be added there too.

## POST /get_alternatives

Asks Gemini for two other places that avoid a problem. Needs `VITE_GOOGLE_API_KEY`.

| Field | Type | Required | Default |
|---|---|---|---|
| `place_name` | text | Yes | |
| `issue` | text | Yes | |
| `destination` | text | Yes | |
| `vibe` | text | No | `tourist` |

```json
{
  "alternatives": [
    { "name": "...", "reason": "It is indoors.", "estimated_cost": "$15" }
  ]
}
```

The list is empty if the key is missing or Gemini fails. The status is still 200.

## POST /get_hotels

Tries Amadeus, then OpenStreetMap (Overpass), then Gemini, and returns the first
source that has results.

| Field | Type | Required | Default |
|---|---|---|---|
| `location_name` | text | Yes | |
| `lat`, `lon` | number | No | none |
| `radius_km` | integer | No | 2 |

Send `lat` and `lon` when you have them: Amadeus is skipped without them.

The response is `{"hotels": [...]}`, and the list is empty if nothing was found.
Fields depend on the source:

| Source | Fields |
|---|---|
| Amadeus | `name`, `lat`, `lon`, `type`, `hotel_id`, `iata_code`, `tags` |
| Overpass | `name`, `lat`, `lon`, `type`, `stars`, `website`, `phone`, `tags` |
| Gemini | `name`, `type`, `estimated_price_per_night`, `description`, `amenities`, `rating`, plus `lat` and `lon` if you sent them |

Gemini hotels are suggestions and may not be accurate. Their coordinates are
random points near the location you sent, not real addresses.
