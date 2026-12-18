"""12/19 추가 동작 테스트: 후보 성분 세는 방법, 성분 이름 확인, 한도 (PLAN.md 3.2, 3.3, 4.2). API를 부르지 않는다."""

import pytest

from conftest import import_app

EMPTY_MEMORY = {"runs": [], "ideas": [], "memos": [], "done_topics": []}
US_URL = "https://www.cosmeticsdesign.com/Article/2026/10/01/spicule-test/"
KR_URL = "https://news.example.kr/test-1"


@pytest.fixture
def run(monkeypatch):
    """execute_tool을 가짜 검색·읽기 결과로 부르는 도우미. run.pages에 URL별 {snippet, text}를 넣는다."""
    agent, tools = import_app("agent"), import_app("tools")

    class Run:
        pages = {}

        def __init__(self):
            self.state = agent.new_state("테스트 주제", EMPTY_MEMORY)

        def call(self, name, **args):
            return agent.execute_tool(name, args, "테스트 이유", self.state)

        def search(self, url, country, targets=()):
            self.call("search_news", query=url, country=country, target_ingredients=list(targets))

        def save(self, url, country, ingredient, **extra):
            self.state["checked"][url] = {"status": tools.STATUS_PASS, "grade": 2}
            return self.call("save_source", ingredient=ingredient, country=country, url=url, title=url,
                             source_name="테스트", grade=2, summary="테스트 요약", **extra)

    helper = Run()
    monkeypatch.setattr(tools, "search_news", lambda query, country, grade_1_2_only=False: [
        {"title": "t", "url": query, "date": "2026-10-01", "snippet": helper.pages[query]["snippet"], "country": country}])
    monkeypatch.setattr(tools, "read_page", lambda url: {
        "url": url, "text": helper.pages[url]["text"], "truncated": False, "published_date": None, "error": None})
    return helper


def test_search_targets_do_not_take_candidate_slots(run):
    run.pages = {US_URL: {"snippet": "Spicule serums are rising"}}
    run.search(US_URL, "US", ["가", "나", "다", "라", "마", "바"])
    assert run.state["candidates"] == []
    assert run.save(US_URL, "US", "spicule")["saved"] is True
    assert run.state["candidates"] == ["spicule"]


def test_sixth_saved_ingredient_is_refused(run):
    names = ["PDRN", "retinol", "ceramide", "niacinamide", "peptide", "squalane"]
    run.pages = {US_URL: {"snippet": ", ".join(names)}}
    run.search(US_URL, "US")
    assert [run.save(US_URL, "US", n)["saved"] for n in names] == [True] * 5 + [False]
    assert run.save(US_URL, "US", "Ceramides")["saved"] is True  # 이미 있는 후보는 계속 저장 가능


def test_rejected_save_does_not_take_slot(run):
    run.pages = {US_URL: {"snippet": "A story about lipstick colors"}}
    run.search(US_URL, "US")
    out = run.save(US_URL, "US", "스피큘", aliases=["spicule"])
    assert out["saved"] is False and "성분 이름" in out["reason"]
    assert run.state["candidates"] == [] and run.state["saved_sources"] == []


def test_save_uses_alias_or_page_body(run):
    run.pages = {US_URL: {"snippet": "New skincare launches", "text": "Micro spicules are in many serums."}}
    run.search(US_URL, "US")
    assert run.save(US_URL, "US", "스피큘", aliases=["spicule"])["saved"] is False  # 요약에는 없음
    run.call("read_page", url=US_URL)
    assert run.save(US_URL, "US", "스피큘")["saved"] is False  # 기사에 나온 이름을 넘기지 않음
    assert run.save(US_URL, "US", "스피큘", aliases=["spicule"])["saved"] is True


def test_mentions_ingredient_matching():
    tools = import_app("tools")
    assert tools.mentions_ingredient("Beta glucan and Ceramides", ["beta-glucan"])
    assert tools.mentions_ingredient("Beta glucan and Ceramides", ["ceramide"])
    assert tools.mentions_ingredient("히알루론 산 세럼", ["히알루론산"])
    assert tools.mentions_ingredient("요즘 PDRN이 인기", ["pdrn"])
    assert tools.mentions_ingredient("NAD+ serum", ["NAD+"])
    assert not tools.mentions_ingredient("a polypeptide chain", ["peptide"])
    assert not tools.mentions_ingredient("아무 글", ["", None])


def test_r34_uses_saved_candidates_and_aliases(run):
    """저장한 성분만 R34로 확인한다. 한국어·영어 이름으로 나눠 검색·저장해도 같은 후보다."""
    agent = import_app("agent")
    run.pages = {US_URL: {"snippet": "spicule trend"}, KR_URL: {"snippet": "스피큘 화장품"}}
    run.search(US_URL, "US", ["spicule", "저장 안 한 성분"])
    run.save(US_URL, "US", "spicule", aliases=["스피큘"])
    assert "KR 검색 안 함" in agent._r34_status(run.state)[1]
    run.search(KR_URL, "KR", ["스피큘"])
    run.save(KR_URL, "KR", "스피큘")
    assert run.state["candidates"] == ["spicule"]
    assert {s["ingredient"] for s in run.state["saved_sources"]} == {"spicule"}
    assert agent._r34_status(run.state) == (True, "")


def test_past_name_is_reused_and_sourceless_past_is_ignored(run):
    """지난 기록과 같은 성분이면 그 이름을 써서 '계속 언급'이 된다. 출처가 0곳이던 이름은 지난 언급으로 보지 않는다."""
    agent = import_app("agent")
    run.state["memory"] = {**EMPTY_MEMORY, "runs": [{"ingredient_cards": [
        {"ingredient": "ceramide", "us_count": 1, "kr_count": 0},
        {"ingredient": "retinol", "us_count": 0, "kr_count": 0},
    ]}]}
    run.pages = {US_URL: {"snippet": "Ceramide and retinol"}}
    run.search(US_URL, "US")
    run.save(US_URL, "US", "세라마이드", aliases=["Ceramide"])
    run.save(US_URL, "US", "retinol")
    trends = agent._trends(run.state)
    assert trends["ceramide"]["status_vs_past"] == "continuing"
    assert trends["retinol"]["status_vs_past"] == "new"


def test_limits_and_prompt():
    agent, tools = import_app("agent"), import_app("tools")
    assert (agent.MAX_INGREDIENTS, agent.MAX_SEARCHES, agent.MAX_TOOL_CALLS) == (5, 30, 70)
    assert "상표명이 아니라 소비자가 아는 성분 이름" in agent.build_system_prompt()
    params = next(s for s in tools.TOOL_SCHEMAS if s["function"]["name"] == "save_source")["function"]["parameters"]
    assert "aliases" in params["properties"] and "aliases" not in params["required"]
