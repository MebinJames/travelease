# TravelEase architecture

How the app turns a destination and a few photos into a day-by-day plan.
Endpoint inputs and outputs are in [API.md](API.md). The demo walkthrough is in
[DEMO.md](../DEMO.md).

## Overview

```
Browser (React + Vite, :5173)
   │  multipart form data
   ▼
FastAPI (backend/main.py, :8000)
   ├── ml_engine.py    photos → vibes (EfficientNet-B0 + CLIP)
   ├── geo_engine.py   places, clustering, routes, weather, hotels
   ├── llm_engine.py   Gemini: places fallback, budget filter, alternatives, hotels
   └── demo_data.py    sample Kochi places and mock forecasts
```

The backend has no database and keeps no trips. The whole plan goes back to the
browser in one response.

## Code map

| Path | What it does |
|---|---|
| `backend/main.py` | FastAPI app, the endpoints and the order of the planning steps |
| `backend/ml_engine.py` | `VibeExtractor`: loads both image models and combines their results |
| `backend/geo_engine.py` | `GeoEngine`: most of the planning logic, plus the lookup tables at the top |
| `backend/llm_engine.py` | `LLMEngine`: the Gemini client, retries and most prompts |
| `backend/demo_data.py` | Demo places and `build_mock_forecast()` |
| `backend/models/travelease_model.pth` | EfficientNet weights the app loads. `travelease_model (1).pth` is not loaded. |
| `src/main.jsx` | Routes: `/` (the app) and `/login` |
| `src/App.jsx` | Trip form, results, and the alternatives and hotels pop-ups |
| `src/components/ItineraryMap.jsx` | Leaflet map with one colour per day |
| `src/pages/Login.jsx`, `src/supabaseClient.js` | Supabase sign-up, sign-in and client |

## How a trip is planned

`POST /generate_itinerary` runs these steps in order.

### 1. Photos to vibes

Each photo goes through two models:

- **EfficientNet-B0**, with our weights: beach, city, heritage, nature, mountain, adventure.
- **CLIP ViT-B-32**, comparing the photo with text prompts: the same six, plus
  luxury, romantic, nightlife, shopping and food.

Confidence is added up per vibe across both models and all photos, and the
strongest vibe comes first. With no usable photos the vibe is `tourist`. If CLIP
can't be loaded, the server still starts and uses EfficientNet alone.

### 2. Vibes to places

`VIBE_TO_PLACE_TYPES` maps each vibe to Google place types. The backend then:

1. Geocodes the destination and searches Google Places within 12 km for each type.
2. Keeps the 25 most popular results and fetches details, such as opening hours, for the top 10.
3. Uses Gemini instead if there is no Google key or Google returns nothing.
4. Cleans the list with `normalize_pois()`, which drops places without coordinates and fills in a missing place type.
5. Scores places by vibe match and rating, and keeps at most 3 of each type.

Demo mode skips this step and uses the 11 places in `demo_data.py`.

### 3. Budget

This runs only when a budget is given. Google's `price_level` removes expensive
places first, then Gemini estimates costs and picks a set that fits. Without a
Gemini key, the second part is skipped.

With or without a budget, the list is then cut to an average of 5 places per day.

### 4. Places to days

K-Means groups places by location, one group per day. If there are fewer places
than days, the plan has fewer days than requested.

### 5. Order within each day

- OSRM gives driving times between stops, and OR-Tools finds a short route.
- If either is unavailable, a nearest-neighbour route on straight-line distance is used.
- Days start at 09:00. Visit length depends on place type, typical crowds and rating.

### 6. Weather

The forecast comes from Open-Meteo, or from a mock scenario. Outdoor stops
(`OUTDOOR_PLACE_TYPES`) that land in a bad-weather hour (`BAD_WEATHER_CODES`)
trigger a change. The planner tries these in order:

1. Swap the stop with an indoor stop on the same day.
2. Move it to another day with dry weather, swapping with an indoor stop if possible.
3. Ask Gemini for an indoor replacement.
4. Keep the stop and add a weather warning.

Every change is listed in `weather.changes`, which the UI shows above the map.
If the forecast can't be fetched, the plan is returned without weather.

## External services

| Service | Used for | Key | If unavailable |
|---|---|---|---|
| Google Places and Geocoding | Places, hours, photos | `GOOGLE_PLACES_API_KEY` | Gemini suggests places |
| Gemini | Places fallback, budget, alternatives, indoor replacements, hotels fallback | `VITE_GOOGLE_API_KEY` | Those features return nothing or are skipped |
| Amadeus (test API) | Hotels | `AMADEUS_CLIENT_ID`, `AMADEUS_CLIENT_SECRET` | Overpass, then Gemini |
| Overpass (OpenStreetMap) | Hotels | None | Gemini |
| OSRM public server | Driving times | None | Straight-line estimate |
| Open-Meteo | Forecast | None | Plan has no weather |
| Hugging Face | CLIP download on first start | None | EfficientNet only |
| Supabase | Login and saved trips | In `src/supabaseClient.js` | Not used while `DEV_MODE` is on |

With neither a Google nor a Gemini key, only demo mode can produce a trip.

## Login and saved trips

`DEV_MODE` in `src/App.jsx` is currently `true`. That skips login and saves trips
to the browser's `localStorage`. With `false`, users must sign in and trips go to
a Supabase table called `itineraries` (`user_id`, `destination`, `vibe`, `days`,
`plan_json`). The repo has no SQL for that table or its access rules.

## Known limits

These come from reading the code, not from testing.

**Planning**
- Day 1 is always today; there is no start date input. Opening hours and weekend crowds also use today.
- Open-Meteo is asked for at most 16 days, so later days get no weather changes.
- The OR-Tools route waits for a place to open but doesn't check closing time.
- The day grouping doesn't limit stops per day, so one day can be much fuller than another.
- Alternatives are only displayed. Picking one doesn't change the plan.

**Security, before any public deployment**
- `photo_url` contains the Google Places key, so anyone using the app can read it. Restrict the key in Google Cloud, or serve photos through the backend.
- The Gemini key's name starts with `VITE_`, the prefix Vite uses for variables that frontend code can read. Only the backend uses it today; don't reference it in `src/`.
- CORS allows every origin, and the API has no login or rate limit.

**Leftovers**
- `BentoGrid.jsx`, `cn.js` and `LLMEngine.generate_detailed_itinerary()` aren't used by the app.
