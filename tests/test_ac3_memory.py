"""AC3 기록장 활용 (PLAN.md 1장, 3.6, R8·R9·R11·R12·R22·R28).

A층: tools.compare_trends(새로 등장/계속 언급), agent.validate_content_idea(완료 주제 재추천)를 fixture로 확인한다.
B층: eval/results/*.json의 아이디어가 memory/의 "완료" 주제와 겹치지 않는지 확인한다.
완료 주제와 같은 아이디어 = 성분 이름과 방향(pick_direction 결과)이 둘 다 같은 경우 (PLAN.md 3.3).
"""

from conftest import import_app, load_fixture, merge_ideas

PAST = load_fixture("ac3_past_records.json")
CURRENT = load_fixture("ac3_current_sources.json")
EXPECTED = load_fixture("ac3_expected.json")
DONE = load_fixture("ac3_done_ideas.json")
NOTES = load_fixture("ac3_user_notes.json")


def _past_ideas():
    """아이디어 본문(research_log 형식)과 상태(user_notes 형식)를 idea_id로 합친다."""
    return merge_ideas({"runs": [{"content_ideas": DONE["ideas"]}]}, NOTES)


def _idea_like(done_idea, **changes):
    idea = {k: v for k, v in done_idea.items()}
    idea["idea_id"] = "test-new-idea"
    idea.update(changes)
    return idea


# ---------- A층 ----------

def test_new_vs_continuing_10_of_10():
    """이전 기록으로 실행했을 때 새로 등장 5개, 계속 언급 5개를 10개 중 10개 정확히 구분."""
    tools = import_app("tools")
    result = tools.compare_trends(CURRENT["sources"], PAST)
    expected = {i: "new" for i in EXPECTED["new"]}
    expected.update({i: "continuing" for i in EXPECTED["continuing"]})
    correct = [i for i, label in expected.items() if result[i]["status_vs_past"] == label]
    assert len(correct) == 10, f"10개 중 {len(correct)}개 정확: {sorted(set(expected) - set(correct))} 틀림"


def test_validate_rejects_done_topic():
    """완료 주제(성분+방향이 같음)와 같은 아이디어는 실패, 방향이 다르면 완료 사유로는 실패하지 않음."""
    agent = import_app("agent")
    past = _past_ideas()
    evidence = [{"source_id": "s1"}, {"source_id": "s2"}]
    done_ideas = [i for i in past if i["status"] == "완료"]
    assert len(done_ideas) == 3

    for done in done_ideas:
        out = agent.validate_content_idea(_idea_like(done), evidence, past)
        assert out["passed"] is False
        assert any("완료" in item for item in out["failed_items"]), out["failed_items"]

    other_direction = _idea_like(
        done_ideas[0],
        category="미국에서 먼저 뜨는 성분",
        direction="미국에서 먼저 주목받는 성분 미리 보기",  # 12/19 요구사항 변경 (R28)
    )
    out = agent.validate_content_idea(other_direction, evidence, past)
    assert not any("완료" in item for item in out["failed_items"]), out["failed_items"]


# ---------- B층 ----------

def test_done_topics_not_recommended(results, memory_ideas):
    """결과 아이디어 중 memory/의 '완료' 주제와 성분·방향이 같은 것 0건."""
    done = {(i["ingredient"], i["direction"]) for i in memory_ideas if i["status"] == "완료"}
    problems = [
        (r["run_id"], i["idea_id"])
        for r in results
        for i in r.get("content_ideas", [])
        if (i["ingredient"], i["direction"]) in done
    ]
    assert not problems, f"완료 주제를 다시 추천: {problems}"
