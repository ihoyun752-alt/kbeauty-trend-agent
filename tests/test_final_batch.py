"""12/19 추가 동작 테스트: 실행 묶음(final)만 채점, 새 제외 출처 (PLAN.md 1장, 3.5). API를 부르지 않는다."""

import json

import pytest

from conftest import TEST_TODAY, import_app, load_fixture

OLD_DIRECTION = "곧 한국에도 올 성분 미리 알기"


def _write(folder, name, batch, direction):
    result = load_fixture("result_sample.json")
    idea = {"idea_id": name, "ingredient": "새성분", "category": "미국에서 먼저 뜨는 성분", "direction": direction,
            "titles": ["제목"], "hook": "훅"}
    result.update(run_id=name, topic_id="T1", run_number=1, batch=batch, content_ideas=[idea])
    (folder / f"{name}.json").write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")


def test_summarize_only_named_batch(tmp_path):
    run_eval, agent = import_app("eval.run_eval"), import_app("agent")
    _write(tmp_path, "old", None, OLD_DIRECTION)
    _write(tmp_path, "new", "final", agent.pick_direction("미국에서 먼저 뜨는 성분"))
    everything = run_eval.summarize_acceptance(tmp_path)
    final = run_eval.summarize_acceptance(tmp_path, batch="final")
    assert (everything["result_files"], final["result_files"]) == (2, 1)
    assert (everything["AC4"]["actual"]["total"], everything["AC4"]["actual"]["matched"]) == (2, 1)  # 옛 문구는 불일치
    assert (final["AC4"]["actual"]["total"], final["AC4"]["actual"]["matched"]) == (1, 1)


def test_missing_batch_is_not_run(tmp_path):
    run_eval = import_app("eval.run_eval")
    _write(tmp_path, "old", None, OLD_DIRECTION)
    summary = run_eval.summarize_acceptance(tmp_path, batch="final")
    assert [summary[ac]["status"] for ac in ("AC2", "AC3", "AC4", "AC5")] == ["미실행"] * 4


def test_run_topics_passes_batch_and_numbers_within_batch(monkeypatch, tmp_path):
    run_eval = import_app("eval.run_eval")
    _write(tmp_path, "old", None, OLD_DIRECTION)
    calls = []

    def fake_run(topic, run_number, results_dir, batch):
        calls.append((run_number, batch))
        _write(tmp_path, f"run{run_number}", batch, OLD_DIRECTION)
        path = tmp_path / f"run{run_number}.json"
        saved = {**json.loads(path.read_text(encoding="utf-8")), "run_number": run_number}
        path.write_text(json.dumps(saved, ensure_ascii=False), encoding="utf-8")
        measurements = {"tool_calls": 0, "searches": 0, "duration_sec": 0, "stop_reason": "r34_met"}
        return {"run_id": f"run{run_number}", "measurements": measurements, "errors": []}

    monkeypatch.setattr(run_eval, "RESULTS_DIR", tmp_path)
    monkeypatch.setattr(run_eval.agent, "run_agent", fake_run)
    run_eval.run_topics(run_eval.TOPICS[:1], repeats=2, batch="final")
    assert calls == [(1, "final"), (2, "final")]


@pytest.mark.parametrize("url", [
    "https://lepandabeaute.com/blogs/news/test", "https://www.netmeds.com/c/health-library/post/test",
    "https://www.selfnamed.com/en/blog/beauty/test", "https://news.example.com/press-releases/test",
])
def test_new_excluded_sources(url):
    tools = import_app("tools")
    assert tools.check_source(url, "2026-10-01", "Example", today=TEST_TODAY)["status"] == "제외"
