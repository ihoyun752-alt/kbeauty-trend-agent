import os
import requests
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("TAVILY_API_KEY")
ENDPOINT = "https://api.tavily.com/search"

queries = [
    "한국 화장품 피부 장벽 성분 트렌드",
    "US skincare ingredient trends skin barrier 2026"
]

for query in queries:
    print("\n" + "=" * 60)
    print("검색어:", query)

    response = requests.post(
        ENDPOINT,
        headers={
            "Authorization": f"Bearer {API_KEY}",
            "Content-Type": "application/json"
        },
        json={
            "query": query,
            "topic": "news",
            "search_depth": "basic",
            "max_results": 3
        },
        timeout=60
    )

    print("상태 코드:", response.status_code)

    if response.status_code == 200:
        data = response.json()

        for i, result in enumerate(data.get("results", []), 1):
            print(f"\n[{i}] {result.get('title')}")
            print("URL:", result.get("url"))
            print("발행일:", result.get("published_date"))
            print("관련도 점수:", result.get("score"))
            print("내용:", result.get("content", "")[:300])
    else:
        print("오류:", response.text[:500])
