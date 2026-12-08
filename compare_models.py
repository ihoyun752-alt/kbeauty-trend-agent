import os
import time
import requests
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("OPENROUTER_API_KEY")
ENDPOINT = "https://openrouter.ai/api/v1/chat/completions"

MODELS = [
    "nvidia/nemotron-3-ultra-550b-a55b:free",
    "nvidia/nemotron-3.5-super-vl:free",
    "google/gemma-4-31b-it:free",
]

ARTICLE = """
최근 미국 뷰티 시장에서는 피부 장벽 관리와 보습에 대한 관심이
높아지고 있다. 세라마이드와 판테놀 같은 성분이 주목받고 있으며,
소비자들은 단순한 피부 개선 효과뿐 아니라 제품의 성분 구성과
사용 목적을 함께 살펴보는 경향을 보이고 있다.

한국에서도 피부 장벽 관리와 저자극 스킨케어에 대한 관심이
이어지고 있다. 브랜드들은 성분 정보를 강조하고 있으며,
소비자들은 자신의 피부 고민에 맞는 제품을 선택하려는 모습을 보인다.
"""

for model in MODELS:
    print("\n" + "=" * 60)
    print("모델:", model)

    start = time.time()

    try:
        response = requests.post(
            ENDPOINT,
            headers={
                "Authorization": f"Bearer {API_KEY}",
                "Content-Type": "application/json",
            },
            json={
                "model": model,
                "messages": [
                    {
                        "role": "user",
                        "content": (
                            "다음 글을 핵심 내용 중심으로 "
                            "한국어 두 문장으로 요약해줘. "
                            "원문에 없는 내용은 추가하지 마.\n\n"
                            + ARTICLE
                        ),
                    }
                ],
            },
            timeout=120,
        )

        elapsed = time.time() - start

        print("상태 코드:", response.status_code)
        print("응답 시간:", round(elapsed, 2), "초")

        if response.status_code == 200:
            data = response.json()
            print("요약 결과:")
            print(data["choices"][0]["message"]["content"])
        else:
            print("오류:", response.text[:500])

    except requests.exceptions.RequestException as e:
        print("요청 실패:", str(e))

print("\n모델 비교 테스트 종료")
