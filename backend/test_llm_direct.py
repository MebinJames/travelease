from llm_engine import LLMEngine
import asyncio

def test_llm():
    print("Initializing LLM Engine...")
    engine = LLMEngine()
    if not engine.client:
        print("FAIL: LLM Engine failed to initialize (likely missing API Key).")
        return

    print("Testing generation...")
    try:
        # Ask for something that requires LLM knowledge
        places = engine.generate_places("Kyoto", vibe="historical", count=2)
        print(f"Result: {places}")
        if places and len(places) > 0 and 'lat' in places[0]:
            print("SUCCESS: LLM returned valid places.")
        else:
            print("FAIL: LLM returned empty or invalid data.")
    except Exception as e:
        print(f"FAIL: Exception during LLM generation: {e}")

if __name__ == "__main__":
    test_llm()
