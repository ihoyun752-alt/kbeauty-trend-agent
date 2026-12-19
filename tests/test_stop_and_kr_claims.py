"""12/19 추가 동작 테스트: 미국 출처 2곳 이상인 후보 3개 조건(R34), 한국 출시 단정 표현(R32), 바뀐 방향 이름(R28). API를 부르지 않는다."""

import json

import pytest

from conftest import import_app

EMPTY_MEMORY = {"runs": [], "ideas": [], "memos": [], "done_topics": []}
US_FIRST = "미국에서 먼저 뜨는 성분"
NEW_DIRECTION = "미국에서 먼저 주목받는 성분 미리 보기"
EVIDENCE = [{"source_id": "s1", "ingredient": "성분A", "country": "US", "summary": "테스트"}]


def _state(agent, count, us_sources=2):
    """R25와 나라별 검색을 채운 후보 count개. 미국 출처는 성분마다 us_sources곳."""
    state = agent.new_state("테스트 주제", EMPTY_MEMORY)
    for n in range(count):
        name = f"성분{n}"
        state["candidates"].append(name)
        state["searched"][name] = {"US": True, "KR": True}
        us = [("US", 2, "a.example-one.com"), ("US", 3, "c.example-two.com")][:us_sources]
        for country, grade, host in (*us, ("KR", 3, "b.example.kr")):
            state["saved_sources"].append({
                "ingredient": name, "country": country, "grade": grade, "date": "2026-10-01",
                "url": f"https://{host}/{n}", "title": f"{host} {n}"})
    return state


@pytest.mark.parametrize("count, stops", [(1, False), (2, False), (3, True)])
def test_r34_checked_only_with_three_candidates(count, stops):
    agent = import_app("agent")
    state = _state(agent, count)
    assert agent._r34_status(state)[0] is True
    assert agent.should_stop(state) is stops
    assert agent._stop_reason(state) == ("r34_met" if stops else "llm_stopped")


def test_three_candidates_with_one_us_source_do_not_stop():
    """4차 T3: 세 후보가 R25를 채워도 미국 출처가 1곳씩이면 멈추지 않는다."""
    agent = import_app("agent")
    state = _state(agent, 3, us_sources=1)
    assert agent._r34_status(state)[0] is True
    assert agent.should_stop(state) is False
    assert "미국 출처" in agent._research_complete(state)[1]


def test_limits_stop_even_with_few_candidates():
    agent = import_app("agent")
    for key, limit in (("searches", agent.MAX_SEARCHES), ("tool_calls", agent.MAX_TOOL_CALLS)):
        state = _state(agent, 1)
        state[key] = limit
        assert agent.should_stop(state) is True
        assert agent._stop_reason(state) == "limit_reached"


def _idea(title="성분A 이야기", hook="성분A, 왜 보일까?"):
    return {
        "idea_id": "test-idea", "ingredient": "성분A", "category": US_FIRST, "direction": NEW_DIRECTION,
        "titles": [title, "성분A 제품 고르는 법"], "hook": hook, "audience": "20대",
        "kr_us_difference": "차이", "why_now": "이유", "evidence_source_ids": ["s1"],
    }


@pytest.mark.parametrize("text", [
    "성분A, 한국 상륙 전 미리 알기", "아직 한국에 없는 성분A", "한국에는 없는 성분A",
    "곧 한국에 올 성분A", "성분A, 한국에도 곧?", "성분A 한국 상륙전",
])
def test_kr_absence_claims_fail_in_title_and_hook(text):
    agent = import_app("agent")
    for idea in (_idea(title=text), _idea(hook=text)):
        failed = agent.validate_content_idea(idea, EVIDENCE, [])["failed_items"]
        assert any("사실 확인 실패" in item for item in failed), failed


def test_new_direction_text_passes():
    agent = import_app("agent")
    assert agent.pick_direction(US_FIRST) == NEW_DIRECTION
    assert agent.validate_content_idea(_idea(title=f"{NEW_DIRECTION}: 성분A"), EVIDENCE, [])["passed"] is True


def test_old_direction_name_in_memory_still_counts_as_duplicate(tmp_path):
    agent = import_app("agent")
    old = {**_idea(), "idea_id": "old-idea", "direction": "곧 한국에도 올 성분 미리 알기"}
    (tmp_path / "research_log.json").write_text(json.dumps({"runs": [{"content_ideas": [old]}]}), encoding="utf-8")
    for status, reason in (("보관", "중복"), ("완료", "완료")):
        notes = {"ideas": [{"idea_id": "old-idea", "status": status}], "memos": []}
        (tmp_path / "user_notes.json").write_text(json.dumps(notes), encoding="utf-8")
        past = agent.load_memory(tmp_path)["ideas"]
        failed = agent.validate_content_idea(_idea(), EVIDENCE, past)["failed_items"]
        assert any(reason in item for item in failed), failed
