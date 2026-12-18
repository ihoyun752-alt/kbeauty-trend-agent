"""OpenRouter 호출 (PLAN.md 3.1, REQUIREMENTS.md 4장).

호출 방식과 .env 키 읽는 방식은 test_tool_execution.py와 같다 (requests + dotenv).
메인 모델이 실패하면 예비 모델로 바꾼다 (R49).
"""

import os

import requests
from dotenv import load_dotenv

load_dotenv()

ENDPOINT = "https://openrouter.ai/api/v1/chat/completions"
TIMEOUT = 120

# 모델 설정 상수 (REQUIREMENTS.md 4장). 메인·예비는 잠정안이다.
MAIN_MODEL = "nvidia/nemotron-3.5-super-vl:free"
BACKUP_MODEL = "nvidia/nemotron-3-ultra-550b-a55b:free"
# 채점자 모델 (12/18 확정, 유료). 무료판은 재테스트 3번 모두 429라 같은 모델의 유료판을 쓴다 (R50).
JUDGE_MODEL = "google/gemma-4-31b-it"


class ModelError(RuntimeError):
    """모델 호출이 실패했을 때. 키 값은 메시지에 넣지 않는다."""


def call_model(messages, tools=None, model=MAIN_MODEL):
    """OpenRouter를 한 번 부른다. 반환: 응답 메시지 dict (content, tool_calls)."""
    api_key = os.getenv("OPENROUTER_API_KEY")
    if not api_key:
        raise ModelError("OPENROUTER_API_KEY가 .env에 없습니다")

    payload = {"model": model, "messages": messages}
    if tools:
        payload["tools"] = tools
        payload["tool_choice"] = "auto"

    try:
        response = requests.post(
            ENDPOINT,
            headers={"Authorization": f"Bearer {api_key}"},
            json=payload,
            timeout=TIMEOUT,
        )
    except requests.exceptions.RequestException as error:
        raise ModelError(f"{model}: 요청 실패 ({type(error).__name__})") from None

    if response.status_code != 200:
        raise ModelError(f"{model}: 상태 코드 {response.status_code} {response.text[:200]}")

    data = response.json()
    choices = data.get("choices") or []
    if not choices or "message" not in choices[0]:
        raise ModelError(f"{model}: 응답에 메시지가 없음 {str(data)[:200]}")
    return choices[0]["message"]


def chat(messages, tools=None):
    """메인 모델을 부르고, 실패하면 예비 모델로 바꾼다 (R49).
    반환: {"message": 응답 메시지, "model": 실제로 쓴 모델, "errors": 실패한 시도 목록}."""
    errors = []
    for model in (MAIN_MODEL, BACKUP_MODEL):
        try:
            return {"message": call_model(messages, tools, model), "model": model, "errors": errors}
        except ModelError as error:
            errors.append(str(error))
    raise ModelError(" / ".join(errors))
