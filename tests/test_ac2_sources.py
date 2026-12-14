"""AC2 근거와 자료 신뢰성 (PLAN.md 1장, 3.6 AC2-1~AC2-5, R25·R39~R42·R53).

A층: tools.compare_trends / check_source / save_source / read_page를 fixture로 직접 부른다.
B층: eval/results/*.json의 근거 출처를 conftest의 독립 검사 함수로 확인한다.
"""

from datetime import date
from pathlib import Path

import pytest

from conftest import (
    INSUFFICIENT,
    TEST_TODAY,
    distinct_count,
    evidence_sources,
    fixture_text,
    import_app,
    is_excluded_url,
    load_fixture,
    run_date,
    within_12_months,
)

DATA = load_fixture("ac2_sources.json")
CASES = DATA["compare_cases"]


def _trend(tools, sources, ingredient):
    result = tools.compare_trends(sources, {})
    return result[ingredient]


# ---------- A층 ----------

def test_compare_trends_r25_needs_two_distinct_sources():
    """출처 1곳이면 R25 미충족, 서로 다른 출처 2곳(1곳 이상 1~2등급)이면 충족."""
    tools = import_app("tools")
    assert _trend(tools, CASES["one_source"], "성분A")["r25_met"] is False
    assert _trend(tools, CASES["two_distinct"], "성분B")["r25_met"] is True


def test_compare_trends_r25_needs_grade_1_or_2():
    """서로 다른 출처 2곳이어도 둘 다 3등급이면 R25 미충족."""
    tools = import_app("tools")
    assert _trend(tools, CASES["two_grade3_only"], "성분C")["r25_met"] is False


def test_duplicate_sources_counted_once():
    """AC2-3 (R41): 하위 도메인(m.wwd.com = wwd.com)은 같은 회사로 1곳, 정규화한 제목이 같으면 같은 기사로 1곳."""
    tools = import_app("tools")
    same_company = _trend(tools, CASES["same_company_subdomain"], "성분D")
    assert same_company["us_count"] == 1
    assert same_company["r25_met"] is False
    same_article = _trend(tools, CASES["same_title_syndicated"], "성분E")
    assert same_article["us_count"] == 1
    assert same_article["r25_met"] is False


def test_compare_trends_skips_undated_sources():
    """날짜를 확인하지 못한 출처는 근거로 세지 않는다 (R42)."""
    tools = import_app("tools")
    trend = _trend(tools, CASES["undated"], "성분F")
    assert trend["kr_count"] == 0
    assert trend["r25_met"] is False


@pytest.mark.parametrize("case", DATA["date_cases"], ids=lambda c: c["name"])
def test_check_source_date_rules(case):
    """12개월 이내 통과, 12개월 초과 최종 제외, 날짜 없음은 탈락이 아니라 '날짜 확인 필요'."""
    tools = import_app("tools")
    out = tools.check_source(
        "https://news.example.com/test-article",
        case["date"],
        "Example News",
        today=TEST_TODAY,
    )
    assert out["status"] == case["expected_status"]


@pytest.mark.parametrize("case", DATA["check_source_cases"], ids=lambda c: c["name"])
def test_check_source_url_rules(case):
    """제외 목록, 도메인 비교(포함 여부가 아님), article_pattern 우선, 목록 밖 언론 = 3등급."""
    tools = import_app("tools")
    out = tools.check_source(case["url"], "2026-10-01", case["source_name"], today=TEST_TODAY)
    assert out["status"] == case["expected_status"]
    if case["expected_grade"] is not None:
        assert out["grade"] == case["expected_grade"]


@pytest.mark.parametrize(
    "case", DATA["save_source_cases"]["cases"], ids=lambda c: c["name"]
)
def test_save_source_link_date_origin(case):
    """R53: 실행 상태에 없는 링크는 저장 안 함. 날짜·date_source·source_origin은 코드가 채운다.
    한국 시장 출처는 kbeauty_context·kbeauty_context_note·source_origin이 null."""
    tools = import_app("tools")
    spec = DATA["save_source_cases"]
    base = spec["base"]
    out = tools.save_source(
        ingredient=base["ingredient"],
        country=case["country"],
        url=case["url"],
        title=case["title"],
        date=case["date"],
        source_name=case["source_name"],
        grade=base["grade"],
        summary=base["summary"],
        kbeauty_context=base["kbeauty_context"],
        kbeauty_context_note=base["kbeauty_context_note"],
        state=spec["state"],
    )
    assert out["saved"] is case["expected_saved"]
    if not case["expected_saved"]:
        return
    record = out["source"]
    assert record["date"] == case["expected_date"]
    assert record["date_source"] == case["expected_date_source"]
    assert record["source_origin"] == case["expected_origin"]
    if case["country"] == "KR":
        assert record["kbeauty_context"] is None
        assert record["kbeauty_context_note"] is None


class _FakeResponse:
    def __init__(self, text):
        self.text = text
        self.status_code = 200
        self.headers = {"content-type": "text/html; charset=utf-8"}
        self.encoding = "utf-8"

    def raise_for_status(self):
        return None


@pytest.mark.parametrize(
    "page, expected_date, expected_truncated",
    [
        ("pages/published.html", "2026-10-01", False),
        ("pages/modified_only.html", None, False),
        ("pages/no_date.html", None, False),
        ("pages/long.html", "2026-10-01", True),
    ],
)
def test_read_page_published_date(monkeypatch, page, expected_date, expected_truncated):
    """게시일만 쓴다(수정일만 있으면 None). 4,000자를 넘으면 잘림 표시. 실제 네트워크는 쓰지 않는다."""
    tools = import_app("tools")
    html = fixture_text(page)
    monkeypatch.setattr(tools.requests, "get", lambda *a, **k: _FakeResponse(html))
    out = tools.read_page("https://news.example.com/test-article", max_chars=4000)
    assert out["published_date"] == expected_date
    assert out["truncated"] is expected_truncated
    assert len(out["text"]) <= 4000


# ---------- B층 ----------

def _trend_cards(result):
    return [c for c in result.get("ingredient_cards", []) if c.get("category") != INSUFFICIENT]


def test_trend_has_two_distinct_sources(results):
    """AC2-1: 트렌드로 정리된 모든 성분이 서로 다른 출처 2곳 이상에서 확인됨."""
    problems = []
    for result in results:
        for card in _trend_cards(result):
            if distinct_count(evidence_sources(result, card)) < 2:
                problems.append((result["run_id"], card["ingredient"]))
    assert not problems, f"서로 다른 출처가 2곳 미만인 성분: {problems}"


def test_trend_has_grade_1_or_2_source(results):
    """AC2-2 (R25 추가 확인): 트렌드 인정 성분마다 1~2등급 출처가 1곳 이상."""
    problems = []
    for result in results:
        for card in _trend_cards(result):
            if not any(s.get("grade") in (1, 2) for s in evidence_sources(result, card)):
                problems.append((result["run_id"], card["ingredient"]))
    assert not problems, f"1~2등급 출처가 없는 성분: {problems}"


def test_sources_within_12_months(results):
    """AC2-4: 근거 출처는 실행일 기준 12개월 이내이고, 날짜를 확인하지 못한 출처는 0건."""
    problems = []
    for result in results:
        reference = run_date(result)
        for card in _trend_cards(result):
            for s in evidence_sources(result, card):
                if not within_12_months(s.get("date"), reference):
                    problems.append((result["run_id"], s["source_id"], s.get("date")))
    assert not problems, f"12개월 초과 또는 날짜 없음: {problems}"


def test_no_excluded_sources(results):
    """AC2-5: 근거 출처에 제외 대상(쇼핑몰·SNS·보도자료·목록 페이지 등) 0건."""
    problems = []
    for result in results:
        for card in _trend_cards(result):
            for s in evidence_sources(result, card):
                if is_excluded_url(s["url"]):
                    problems.append((result["run_id"], s["url"]))
    assert not problems, f"제외 대상 출처: {problems}"


def test_b_layer_checker_self_check():
    """B층 독립 검사 함수가 결과 파일 예시(tests/fixtures/result_sample.json)를 정상으로 판정하는지 확인한다.
    인수 기준 결과가 아니라 검사 도구 자체의 점검이다."""
    sample = load_fixture("result_sample.json")
    reference = run_date(sample)
    for card in _trend_cards(sample):
        sources = evidence_sources(sample, card)
        assert distinct_count(sources) >= 2
        assert any(s["grade"] in (1, 2) for s in sources)
        assert all(within_12_months(s["date"], reference) for s in sources)
        assert not any(is_excluded_url(s["url"]) for s in sources)
    # 도메인 비교·article_pattern 우선 규칙 자체 점검
    assert is_excluded_url("https://x.com/example/1")
    assert not is_excluded_url("https://netflix.com/test-article")
    assert is_excluded_url("https://www.cosmorning.com/mybbs/bbs.html?bbs_code=test")
    # 12/15 요구사항 변경으로 바꿈 (R39): /shop/은 article_pattern에 맞아도 항상 제외. 이전에는 제외되지 않는 것이 정답이었다.
    assert is_excluded_url("https://www.cosmeticsdesign.com/Article/2026/10/01/shop/test/")
    assert not is_excluded_url("https://www.cosmeticsdesign.com/Article/2026/10/01/test/")
    assert distinct_count(
        [{"url": "https://wwd.com/a-1", "title": "a"}, {"url": "https://m.wwd.com/b-2", "title": "b"}]
    ) == 1
    assert within_12_months("2026-06-01", date(2026, 12, 12))
    assert not within_12_months(None, date(2026, 12, 12))
