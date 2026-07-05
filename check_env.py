"""Quick connectivity check for the Gemini API key in .env"""
import os
from dotenv import load_dotenv

load_dotenv()

llm_key = os.getenv("LLM_API_KEY", "")
cognee_key = os.getenv("COGNEE_API_KEY", "")
embed_key = os.getenv("EMBEDDING_API_KEY", "")
model = os.getenv("LLM_MODEL", "")

print("=" * 50)
print("ENV CHECK")
print("=" * 50)
print(f"LLM_API_KEY    : {llm_key[:12]}...  (valid Google key: {llm_key.startswith('AIzaSy')})")
print(f"COGNEE_API_KEY : {cognee_key[:12]}...")
print(f"EMBEDDING_KEY  : {embed_key[:12]}...  (same as LLM: {embed_key == llm_key})")
print(f"LLM_MODEL      : {model}")

# Test the Gemini API directly
print()
print("=" * 50)
print("GEMINI API TEST")
print("=" * 50)

try:
    import httpx
    import asyncio

    async def test_gemini():
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={llm_key}"
        payload = {
            "contents": [{"parts": [{"text": "Reply with exactly: GEMINI_OK"}]}]
        }
        async with httpx.AsyncClient(timeout=15) as client:
            r = await client.post(url, json=payload)
            print(f"HTTP status : {r.status_code}")
            if r.status_code == 200:
                text = r.json()["candidates"][0]["content"]["parts"][0]["text"]
                print(f"Response    : {text.strip()}")
                print(">>> Gemini API key is VALID")
            else:
                print(f"Error body  : {r.text[:300]}")
                print(">>> Gemini API key is INVALID or quota exceeded")

    asyncio.run(test_gemini())
except Exception as e:
    print(f"Test failed : {e}")
