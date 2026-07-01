from fastapi import FastAPI, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from typing import List, Optional
from ml_engine import VibeExtractor
from geo_engine import GeoEngine
import uvicorn

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

vibe_extractor = VibeExtractor()
geo_engine     = GeoEngine()


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request, exc):
    print(f"Validation Error: {exc}")
    return JSONResponse(status_code=422, content={"detail": str(exc), "body": exc.body})


@app.post("/generate_itinerary")
async def generate_itinerary(
    files:       List[UploadFile] = File(default=[]),
    destination: str              = Form(...),
    days:        int              = Form(...),
    people:      Optional[int]    = Form(default=1),
    budget:      str              = Form(default=""),
):
    print(f"[REQUEST] {destination} | {days} days | {people} people | budget: '{budget}'")

    # 1. Extract vibes from uploaded inspiration images
    detected_vibes = []
    for file in files:
        contents = await file.read()
        vibes = vibe_extractor.extract_vibes(contents)
        for v in vibes:
            detected_vibes.append(v["vibe"])

    all_vibes = detected_vibes if detected_vibes else ["tourist"]
    print(f"[VIBES] {all_vibes}")

    # 2. Fetch real POIs from Google Places (falls back to LLM if unavailable)
    pois = geo_engine.fetch_pois_for_vibes(destination, all_vibes)
    print(f"[POIs] Total fetched: {len(pois)}")

    # 3. Fast budget pre-filter using Google price_level (free, no LLM call)
    if budget:
        pois = geo_engine.prefilter_by_price_level(pois, budget)

    # 4. Precise LLM budget filter (uses Gemini to estimate costs per POI)
    if budget and pois:
        print(f"[BUDGET] LLM filtering {len(pois)} POIs for budget '{budget}'")
        pois = geo_engine.llm_engine.select_pois_by_budget(pois, budget, days, people)
        print(f"[BUDGET] {len(pois)} POIs after LLM filter")

    # 5. Cluster POIs into days by geography (K-Means)
    n_clusters = min(days, len(pois)) if pois else 1
    itinerary_clusters = geo_engine.cluster_places(pois, n_days=n_clusters)

    # 6. Optimise each day's route (OSRM travel times + OR-Tools TSP)
    itinerary = {}
    for day, day_pois in itinerary_clusters.items():
        itinerary[day] = geo_engine.optimize_route(day_pois)

    # 7. Attach photo URLs (convert Google photo_reference → usable image URL)
    itinerary = geo_engine.attach_photo_urls(itinerary)

    # 8. Weather-aware routing — fetch Open-Meteo forecast, auto-swap outdoor
    #    POIs that clash with bad weather, attach weather info to response.
    #    We need the destination's lat/lon — grab from any POI (they're all
    #    in the same city), or fall back to None if no POIs were found.
    dest_lat = dest_lon = None
    all_pois_flat = [p for day in itinerary.values()
                     if isinstance(day, list) for p in day]
    if all_pois_flat:
        dest_lat = all_pois_flat[0].get("lat")
        dest_lon = all_pois_flat[0].get("lon")

    if dest_lat and dest_lon:
        itinerary = geo_engine.apply_weather_aware_routing(
            itinerary, destination, dest_lat, dest_lon
        )
    else:
        print("[WEATHER] No coordinates available — skipping weather step")

    # Extract weather summary before returning (it's stored under "_weather" key)
    weather_summary = itinerary.pop("_weather", None)

    return {
        "destination": destination,
        "vibes":       all_vibes,
        "itinerary":   itinerary,
        "weather":     weather_summary,
    }


@app.post("/get_alternatives")
async def get_alternatives(
    place_name:  str = Form(...),
    issue:       str = Form(...),
    destination: str = Form(...),
    vibe:        str = Form(default="tourist"),
):
    print(f"[ALTERNATIVES] '{place_name}' | issue: '{issue}'")
    alternatives = geo_engine.llm_engine.get_alternatives(place_name, issue, destination, vibe)
    return {"alternatives": alternatives}


@app.post("/get_hotels")
async def get_hotels(
    location_name: str            = Form(...),
    lat:           Optional[float] = Form(default=None),
    lon:           Optional[float] = Form(default=None),
    radius_km:     Optional[int]   = Form(default=2),
):
    print(f"[HOTELS] '{location_name}' | lat={lat} lon={lon} radius={radius_km}km")
    hotels = geo_engine.fetch_hotels(location_name, lat, lon, radius_km)
    return {"hotels": hotels}


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)