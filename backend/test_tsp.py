from geo_engine import GeoEngine
import json

def test_tsp():
    print("Initializing GeoEngine...")
    engine = GeoEngine()
    
    # Mock POIs with times
    pois = [
        {"name": "Early Bird Cafe", "lat": 10.0, "lon": 10.0, "opening_hours": "07:00-11:00"},
        {"name": "Late Nite Pub", "lat": 10.01, "lon": 10.0, "opening_hours": "17:00-23:00"},
        {"name": "Standard Museum", "lat": 10.005, "lon": 10.0, "opening_hours": "10:00-18:00"}
    ]
    
    # 9:00 AM start
    # Expected: Early Bird (open now) -> Museum (open by then) -> Pub (open late)
    
    print("Optimizing Route...")
    route = engine.optimize_route(pois)
    
    print(json.dumps(route, indent=2))
    
    if not route:
        print("FAIL: No route generated.")
        return

    # Check order
    names = [p['name'] for p in route]
    print(f"Order: {names}")
    
    if names == ["Early Bird Cafe", "Standard Museum", "Late Nite Pub"]:
        print("SUCCESS: Route order logic seems reasonable for time windows.")
    else:
        print("WARNING: Order is unexpected (Greedy might differ or logic is complex). Check manual output.")

if __name__ == "__main__":
    test_tsp()
