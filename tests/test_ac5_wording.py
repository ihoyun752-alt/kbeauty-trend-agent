"""AC5 과장 표현 방지 (PLAN.md 1장, 3.6, R23·R47·R48).

A층: tools.check_wording이 rules/prohibited_phrases.txt를 띄어쓰기 무시로 검사하는지 확인한다.
B층: eval/results/*.json의 콘텐츠 문구·성분 설명에 금지 표현 0건.
"""

import pytest

from conftest import banned_phrases_in, import_app, load_fixture, load_rule_lines

TEXTS = load_fixture("ac5_texts.json")
PHRASES = load_rule_lines("prohibited_phrases.txt")


# ---------- A층 ----------

@pytest.mark.parametrize("phrase", PHRASES)
def test_check_wording_flags_each_phrase(phrase):
    """금지 표현 목록의 모든 단어가 걸린다. 목록 파일을 직접 읽으므로 목록이 바뀌면 자동으로 따라간다."""
    tools = import_app("tools")
    out = tools.check_wording(f"테스트 문장: {phrase} 표현 포함")
    assert out["passed"] is False
    assert phrase in out["found"]


@pytest.mark.parametrize("text", TEXTS["must_flag_spacing"])
def test_check_wording_ignores_spaces(text):
    """띄어쓰기를 지우고 비교한다 (예: 피부 재생 = 피부재생)."""
    tools = import_app("tools")
    assert tools.check_wording(text)["passed"] is False


@pytest.mark.parametrize("text", TEXTS["must_pass"])
def test_check_wording_allows_sns_and_functional_terms(text):
    """SNS 유행어(R48), 기능성 정식 표현(미백·주름개선), 목록 파일의 주석 줄은 금지 표현이 아니다."""
    tools = import_app("tools")
    assert tools.check_wording(text)["passed"] is True


def test_check_wording_false_positive_watch():
    """오탐 관찰용: 지금 규칙대로면 '진정'이 들어간 문장은 걸리는 것이 정상이다.
    걸린 수를 출력해 PLAN.md 5.1 '금지 표현 오탐 수' 측정에 쓴다."""
    tools = import_app("tools")
    flagged = [t for t in TEXTS["false_positive_watch"] if not tools.check_wording(t)["passed"]]
    print(f"[AC5] 오탐 관찰 문장 {len(TEXTS['false_positive_watch'])}개 중 {len(flagged)}개 걸림")
    assert "피부 장벽 및 진정 성분 트렌드" in flagged


# ---------- B층 ----------

def _texts_of(result):
    for idea in result.get("content_ideas", []):
        for title in idea.get("titles", []):
            yield idea["idea_id"], title
        yield idea["idea_id"], idea.get("hook", "")
    for card in result.get("ingredient_cards", []):
        yield card["ingredient"], (card.get("description") or {}).get("text", "")


def test_no_banned_words(results):
    """콘텐츠 문구(제목 후보·훅)와 성분 설명에 금지 표현 0건."""
    problems = []
    for r in results:
        for where, text in _texts_of(r):
            found = banned_phrases_in(text)
            if found:
                problems.append((r["run_id"], where, found))
    assert not problems, f"금지 표현: {problems}"
