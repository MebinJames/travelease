"""
Quick check of the weather-aware rerouting, without starting the server and
without API keys. Uses the bundled Kochi sample places and a mock forecast.

    cd backend
    python test_weather_demo.py            # rain all of Day 1
    python test_weather_demo.py rain_afternoons
"""
import sys
from geo_engine import GeoEngine
from demo_data import build_mock_forecast, get_demo_pois

scenario = sys.argv[1] if len(sys.argv) > 1 else "rain_day1"
engine = GeoEngine()
pois = get_demo_pois()
names_before = {p["name"] for p in pois}

clusters = engine.cluster_places(pois, n_days=3)
itinerary = {day: engine.optimize_route(day_pois) for day, day_pois in clusters.items()}
itinerary = engine.apply_weather_aware_routing(
    itinerary, "Kochi", 9.96, 76.24, forecast=build_mock_forecast(scenario, days=4))
weather = itinerary.pop("_weather")

print(f"\nWeather: {weather['source']}")
for day in sorted(itinerary, key=lambda d: int(d.split()[-1])):
    print(f"\n{day}  ({weather['days'][day]['description']})")
    for p in itinerary[day]:
        note = p.get("move_reason") or p.get("weather_warning") or ""
        print(f"  {p['arrival_time']}  {p['name']:<32} {p['weather']['description']:<15} {note}")

print("\nChanges:")
for c in weather["changes"] or [{"message": "none"}]:
    print(" -", c["message"])

names_after = {p["name"] for day in itinerary.values() for p in day}
print("\nAll places still in the trip:", names_before == names_after)
