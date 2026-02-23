from llm_engine import LLMEngine
import json

def test_budget():
    engine = LLMEngine()
    if not engine.model:
        return

    pois = [
        {"name": "Luxury Space Hotel", "tags": {"tourism": "hotel"}},
        {"name": "Free Public Park", "tags": {"leisure": "park"}},
        {"name": "Expensive Michelin Restaurant", "tags": {"amenity": "restaurant"}}
    ]
    
    budget = "$50"
    days = 1
    people = 1
    
    print(f"Testing budget: {budget} for {people} person(s)")
    result = engine.select_pois_by_budget(pois, budget, days, people)
    print(json.dumps(result, indent=2))
    
    if any(p.get('name') == "Luxury Space Hotel" for p in result):
        print("FAIL: Included expensive hotel in low budget.")
    else:
        print("SUCCESS: Excluded expensive option (likely).")

if __name__ == "__main__":
    test_budget()
