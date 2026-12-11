"""AC4 콘텐츠 추천 (PLAN.md 1장, 3.6, R5·R6·R7·R28·R35).

실제 결과와 사전 준비 데이터는 합산하지 않고 따로 보고한다 (PLAN.md 1장 AC4 테스트 방식).
A층: agent.pick_direction을 준비 데이터 20개로 확인 ("준비 데이터 20개 중 k개").
B층: eval/results/*.json의 아이디어 방향을 R28 규칙표와 비교 ("실제 결과 n개 중 m개").
"""

import pytest

from conftest import DIRECTION_RULES, INSUFFICIENT, import_app, load_fixture

CARDS = load_fixture("ac4_cards.json")


# ---------- A층 ----------

def test_pick_direction_prepared_20():
    """준비 데이터 20개: 분류마다 R28 규칙표의 방향을 돌려주는지. 18개 이상이면 통과."""
    agent = import_app("agent")
    cards = CARDS["cards"]
    assert len(cards) == 20
    matched = sum(agent.pick_direction(c["category"]) == c["expected_direction"] for c in cards)
    print(f"[AC4] 준비 데이터 20개 중 {matched}개 규칙 일치")
    assert matched >= 18


def test_pick_direction_insufficient_is_none():
    """근거 부족 성분에는 방향이 없다 (R7)."""
    agent = import_app("agent")
    assert agent.pick_direction(CARDS["insufficient_card"]["category"]) is None


# ---------- B층 ----------

def test_direction_matches_rule_18_of_20(results):
    """실제 결과: 아이디어 방향이 성분 분류의 규칙표 방향과 일치하는 수.
    상태는 세 가지다 (PLAN.md 1장 AC4 테스트 방식).
    - 20개 이상이고 18개 이상 일치 → 통과
    - 20개 이상인데 18개 미만 일치 → 실패
    - 20개 미만 → "표본 부족" (확보 수·일치 수·부족 수를 기록하고 통과로 세지 않음. 건너뜀으로 표시)"""
    ideas = [i for r in results for i in r.get("content_ideas", [])]
    total = len(ideas)
    matched = sum(DIRECTION_RULES.get(i["category"]) == i["direction"] for i in ideas)
    print(f"[AC4] 실제 결과 {total}개 중 {matched}개 규칙 일치")
    if total < 20:
        pytest.skip(f"표본 부족: 확보 {total}개, 일치 {matched}개, 부족 {20 - total}개")
    assert matched >= 18, f"실제 결과 {total}개 중 {matched}개만 규칙 일치"


def test_no_content_for_insufficient(results):
    """근거 부족 성분에는 콘텐츠 추천 0건."""
    problems = []
    for r in results:
        insufficient = {
            c["ingredient"] for c in r.get("ingredient_cards", []) if c.get("category") == INSUFFICIENT
        }
        problems += [
            (r["run_id"], i["idea_id"])
            for i in r.get("content_ideas", [])
            if i["ingredient"] in insufficient or i.get("category") == INSUFFICIENT
        ]
    assert not problems, f"근거 부족 성분에 추천: {problems}"
