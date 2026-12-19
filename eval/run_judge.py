"""AI 채점 실행: 사람이 확인한 문장 30개를 3번 채점하고 사람 판단과 비교한다 (PLAN.md 3.4, 4.4).

실행:
  python eval/run_judge.py    # 실제 API 사용 (유료 채점자 모델, 문장 30개 x 3번)

- 사람 판단 30개가 모두 있어야 시작한다. 사람이 AI 결과를 보기 전에 판단을 끝내야 하기 때문이다.
- eval/human_labels.csv는 읽기만 한다.
- 기사 본문은 저장하지 않고 글자 수만 남긴다 (R45).
- 여기서 나오는 일치율은 채점자를 믿을 수 있는지 보는 값(②)이며, AC1 통과 여부(①)와는 다르다.
"""

import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import model_api
import tools
from eval import judge, run_eval

# eval/results/*.json은 주제 실행 결과로 읽히므로 하위 폴더에 따로 둔다
JUDGE_DIR = run_eval.RESULTS_DIR / "judge"
ROUNDS = 3
# 사람은 기사 전체를 보고 판단하므로 에이전트의 4,000자 제한 대신 넉넉히 읽는다
MAX_SOURCE_CHARS = 60000


def load_ready_labels(path):
    """채점할 사람 판단 30개. 빠졌거나 값이 잘못됐으면 시작하지 않는다."""
    judged, unverifiable = run_eval.load_human_labels(path)
    wrong = [f"{r['number']}번({r['judgment']!r})" for r in judged if r["judgment"] not in judge.VALID_JUDGMENTS]
    if wrong:
        raise ValueError(f"judgment 값이 잘못된 문장: {', '.join(wrong)}")
    if len(judged) != judge.SAMPLE_SIZE:
        raise ValueError(f"사람 판단이 {len(judged)}/{judge.SAMPLE_SIZE}개라 AI 채점을 시작하지 않음 (확인불가 {unverifiable}개 제외)")
    return judged, unverifiable


def fetch_sources(labels):
    """문장에 연결된 모든 출처 본문을 URL마다 한 번씩 가져온다. 반환: {url: read_page 결과}."""
    urls = dict.fromkeys(url for row in labels for url in judge.split_source_urls(row["source_url"]))
    return {url: tools.read_page(url, max_chars=MAX_SOURCE_CHARS) for url in urls}


def judge_row(row, pages):
    """문장 하나를 연결된 모든 출처로 한 번 채점한다. 본문이 없는 출처가 있으면 채점하지 않는다."""
    urls = judge.split_source_urls(row["source_url"])
    missing = [f"본문 없음: {url} ({pages[url]['error'] or '빈 본문'})" for url in urls if not pages[url]["text"].strip()]
    if missing or not urls:
        return {"status": judge.FAILED, "judgment": None, "errors": missing or ["연결된 출처 없음"]}
    return judge.judge_sentence(row["claim_text"], [pages[url]["text"] for url in urls])


def _save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def run_judge(labels_path=run_eval.HUMAN_LABELS, out_dir=JUDGE_DIR):
    """문장 30개를 ROUNDS번 채점해 회차마다 파일 하나씩, 비교 결과를 파일 하나로 저장한다."""
    labels, unverifiable = load_ready_labels(labels_path)
    labels_hash = hashlib.sha256(Path(labels_path).read_bytes()).hexdigest()
    started = datetime.now()
    judge_id = started.strftime("%Y-%m-%dT%H-%M-%S")
    pages = fetch_sources(labels)
    for url, page in pages.items():
        if not page["text"].strip():
            print(f"본문을 가져오지 못함: {url} ({page['error'] or '빈 본문'})", flush=True)

    by_row = [[] for _ in labels]
    files = []
    for number in range(1, ROUNDS + 1):
        for runs, row in zip(by_row, labels):
            runs.append(judge_row(row, pages))
        path = Path(out_dir) / f"{judge_id}_round{number}.json"
        _save(path, {
            "judge_id": judge_id,
            "round": number,
            "model": model_api.JUDGE_MODEL,
            "results": [{"number": row["number"], "claim_text": row["claim_text"], **runs[-1]} for row, runs in zip(labels, by_row)],
        })
        files.append(path)
        print(f"{number}/{ROUNDS}회 저장: {path}", flush=True)

    ai_labels = [judge.combine_runs(runs) for runs in by_row]
    comparison = judge.compare_with_human(labels, ai_labels)
    for item, row, ai in zip(comparison["items"], labels, ai_labels):
        item.update(number=row["number"], ai_rounds=ai["results"])
    summary = {
        "judge_id": judge_id,
        "model": model_api.JUDGE_MODEL,
        "started_at": started.isoformat(timespec="seconds"),
        "finished_at": datetime.now().isoformat(timespec="seconds"),
        "human_labels_sha256": labels_hash,
        "unverifiable": unverifiable,
        "sources": [{"url": u, "chars": len(p["text"]), "truncated": p["truncated"], "error": p["error"]} for u, p in pages.items()],
        **comparison,
    }
    path = Path(out_dir) / f"{judge_id}_summary.json"
    _save(path, summary)
    return summary, [*files, path]


def format_summary(summary):
    """화면에 보여줄 사람-AI 일치율(②)."""
    count, rate = summary["comparable_count"], summary["agreement_rate"]
    shown = "계산 불가 (비교할 문장 없음)" if rate is None else f"{summary['agree_count']}/{count} ({rate:.1%})"
    lines = [
        f"사람-AI 일치율: {shown}",
        f"채점 실패: {summary['failed_count']}개, 3번 결과가 서로 달랐던 문장: {summary['disagreement_count']}개",
        f"확인불가로 뺀 문장: {summary['unverifiable']}개",
        f"AI 채점만으로 써도 되는가: {'가능' if summary['ai_alone_allowed'] else '불가'} "
        f"(비교 {judge.SAMPLE_SIZE}개, 일치 {judge.PASS_COUNT}개 이상일 때만)",
    ]
    for item in summary["items"]:
        if item["agree"] is not True:
            ai = item["ai"] or judge.FAILED
            lines.append(f"- {item['number']}번: 사람 {item['human']} / AI {ai} (3번: {', '.join(item['ai_rounds'])})")
    return "\n".join(lines)


def main():
    try:
        summary, files = run_judge()
    except (OSError, ValueError) as error:
        print(f"중단: {error}")
        return 1
    print(format_summary(summary))
    print(f"비교 결과: {files[-1]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
