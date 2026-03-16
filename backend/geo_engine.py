import requests
import numpy as np
import os
import time
from dotenv import load_dotenv
try:
    from sklearn.cluster import KMeans
except ImportError:
    KMeans = None

from llm_engine import LLMEngine

load_dotenv(dotenv_path="../.env")
if not os.getenv("AMADEUS_CLIENT_ID"):
    load_dotenv()

class GeoEngine:
    def __init__(self):
        self.llm_engine = LLMEngine()
        
        # Amadeus API credentials
        self.amadeus_client_id = os.getenv("AMADEUS_CLIENT_ID")
        self.amadeus_client_secret = os.getenv("AMADEUS_CLIENT_SECRET")
        self.amadeus_access_token = None
        self.amadeus_token_expiry = 0
        
        # Initialize Amadeus token if credentials available
        if self.amadeus_client_id and self.amadeus_client_secret:
            self._get_amadeus_token()

    def fetch_pois(self, location_name, vibe="tourist"):
        """
        Fetches POIs using LLM based on location and vibe.
        """
        try:
            print(f"Generating POIs for {location_name} with vibe {vibe} using LLM...")
            pois = self.llm_engine.generate_places(location_name, vibe)
            
            if pois:
                print(f"Generated {len(pois)} POIs")
                return pois
            else:
                print(f"LLM generation failed. Returning generic fallback.")
                return [
                    {"name": f"Explore {location_name} City Center", "lat": 0, "lon": 0, "tags": {"tourism": "attraction"}},
                    {"name": f"{location_name} Local Market", "lat": 0, "lon": 0, "tags": {"amenity": "marketplace"}}
                ]
        except Exception as e:
            print(f"Error generating POIs: {e}")
            return []

    def fetch_pois_for_vibes(self, location_name, vibes_list):
        """
        Fetches POIs that combine all detected vibes using LLM.
        Generates places that mix the characteristics of all vibes.
        """
        try:
            print(f"Generating POIs mixing vibes {vibes_list} for {location_name} using LLM...")
            mixed_pois = self.llm_engine.generate_places_for_mixed_vibes(location_name, vibes_list)
            
            if mixed_pois:
                print(f"Generated {len(mixed_pois)} mixed vibe POIs")
                return mixed_pois
            else:
                print(f"LLM generation failed. Returning generic fallback.")
                return [
                    {"name": f"Explore {location_name} City Center", "lat": 0, "lon": 0, "tags": {"tourism": "attraction"}, "related_vibes": vibes_list},
                    {"name": f"{location_name} Local Market", "lat": 0, "lon": 0, "tags": {"amenity": "marketplace"}, "related_vibes": vibes_list},
                    {"name": f"{location_name} Nature Area", "lat": 0, "lon": 0, "tags": {"leisure": "park"}, "related_vibes": vibes_list}
                ]
        except Exception as e:
            print(f"Error generating mixed vibe POIs: {e}")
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

    def _get_amadeus_token(self):
        """Get access token from Amadeus API"""
        try:
            auth_url = "https://test.api.amadeus.com/v1/security/oauth2/token"
            
            response = requests.post(
                auth_url,
                data={
                    "client_id": self.amadeus_client_id,
                    "client_secret": self.amadeus_client_secret,
                    "grant_type": "client_credentials"
                }
            )
            
            if response.status_code == 200:
                data = response.json()
                self.amadeus_access_token = data.get("access_token")
                self.amadeus_token_expiry = time.time() + data.get("expires_in", 1800)
                print("[OK] Amadeus token obtained")
                return True
            else:
                print(f"[ERROR] Failed to get Amadeus token: {response.status_code}")
                return False
        except Exception as e:
            print(f"[ERROR] Amadeus auth error: {e}")
            return False

    def _ensure_amadeus_token(self):
        """Check if token is valid, refresh if needed"""
        if not self.amadeus_access_token or time.time() > self.amadeus_token_expiry:
            self._get_amadeus_token()
        return self.amadeus_access_token is not None

    def fetch_hotels(self, location_name, lat=None, lon=None, radius_km=2):
        """
        Fetches hotels using Amadeus API near coordinates.
        Falls back to Overpass API and LLM if Amadeus fails.
        """
        try:
            # Try Amadeus API first if token available
            if self._ensure_amadeus_token() and lat and lon:
                hotels = self._fetch_hotels_amadeus(lat, lon, radius_km)
                if hotels:
                    print(f"Found {len(hotels)} hotels via Amadeus API")
                    return hotels
            
            # Fallback to Overpass API
            print(f"Amadeus unavailable, trying Overpass API...")
            hotels = self._fetch_hotels_overpass(location_name, lat, lon, radius_km)
            if hotels:
                print(f"Found {len(hotels)} hotels via Overpass API")
                return hotels
            
            # Final fallback to LLM
            print(f"No hotels from Overpass. Generating via LLM...")
            hotels = self.llm_engine.generate_hotels(location_name, lat, lon)
            if hotels:
                print(f"Generated {len(hotels)} hotels via LLM")
                return hotels
            
            return []
        
        except Exception as e:
            print(f"Error fetching hotels: {e}")
            return []

    def _fetch_hotels_amadeus(self, lat, lon, radius_km=2):
        """Fetch hotels using Amadeus API"""
        try:
            search_url = "https://test.api.amadeus.com/v1/reference-data/locations/hotels/by-geocode"
            
            headers = {
                "Authorization": f"Bearer {self.amadeus_access_token}"
            }
            
            params = {
                "latitude": lat,
                "longitude": lon,
                "radius": radius_km,
                "radiusUnit": "KM",
                "pageLimit": 10
            }
            
            response = requests.get(search_url, headers=headers, params=params)
            
            if response.status_code != 200:
                print(f"Amadeus API error: {response.status_code}")
                return []
            
            data = response.json()
            hotels = []
            
            for hotel in data.get("data", []):
                hotel_obj = {
                    'name': hotel.get('name'),
                    'lat': float(hotel.get('geoCode', {}).get('latitude', lat)),
                    'lon': float(hotel.get('geoCode', {}).get('longitude', lon)),
                    'type': 'hotel',
                    'hotel_id': hotel.get('id'),
                    'iata_code': hotel.get('iataCode'),
                    'tags': {'source': 'amadeus'}
                }
                hotels.append(hotel_obj)
            
            return hotels
        
        except Exception as e:
            print(f"Error fetching from Amadeus: {e}")
            return []

    def _fetch_hotels_overpass(self, location_name, lat=None, lon=None, radius_km=2):
        """
        Fetches hotels near a location using coordinates or location name.
        Uses Overpass API to query hotel amenities within a radius.
        """
        try:
            overpass_url = "http://overpass-api.de/api/interpreter"
            
            # If coordinates provided, use them; otherwise use location name
            if lat is not None and lon is not None:
                # Use bbox around coordinates
                bbox_size = radius_km / 111  # Approximate km to degrees
                overpass_query = f"""
                [out:json];
                (
                  node["tourism"="hotel"]({lat-bbox_size},{lon-bbox_size},{lat+bbox_size},{lon+bbox_size});
                  node["tourism"="guest_house"]({lat-bbox_size},{lon-bbox_size},{lat+bbox_size},{lon+bbox_size});
                  node["amenity"="hostel"]({lat-bbox_size},{lon-bbox_size},{lat+bbox_size},{lon+bbox_size});
                );
                out center 15;
                """
            else:
                # Use location name
                overpass_query = f"""
                [out:json];
                area[name="{location_name}"]->.searchArea;
                (
                  node["tourism"="hotel"](area.searchArea);
                  node["tourism"="guest_house"](area.searchArea);
                  node["amenity"="hostel"](area.searchArea);
                );
                out center 15;
                """
            
            print(f"Querying Overpass for hotels near {location_name}...")
            response = requests.get(overpass_url, params={'data': overpass_query})
            
            if response.status_code != 200:
                print(f"Overpass Error: {response.status_code}")
                return []
            
            data = response.json()
            hotels = []
            
            for element in data.get('elements', []):
                hotel_lat = element.get('lat') or element.get('center', {}).get('lat')
                hotel_lon = element.get('lon') or element.get('center', {}).get('lon')
                hotel_name = element.get('tags', {}).get('name')
                
                if hotel_lat and hotel_lon and hotel_name:
                    hotel_type = element.get('tags', {}).get('tourism', element.get('tags', {}).get('amenity', 'hotel'))
                    hotels.append({
                        'name': hotel_name,
                        'lat': hotel_lat,
                        'lon': hotel_lon,
                        'type': hotel_type,
                        'stars': element.get('tags', {}).get('stars'),
                        'website': element.get('tags', {}).get('website'),
                        'phone': element.get('tags', {}).get('phone'),
                        'tags': element.get('tags', {})
                    })
            
            return hotels
        
        except Exception as e:
            print(f"Error fetching hotels from Overpass: {e}")
            return []
