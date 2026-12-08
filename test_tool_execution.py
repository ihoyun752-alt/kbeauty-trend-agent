import os
import json
import requests
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("OPENROUTER_API_KEY")
ENDPOINT = "https://openrouter.ai/api/v1/chat/completions"

MODEL = "nvidia/nemotron-3.5-super-vl:free"

# 실제 실행할 Python 함수
def add_numbers(a, b):
    return a + b


# AI에게 제공할 도구 설명
tools = [
    {
        "type": "function",
        "function": {
            "name": "add_numbers",
            "description": "두 숫자를 더합니다.",
            "parameters": {
                "type": "object",
                "properties": {
                    "a": {"type": "number"},
                    "b": {"type": "number"}
                },
                "required": ["a", "b"]
            }
        }
    }
]


messages = [
    {
        "role": "user",
        "content": "247 더하기 38을 계산해줘. 반드시 도구를 사용해줘."
    }
]


# 1차 요청: AI에게 도구 호출 요청
response = requests.post(
    ENDPOINT,
    headers={"Authorization": f"Bearer {API_KEY}"},
    json={
        "model": MODEL,
        "messages": messages,
        "tools": tools,
        "tool_choice": "auto"
    },
    timeout=120
)

response.raise_for_status()

data = response.json()
message = data["choices"][0]["message"]

print("1. AI의 도구 호출 요청")

if not message.get("tool_calls"):
    print("도구 호출 실패:", message.get("content"))
    raise SystemExit

messages.append(message)

# 2차: Python에서 실제 함수 실행
for call in message["tool_calls"]:
    function_name = call["function"]["name"]
    arguments = json.loads(call["function"]["arguments"])

    if function_name == "add_numbers":
        result = add_numbers(
            arguments["a"],
            arguments["b"]
        )
    else:
        raise ValueError("등록되지 않은 도구입니다.")

    print("함수 이름:", function_name)
    print("전달된 인자:", arguments)
    print("Python 실행 결과:", result)

    # 실행 결과를 AI에게 반환
    messages.append({
        "role": "tool",
        "tool_call_id": call["id"],
        "content": str(result)
    })


# 3차 요청: AI가 실행 결과를 바탕으로 최종 답변
final_response = requests.post(
    ENDPOINT,
    headers={"Authorization": f"Bearer {API_KEY}"},
    json={
        "model": MODEL,
        "messages": messages,
        "tools": tools
    },
    timeout=120
)

final_response.raise_for_status()

final_data = final_response.json()

print("\n2. AI의 최종 답변")
print(final_data["choices"][0]["message"]["content"])
