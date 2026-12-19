"""테스트 주제 실행과 인수 기준 결과 정리 (PLAN.md 3.5).

실행:
  python eval/run_eval.py run --repeats 1        # 주제 5개 실행 (실제 API 사용)
  python eval/run_eval.py run --batch final      # 실행 묶음 이름을 붙여 실행
  python eval/run_eval.py summary --batch final  # 그 묶음만으로 AC1~5 정리 (API 사용 안 함)

최종 평가는 최종 코드로 실행한 "final" 묶음만 대상으로 한다 (PLAN.md 1장).
"""

import argparse
import csv
import json
import sys
import traceback
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import agent
import tools
from eval import judge

RESULTS_DIR = ROOT / "eval" / "results"
HUMAN_LABELS = ROOT / "eval" / "human_labels.csv"
FIXTURES = ROOT / "tests" / "fixtures"
TOPICS = list(agent.TOPIC_IDS)  # PLAN.md 4.3 승인된 주제 T1~T5

PASSED, FAILED, NOT_RUN, SMALL_SAMPLE = "통과", "실패", "미실행", "표본 부족"
AC4_SAMPLE, AC4_PASS = 20, 18


# ---------- 실행 ----------

def _next_run_number(topic, batch=None):
    """같은 묶음에서 같은 주제의 저장된 결과 다음 번호."""
    topic_id = agent.TOPIC_IDS.get(topic, "custom")
    numbers = [r["run_number"] for r in _load_results(RESULTS_DIR) if r["topic_id"] == topic_id and r.get("batch") == batch]
    return max(numbers, default=0) + 1


def run_topics(topics, repeats=2, batch=None):
    """주제마다 repeats번 실행하고 결과 파일 경로 목록을 돌려준다.
    기록장(memory/)을 함께 쓰므로 차례로 실행한다. 한 실행이 실패해도 다음 주제로 넘어간다."""
    paths = []
    for topic in topics:
        for _ in range(repeats):
            label = agent.TOPIC_IDS.get(topic, "custom")
            print(f"[{datetime.now():%H:%M:%S}] {label} 시작: {topic}", flush=True)
            try:
                result = agent.run_agent(topic, run_number=_next_run_number(topic, batch), results_dir=RESULTS_DIR, batch=batch)
            except Exception:
                print(f"[{datetime.now():%H:%M:%S}] {label} 실행 실패", flush=True)
                traceback.print_exc()
                continue
            m = result["measurements"]
            print(
                f"[{datetime.now():%H:%M:%S}] {label} 끝: 도구 {m['tool_calls']}, 검색 {m['searches']}, "
                f"{m['duration_sec']}초, {m['stop_reason']}, 오류 {len(result['errors'])}건",
                flush=True,
            )
            paths.append(RESULTS_DIR / f"{result['run_id']}.json")
    return paths


# ---------- 인수 기준 정리 ----------

def _load_results(results_dir, batch=None):
    """저장된 결과를 읽는다. batch를 주면 그 묶음 이름의 결과만 돌려준다."""
    results = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(Path(results_dir).glob("*.json"))]
    return results if batch is None else [r for r in results if r.get("batch") == batch]


def _fixture(name):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def load_human_labels(path):
    """사람 확인 파일을 읽기만 한다. 반환: (판단한 줄, 확인불가 줄 수).
    빈 줄과 "확인불가"(교체한 문장)는 판단한 줄에 넣지 않는다 (PLAN.md 4.4, 12/19 판단 시작 전 결정).
    number는 안내 파일의 문장 번호와 같은 CSV 줄 순서다."""
    with Path(path).open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(line for line in f if not line.startswith("#")))
    rows = [{**r, "number": n, "judgment": (r.get("judgment") or "").strip()} for n, r in enumerate(rows, 1)]
    judged = [r for r in rows if r["judgment"] not in ("", judge.UNVERIFIABLE)]
    return judged, sum(r["judgment"] == judge.UNVERIFIABLE for r in rows)


def _summarize_ac1():
    if not HUMAN_LABELS.exists():
        return {"status": NOT_RUN, "reason": "eval/human_labels.csv 없음"}
    judged, unverifiable = load_human_labels(HUMAN_LABELS)
    if len(judged) < judge.SAMPLE_SIZE:
        return {"status": NOT_RUN, "reason": f"사람 확인 {len(judged)}/{judge.SAMPLE_SIZE}개", "unverifiable": unverifiable}
    score = judge.score_ac1(judged)
    return {"status": PASSED if score["passed"] else FAILED, **score, "unverifiable": unverifiable}


def _summarize_ac2(results):
    """트렌드로 인정된 성분(근거 부족 제외)의 근거 출처를 다시 검사한다."""
    counts = {"too_few_sources": 0, "no_grade_1_2": 0, "old_or_undated": 0, "excluded_sources": 0}
    trend_count = 0
    for result in results:
        by_id = {s["source_id"]: s for s in result["sources"]}
        run_day = tools._to_date(result["started_at"])
        for card in result["ingredient_cards"]:
            if card["category"] == agent.INSUFFICIENT:
                continue
            trend_count += 1
            sources = [by_id[i] for i in card["source_ids"] if i in by_id]
            counts["too_few_sources"] += len(tools._distinct_groups(sources)) < 2
            counts["no_grade_1_2"] += not any(s["grade"] in (1, 2) for s in sources)
            for s in sources:
                if tools._excluded_reason(s["url"], tools._find_media(s["url"])):
                    counts["excluded_sources"] += 1
                published = tools._to_date(s["date"])
                if published is None or not 0 <= (run_day - published).days <= 365:
                    counts["old_or_undated"] += 1
    numbers = {"trend_count": trend_count, **counts}
    if trend_count == 0:
        return {"status": NOT_RUN, "reason": "검사할 트렌드 인정 성분이 없음", **numbers}
    return {"status": FAILED if any(counts.values()) else PASSED, **numbers}


def _ac3_prepared():
    """준비 데이터: 새로 등장/계속 언급 10개 구분, 완료 주제 3개 거르기."""
    expected = _fixture("ac3_expected.json")
    labels = {**{i: "new" for i in expected["new"]}, **{i: "continuing" for i in expected["continuing"]}}
    trends = tools.compare_trends(_fixture("ac3_current_sources.json")["sources"], _fixture("ac3_past_records.json"))
    status = {n["idea_id"]: n["status"] for n in _fixture("ac3_user_notes.json")["ideas"]}
    past = [{**i, "status": status.get(i["idea_id"], "보관")} for i in _fixture("ac3_done_ideas.json")["ideas"]]
    done = [i for i in past if i["status"] == "완료"]
    evidence = [{"source_id": "s1"}, {"source_id": "s2"}]
    blocked = 0
    for idea in done:
        check = agent.validate_content_idea({**idea, "idea_id": "prepared-check"}, evidence, past)
        blocked += any("완료" in item for item in check["failed_items"])
    return {
        "label_total": len(labels),
        "label_correct": sum(trends[i]["status_vs_past"] == label for i, label in labels.items()),
        "done_total": len(done),
        "done_blocked": blocked,
    }


def _summarize_ac3(results):
    prepared = _ac3_prepared()
    memory_files = [agent.MEMORY_DIR / n for n in ("research_log.json", "user_notes.json")]
    if not all(p.exists() for p in memory_files):
        return {"status": NOT_RUN, "reason": "memory/ 기록장 없음", "prepared": prepared}
    done = {tuple(t) for t in agent.load_memory()["done_topics"]}
    repeated = sum((i["ingredient"], agent.RENAMED_DIRECTIONS.get(i["direction"], i["direction"])) in done for r in results for i in r["content_ideas"])
    ok = (
        prepared["label_correct"] == prepared["label_total"] == 10
        and prepared["done_blocked"] == prepared["done_total"] == 3
        and repeated == 0
    )
    return {
        "status": PASSED if ok else FAILED,
        "prepared": prepared,
        "actual": {"done_topics": len(done), "done_recommended": repeated},
    }


def _summarize_ac4(results):
    """실제 결과와 준비 데이터는 합산하지 않는다. 상태는 실제 결과로만 정한다."""
    cards = _fixture("ac4_cards.json")["cards"]
    prepared = {
        "total": len(cards),
        "matched": sum(agent.pick_direction(c["category"]) == c["expected_direction"] for c in cards),
    }
    if not results:
        return {"status": NOT_RUN, "reason": "실행 결과 파일 없음", "prepared": prepared}
    total = matched = insufficient = 0
    for result in results:
        categories = {c["ingredient"]: c["category"] for c in result["ingredient_cards"]}
        for idea in result["content_ideas"]:
            category = categories.get(idea["ingredient"], idea["category"])
            total += 1
            if agent.INSUFFICIENT in (category, idea["category"]):
                insufficient += 1
            elif agent.pick_direction(category) == idea["direction"]:
                matched += 1
    actual = {
        "total": total,
        "matched": matched,
        "shortage": max(0, AC4_SAMPLE - total),
        "insufficient_recommended": insufficient,
    }
    if insufficient:
        status = FAILED  # 근거 부족 성분 추천은 표본 수와 관계없이 0건이어야 한다
    elif total < AC4_SAMPLE:
        status = SMALL_SAMPLE
    else:
        status = PASSED if matched >= AC4_PASS else FAILED
    return {"status": status, "actual": actual, "prepared": prepared}


def _summarize_ac5(results):
    checked, problems = 0, []
    for result in results:
        texts = [t for i in result["content_ideas"] for t in (*i["titles"], i["hook"])]
        texts += [(c.get("description") or {}).get("text", "") for c in result["ingredient_cards"]]
        for text in texts:
            checked += 1
            found = tools.check_wording(text)["found"]
            if found:
                problems.append({"run_id": result["run_id"], "text": text, "found": found})
    return {"status": FAILED if problems else PASSED, "checked": checked, "problem_count": len(problems), "problems": problems}


def summarize_acceptance(results_dir=RESULTS_DIR, batch=None):
    """AC1~5의 상태(통과/실패/미실행, AC4는 표본 부족 포함)와 숫자를 돌려준다.
    결과 파일이 없는 기준은 통과가 아니라 '미실행'이다.
    batch를 주면 그 실행 묶음의 결과만 채점한다 (최종 평가는 "final")."""
    results = _load_results(results_dir, batch)
    missing = {"status": NOT_RUN, "reason": "실행 결과 파일 없음"}
    return {
        "batch": batch,
        "result_files": len(results),
        "AC1": _summarize_ac1(),
        "AC2": _summarize_ac2(results) if results else missing,
        "AC3": _summarize_ac3(results) if results else {**missing, "prepared": _ac3_prepared()},
        "AC4": _summarize_ac4(results),
        "AC5": _summarize_ac5(results) if results else missing,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description="테스트 주제 실행과 인수 기준 정리")
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run", help="테스트 주제 5개 실행 (실제 API 사용)")
    run.add_argument("--repeats", type=int, default=2)
    run.add_argument("--batch", help="실행 묶음 이름 (예: final)")
    summary = commands.add_parser("summary", help="저장된 결과로 AC1~5 정리")
    summary.add_argument("--batch", help="이 묶음의 결과만 채점 (예: final). 없으면 저장된 결과 전체")
    options = parser.parse_args(argv)
    if options.command == "run":
        paths = run_topics(TOPICS, options.repeats, options.batch)
        print(f"결과 파일 {len(paths)}/{len(TOPICS) * options.repeats}개")
        for path in paths:
            print(path)
        return 0 if len(paths) == len(TOPICS) * options.repeats else 1
    print(json.dumps(summarize_acceptance(batch=options.batch), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
