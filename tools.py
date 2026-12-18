"""에이전트가 쓰는 도구 6개 (PLAN.md 3.2).

도구: search_news, read_page, check_source, save_source, compare_trends, check_wording
내부 보조 함수: load_rule (에이전트가 고르는 도구가 아님)

- API 호출과 .env 키 읽는 방식은 test_tavily.py와 같다 (requests + dotenv).
- today, state 같은 내부 인자는 TOOL_SCHEMAS에 넣지 않는다. LLM이 볼 필요가 없는 값이다.
- 날짜와 source_origin은 LLM이 아니라 코드가 채운다 (R53).
"""

import html
import json
import os
import re
import unicodedata
from datetime import date, datetime, timedelta
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urlparse

import requests
from dotenv import load_dotenv

load_dotenv()

TAVILY_ENDPOINT = "https://api.tavily.com/search"
NEWSAPI_ENDPOINT = "https://newsapi.org/v2/everything"
RULES_DIR = Path(__file__).resolve().parent / "rules"

DEFAULT_MAX_CHARS = 4000  # PLAN.md 4.5 초기 후보
SEARCH_MAX_RESULTS = 5
TIMEOUT = 60

STATUS_PASS = "통과"
STATUS_EXCLUDED = "제외"
STATUS_DATE_NEEDED = "날짜 확인 필요"

KBEAUTY_VALUES = ("yes", "no", "unable_to_verify")
# 쇼핑 성격 주소 패턴: article_pattern에 맞아도 항상 제외한다 (R39, 12/15 변경)
ALWAYS_EXCLUDED_PATTERNS = ("/shop/", "/shopping/", "/product/")
_TWO_LEVEL_SUFFIXES = ("co.kr", "or.kr", "go.kr", "ac.kr", "ne.kr", "re.kr", "co.uk", "com.au")
_HANGUL = re.compile(r"[가-힣]")


# ---------- 내부 보조 함수 ----------

def load_rule(name):
    """rules/ 파일을 읽는다. JSON은 그대로, TXT는 빈 줄과 '#' 주석 줄을 뺀 목록으로 돌려준다."""
    path = RULES_DIR / name
    text = path.read_text(encoding="utf-8")
    if path.suffix == ".json":
        return json.loads(text)
    return [line.strip() for line in text.splitlines() if line.strip() and not line.strip().startswith("#")]


def _host(url):
    return (urlparse(url).hostname or "").lower()


def _domain_matches(host, rule_domain):
    """정확히 같거나 하위 도메인('.'이 앞에 붙은 경우)일 때만 일치 (R39)."""
    rule_domain = rule_domain.lower()
    return host == rule_domain or host.endswith("." + rule_domain)


def _company_domain(url):
    """같은 회사 판정용 도메인. 하위 도메인은 같은 회사로 본다 (예: m.wwd.com = wwd.com)."""
    labels = _host(url).split(".")
    if len(labels) >= 3 and ".".join(labels[-2:]) in _TWO_LEVEL_SUFFIXES:
        return ".".join(labels[-3:])
    return ".".join(labels[-2:])


def _normalize_title(title):
    """제목 정규화: 공백·기호 제거, 소문자 (R41)."""
    return re.sub(r"[\W_]+", "", (title or "").lower())


def _find_media(url):
    """rules/source_grades.json에서 이 주소의 매체를 찾는다. 없으면 None."""
    host = _host(url)
    for media in load_rule("source_grades.json")["sources"]:
        if _domain_matches(host, media["domain"]):
            return media
    return None


def _to_date(value):
    """여러 날짜 형식(YYYY-MM-DD, ISO, RFC 2822)을 date로 바꾼다. 모르면 None."""
    if not value:
        return None
    if isinstance(value, date):
        return value
    text = str(value).strip()
    match = re.match(r"(\d{4})-(\d{2})-(\d{2})", text)
    if match:
        try:
            return date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
        except ValueError:
            return None
    try:
        return parsedate_to_datetime(text).date()
    except (TypeError, ValueError, IndexError):
        return None


def _date_text(value):
    parsed = _to_date(value)
    return parsed.isoformat() if parsed else None


# ---------- 도구 1: search_news ----------

def grade_1_2_domains():
    """rules/source_grades.json의 1~2등급 매체 도메인 목록."""
    return [m["domain"] for m in load_rule("source_grades.json")["sources"] if m.get("grade") in (1, 2)]


def search_news(query, country, grade_1_2_only=False):
    """Tavily로 뉴스를 검색한다 (R18, R36). country는 "US" 또는 "KR".
    grade_1_2_only가 True면 rules/source_grades.json의 1~2등급 매체 도메인 안에서만 검색한다
    (Tavily include_domains). 쓸지 말지는 LLM이 정한다.
    Tavily를 쓸 수 없으면 미국 검색에 한해 NewsAPI로 바꾼다 (R38). 네이버·다음은 쓰지 않는다 (R37).
    반환: [{title, url, date, snippet, country}] (date는 YYYY-MM-DD 또는 None)."""
    domains = grade_1_2_domains() if grade_1_2_only else None
    try:
        return _search_tavily(query, country, domains)
    except (requests.exceptions.RequestException, RuntimeError) as error:
        if country == "US" and os.getenv("NEWSAPI_API_KEY"):
            return _search_newsapi(query, domains)
        raise RuntimeError(f"검색 실패: {type(error).__name__}") from None


def _search_tavily(query, country, domains=None):
    api_key = os.getenv("TAVILY_API_KEY")
    if not api_key:
        raise RuntimeError("TAVILY_API_KEY가 .env에 없습니다")
    payload = {
        "query": query,
        "topic": "news",
        "search_depth": "basic",
        "max_results": SEARCH_MAX_RESULTS,
    }
    if domains:
        payload["include_domains"] = domains
    response = requests.post(
        TAVILY_ENDPOINT,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        json=payload,
        timeout=TIMEOUT,
    )
    if response.status_code != 200:
        raise RuntimeError(f"Tavily 상태 코드 {response.status_code}")
    return [
        {
            "title": item.get("title"),
            "url": item.get("url"),
            "date": _date_text(item.get("published_date")),
            "snippet": (item.get("content") or "")[:300],
            "country": country,
        }
        for item in response.json().get("results", [])
    ]


def _search_newsapi(query, domains=None):
    params = {"q": query, "language": "en", "pageSize": SEARCH_MAX_RESULTS, "sortBy": "publishedAt"}
    if domains:
        params["domains"] = ",".join(domains)
    response = requests.get(
        NEWSAPI_ENDPOINT,
        params=params,
        headers={"X-Api-Key": os.getenv("NEWSAPI_API_KEY")},
        timeout=TIMEOUT,
    )
    if response.status_code != 200:
        raise RuntimeError(f"NewsAPI 상태 코드 {response.status_code}")
    return [
        {
            "title": item.get("title"),
            "url": item.get("url"),
            "date": _date_text(item.get("publishedAt")),
            "snippet": (item.get("description") or "")[:300],
            "country": "US",
        }
        for item in response.json().get("articles", [])
    ]


# ---------- 도구 2: read_page ----------

_PUBLISHED_KEYS = {
    "article:published_time",
    "og:published_time",
    "datepublished",
    "pubdate",
    "publishdate",
    "publish-date",
    "publication_date",
    "parsely-pub-date",
    "sailthru.date",
    "dc.date.issued",
}
_META_TAG = re.compile(r"<meta\b[^>]*>", re.IGNORECASE)
_ATTR = re.compile(r'([\w:.\-]+)\s*=\s*("([^"]*)"|\'([^\']*)\')')


def _published_date_from_html(page):
    """본문에서 게시일만 찾는다. 수정일(modified)만 있으면 None (PLAN.md 4.1 출처 날짜 기준)."""
    for tag in _META_TAG.findall(page):
        attrs = {m.group(1).lower(): (m.group(3) if m.group(3) is not None else m.group(4)) for m in _ATTR.finditer(tag)}
        key = (attrs.get("property") or attrs.get("name") or attrs.get("itemprop") or "").lower()
        if key in _PUBLISHED_KEYS:
            found = _date_text(attrs.get("content"))
            if found:
                return found
    match = re.search(r'"datePublished"\s*:\s*"([^"]+)"', page)
    if match:
        return _date_text(match.group(1))
    return None


def _main_text(page):
    """본문 텍스트. 가능하면 <article> 또는 <main> 안쪽을 써서 메뉴 텍스트를 줄인다 (PLAN.md 4.5)."""
    cleaned = re.sub(r"<!--.*?-->", " ", page, flags=re.DOTALL)
    cleaned = re.sub(r"<(script|style|noscript)\b.*?</\1>", " ", cleaned, flags=re.DOTALL | re.IGNORECASE)
    for tag in ("article", "main", "body"):
        match = re.search(rf"<{tag}\b[^>]*>(.*)</{tag}>", cleaned, flags=re.DOTALL | re.IGNORECASE)
        if match:
            cleaned = match.group(1)
            break
    text = html.unescape(re.sub(r"<[^>]+>", " ", cleaned))
    return re.sub(r"\s+", " ", text).strip()


def read_page(url, max_chars=DEFAULT_MAX_CHARS):
    """링크를 열어 본문 일부를 가져온다 (R19). 저장하지 않는다 (R45).
    반환: {url, text, truncated, published_date, error}. published_date는 코드가 본문에서 찾은 게시일만."""
    try:
        response = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=TIMEOUT)
        response.raise_for_status()
        if getattr(response, "encoding", None) in (None, "ISO-8859-1") and hasattr(response, "apparent_encoding"):
            response.encoding = response.apparent_encoding
        page = response.text
    except requests.exceptions.RequestException as error:
        return {"url": url, "text": "", "truncated": False, "published_date": None, "error": type(error).__name__}

    full_text = _main_text(page)
    return {
        "url": url,
        "text": full_text[:max_chars],
        "truncated": len(full_text) > max_chars,
        "published_date": _published_date_from_html(page),
        "error": None,
    }


# ---------- 도구 3: check_source ----------

def _excluded_reason(url, media):
    """제외 대상이면 이유를, 아니면 None.
    /shop/, /shopping/, /product/는 article_pattern에 맞아도 항상 제외한다.
    그다음 목록 매체는 article_pattern을 보고, 맞으면 나머지 제외 패턴은 보지 않는다."""
    path = urlparse(url).path
    for pattern in ALWAYS_EXCLUDED_PATTERNS:
        if pattern in path:
            return f"쇼핑 주소 패턴 {pattern} (항상 제외)"
    if media and media.get("article_pattern"):
        if re.search(media["article_pattern"], url):
            return None
        return f"{media['name']} 기사 주소 모양이 아님"
    host = _host(url)
    for rule in load_rule("excluded_sources.txt"):
        if rule.startswith("/"):
            if rule in path:
                return f"제외 주소 패턴 {rule}"
        elif _domain_matches(host, rule):
            return f"제외 대상 도메인 {rule}"
    return None


def check_source(url, date, source_name, today=None):
    """출처가 규칙에 맞는지 코드로 검사하고 등급을 붙인다 (R20, R26, R39, R40, R42).
    반환: {status: "통과"|"제외"|"날짜 확인 필요", passed, reason, grade}.
    날짜가 없으면 탈락이 아니라 "날짜 확인 필요". 12개월 초과만 최종 제외.
    today는 테스트용 선택 인자이며 LLM에게 주는 도구 설명에는 넣지 않는다."""
    media = _find_media(url)
    reason = _excluded_reason(url, media)
    if reason:
        return {"status": STATUS_EXCLUDED, "passed": False, "reason": reason, "grade": None}

    grade = media["grade"] if media else 3  # 목록에 없고 제외 대상이 아닌 언론 기사는 3등급
    published = _to_date(date)
    if published is None:
        return {"status": STATUS_DATE_NEEDED, "passed": None, "reason": "게시일 없음 — read_page로 확인 필요", "grade": grade}

    reference = today or datetime.now().date()
    if published < reference - timedelta(days=365):
        return {"status": STATUS_EXCLUDED, "passed": False, "reason": f"12개월 초과 자료 ({published.isoformat()})", "grade": grade}
    return {"status": STATUS_PASS, "passed": True, "reason": "규칙 통과", "grade": grade}


# ---------- 성분 이름 비교 ----------

def name_key(name):
    """같은 성분 이름인지 비교하는 열쇠: 대소문자·공백·하이픈과 영어 복수형 s를 무시한다 (Ceramides = ceramide)."""
    key = re.sub(r"[\s\-]+", "", unicodedata.normalize("NFKC", str(name or "")).casefold())
    return key[:-1] if key.isascii() and len(key) > 3 and key.endswith("s") else key


def mentions_ingredient(text, names):
    """names 중 하나라도 text에 실제로 나오는가.
    한글 이름은 띄어쓰기를 지우고 비교하고, 영어 이름은 다른 단어의 일부(peptide ↔ polypeptide)는 세지 않는다."""
    text = unicodedata.normalize("NFKC", text or "").casefold()
    for name in names:
        key = name_key(name)
        if not key:
            continue
        if not key.isascii():
            if key in re.sub(r"[\s\-]+", "", text):
                return True
        elif re.search(rf"(?<![a-z0-9]){r'[\s-]*'.join(map(re.escape, key))}(?:s|es)?(?![a-z0-9])", text):
            return True
    return False


# ---------- 도구 4: save_source ----------

def _source_origin(country, url, title):
    """미국 시장 출처만 판정한다. 목록의 origin 값 → 한국어 기사 또는 .kr 도메인이면 kr_publisher → 그 외 us_local."""
    if country != "US":
        return None
    media = _find_media(url)
    if media and media.get("origin"):
        return media["origin"]
    if _host(url).endswith(".kr") or _HANGUL.search(title or ""):
        return "kr_publisher"
    return "us_local"


def save_source(
    ingredient,
    country,
    url,
    title,
    date,
    source_name,
    grade,
    summary,
    kbeauty_context=None,
    kbeauty_context_note=None,
    aliases=None,
    state=None,
):
    """통과한 출처를 저장 가능 항목만 저장한다 (R21, R45, R46, R53).
    - 같은 실행의 search_news·read_page 결과에 있던 링크만 저장한다 (state["seen_urls"]).
    - date·date_source는 실행 상태에서 코드가 채운다. LLM이 넘긴 date는 쓰지 않는다.
    - source_origin은 코드가 판정한다. 한국 시장 출처는 K-뷰티 맥락 두 항목과 origin이 null.
    - 같은 실행에서 read_page로 읽지 않은 URL의 kbeauty_context가 yes나 no면 unable_to_verify로 바꾼다
      (yes·no는 본문 확인이 필요하다, PLAN.md 4.1). 읽은 URL 목록은 state["read_urls"].
    - 성분 이름이나 aliases(같은 성분의 다른 이름)가 그 URL의 검색 요약이나 읽은 본문에 실제로 있어야 저장한다
      (state["url_texts"]. 실행 중에만 쓰고 파일에는 저장하지 않는다, R45).
    state는 execute_tool이 넘기는 내부 인자이며 LLM에게 주는 도구 설명에는 넣지 않는다.
    반환: {saved, source_id, source, reason}."""
    state = state if state is not None else {}
    seen = state.get("seen_urls", {})
    if url not in seen:
        return {"saved": False, "source_id": None, "source": None, "reason": "같은 실행의 검색·읽기 결과에 없던 링크"}
    if "url_texts" in state and not mentions_ingredient(state["url_texts"].get(url), [ingredient, *(aliases or [])]):
        return {
            "saved": False,
            "source_id": None,
            "source": None,
            "reason": f"이 링크의 검색 요약이나 읽은 본문에 성분 이름({ingredient})이 없음. "
            "본문을 안 읽었으면 read_page로 확인하고, 기사에 다른 이름으로 나오면 aliases에 적는다",
        }

    is_us = country == "US"
    saved_list = state.setdefault("saved_sources", [])
    source_id = f"s{len(saved_list) + 1}"
    record = {
        "source_id": source_id,
        "ingredient": ingredient,
        "country": country,
        "url": url,
        "title": title,
        "date": seen[url].get("date"),
        "date_source": seen[url].get("date_source"),
        "source_name": source_name,
        "grade": grade,
        "summary": summary,
        "source_origin": _source_origin(country, url, title),
        "kbeauty_context": kbeauty_context if is_us else None,
        "kbeauty_context_note": kbeauty_context_note if is_us else None,
    }
    if is_us and record["kbeauty_context"] not in KBEAUTY_VALUES:
        record["kbeauty_context"] = "unable_to_verify"
    if is_us and record["kbeauty_context"] in ("yes", "no") and url not in state.get("read_urls", set()):
        record["kbeauty_context_note"] = f"본문을 read_page로 읽지 않아 확인 불가로 처리 (원래 판단: {record['kbeauty_context']})"
        record["kbeauty_context"] = "unable_to_verify"
    saved_list.append(record)
    return {"saved": True, "source_id": source_id, "source": record, "reason": None}


# ---------- 도구 5: compare_trends ----------

def _distinct_groups(sources):
    """같은 회사(하위 도메인 포함) 또는 같은 기사(정규화 제목)는 하나로 묶는다 (R41)."""
    groups = []
    for s in sources:
        company = _company_domain(s["url"])
        title = _normalize_title(s.get("title"))
        for group in groups:
            if company in group["companies"] or (title and title in group["titles"]):
                group["companies"].add(company)
                group["titles"].add(title)
                group["sources"].append(s)
                break
        else:
            groups.append({"companies": {company}, "titles": {title}, "sources": [s]})
    return groups


def _past_ingredients(past_records):
    names = set()
    for run in (past_records or {}).get("runs", []):
        for card in run.get("ingredient_cards", []):
            if card.get("us_count") == 0 and card.get("kr_count") == 0:  # 근거 출처가 0곳이던 이름은 언급된 성분으로 보지 않는다
                continue
            names.add(card.get("ingredient"))
    return names


def compare_trends(sources, past_records):
    """저장된 출처를 성분별·나라별로 세고 지난 기록과 비교한다 (R9, R22, R25, R41).
    날짜를 확인하지 못한 출처는 근거로 세지 않는다 (R42).
    반환: {성분: {us_count, kr_count, grades, r25_met, market_shortage, status_vs_past}}."""
    past = _past_ingredients(past_records)
    by_ingredient = {}
    for s in sources:
        by_ingredient.setdefault(s["ingredient"], []).append(s)

    result = {}
    for ingredient, items in by_ingredient.items():
        dated = [s for s in items if _to_date(s.get("date"))]
        groups = _distinct_groups(dated)
        us_count = len(_distinct_groups([s for s in dated if s.get("country") == "US"]))
        kr_count = len(_distinct_groups([s for s in dated if s.get("country") == "KR"]))
        grades = sorted({s.get("grade") for s in dated if s.get("grade") is not None})
        r25_met = len(groups) >= 2 and any(g in (1, 2) for g in grades)
        result[ingredient] = {
            "us_count": us_count,
            "kr_count": kr_count,
            "grades": grades,
            "r25_met": r25_met,
            "market_shortage": {"US": us_count <= 1, "KR": kr_count <= 1},
            "status_vs_past": "continuing" if ingredient in past else "new",
        }
    return result


# ---------- 도구 6: check_wording ----------

def _squeeze(text):
    return re.sub(r"\s+", "", text or "")


def _phrases_in(text, rule_name):
    """rules/ 목록의 표현 중 text에 있는 것. 띄어쓰기를 지우고 비교한다."""
    squeezed = _squeeze(text)
    return [phrase for phrase in load_rule(rule_name) if _squeeze(phrase) in squeezed]


def check_wording(text):
    """콘텐츠 문구와 성분 설명에 금지 표현이 있는지 검사한다 (R23, R47).
    띄어쓰기를 지우고 비교한다(예: 피부 재생 = 피부재생). SNS 유행어는 목록에 없으므로 통과한다 (R48).
    반환: {passed, found}."""
    found = _phrases_in(text, "prohibited_phrases.txt")
    return {"passed": not found, "found": found}


def find_common_expressions(text):
    """흔한 콘텐츠 표현(PLAN.md D4)을 찾는다. 내부 보조 함수이며 LLM 도구가 아니다."""
    return _phrases_in(text, "common_expressions.txt")


# ---------- 도구 설명 (LLM에게 주는 것. 내부 인자는 넣지 않는다) ----------

TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "search_news",
            "description": "미국 또는 한국의 뉴스·공개 자료를 검색해 제목, 링크, 날짜, 짧은 요약 목록을 돌려준다.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "검색어. 미국은 영어, 한국은 한국어로 쓴다."},
                    "country": {"type": "string", "enum": ["US", "KR"], "description": "조사할 시장"},
                    "grade_1_2_only": {
                        "type": "boolean",
                        "description": "true면 출처 등급 목록의 1~2등급 매체 안에서만 검색한다. 1~2등급 출처가 부족할 때 쓸 수 있다. 기본값 false",
                    },
                },
                "required": ["query", "country"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_page",
            "description": "링크를 열어 본문 일부를 읽는다. 너무 길면 잘라서 가져오고, 본문에서 찾은 게시일을 함께 돌려준다.",
            "parameters": {
                "type": "object",
                "properties": {"url": {"type": "string", "description": "읽을 링크"}},
                "required": ["url"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "check_source",
            "description": "출처가 규칙에 맞는지 검사한다. 최근 12개월 이내인지, 쇼핑몰·SNS·보도자료 같은 제외 대상이 아닌지 확인하고 등급(1~3)을 붙인다. 날짜가 없으면 '날짜 확인 필요'를 돌려준다.",
            "parameters": {
                "type": "object",
                "properties": {
                    "url": {"type": "string", "description": "검사할 링크"},
                    "date": {"type": ["string", "null"], "description": "검색 결과나 본문에서 확인한 게시일(YYYY-MM-DD). 없으면 null"},
                    "source_name": {"type": "string", "description": "매체 이름"},
                },
                "required": ["url", "date", "source_name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "save_source",
            "description": "check_source를 통과한 출처를 성분, 나라, 링크, 한 줄 요약과 함께 저장한다. 날짜와 출처 구분은 프로그램이 검색·읽기 결과에서 채운다. 미국 출처는 K-뷰티 맥락 판단을 함께 적는다.",
            "parameters": {
                "type": "object",
                "properties": {
                    "ingredient": {"type": "string", "description": "성분 이름. 상표명이 아니라 소비자가 아는 이름"},
                    "aliases": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "같은 성분의 다른 이름(영어·한국어 표기, 예: 스피큘이면 spicule). 다른 성분이나 넓은 분류 이름은 적지 않는다",
                    },
                    "country": {"type": "string", "enum": ["US", "KR"], "description": "기사가 다루는 시장"},
                    "url": {"type": "string", "description": "출처 링크 (같은 실행의 검색·읽기 결과에 있던 링크만 저장된다)"},
                    "title": {"type": "string", "description": "기사 제목"},
                    "date": {"type": ["string", "null"], "description": "참고용. 실제 저장 날짜는 프로그램이 정한다"},
                    "source_name": {"type": "string", "description": "매체 이름"},
                    "grade": {"type": "integer", "enum": [1, 2, 3], "description": "check_source가 붙인 등급"},
                    "summary": {"type": "string", "description": "출처 내용을 직접 쓴 한 줄 요약. 원문 문장을 그대로 옮기지 않는다"},
                    "kbeauty_context": {
                        "type": ["string", "null"],
                        "enum": ["yes", "no", "unable_to_verify", None],
                        "description": "미국 시장 출처만: 본문이 이 성분을 한국 또는 K-뷰티와 직접 연결해 소개하면 yes, 충분히 읽었는데 없으면 no, 본문을 읽지 못했거나 잘려 판단할 수 없으면 unable_to_verify. 한국 시장 출처는 null",
                    },
                    "kbeauty_context_note": {
                        "type": ["string", "null"],
                        "description": "미국 시장 출처만: 판단 근거나 확인 불가 사유를 직접 쓴 짧은 메모. 한국 시장 출처는 null",
                    },
                },
                "required": ["ingredient", "country", "url", "title", "source_name", "grade", "summary"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "compare_trends",
            "description": "지금까지 저장한 출처를 성분별·나라별로 세고, 트렌드 인정 기준 충족 여부와 지난 기록 대비 새로 등장/계속 언급을 돌려준다.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "check_wording",
            "description": "콘텐츠 문구나 성분 설명에 금지 표현(효능 과장 등)이 있는지 검사한다.",
            "parameters": {
                "type": "object",
                "properties": {"text": {"type": "string", "description": "검사할 문장"}},
                "required": ["text"],
            },
        },
    },
]

TOOL_FUNCTIONS = {
    "search_news": search_news,
    "read_page": read_page,
    "check_source": check_source,
    "save_source": save_source,
    "compare_trends": compare_trends,
    "check_wording": check_wording,
}
