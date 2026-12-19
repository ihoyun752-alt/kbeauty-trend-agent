"""12/15 추가 동작 테스트 (PLAN.md 3.2 search_news, 3.3 run_agent·should_stop). 실제 API는 부르지 않는다.

- search_news(grade_1_2_only=True): 1~2등급 매체 도메인만 Tavily include_domains로 보낸다.
- excluded_sources.txt의 /shopping/ 주소 패턴.
- 시스템 프롬프트에 실행 날짜(오늘)가 자동으로 들어간다.
- 검색 바로 다음 반복에서는 should_stop이 멈추지 않는다.
"""

from datetime import date

from conftest import TEST_TODAY, import_app, load_grades


class _FakePost:
    def __init__(self):
        self.payloads = []

    def __call__(self, url, headers=None, json=None, timeout=None):
        self.payloads.append(json)
        return _FakeResponse()


class _FakeResponse:
    status_code = 200

    def json(self):
        return {"results": []}


def _search_payload(monkeypatch, **kwargs):
    tools = import_app("tools")
    fake = _FakePost()
    monkeypatch.setattr(tools.requests, "post", fake)
    monkeypatch.setenv("TAVILY_API_KEY", "test-key-not-real")
    tools.search_news("test query", "US", **kwargs)
    return fake.payloads[0]


def test_search_news_grade_1_2_only_limits_domains(monkeypatch):
    payload = _search_payload(monkeypatch, grade_1_2_only=True)
    expected = sorted(m["domain"] for m in load_grades() if m["grade"] in (1, 2))
    assert sorted(payload["include_domains"]) == expected


def test_search_news_default_has_no_domain_limit(monkeypatch):
    payload = _search_payload(monkeypatch)
    assert "include_domains" not in payload


def test_search_news_schema_has_optional_grade_flag():
    tools = import_app("tools")
    schema = next(s for s in tools.TOOL_SCHEMAS if s["function"]["name"] == "search_news")
    params = schema["function"]["parameters"]
    assert "grade_1_2_only" in params["properties"]
    assert "grade_1_2_only" not in params["required"]


def test_shopping_path_is_excluded():
    tools = import_app("tools")
    out = tools.check_source("https://news.example.com/select/shopping/test", "2026-10-01", "Example", today=TEST_TODAY)
    assert out["status"] == "제외"


def test_system_prompt_has_run_date():
    agent = import_app("agent")
    assert "2026-12-12" in agent.build_system_prompt(date(2026, 12, 12))


def _state_meeting_r34(agent):
    state = agent.new_state("테스트 주제", {"runs": [], "ideas": [], "memos": [], "done_topics": []})
    # 12/19 요구사항 변경 (R34): 미국 출처 2곳 이상인 후보가 3개 이상이어야 멈추므로 후보와 미국 출처를 늘림
    names = ["성분A", "성분B", "성분C"]
    state["candidates"] = list(names)
    state["searched"] = {n: {"US": True, "KR": True} for n in names}
    state["saved_sources"] = [
        {**source, "ingredient": n}
        for n in names
        for source in (
        {"ingredient": "성분A", "country": "US", "url": "https://www.cosmeticsdesign.com/Article/2026/10/01/a/", "title": "테스트 1", "date": "2026-10-01", "grade": 2},
        {"ingredient": "성분A", "country": "US", "url": "https://news.example.com/c", "title": "테스트 3", "date": "2026-10-03", "grade": 3},
        {"ingredient": "성분A", "country": "KR", "url": "https://news.example.kr/b", "title": "테스트 2", "date": "2026-10-02", "grade": 3},
        )
    ]
    return state


def test_should_stop_waits_one_round_after_search():
    agent = import_app("agent")
    state = _state_meeting_r34(agent)
    assert agent.should_stop(state) is True  # R34 충족, 검색 직후 아님

    agent._update_grace(state, ["search_news"])
    assert agent.should_stop(state) is False  # 검색 바로 다음 반복은 멈추지 않음

    agent._update_grace(state, ["check_source", "save_source"])
    assert agent.should_stop(state) is True  # 검사·저장 기회를 쓴 뒤 멈춤 조건 확인


def test_should_stop_after_search_limit_still_gives_one_round():
    agent = import_app("agent")
    state = _state_meeting_r34(agent)
    state["searches"] = agent.MAX_SEARCHES
    agent._update_grace(state, ["search_news"])
    assert agent.should_stop(state) is False
    state["tool_calls"] = agent.MAX_TOOL_CALLS
    assert agent.should_stop(state) is True  # 도구 호출 한도는 바로 멈춤


# ---------- 12/15 두 번째 보완 ----------

def _save_us(tools, url, kbeauty, read_urls):
    state = {"seen_urls": {url: {"date": "2026-10-01", "date_source": "search_result"}}, "read_urls": set(read_urls)}
    return tools.save_source(
        ingredient="성분A", country="US", url=url, title="Test Article", date=None,
        source_name="Example News", grade=3, summary="테스트 요약",
        kbeauty_context=kbeauty, kbeauty_context_note="테스트 메모", state=state,
    )["source"]


def test_save_source_unread_yes_no_become_unable():
    """read_page로 읽지 않은 URL의 yes·no는 unable_to_verify로 바뀐다 (PLAN.md 4.1 본문 확인)."""
    tools = import_app("tools")
    url = "https://news.example.com/test-kbeauty"
    for value in ("yes", "no"):
        record = _save_us(tools, url, value, read_urls=[])
        assert record["kbeauty_context"] == "unable_to_verify"
    assert _save_us(tools, url, "yes", read_urls=[url])["kbeauty_context"] == "yes"
    assert _save_us(tools, url, "no", read_urls=[url])["kbeauty_context"] == "no"


def test_shop_patterns_excluded_even_with_article_pattern():
    """/shop/, /shopping/, /product/는 article_pattern에 맞아도 항상 제외 (R39)."""
    tools = import_app("tools")
    for path in ("shop", "shopping", "product"):
        url = f"https://wwd.com/{path}/test-deals-1234567890"
        assert tools.check_source(url, "2026-10-01", "WWD", today=TEST_TODAY)["status"] == "제외", path
    assert tools.check_source("https://wwd.com/beauty/test-1234567890", "2026-10-01", "WWD", today=TEST_TODAY)["status"] == "통과"


def test_corporate_newsroom_excluded():
    tools = import_app("tools")
    for url in ("https://corp.oliveyoung.com/ko/editorial/1", "https://brand.example.com/newsroom/1"):
        assert tools.check_source(url, "2026-10-01", "Example", today=TEST_TODAY)["status"] == "제외", url


def test_no_search_when_three_or_fewer_calls_left(monkeypatch):
    """도구 호출이 3번 이하로 남으면 search_news를 실행하지 않고 검사·저장하라고 알린다."""
    agent = import_app("agent")
    tools = import_app("tools")
    called = []
    monkeypatch.setattr(tools, "search_news", lambda *a, **k: called.append(a) or [])
    state = agent.new_state("테스트 주제", {"runs": [], "ideas": [], "memos": [], "done_topics": []})
    state["tool_calls"] = agent.MAX_TOOL_CALLS - 3
    out = agent.execute_tool("search_news", {"query": "test", "country": "US"}, "테스트 이유", state)
    assert called == []
    assert state["searches"] == 0
    assert "검사하고 저장하라" in out["message"]
