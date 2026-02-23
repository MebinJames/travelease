from google import genai
import os
import json
import time
from dotenv import load_dotenv

load_dotenv(dotenv_path="../.env") # Try root .env first
if not os.getenv("VITE_GOOGLE_API_KEY"):
    load_dotenv() # Try current dir .env

API_KEY = os.getenv("VITE_GOOGLE_API_KEY")

class LLMEngine:
    def __init__(self):
        if API_KEY:
            self.client = genai.Client(api_key=API_KEY)
            # Use the correct model format for google-genai SDK
            self.model_name = 'gemini-2.0-flash-exp'  # Gemini 1.5 Flash not available in v1beta, using 2.0 Flash experimental
            print(f"[OK] LLM Engine initialized with {self.model_name}")
        else:
            print("Warning: VITE_GOOGLE_API_KEY not found. LLM features disabled.")
            self.client = None
            self.model_name = None

    def _generate_with_retry(self, prompt, max_retries=3):
        """Generate content with exponential backoff retry logic"""
        if not self.client:
            return None
            
        for attempt in range(max_retries):
            try:
                response = self.client.models.generate_content(
                    model=self.model_name,
                    contents=prompt
                )
                return response.text
            except Exception as e:
                error_msg = str(e)
                
                # Check if it's a quota error
                if "RESOURCE_EXHAUSTED" in error_msg or "quota" in error_msg.lower():
                    print(f"[WARNING] API Quota exceeded. Please wait or use a different API key.")
                    print(f"Error details: {error_msg}")
                    return None
                
                # For other errors, retry with exponential backoff
                if attempt < max_retries - 1:
                    wait_time = (2 ** attempt) * 1  # 1s, 2s, 4s
                    print(f"[RETRY] Attempt {attempt + 1} failed: {error_msg}. Retrying in {wait_time}s...")
                    time.sleep(wait_time)
                else:
                    print(f"[ERROR] All retry attempts failed: {error_msg}")
                    return None
        
        return None

    def generate_places(self, location, vibe="tourist", count=5):
        if not self.client:
            return []
            
        prompt = f"""
        List {count} specific, real locations in {location} that fit the vibe '{vibe}'.
        Return ONLY a raw JSON array of objects with these exact keys: "name", "lat" (approximate), "lon" (approximate), "tags" (dict with 'tourism', 'amenity', or similar).
        Do not include markdown formatting like ```json.
        Example:
        [
            {{"name": "Location Name", "lat": 12.34, "lon": 56.78, "tags": {{"tourism": "attraction", "description": "Short description"}} }}
        ]
        """
        
        try:
            text = self._generate_with_retry(prompt)
            if not text:
                return []
                
            data = text.strip().replace("```json", "").replace("```", "")
            return json.loads(data)
        except json.JSONDecodeError as e:
            print(f"[ERROR] JSON parsing error: {e}")
            print(f"Response text: {text[:200]}...")
            return []
        except Exception as e:
            print(f"[ERROR] LLM Generation Error: {e}")
            return []

    def select_pois_by_budget(self, pois, budget, days, people):
        if not self.client or not budget:
            return pois

        prompt = f"""
        Given a list of POIs, a total budget of {budget} for {people} people for {days} days.
        1. Estimate the cost per person to visit/enter each place.
        2. Select a set of places that fits within the budget.
        3. Return ONLY a raw JSON array of the selected objects (keep original fields) with an added "estimated_cost" field (e.g. "$10" or "Free").
        
        POIs:
        {json.dumps(pois)}
        """

        try:
            text = self._generate_with_retry(prompt)
            if not text:
                print("[WARNING] Budget filtering failed, returning all POIs")
                return pois
                
            data = text.strip().replace("```json", "").replace("```", "")
            filtered = json.loads(data)
            return filtered if filtered else pois
        except json.JSONDecodeError as e:
            print(f"[ERROR] JSON parsing error in budget filter: {e}")
            return pois
        except Exception as e:
            print(f"[ERROR] LLM Budget Filter Error: {e}")
            return pois

    def get_alternatives(self, original_place, issue, destination, vibe):
        if not self.client:
            return []

        prompt = f"""
        The user is currently at "{original_place}" in "{destination}" (Vibe: {vibe}).
        They have reported an issue: "{issue}".
        Suggest 2 alternative places in the same city that strictly avoid this issue.
        For example, if the issue is "Rain", suggest indoor places.
        Return ONLY a raw JSON array of objects with these keys: "name", "reason" (short explanation), "estimated_cost".
        
        Example:
        [
            {{"name": "Alternative Place", "reason": "It is indoors.", "estimated_cost": "$15"}}
        ]
        """
        
        try:
            text = self._generate_with_retry(prompt)
            if not text:
                return []
                
            data = text.strip().replace("```json", "").replace("```", "")
            return json.loads(data)
        except json.JSONDecodeError as e:
            print(f"[ERROR] JSON parsing error in alternatives: {e}")
            return []
        except Exception as e:
            print(f"[ERROR] LLM Alternatives Error: {e}")
            return []

    def generate_detailed_itinerary(self, destination, vibe, days, pois, people=1):
        """Generate a detailed day-by-day itinerary using Gemini"""
        if not self.client:
            return {}

        # Format POIs for the prompt
        pois_text = json.dumps(pois[:20], indent=2)  # Limit to 20 POIs for context

        prompt = f"""
        Create a detailed {days}-day travel itinerary for {people} people visiting {destination} with a "{vibe}" vibe.
        
        Available places to visit:
        {pois_text}
        
        Return ONLY a valid JSON object with this exact structure:
        {{
            "Day 1": [
                {{
                    "name": "Place Name",
                    "time": "09:00 AM",
                    "duration": "2 hours",
                    "description": "What to do here and why it fits the vibe"
                }}
            ],
            "Day 2": [
                {{
                    "name": "Place Name",
                    "time": "10:00 AM",
                    "duration": "1.5 hours",
                    "description": "What to do here"
                }}
            ]
        }}
        
        Guidelines:
        - Start each day at 9:00 AM
        - Include 4-6 activities per day
        - Space activities 2-3 hours apart
        - Include meal breaks
        - Consider opening hours (most places close around 5-6 PM)
        - Make descriptions specific to the "{vibe}" vibe
        - Only use places from the provided list
        
        Return ONLY the JSON object, no markdown formatting or code blocks.
        """

        try:
            text = self._generate_with_retry(prompt)
            if not text:
                print("[WARNING] Itinerary generation failed")
                return {}

            # Clean up the response
            data = text.strip().replace("```json", "").replace("```", "").strip()
            itinerary = json.loads(data)
            return itinerary
        except json.JSONDecodeError as e:
            print(f"[ERROR] JSON parsing error in itinerary generation: {e}")
            print(f"Response text: {text[:300]}...")
            return {}
        except Exception as e:
            print(f"[ERROR] LLM Itinerary Generation Error: {e}")
            return {}
