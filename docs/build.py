"""GitHub Pages용 정적 화면을 만든다. 서버 없이 docs/ 폴더만으로 화면 5개가 뜬다.

실행: .venv/bin/python docs/build.py
web/server.py가 /api로 주던 값을 그대로 계산해 docs/data/*.json으로 저장하고,
web/의 index.html·app.js·style.css를 복사하면서 /api 주소만 JSON 파일 주소로 바꾼다.
web/과 결과 파일은 읽기만 한다. 결과 파일은 git에 커밋된 것만 쓴다 (커밋 전 결과는 공개하지 않음).
"""

import json
import shutil
import subprocess
import sys
from pathlib import Path

DOCS = Path(__file__).resolve().parent
ROOT = DOCS.parent
sys.path.insert(0, str(ROOT / "web"))
import server  # noqa: E402  (web/server.py의 계산을 그대로 쓴다)


def tracked_results():
    """git에 커밋된 eval/results/*.json 이름(확장자 뺀 것)."""
    done = subprocess.run(
        ["git", "ls-files", "--", "eval/results/*.json"],
        cwd=ROOT, capture_output=True, encoding="utf-8", check=True,
    )
    return {Path(line).stem for line in done.stdout.splitlines() if Path(line).parent.name == "results"}


def load_tracked_runs():
    runs, unreadable = server_load_runs()
    keep = tracked_results()
    return {k: v for k, v in runs.items() if k in keep}, unreadable


server_load_runs = server.load_runs
server.load_runs = load_tracked_runs

# web/app.js에서 바꿀 곳: (원래 글, 바꿀 글, 나와야 하는 횟수)
APP_CHANGES = [
    ("// 화면의 값은 모두 /api(결과 파일, run_eval.py summary)에서 온다.",
     "// docs/build.py가 web/app.js에서 만든 파일이다. 직접 고치지 말고 web/app.js를 고친 뒤 build.py를 다시 실행한다.\n"
     "// 화면의 값은 모두 data/*.json(결과 파일, run_eval.py summary를 미리 뽑은 것)에서 온다.", 1),
    ('getJSON("/api/runs")', 'getJSON("data/runs.json")', 2),
    ("`/api/runs/${encodeURIComponent(current)}`", "`data/runs/${encodeURIComponent(current)}.json`", 1),
    ('api: "/api/acceptance"', 'api: "data/acceptance.json"', 1),
    ('api: "/api/history"', 'api: "data/history.json"', 1),
    ('''  const help = error?.status === 404
    ? "서버가 예전 코드로 켜져 있을 수 있습니다. 서버를 끄고(Ctrl+C) python web/server.py 로 다시 켠 뒤 불러오세요."
    : "실행 결과를 저장하는 중이거나 서버가 꺼져 있을 수 있습니다. 서버를 확인하고 다시 불러오세요.";''',
     '  const help = "데이터 파일을 읽지 못했습니다. 인터넷 연결을 확인하고 다시 불러오세요.";', 1),
    ("setInterval(refreshList, 30000);\n", "", 1),  # 정적 화면은 새 결과가 생기지 않는다
]
HTML_CHANGES = [
    ('href="/style.css"', 'href="style.css"', 1),
    ('src="/app.js"', 'src="app.js"', 1),
]


def rewrite(text, changes, name):
    for old, new, count in changes:
        found = text.count(old)
        if found != count:
            raise SystemExit(f"{name}: '{old[:40]}' 가 {found}번 있음 (기대 {count}번). web/ 코드가 바뀌었으면 build.py를 고칠 것")
        text = text.replace(old, new)
    return text


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def main():
    data = DOCS / "data"
    if data.exists():
        shutil.rmtree(data)
    runs = server.list_runs()
    write_json(data / "runs.json", runs)
    for item in runs["runs"]:
        source = server.RESULTS_DIR / f"{item['id']}.json"
        write_json(data / "runs" / f"{item['id']}.json", json.loads(source.read_text(encoding="utf-8")))
    write_json(data / "history.json", server.history())
    write_json(data / "acceptance.json", server.acceptance())

    web = ROOT / "web"
    (DOCS / "app.js").write_text(rewrite(web.joinpath("app.js").read_text(encoding="utf-8"), APP_CHANGES, "app.js"), encoding="utf-8")
    (DOCS / "index.html").write_text(rewrite(web.joinpath("index.html").read_text(encoding="utf-8"), HTML_CHANGES, "index.html"), encoding="utf-8")
    shutil.copyfile(web / "style.css", DOCS / "style.css")
    (DOCS / ".nojekyll").write_text("", encoding="utf-8")  # GitHub Pages가 파일을 가공하지 않고 그대로 내보내게 한다
    print(f"실행 {len(runs['runs'])}개, 읽지 못한 파일 {runs['unreadable']}")


if __name__ == "__main__":
    main()
