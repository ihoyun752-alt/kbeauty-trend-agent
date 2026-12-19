"""AI 채점 실행과 확인불가 제외 테스트 (PLAN.md 3.4, 3.5, 4.4). API와 인터넷을 쓰지 않는다."""

import csv
import json

import pytest

from conftest import import_app

A, B = "https://a.example.com/1", "https://b.example.com/2"


def _labels(path, judgments):
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["claim_text", "source_url", "judgment", "note"])
        for n, judgment in enumerate(judgments, 1):
            writer.writerow([f"문장{n}", f"{A} | {B}" if n == 1 else A, judgment, ""])
    return path


@pytest.fixture
def run_judge(monkeypatch):
    """본문과 채점자를 가짜로 바꾼다. 채점자는 replies에 정한 답을 주고, 없으면 '있음'."""
    module = import_app("eval.run_judge")
    module.calls, module.fetched, module.replies, module.broken = [], [], {}, set()

    def fake_read(url, max_chars):
        module.fetched.append(url)
        bad = url in module.broken
        return {"url": url, "text": "" if bad else f"비밀본문 {url}", "truncated": False, "error": "HTTPError" if bad else None}

    def fake_judge(sentence, texts):
        module.calls.append((sentence, texts))
        answers = module.replies.get(sentence, ["있음"] * 3)
        answer = answers[sum(s == sentence for s, _ in module.calls) - 1]
        return {"status": "성공" if answer else "채점 실패", "judgment": answer, "errors": [] if answer else ["오류"]}

    monkeypatch.setattr(module.tools, "read_page", fake_read)
    monkeypatch.setattr(module.judge, "judge_sentence", fake_judge)
    return module


def test_three_rounds_saved_and_agreement(run_judge, tmp_path):
    path = _labels(tmp_path / "labels.csv", ["있음"] * 28 + ["없음"] * 2 + ["확인불가", ""])
    before = path.read_bytes()
    run_judge.replies = {"문장2": ["있음", "없음", "있음"], "문장30": ["없음"] * 3}
    summary, files = run_judge.run_judge(path, tmp_path / "out")
    saved = [json.loads(f.read_text(encoding="utf-8")) for f in files]
    assert [s.get("round") for s in saved] == [1, 2, 3, None]
    assert [s["results"][1]["judgment"] for s in saved[:3]] == ["있음", "없음", "있음"]
    assert (summary["agree_count"], summary["comparable_count"]) == (29, 30)  # 29번만 사람 없음 / AI 있음
    assert (summary["disagreement_count"], summary["unverifiable"]) == (1, 1)
    assert "29/30 (96.7%)" in run_judge.format_summary(summary)
    assert "29번: 사람 없음 / AI 있음" in run_judge.format_summary(summary)
    assert len(run_judge.calls) == 90 and not any(s in ("문장31", "문장32") for s, _ in run_judge.calls)
    assert path.read_bytes() == before


def test_all_linked_sources_are_sent_and_text_is_not_saved(run_judge, tmp_path):
    path = _labels(tmp_path / "labels.csv", ["있음"] * 30)
    _, files = run_judge.run_judge(path, tmp_path / "out")
    assert run_judge.calls[0] == ("문장1", [f"비밀본문 {A}", f"비밀본문 {B}"])
    assert run_judge.fetched == [A, B]  # URL마다 한 번
    assert not any("비밀본문" in f.read_text(encoding="utf-8") for f in files)


def test_missing_source_is_recorded_as_failure(run_judge, tmp_path):
    run_judge.broken = {B}
    summary, _ = run_judge.run_judge(_labels(tmp_path / "labels.csv", ["있음"] * 30), tmp_path / "out")
    assert (summary["comparable_count"], summary["failed_count"]) == (29, 1)
    assert summary["ai_alone_allowed"] is False
    assert "문장1" not in [s for s, _ in run_judge.calls]


@pytest.mark.parametrize("judgments, message", [
    (["있음"] * 29 + ["확인불가"], "29/30"),
    (["있음"] * 29 + [""], "29/30"),
    (["있음"] * 31, "31/30"),
    (["있음"] * 29 + ["아마도"], "30번"),
])
def test_does_not_start_before_human_is_done(run_judge, tmp_path, judgments, message):
    with pytest.raises(ValueError, match=message):
        run_judge.run_judge(_labels(tmp_path / "labels.csv", judgments), tmp_path / "out")
    assert run_judge.fetched == run_judge.calls == []
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize("judgments, status, unverifiable", [
    (["확인불가"] + ["있음"] * 29, "미실행", 1),
    (["확인불가"] + ["있음"] * 29 + ["있음"], "통과", 1),
    (["확인불가"] * 2 + ["있음"] * 26 + ["없음"] * 4, "실패", 2),
])
def test_summary_leaves_out_unverifiable(monkeypatch, tmp_path, judgments, status, unverifiable):
    run_eval = import_app("eval.run_eval")
    monkeypatch.setattr(run_eval, "HUMAN_LABELS", _labels(tmp_path / "labels.csv", judgments))
    ac1 = run_eval.summarize_acceptance(tmp_path)["AC1"]
    assert (ac1["status"], ac1["unverifiable"]) == (status, unverifiable)


def test_judge_files_are_not_read_as_topic_results():
    run_judge = import_app("eval.run_judge")
    assert run_judge.JUDGE_DIR.parent == run_judge.run_eval.RESULTS_DIR
