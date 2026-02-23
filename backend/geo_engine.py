import requests
import numpy as np
try:
    from sklearn.cluster import KMeans
except ImportError:
    KMeans = None

from llm_engine import LLMEngine

class GeoEngine:
    def __init__(self):
        self.overpass_url = "http://overpass-api.de/api/interpreter"
        self.llm_engine = LLMEngine()

    def fetch_pois(self, location_name, vibe="tourist"):
        """
        Fetches POIs from Overpass API based on location and vibe.
        """
        # ... (rest of function until fallback)
        
        # Map vibes to OSM tags (Simple heuristic)
        tag_query = 'node["tourism"="attraction"](area.searchArea);'
        # ... (keep existing tag logic)
        if vibe.lower() == "nature":
            tag_query = '(node["natural"="beach"](area.searchArea); node["leisure"="park"](area.searchArea););'
        elif vibe.lower() == "historic":
            tag_query = 'node["historic"](area.searchArea);'
        elif vibe.lower() == "urban":
            tag_query = 'node["amenity"~"cafe|bar|restaurant"](area.searchArea);'

        overpass_query = f"""
        [out:json];
        area[name="{location_name}"]->.searchArea;
        (
          {tag_query}
        );
        out center 20;
        """
        
        try:
            print(f"Querying Overpass for {location_name} with vibe {vibe}...")
            response = requests.get(self.overpass_url, params={'data': overpass_query})
            # ... (keep response check)

            if response.status_code != 200:
                 # existing error handling
                 print(f"Overpass Error. Status: {response.status_code}")
                 data = {}
            else:
                 data = response.json()
            
            pois = []
            for element in data.get('elements', []):
                # ... (existing parsing)
                lat = element.get('lat') or element.get('center', {}).get('lat')
                lon = element.get('lon') or element.get('center', {}).get('lon')
                name = element.get('tags', {}).get('name')
                if lat and lon and name:
                    pois.append({
                        "name": name, 
                        "lat": lat, 
                        "lon": lon, 
                        "tags": element.get('tags', {}),
                        "opening_hours": element.get('tags', {}).get('opening_hours')
                    })
            
            if not pois:
                 print(f"Overpass returned no results. Trying secondary source (LLM Backup)...")
                 pois = self.llm_engine.generate_places(location_name, vibe)
                 
            if not pois:
                 print(f"All sources failed. Returning generic fallback.")
                 return [
                    {"name": f"Explore {location_name} City Center", "lat": 0, "lon": 0, "tags": {"tourism": "attraction"}},
                    {"name": f"{location_name} Local Market", "lat": 0, "lon": 0, "tags": {"amenity": "marketplace"}}
                ]

            return pois
        except Exception as e:
            print(f"Error fetching POIs: {e}")
            return []



    def cluster_places(self, pois, n_days=3):
        """
        Clusters POIs into n_days groups using K-Means.
        """
        if not pois:
            return {}
            
        if len(pois) < n_days or KMeans is None:
            # Fallback: just split broadly or return all in day 1
            chunks = np.array_split(pois, n_days)
            return {f"Day {i+1}": chunk.tolist() for i, chunk in enumerate(chunks) if len(chunk) > 0}
            
        coords = np.array([[p['lat'], p['lon']] for p in pois])
        kmeans = KMeans(n_clusters=n_days, random_state=42)
        kmeans.fit(coords)
        
        clusters = {f"Day {i+1}": [] for i in range(n_days)}
        for item, label in zip(pois, kmeans.labels_):
            clusters[f"Day {label+1}"].append(item)
            
        return clusters

    def optimize_route(self, day_pois):
        """
        Orders POIs using Greedy TSP with basic time constraints.
        Starts at 9:00 AM (540 minutes).
        Assumes 60 mins visit duration + travel time.
        """
        if not day_pois:
            return []
            
        # Helper to parse time window
        def parse_opening_hours(oh_str):
            # Simplistic parser for "09:00-17:00" format
            # Returns (start_min, end_min) or None
            try:
                if not oh_str or '-' not in oh_str:
                    return None
                start_s, end_s = oh_str.split('-')
                sh, sm = map(int, start_s.split(':'))
                eh, em = map(int, end_s.split(':'))
                return (sh * 60 + sm, eh * 60 + em)
            except:
                return None

        # Helper for distance (approx in km)
        def dist(p1, p2):
            # Haversine or simple Euclidean on coords since localized
            return np.sqrt((p1['lat'] - p2['lat'])**2 + (p1['lon'] - p2['lon'])**2) * 111

        current_time = 9 * 60 # 9:00 AM
        visit_duration = 60 # 1 hour
        
        # Start with the first place arbitrarily or center
        # For greedy TSP, pick a starting point (e.g., simplistic 'northernmost' or just first in list)
        # Let's pick standard 'first' from the list as the 'hotel/start'
        unvisited = day_pois[:]
        # Sort unvisited by something stable initially?
        
        route = []
        
        # Pick first point (closest to 9 AM open?)
        # For simplicity, pick the first item as start
        current_loc = unvisited.pop(0)
        current_loc['arrival_time'] = f"{current_time // 60:02d}:{current_time % 60:02d}"
        route.append(current_loc)
        current_time += visit_duration
        
        while unvisited:
            best_next = None
            min_score = float('inf')
            
            for candidate in unvisited:
                d = dist(current_loc, candidate)
                travel_time = int(d * 3) # Assume 3 min per km? Rough heuristic.
                arrival = current_time + travel_time
                
                # Check Time Constraint
                oh = parse_opening_hours(candidate.get('opening_hours'))
                is_open = True
                if oh:
                    open_time, close_time = oh
                    if arrival < open_time:
                         # Too early, have to wait. Cost is wait time.
                         wait = open_time - arrival
                         arrival = open_time
                    elif arrival + visit_duration > close_time:
                         # Too late.
                         is_open = False
                
                # Greedy Score: Distance + Penalty for being closed/late
                # If closed, we push it to end or give high penalty
                score = d
                if not is_open:
                    score += 1000 # Huge penalty
                
                if score < min_score:
                    min_score = score
                    best_next = candidate
                    best_next['travel_time_min'] = travel_time
                    best_next['arrival_ts'] = arrival
            
            if best_next:
                unvisited.remove(best_next)
                current_time = best_next.get('arrival_ts', current_time + 10)
                current_time += visit_duration
                
                # Format time string
                hh = min(23, int(current_time - visit_duration) // 60)
                mm = int(current_time - visit_duration) % 60
                
                best_next['arrival_time'] = f"{hh:02d}:{mm:02d}"
                route.append(best_next)
                current_loc = best_next
            else:
                break # Should not happen with greedy check
                
        return route
