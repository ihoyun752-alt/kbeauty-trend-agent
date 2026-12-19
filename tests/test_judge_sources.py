"""여러 출처를 합친 문장의 채점 입력 (PLAN.md 4.4, 12/19 판단 시작 전 결정). API를 부르지 않는다."""

import pytest

from conftest import import_app


@pytest.fixture
def judge(monkeypatch):
    module = import_app("eval.judge")
    module.sent = []

    def fake_call(messages, model=None):
        module.sent.append(messages)
        return {"content": "있음"}

    monkeypatch.setattr(module.model_api, "call_model", fake_call)
    return module


def test_split_source_urls(judge):
    assert judge.split_source_urls("https://a.com/1") == ["https://a.com/1"]
    assert judge.split_source_urls("https://a.com/1 | https://b.com/?x=1&y=2") == ["https://a.com/1", "https://b.com/?x=1&y=2"]


def test_single_source_input_is_unchanged(judge):
    judge.judge_sentence("문장", "본문")
    judge.judge_sentence("문장", ["본문"])
    assert judge.sent[0] == judge.sent[1]
    assert judge.sent[0][1]["content"] == "[검증 대상 문장]\n문장\n\n[출처 내용]\n본문"


def test_every_call_gets_all_sources(judge):
    out = judge.judge_repeated("문장", ["미국 기사", "한국 기사"])
    assert out["provisional"] == "있음"
    assert len(judge.sent) == 3
    for messages in judge.sent:
        assert messages[0]["content"] == judge.JUDGE_PROMPT  # 판단 기준은 그대로
        assert "미국 기사" in messages[1]["content"] and "한국 기사" in messages[1]["content"]


@pytest.mark.parametrize("texts", [[], ["기사", ""], ["기사", None]])
def test_missing_source_is_not_judged(judge, texts):
    """연결된 출처 중 하나라도 본문이 없으면 일부 출처만으로 채점하지 않는다."""
    with pytest.raises(ValueError):
        judge.judge_sentence("문장", texts)
    assert judge.sent == []
