
import os
from dotenv import load_dotenv
from groq import Groq

load_dotenv()

api_key = os.getenv("GROQ_API_KEY")

if not api_key:
    print("FAIL: GROQ_API_KEY not found")
    raise SystemExit(1)

try:
    client = Groq(api_key=api_key)

    response = client.chat.completions.create(
        model="openai/gpt-oss-120b",
        messages=[
            {"role": "user", "content": "Reply exactly: Groq API is working"}
        ],
        max_tokens=50,
    )

    print("SUCCESS: Groq API is working!")
    print("Model:", response.model)
    print("Response:", response.choices[0].message.content)

except Exception as e:
    print("FAILED:", type(e).__name__, str(e))
