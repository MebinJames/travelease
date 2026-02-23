from fastapi import FastAPI, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from typing import List, Optional
from ml_engine import VibeExtractor
from geo_engine import GeoEngine
import uvicorn

app = FastAPI()

# Enable CORS for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

vibe_extractor = VibeExtractor()
geo_engine = GeoEngine()

from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request, exc):
    print(f"Validation Error: {exc}")
    return JSONResponse(status_code=422, content={"detail": str(exc), "body": exc.body})

@app.post("/generate_itinerary")
async def generate_itinerary(
    files: List[UploadFile] = File(default=[]),
    destination: str = Form(...),
    days: int = Form(...),
    people: Optional[int] = Form(default=1),
    budget: str = Form(default=""),
):
    print(f"Received request for {destination}, {days} days, budget {budget}, people {people}")
    
    # 1. Extract Vibes from Images
    detected_vibes = []
    if files:
        for file in files:
            contents = await file.read()
            vibe = vibe_extractor.extract_vibe(contents)
            detected_vibes.append(vibe)
    
    # Majority vote or simple selection for the vibe
    # For now, just take the first one or a default
    final_vibe = detected_vibes[0] if detected_vibes else "tourist"
    print(f"Detected Vibes: {detected_vibes} -> Final: {final_vibe}")
    
    # 2. Fetch POIs
    pois = geo_engine.fetch_pois(destination, final_vibe)
    print(f"Fetched {len(pois)} POIs")

    # 2.5 Filter by Budget
    if budget:
        print(f"Filtering by budget: {budget}")
        pois = geo_engine.llm_engine.select_pois_by_budget(pois, budget, days, people)
        print(f"Filtered to {len(pois)} POIs")
    
    # 3. Cluster POIs by K-Means
    itinerary_clusters = geo_engine.cluster_places(pois, n_days=min(days, len(pois)) if pois else 1)
    
    # 4. Optimize Route using Traveling Salesman Problem (TSP)
    itinerary = {}
    for day, day_pois in itinerary_clusters.items():
        itinerary[day] = geo_engine.optimize_route(day_pois)
    
    return {
        "destination": destination,
        "vibe": final_vibe,
        "itinerary": itinerary
    }

@app.post("/get_alternatives")
async def get_alternatives(
    place_name: str = Form(...),
    issue: str = Form(...),
    destination: str = Form(...),
    vibe: str = Form(default="tourist")
):
    print(f"Finding alternatives for {place_name} due to {issue}")
    alternatives = geo_engine.llm_engine.get_alternatives(place_name, issue, destination, vibe)
    return {"alternatives": alternatives}

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
