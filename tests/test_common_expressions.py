"""흔한 콘텐츠 표현 검사 테스트 (PLAN.md D4, 3.3 validate_content_idea). API를 부르지 않는다."""

from conftest import import_app, load_rule_lines

EVIDENCE = [
    {"source_id": "s1", "ingredient": "성분A", "country": "US", "summary": "미국에서 품절된 인기 제품"},
    {"source_id": "s2", "ingredient": "성분A", "country": "KR", "summary": "한국 기사"},
]


def _failed_items(title):
    idea = {
        "idea_id": "test-idea", "ingredient": "성분A",
        "category": "양쪽 모두 유명한 성분",
        "direction": "같이 쓰면 좋은 조합, 제품 고르는 법 등 새로운 관점",
        "titles": [title, "성분A 제품 고르는 법"], "hook": "성분A, 왜 자주 보일까?",
        "audience": "20대", "kr_us_difference": "미국과 한국의 차이", "why_now": "최근 기사에 나옴",
        "evidence_source_ids": ["s1", "s2"],
    }
    return import_app("agent").validate_content_idea(idea, EVIDENCE, [])["failed_items"]


def test_common_expression_fails_with_reason():
    """걸리면 어떤 표현인지 이유에 나온다 (이 이유가 다시 쓰기 안내로 전달됨)."""
    failed = _failed_items("뽀뽀를 부르는 립")
    assert any("흔한 표현" in item and "뽀뽀를 부르는" in item for item in failed), failed


def test_common_expression_ignores_spaces():
    assert any("총정리" in item for item in _failed_items("성분A 총 정리"))


def test_sns_buzzword_passes():
    """'대란'은 흔한 표현이 아니다. 미국 인기 근거가 있으면 통과 (R32, R48)."""
    assert _failed_items("성분A 대란") == []


def test_comment_lines_are_not_checked():
    tools = import_app("tools")
    phrases = tools.load_rule("common_expressions.txt")
    assert phrases == load_rule_lines("common_expressions.txt")
    assert not any(p.startswith("#") for p in phrases)
    assert tools.find_common_expressions("# 뻔한 말투") == []


def test_rewrite_gets_the_reason(monkeypatch, tmp_path):
    """run_agent가 걸린 이유를 write_content_idea에 넘겨 다시 쓰게 한다."""
    agent = import_app("agent")

    def fake_research(state, errors, used_models):
        state["candidates"] = ["성분A"]
        for n, (country, host) in enumerate(
            [("US", "www.cosmeticsdesign.com"), ("US", "a.example.com"), ("KR", "b.example.kr")], 1
        ):
            state["saved_sources"].append({
                "source_id": f"s{n}", "ingredient": "성분A", "country": country, "url": f"https://{host}/{n}",
                "title": f"테스트 {n}", "date": "2026-10-01", "date_source": "search_result", "source_name": host,
                "grade": 2 if n == 1 else 3, "summary": "테스트", "source_origin": "us_local" if country == "US" else None,
                "kbeauty_context": None, "kbeauty_context_note": None,
            })

    feedbacks = []

    def fake_write(ingredient, category, direction, evidence, memos, done, feedback=None, errors=None):
        feedbacks.append(feedback)
        title = "새로 보이는 성분A" if feedback else "성분A 총정리"
        return {
            "ingredient": ingredient, "category": category, "direction": direction, "titles": [title, "성분A 이야기"],
            "hook": "훅", "audience": "대상", "kr_us_difference": "차이", "why_now": "이유", "evidence_source_ids": ["s1"],
        }

    monkeypatch.setattr(agent, "_research_loop", fake_research)
    monkeypatch.setattr(agent, "write_content_idea", fake_write)
    monkeypatch.setattr(agent, "describe_ingredient", lambda *a: {"text": "설명", "source_ids": ["s1"]})
    result = agent.run_agent("테스트 주제", memory_dir=tmp_path, results_dir=tmp_path, save=False)
    assert len(feedbacks) == 2 and "총정리" in feedbacks[1]
    assert result["content_ideas"][0]["validation"] == {"passed": True, "rewrites": 1, "failed_items": []}
