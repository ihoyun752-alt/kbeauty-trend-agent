"""AC1 계산 함수 테스트 (PLAN.md 3.4, 4.4). API를 부르지 않는다.

① score_ac1: 사람 판단(기준값)만 쓴다. '있음'만 일치, 30개 중 27개 이상이면 통과.
② compare_with_human: 유효한 다수결 결과가 있는 문장만 비교. 분모 = 비교 가능한 문장 수.
   비교 가능한 문장이 30개 미만이면 AI 단독 사용 금지. 정확히 30개이고 27/30 이상일 때만 가능.
"""

from conftest import import_app, load_fixture_csv

HUMAN = load_fixture_csv("human_labels_sample.csv")


def _ai(provisional, valid=3):
    """judge_repeated 반환 형식 (3회 결과, 유효 응답 수, 임시 판정 또는 없음, 3회 불일치 여부)."""
    results = [provisional] * valid + ["채점 실패"] * (3 - valid)
    return {
        "results": results,
        "valid_count": valid,
        "provisional": provisional if valid == 3 else None,
        "disagreement": False,
    }


def _ai_same_as_human(human):
    return [_ai(h["judgment"]) for h in human]


def test_fixture_has_30_rows():
    assert len(HUMAN) == 30


def test_score_ac1_passes_at_27_of_30():
    judge = import_app("eval.judge")
    out = judge.score_ac1(HUMAN)
    assert out["total"] == 30
    assert out["matched"] == 27
    assert out["passed"] is True


def test_score_ac1_fails_at_26_and_counts_partial_as_mismatch():
    judge = import_app("eval.judge")
    labels = [dict(h) for h in HUMAN]
    labels[0]["judgment"] = "없음"
    labels[0]["note"] = "부분적으로 뒷받침됨"
    out = judge.score_ac1(labels)
    assert out["matched"] == 26
    assert out["passed"] is False


def test_compare_allows_ai_alone_only_with_30_comparable_and_27_agree():
    judge = import_app("eval.judge")
    ai = _ai_same_as_human(HUMAN)
    for i in range(3):  # 3개 불일치 → 27/30
        ai[i] = _ai("없음" if HUMAN[i]["judgment"] == "있음" else "있음")
    out = judge.compare_with_human(HUMAN, ai)
    assert out["comparable_count"] == 30
    assert out["mismatch_count"] == 3
    assert out["ai_alone_allowed"] is True


def test_compare_blocks_ai_alone_below_27():
    judge = import_app("eval.judge")
    ai = _ai_same_as_human(HUMAN)
    for i in range(4):  # 4개 불일치 → 26/30
        ai[i] = _ai("없음" if HUMAN[i]["judgment"] == "있음" else "있음")
    out = judge.compare_with_human(HUMAN, ai)
    assert out["ai_alone_allowed"] is False


def test_compare_denominator_is_comparable_count_and_blocks_below_30():
    """채점 실패 1개 → 비교 가능 29개, 분모 29, 전부 일치해도 AI 단독 사용 금지."""
    judge = import_app("eval.judge")
    ai = _ai_same_as_human(HUMAN)
    ai[0] = _ai(None, valid=2)
    out = judge.compare_with_human(HUMAN, ai)
    assert out["comparable_count"] == 29
    assert out["failed_count"] == 1
    assert abs(out["agreement_rate"] - 29 / 29) < 1e-9
    assert out["ai_alone_allowed"] is False


def test_compare_counts_partial_cases_separately():
    """사람이 '없음'이고 note가 '부분적으로 뒷받침됨'인 문장을 따로 센다 (세 번째 판단 상태 아님)."""
    judge = import_app("eval.judge")
    out = judge.compare_with_human(HUMAN, _ai_same_as_human(HUMAN))
    partial = [h for h in HUMAN if h["judgment"] == "없음" and h["note"] == "부분적으로 뒷받침됨"]
    assert out["partial_case_count"] == len(partial) == 1
