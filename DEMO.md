# TravelEase demo guide

## Setup (once)

```bash
npm install
pip install -r backend/requirements.txt
```

Optional `.env` in the project root (only needed for real cities, not the demo trip):

```
GOOGLE_PLACES_API_KEY=...   # real places for any destination
VITE_GOOGLE_API_KEY=...     # Gemini: budget filter, alternatives, hotels fallback, indoor replacements
```

The first backend start downloads the CLIP model (about 350 MB) from Hugging Face.
Do this once before the demo on good internet. If it can't download, the server
still starts and uses the CNN alone for vibes.

## Run

Two terminals:

```bash
cd backend && uvicorn main:app --reload     # http://localhost:8000
npm run dev                                  # http://localhost:5173
```

## Demo script (about 3 minutes)

1. Open http://localhost:5173. Optionally upload 1–2 photos (beach, temple) to show vibe detection.
2. Leave **Weather** on "Live forecast" and press **Try the demo trip (Kochi, rain on Day 1)**.
   This uses 11 real Kochi places bundled with the app (no API keys needed)
   and a mock forecast: rain all of Day 1, clear after.
3. Point out the blue box at the top: "Kochi Dutch Cemetery moved from Day 1 to Day 3
   (moderate rain on Day 1); Lulu Mall moved to Day 1 instead."
4. Scroll: Day 1 shows a rain badge and only indoor stops (churches, museum, palace,
   synagogue, mall). Day 3 shows the cemetery with its "Moved from Day 1" note.
   All 11 places are still in the trip, so the whole area is still covered.
5. Press **Edit Plan**, set Weather to "Demo: storms every afternoon", press the demo
   button again: this time stops are re-ordered inside the same day so parks are
   visited in the dry morning and the mall takes the stormy afternoon.
6. Optional: the ⚠️ button on any stop ("Don't like it", "Too crowded", "Weather")
   asks Gemini for 2 alternatives. This needs `VITE_GOOGLE_API_KEY`.

For a real city with real weather, type a destination, keep "Live forecast"
and press **Generate Itinerary** (needs the API keys above).

## Check without the UI

```bash
cd backend
python test_weather_demo.py              # rain on Day 1
python test_weather_demo.py rain_afternoons
```

## How the weather rerouting works

For every outdoor stop (beach, park, zoo, hiking area, cemetery...), the planner
looks up the forecast at its arrival hour. If the weather is bad:

1. **Same day:** swap it with an indoor stop of the same day if that puts it in dry hours.
2. **Another day:** move it to the nearest day with dry weather, swapping with an indoor
   stop there when possible, so every place stays in the trip.
3. **Last resort:** if there is no dry slot anywhere, ask Gemini for an indoor replacement
   (needs the key); without a key the stop stays with a weather warning.

Mock weather scenarios (`backend/demo_data.py`): `rain_day1`, `rain_afternoons`, `clear`.
The API also takes `demo=true` and `weather_scenario=...` form fields, or the env vars
`TRAVELEASE_DEMO=1` and `TRAVELEASE_MOCK_WEATHER=rain_day1`.
