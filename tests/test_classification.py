"""분류 규칙 테스트 (PLAN.md 4.1 순서 1~6, K-뷰티 맥락 집계 0~5번, R5).

AC4는 '분류에 맞는 방향인가'만 보므로 분류 자체는 여기서 따로 확인한다.
classify_ingredient에는 추가 확인 절차가 끝난 뒤의 최종 kbeauty_context 값을 넣는다고 가정한다.
"""

import pytest

from conftest import INSUFFICIENT, import_app, load_fixture

DATA = load_fixture("classification_cases.json")


def _classify(agent, case):
    return agent.classify_ingredient(
        counts=case["counts"],
        r25_met=case["r25_met"],
        thresholds=DATA["thresholds"],
        us_sources=case["us_sources"],
    )


@pytest.mark.parametrize("case", DATA["cases"], ids=lambda c: c["name"])
def test_classify_ingredient_cases(case):
    agent = import_app("agent")
    out = _classify(agent, case)
    expected = case["expected"]
    assert out["category"] == expected["category"]
    for key in ("insufficient_reason", "kr_data_shortage", "kbeauty_context", "kbeauty_flag_reason"):
        if key in expected:
            assert out[key] == expected[key], key
    if expected.get("has_interpretation_note"):
        assert out["interpretation_note"], "해석 한계 문구가 비어 있음"


def test_unable_to_verify_is_not_insufficient():
    """K-뷰티 맥락이 unable_to_verify라는 이유만으로 근거 부족이 되지 않는다."""
    agent = import_app("agent")
    unable_cases = [c for c in DATA["cases"] if c["expected"].get("kbeauty_context") == "unable_to_verify"]
    assert unable_cases
    for case in unable_cases:
        assert _classify(agent, case)["category"] != INSUFFICIENT, case["name"]
