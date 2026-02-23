import requests
from PIL import Image
import io

# Create a dummy image
img = Image.new('RGB', (100, 100), color = 'red')
img_byte_arr = io.BytesIO()
img.save(img_byte_arr, format='PNG')
img_byte_arr.seek(0)

url = "http://127.0.0.1:8000/generate_itinerary"
files = {'files': ('test.png', img_byte_arr, 'image/png')}
data = {
    'destination': 'Paris',
    'days': 3,
    'budget': '1000'
}

try:
    print("Sending request...")
    response = requests.post(url, files=files, data=data)
    print("Status Code:", response.status_code)
    print("Response:", response.json())
except Exception as e:
    print("Failed:", e)
