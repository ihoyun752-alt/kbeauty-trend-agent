import requests

# OpenRouter의 공개 모델 목록 가져오기
response = requests.get(
    "https://openrouter.ai/api/v1/models",
    params={"supported_parameters": "tools"},
    timeout=60
)

response.raise_for_status()
models = response.json()["data"]

print("=== 무료 Tool Calling 지원 모델 목록 ===\n")

count = 0

for model in models:
    if model["id"].endswith(":free"):
        print(model["id"])
        count += 1

print(f"\n총 {count}개 모델")

