from geo_engine import GeoEngine
import json

def test_clustering_kmeans():
    print("Initializing GeoEngine...")
    engine = GeoEngine()
    
    # Check imports
    try:
        from sklearn.cluster import KMeans
        print("SUCCESS: scikit-learn (KMeans) is importable.")
    except ImportError:
        print("FAIL: scikit-learn is NOT installed. Fallback logic will contain random/arbitrary splits.")
        return

    # Create dummy points: 2 clear groups
    # Group 1: 10,10 to 10.1,10.1
    # Group 2: 20,20 to 20.1,20.1
    pois = [
        {"name": "P1", "lat": 10.0, "lon": 10.0},
        {"name": "P2", "lat": 10.1, "lon": 10.0},
        {"name": "P3", "lat": 10.0, "lon": 10.1},
        
        {"name": "P4", "lat": 20.0, "lon": 20.0},
        {"name": "P5", "lat": 20.1, "lon": 20.0},
        {"name": "P6", "lat": 20.0, "lon": 20.1},
    ]
    
    print("Clustering 6 points into 2 days...")
    result = engine.cluster_places(pois, n_days=2)
    print(json.dumps(result, indent=2))
    
    # Validation: P1, P2, P3 should be in one day. P4, P5, P6 in another.
    day1 = result.get("Day 1", [])
    day2 = result.get("Day 2", [])
    
    names1 = {p['name'] for p in day1}
    names2 = {p['name'] for p in day2}
    
    if (names1 == {'P1', 'P2', 'P3'} and names2 == {'P4', 'P5', 'P6'}) or \
       (names2 == {'P1', 'P2', 'P3'} and names1 == {'P4', 'P5', 'P6'}):
        print("SUCCESS: Clustering correctly separated the two groups.")
    else:
        print(f"FAIL: Clustering mixed the groups. Day 1: {names1}, Day 2: {names2}")

if __name__ == "__main__":
    test_clustering_kmeans()
