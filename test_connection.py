import os
import requests
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("OPENROUTER_API_KEY")
ENDPOINT = "https://openrouter.ai/api/v1/chat/completions"

response = requests.post(
    ENDPOINT,
    headers={
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json",
    },
    json={
        "model": "nvidia/nemotron-3-ultra-550b-a55b:free",
        "messages": [
            {"role": "user", "content": "안녕. 한국어로 짧게 인사해줘."}
        ],
    },
    timeout=60,
)

print("상태 코드:", response.status_code)

if response.status_code == 200:
    data = response.json()
    print("모델 응답:", data["choices"][0]["message"]["content"])
else:
    print("오류:", response.text)
