import requests
import json

def test_alternatives():
    url = "http://127.0.0.1:8000/get_alternatives"
    data = {
        'place_name': 'Central Park',
        'issue': 'Rain',
        'destination': 'New York',
        'vibe': 'Urban'
    }
    
    print(f"Testing alternatives for {data['place_name']} due to {data['issue']}...")
    try:
        response = requests.post(url, data=data)
        if response.status_code == 200:
            res = response.json()
            alts = res.get("alternatives", [])
            print(json.dumps(alts, indent=2))
            if alts and len(alts) > 0:
                print("SUCCESS: Received alternatives.")
            else:
                print("FAIL: No alternatives received.")
        else:
            print(f"FAIL: Status {response.status_code}")
            print(response.text)
            
    except Exception as e:
        print(f"FAIL: Exception {e}")

if __name__ == "__main__":
    test_alternatives()
