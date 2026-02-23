
import requests

URL = "https://akjjirzfqhkslbzxymuy.supabase.co/rest/v1/"
KEY = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6ImFramppcnpmcWhrc2xienh5bXV5Iiwicm9sZSI6ImFub24iLCJpYXQiOjE3Njk1Mzg0MzcsImV4cCI6MjA4NTExNDQzN30.1byeRRLCncWHVkwFmgMVI-Gx4mMfTjaMS52S-mOdEKs"

def test_connection():
    headers = {
        "apikey": KEY,
        "Authorization": f"Bearer {KEY}"
    }
    
    # Try to access a public endpoint or just root
    # Usually /rest/v1/ requires a valid JWT
    print(f"Testing connection to {URL}...")
    
    try:
        response = requests.get(URL, headers=headers)
        print(f"Status Code: {response.status_code}")
        print(f"Response: {response.text}")
        
        if response.status_code == 200:
            print("SUCCESS: Key seems valid.")
        elif response.status_code == 401 or "JWT" in response.text:
            print("FAIL: Key is likely invalid (Unauthorized).")
        else:
            print("FAIL: Other error.")
            
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    test_connection()
