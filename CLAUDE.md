# TravelEase

AI travel planner. React + Vite frontend in `src/`, FastAPI backend in `backend/`.
Photos become "vibes", vibes become places, and places become a day-by-day plan
that is rearranged around bad weather.

- How it works and known limits: `docs/ARCHITECTURE.md`
- Endpoints: `docs/API.md`
- Demo script: `DEMO.md`

`SETUP.md` is outdated (Windows path from another computer). Use the commands below.

## Setup

Mac:

```bash
npm install
python3 -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt
```

Windows (PowerShell):

```powershell
npm install
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r backend/requirements.txt
```

If pip can't find `torch` or `ortools`, the Python version is probably too new for
them. Use an older one for the virtual environment.

## Run

Use two terminals. Start the backend from inside `backend/`, with the virtual
environment active, because its imports depend on that folder.

```bash
cd backend
uvicorn main:app --reload
```

```bash
npm run dev
```

Backend: http://localhost:8000. Frontend: http://localhost:5173.
The first backend start downloads the CLIP model (about 350 MB).

## Environment variables

Put these in `.env` in the project root. It is gitignored; never commit it. All are
optional, and demo mode needs none. Restart both servers after a change.

| Variable | Purpose |
|---|---|
| `GOOGLE_PLACES_API_KEY` | Real places, opening hours, photos |
| `VITE_GOOGLE_API_KEY` | Gemini. Read by the backend; don't use it in `src/`. |
| `AMADEUS_CLIENT_ID`, `AMADEUS_CLIENT_SECRET` | Hotels |
| `VITE_API_URL` | Backend address, if not `http://localhost:8000` |
| `TRAVELEASE_DEMO=1` | Always use the Kochi demo places |
| `TRAVELEASE_MOCK_WEATHER` | `clear`, `rain_day1` or `rain_afternoons` |

## Checks

There is no automated test suite. The `backend/test_*.py` files are scripts that
print results. Run them from `backend/` with `python <file>`, not pytest.

| Script | Needs |
|---|---|
| `test_weather_demo.py [scenario]` | No keys or server. Run it after any routing or weather change. |
| `test_clustering.py`, `test_tsp.py` | No keys or server |
| `test_llm_direct.py` | Gemini key |
| `test_supabase_key.py` | Internet access |
| `verify_backend.py`, `test_pois.py`, `test_alternatives.py` | Running backend and API keys |
| `test_llm_budget.py` | Broken: it uses `engine.model`, which doesn't exist (should be `engine.client`) |

For frontend changes, run `npm run build`. `npm run lint` needs an ESLint config,
and the repo doesn't have one.

## Things that must stay in sync

- **Vibes:** `class_labels` and `vibe_prompt_keys` in `ml_engine.py` must match the keys of `VIBE_TO_PLACE_TYPES` in `geo_engine.py`. `class_labels` must also keep its order, which matches the trained weights.
- **CLIP prompts:** `vibe_prompts` and `vibe_prompt_keys` are matched by position.
- **Weather scenarios:** `MOCK_SCENARIOS` in `demo_data.py` and `WEATHER_OPTIONS` in `src/App.jsx`.
- **Outdoor places:** a new outdoor type must be in `OUTDOOR_PLACE_TYPES`, or weather routing ignores it.
- **API changes:** update `docs/API.md`.

## Conventions in this code

- Most external services have a fallback. Catch the error, print it with a tag such as `[WEATHER]`, and carry on.
- Demo mode must keep working without API keys.
- Lists of places from a new source must go through `normalize_pois()`.
- Place dicts are modified in place. Copy shared data first, as `get_demo_pois()` does.
- The frontend calls the backend through `API_URL`, never a hard-coded address.
- `DEV_MODE` in `src/App.jsx` is `true`, which skips login. Don't change it as a side effect of other work.
