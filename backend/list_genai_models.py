from google import genai
import os
from dotenv import load_dotenv

load_dotenv()  # Try current dir .env
if not os.getenv("VITE_GOOGLE_API_KEY"):
    load_dotenv(dotenv_path="../.env")  # Try root .env

API_KEY = os.getenv("VITE_GOOGLE_API_KEY")

if API_KEY:
    client = genai.Client(api_key=API_KEY)
    print("Listing available models...")
    try:
        models = client.models.list()
        for model in models:
            print(f"- {model.name}")
    except Exception as e:
        print(f"Error: {e}")
else:
    print("No API Key found")
