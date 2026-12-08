import os
import json
import requests
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("OPENROUTER_API_KEY")
ENDPOINT = "https://openrouter.ai/api/v1/chat/completions"

MODEL = "google/gemma-4-31b-it:free"

tools = [{
    "type": "function",
    "function": {
        "name": "add_numbers",
        "description": "두 숫자를 더합니다.",
        "parameters": {
            "type": "object",
            "properties": {
                "a": {"type": "number"},
                "b": {"type": "number"},
            },
            "required": ["a", "b"],
        },
    },
}]

response = requests.post(
    ENDPOINT,
    headers={"Authorization": f"Bearer {API_KEY}"},
    json={
        "model": MODEL,
        "messages": [
            {
                "role": "user",
                "content": "247 더하기 38은? 반드시 도구를 사용해서 계산해줘."
            }
        ],
        "tools": tools,
    },
    timeout=60,
)

print("모델:", MODEL)
print("상태 코드:", response.status_code)

if response.status_code != 200:
    print("오류:", response.text)
else:
    data = response.json()
    message = data["choices"][0]["message"]

    if message.get("tool_calls"):
        call = message["tool_calls"][0]["function"]
        print("성공! 도구를 불렀어요:", call["name"])
        print("전달된 인자:", json.loads(call["arguments"]))
    else:
        print("실패: 도구를 부르지 않았어요.")
        print("모델 응답:", message.get("content"))
