import os
import re
from datetime import datetime, timedelta
from email.utils import parsedate_to_datetime

import requests
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("TAVILY_API_KEY")
ENDPOINT = "https://api.tavily.com/search"

# (도메인, 검색어) — 도메인마다 1번만 검색한다.
TARGETS = [
    ("cosmeticsdesign.com", "skincare ingredient trend"),
    ("gcimagazine.com", "skincare ingredient trend"),
    ("glossy.co", "skincare ingredient trend"),
    ("wwd.com", "skincare ingredient trend"),
    ("cosmorning.com", "스킨케어 성분 트렌드"),
    ("cosinkorea.com", "스킨케어 성분 트렌드"),
    ("dream.kotra.or.kr", "스킨케어 성분 트렌드"),
]

# 유료 벽·로그인·등록 안내로 보이는 표현
PAYWALL_WORDS = [
    "subscribe", "subscription", "sign in", "log in", "login", "register",
    "paywall", "create an account", "already a subscriber", "premium",
    "구독", "로그인", "회원가입", "유료", "회원 전용",
]

CUTOFF = datetime.now() - timedelta(days=365)


def paywall_hits(text):
    lower = (text or "").lower()
    return [w for w in PAYWALL_WORDS if w in lower]


def parse_date(value):
    """published_date 문자열을 날짜로 바꾼다. 형식을 모르면 None."""
    if not value:
        return None
    try:
        return parsedate_to_datetime(value).replace(tzinfo=None)
    except (TypeError, ValueError):
        pass
    match = re.search(r"\d{4}-\d{2}-\d{2}", value)
    if match:
        return datetime.strptime(match.group(0), "%Y-%m-%d")
    return None


if not API_KEY:
    raise SystemExit("TAVILY_API_KEY가 .env에 없습니다.")

for domain, query in TARGETS:
    print("\n" + "=" * 70)
    print("매체:", domain, "| 검색어:", query)

    try:
        response = requests.post(
            ENDPOINT,
            headers={
                "Authorization": f"Bearer {API_KEY}",
                "Content-Type": "application/json",
            },
            json={
                "query": query,
                "topic": "news",
                "search_depth": "basic",
                "max_results": 3,
                "include_domains": [domain],
                "include_raw_content": True,
            },
            timeout=60,
        )
    except requests.exceptions.RequestException as e:
        print("요청 실패:", type(e).__name__)
        continue

    print("상태 코드:", response.status_code)
    if response.status_code != 200:
        print("오류:", response.text[:300])
        continue

    results = response.json().get("results", [])
    print("결과 수:", len(results))

    for i, r in enumerate(results, 1):
        date_raw = r.get("published_date")
        date = parse_date(date_raw)
        recent = None if date is None else date >= CUTOFF
        content = r.get("content") or ""
        raw = r.get("raw_content") or ""
        print(f"\n[{i}] {r.get('title')}")
        print("  URL:", r.get("url"))
        print("  published_date:", date_raw, "| 12개월 이내:", recent)
        print("  content 길이:", len(content), "| 안내 문구:", paywall_hits(content))
        print("  content 앞부분(판단용):", content[:160].replace("\n", " "))
        print("  raw_content 길이:", len(raw), "| 안내 문구:", paywall_hits(raw))
        print("  raw_content 앞부분(판단용):", raw[:160].replace("\n", " "))
