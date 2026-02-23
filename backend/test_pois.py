import requests
import io

def test_loc(loc="Paris"):
    url = "http://127.0.0.1:8000/generate_itinerary"
    data = {
        'destination': loc,
        'days': 2,
        'budget': '1000',
        'people': 2
    }
    # No files, should default to tourist/nature depending on fallback
    try:
        print(f"Testing {loc}...")
        response = requests.post(url, data=data) # files optional now
        if response.status_code == 200:
            res = response.json()
            days = res.get("itinerary", {})
            count = sum(len(v) for v in days.values())
            print(f"Success! Got {count} POIs for {loc}. Vibe: {res.get('vibe')}")
        else:
            print(f"Failed {loc}: {response.status_code} - {response.text}")
    except Exception as e:
        print(f"Error {loc}: {e}")

test_loc("Paris")
test_loc("Tokyo")
test_loc("Goa")
