"""결과 보기 전용 웹 서버 (PLAN.md 3.7). 파이썬 표준 라이브러리만 쓴다.

실행: python web/server.py  →  http://127.0.0.1:8000
결과 파일과 기록장은 읽기만 한다. 새 리서치를 실행하는 기능은 없다 (R17).
"""

import argparse
import json
import re
import subprocess
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

WEB = Path(__file__).resolve().parent
ROOT = WEB.parent
RESULTS_DIR = ROOT / "eval" / "results"
FINAL = "final"
INSUFFICIENT = "근거 부족"
# 차수마다 고친 이유를 PLAN.md에서 그대로 찾아온다. 문장이 바뀌어 못 찾으면 화면에 "없음"으로 나온다.
PLAN_REASONS = {
    1: r"^- (12/18 조정: .+)$",
    2: r"^- (12/19 조정: .+)$",
    3: r"^- (12/19 보완: .+)$",
    4: r"12/19 추가: (3차 실행에서 .+? 확인\.)",
    FINAL: r"12/19 (4차 실행에서 확인: .+? 끝남\.)",
}
STATIC = {
    "/": ("index.html", "text/html"),
    "/style.css": ("style.css", "text/css"),
    "/app.js": ("app.js", "text/javascript"),
}


def load_runs():
    """결과 파일을 이름(시각) 순으로 읽는다. 저장 중이라 아직 읽을 수 없는 파일은 unreadable로 알린다."""
    runs, unreadable = {}, []
    for path in sorted(RESULTS_DIR.glob("*.json")):
        try:
            runs[path.stem] = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            unreadable.append(path.name)
    return runs, unreadable


def numbered_runs():
    """(파일 이름, 결과, 차수) 목록. 차수는 묶음 이름이 없는 결과에만 있다.
    차수는 파일에 없으므로 순서로 정한다: 주제 T1이 나올 때마다 새 차수가 시작된다. 그 전은 0(첫 실행)."""
    runs, unreadable = load_runs()
    items, round_number = [], 0
    for file_id, run in runs.items():
        if run.get("batch") is None and run.get("topic_id") == "T1":
            round_number += 1
        items.append((file_id, run, round_number if run.get("batch") is None else None))
    return items, unreadable


def korean_names(runs):
    """{성분 이름(소문자): 한글 이름}. 모든 실행의 aliases에서 먼저 저장된 한글 이름을 쓴다. 영어 이름만 저장된 성분은 넣지 않는다.
    번역하지 않고 저장된 글자만 쓴다. aliases는 진행 기록의 입력값에만 남아서, "저장 s5"의 출처 번호로 성분과 잇는다."""
    found = {}
    for run in runs:
        by_id = {s["source_id"]: s for s in run.get("sources") or []}
        for step in run.get("trace") or []:
            saved = re.fullmatch(r"저장 (s\d+)", step.get("result_summary") or "")
            source = by_id.get(saved.group(1)) if saved and step.get("tool") == "save_source" else None
            if not source or re.search("[가-힣]", source["ingredient"]):
                continue
            args = step.get("args_summary") or ""
            given = re.search(r"(?:^|, )ingredient=(.*?)(?=, \w+=|$)", args)
            aliases = re.search(r"(?:^|, )aliases=\[([^\]]*)", args)
            # 입력값은 80자에서 잘려 저장되므로, 따옴표가 닫힌 온전한 이름만 쓴다
            names = ([given.group(1)] if given else []) + (re.findall(r'"([^"]*)"', aliases.group(1)) if aliases else [])
            key = source["ingredient"].lower()
            for name in map(str.strip, names):
                # "상표명 PDRN"처럼 원래 이름에 말을 붙인 것은 뺀다
                if re.search("[가-힣]", name) and key not in name.lower():
                    found.setdefault(key, name)
    return found


def list_runs():
    """실행 고르기 목록."""
    items, unreadable = numbered_runs()
    keys = ("batch", "topic_id", "topic", "run_number", "started_at")
    return {
        "final_batch": FINAL,
        "korean_names": korean_names(run for _, run, _ in items),
        "runs": [
            {"id": file_id, "round": number, "idea_count": len(run.get("content_ideas") or []), **{k: run.get(k) for k in keys}}
            for file_id, run, number in items
        ],
        "unreadable": unreadable,
    }


def _commits():
    """커밋 기록 (해시, 시각, 제목). 결과 파일만 올린 커밋도 들어 있다. git을 쓸 수 없으면 빈 목록."""
    try:
        done = subprocess.run(
            ["git", "log", "--date=format-local:%Y-%m-%dT%H:%M:%S", "--format=%h%x09%ad%x09%s", "--", "*.py", "rules"],
            cwd=ROOT, capture_output=True, encoding="utf-8", timeout=20, check=True,
        )
    except (OSError, subprocess.SubprocessError) as error:
        print(f"git log: {error}", file=sys.stderr)
        return []
    return [line.split("\t", 2) for line in done.stdout.splitlines()]


def history():
    """1차~final의 합계와, 그 차수가 시작되기 직전의 코드 커밋. 첫 실행(주제 1개)은 비교에 넣지 않는다."""
    groups = {}
    for _, run, number in numbered_runs()[0]:
        key = number if run.get("batch") is None else run["batch"]
        if key == FINAL or (isinstance(key, int) and key > 0):
            groups.setdefault(key, []).append(run)
    plan = (ROOT / "PLAN.md").read_text(encoding="utf-8")
    commits = _commits()
    rounds = []
    for key in sorted(groups, key=lambda k: (k == FINAL, k)):
        runs = groups[key]
        started = min(run["started_at"] for run in runs)
        commit = max((c for c in commits if c[1] <= started), key=lambda c: c[1], default=None)
        reason = re.search(PLAN_REASONS[key], plan, re.MULTILINE) if key in PLAN_REASONS else None
        rounds.append(
            {
                "key": key,
                "started_at": started,
                "runs": len(runs),
                "topics": sorted({run["topic_id"] for run in runs}),
                "trend_count": sum(c["category"] != INSUFFICIENT for run in runs for c in run["ingredient_cards"]),
                "idea_count": sum(len(run["content_ideas"]) for run in runs),
                # 한 실행 안에서 같은 링크는 1번만 센다
                "grade_1_2_count": sum(len({s["url"] for s in run["sources"] if s["grade"] in (1, 2)}) for run in runs),
                "commit": {"hash": commit[0], "date": commit[1], "subject": commit[2]} if commit else None,
                "plan_reason": re.sub(r"[`*]", "", reason.group(1)) if reason else None,
            }
        )
    return {"rounds": rounds}


def ai_judge():
    """가장 최근 AI 채점 요약 (eval/results/judge/*_summary.json). 기준 수는 eval/judge.py의 값을 읽는다. 없으면 None."""
    path = max((RESULTS_DIR / "judge").glob("*_summary.json"), key=lambda p: p.name, default=None)
    if path is None:
        return None
    summary = json.loads(path.read_text(encoding="utf-8"))
    code = (ROOT / "eval" / "judge.py").read_text(encoding="utf-8")
    limits = dict(re.findall(r"^(SAMPLE_SIZE|PASS_COUNT) = (\d+)", code, re.MULTILINE))
    return {
        **{k: summary[k] for k in ("agree_count", "comparable_count", "agreement_rate", "failed_count", "ai_alone_allowed")},
        "failed_numbers": [item["number"] for item in summary["items"] if item["ai"] is None],
        "pass_count": int(limits["PASS_COUNT"]),
        "sample_size": int(limits["SAMPLE_SIZE"]),
    }


def acceptance():
    """python eval/run_eval.py summary --batch final 을 그대로 실행한 결과에 AI 채점 요약(ai_judge)을 더해 돌려준다."""
    venv_python = ROOT / ".venv" / "bin" / "python"
    python = str(venv_python) if venv_python.exists() else sys.executable
    done = subprocess.run(
        [python, "-B", "eval/run_eval.py", "summary", "--batch", FINAL],
        cwd=ROOT, capture_output=True, encoding="utf-8", timeout=60,
    )
    if done.returncode != 0:
        print(done.stderr, file=sys.stderr)
        raise RuntimeError("run_eval.py summary 실행 실패")
    return {**json.loads(done.stdout), "ai_judge": ai_judge()}


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        path = unquote(urlparse(self.path).path)
        try:
            if path in STATIC:
                name, content_type = STATIC[path]
                return self._send(200, (WEB / name).read_bytes(), content_type)
            if path == "/api/runs":
                return self._json(200, list_runs())
            if path.startswith("/api/runs/"):
                # 폴더에 실제로 있는 이름과 비교하므로 다른 경로의 파일은 열 수 없다
                file_id = path.removeprefix("/api/runs/")
                match = next((p for p in RESULTS_DIR.glob("*.json") if p.stem == file_id), None)
                if match:
                    return self._json(200, json.loads(match.read_text(encoding="utf-8")))
            elif path == "/api/history":
                return self._json(200, history())
            elif path == "/api/acceptance":
                return self._json(200, acceptance())
            return self._json(404, {"error": "찾을 수 없음"})
        except ConnectionError:
            pass  # 응답을 받기 전에 브라우저가 화면을 떠났다
        except (OSError, ValueError, KeyError, TypeError, RuntimeError, subprocess.SubprocessError) as error:
            print(f"{path}: {error}", file=sys.stderr)
            return self._json(500, {"error": "결과를 읽지 못함"})

    def _json(self, status, data):
        self._send(status, json.dumps(data, ensure_ascii=False).encode("utf-8"), "application/json")

    def _send(self, status, body, content_type):
        self.send_response(status)
        self.send_header("Content-Type", f"{content_type}; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


def main():
    parser = argparse.ArgumentParser(description="결과 보기 전용 웹 서버")
    parser.add_argument("--host", default="127.0.0.1", help="같은 와이파이의 휴대폰에서 보려면 0.0.0.0")
    parser.add_argument("--port", type=int, default=8000)
    options = parser.parse_args()
    server = ThreadingHTTPServer((options.host, options.port), Handler)
    print(f"http://{options.host}:{options.port}  (끝내기: Ctrl+C)", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
