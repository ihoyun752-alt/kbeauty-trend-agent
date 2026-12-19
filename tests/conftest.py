"""테스트 공통 도구 (PLAN.md 3.6).

- A층(함수 계약 테스트): import_app()으로 앱 모듈을 불러온다. 앱 코드가 없으면 ImportError로 실패한다.
- B층(저장된 결과 검사): eval/results/*.json을 읽는다. 결과 파일이 없으면 건너뛴다(skip = "미실행").
  B층은 앱 코드로 다시 계산하지 않고, 이 파일의 독립 검사 함수로 확인한다.
- 실제 API(OpenRouter, Tavily)는 부르지 않는다.
"""

import csv
import importlib
import json
import re
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import urlparse

import pytest

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "tests" / "fixtures"
RESULTS_DIR = ROOT / "eval" / "results"
FINAL_BATCH = "final"  # 12/19 요구사항 변경: 최종 평가는 최종 코드로 실행한 묶음만 대상 (PLAN.md 1장)
RULES = ROOT / "rules"
MEMORY = ROOT / "memory"

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# 테스트 기준일. A층 날짜 테스트는 이 날짜를 today로 넘긴다 (PLAN.md 3.2 check_source).
TEST_TODAY = date(2026, 12, 12)

# R28 분류별 콘텐츠 방향 (REQUIREMENTS.md R28). B층 독립 검사용.
DIRECTION_RULES = {
    "한국에서는 흔하지만 미국에서 뜨는 성분": "미국에서 주목받는 한국 성분",
    "미국에서 먼저 뜨는 성분": "미국에서 먼저 주목받는 성분 미리 보기",  # 12/19 요구사항 변경 (R28)
    "양쪽 모두 유명한 성분": "같이 쓰면 좋은 조합, 제품 고르는 법 등 새로운 관점",
    "근거 부족": None,
}
INSUFFICIENT = "근거 부족"

# 두 단계 국가 도메인 (회사 단위 도메인을 구할 때 사용)
_TWO_LEVEL_SUFFIXES = ("co.kr", "or.kr", "go.kr", "ac.kr", "ne.kr", "re.kr", "co.uk", "com.au")


# ---------- 공통 읽기 ----------

def import_app(module_name):
    """앱 모듈을 불러온다. 없으면 ImportError가 그대로 올라가 테스트가 실패한다."""
    return importlib.import_module(module_name)


def load_fixture(name):
    """tests/fixtures/의 JSON을 읽는다. 테스트용 가상 데이터 표시가 있는지 확인한다."""
    data = json.loads((FIXTURES / name).read_text(encoding="utf-8"))
    assert data.get("_test_data") is True, f"{name}에 테스트용 가상 데이터 표시가 없습니다"
    return data


def load_fixture_csv(name):
    """'#'으로 시작하는 줄은 설명 주석으로 보고 건너뛴다."""
    lines = (FIXTURES / name).read_text(encoding="utf-8").splitlines()
    rows = [line for line in lines if not line.startswith("#")]
    return list(csv.DictReader(rows))


def fixture_text(name):
    return (FIXTURES / name).read_text(encoding="utf-8")


def load_rule_lines(name):
    """rules/의 TXT 목록. 빈 줄과 '#' 주석 줄은 뺀다."""
    lines = (RULES / name).read_text(encoding="utf-8").splitlines()
    return [line.strip() for line in lines if line.strip() and not line.strip().startswith("#")]


def load_grades():
    return json.loads((RULES / "source_grades.json").read_text(encoding="utf-8"))["sources"]


# ---------- B층: 결과 파일 ----------

def _result_files():
    if not RESULTS_DIR.exists():
        return []
    return sorted(RESULTS_DIR.glob("*.json"))


@pytest.fixture
def results():
    """eval/results/의 final 묶음 실행 결과 목록. 없으면 '미실행'으로 건너뛴다."""
    loaded = [json.loads(f.read_text(encoding="utf-8")) for f in _result_files()]
    final = [r for r in loaded if r.get("batch") == FINAL_BATCH]
    if not final:
        pytest.skip("미실행: eval/results/에 final 묶음 실행 결과가 없음")
    return final


@pytest.fixture
def memory_ideas():
    """memory/의 아이디어 본문(research_log)과 상태(user_notes)를 idea_id로 합친다. 없으면 건너뛴다."""
    log_path = MEMORY / "research_log.json"
    notes_path = MEMORY / "user_notes.json"
    if not (log_path.exists() and notes_path.exists()):
        pytest.skip("미실행: memory/research_log.json 또는 user_notes.json이 없음")
    log = json.loads(log_path.read_text(encoding="utf-8"))
    notes = json.loads(notes_path.read_text(encoding="utf-8"))
    return merge_ideas(log, notes)


def merge_ideas(log, notes):
    """research_log의 아이디어 본문에 user_notes의 상태를 idea_id로 붙인다 (PLAN.md 2.1)."""
    status = {item["idea_id"]: item["status"] for item in notes.get("ideas", [])}
    merged = []
    for run in log.get("runs", []):
        for idea in run.get("content_ideas", []):
            merged.append({**idea, "status": status.get(idea["idea_id"], "보관")})
    return merged


def evidence_sources(result, card):
    """성분 카드가 근거로 쓴 출처 목록."""
    by_id = {s["source_id"]: s for s in result.get("sources", [])}
    return [by_id[sid] for sid in card.get("source_ids", []) if sid in by_id]


def run_date(result):
    return datetime.fromisoformat(result["started_at"]).date()


# ---------- B층: 독립 검사 함수 ----------

def host_of(url):
    return (urlparse(url).hostname or "").lower()


def domain_matches(host, rule_domain):
    """정확히 같거나 하위 도메인('.'이 앞에 붙은 경우)일 때만 일치 (REQUIREMENTS.md R39)."""
    host, rule_domain = host.lower(), rule_domain.lower()
    return host == rule_domain or host.endswith("." + rule_domain)


def company_domain(url):
    """같은 회사 판정용 도메인. 하위 도메인은 같은 회사로 본다 (PLAN.md 4.1, 예: m.wwd.com = wwd.com)."""
    labels = host_of(url).split(".")
    if len(labels) >= 3 and ".".join(labels[-2:]) in _TWO_LEVEL_SUFFIXES:
        return ".".join(labels[-3:])
    return ".".join(labels[-2:])


def normalize_title(title):
    """제목 정규화: 공백·기호 제거, 소문자 (PLAN.md 4.1 R41)."""
    return re.sub(r"[\W_]+", "", (title or "").lower())


def distinct_count(sources):
    """같은 회사(도메인) 또는 같은 기사(정규화 제목)는 1곳으로 센다."""
    groups = []
    for s in sources:
        key_company = company_domain(s["url"])
        key_title = normalize_title(s.get("title"))
        for g in groups:
            if key_company in g["companies"] or (key_title and key_title in g["titles"]):
                g["companies"].add(key_company)
                g["titles"].add(key_title)
                break
        else:
            groups.append({"companies": {key_company}, "titles": {key_title}})
    return len(groups)


# 12/15 요구사항 변경으로 바꿈 (R39): 쇼핑 성격 주소 패턴은 article_pattern에 맞아도 항상 제외한다.
ALWAYS_EXCLUDED_PATTERNS = ("/shop/", "/shopping/", "/product/")


def is_excluded_url(url):
    """제외 대상인지 (R39·R40).
    /shop/, /shopping/, /product/는 article_pattern에 맞아도 항상 제외한다 (12/15 요구사항 변경).
    그다음 source_grades.json 매체는 article_pattern을 확인하고, 맞으면 나머지 제외 패턴은 보지 않는다.
    맞지 않으면 기사가 아니므로 제외."""
    host = host_of(url)
    path = urlparse(url).path
    if any(p in path for p in ALWAYS_EXCLUDED_PATTERNS):
        return True
    for media in load_grades():
        if domain_matches(host, media["domain"]) and media.get("article_pattern"):
            return re.search(media["article_pattern"], url) is None
    for rule in load_rule_lines("excluded_sources.txt"):
        if rule.startswith("/"):
            if rule in urlparse(url).path:
                return True
        elif domain_matches(host, rule):
            return True
    return False


def within_12_months(date_text, reference):
    if not date_text:
        return False
    published = date.fromisoformat(date_text)
    return reference - timedelta(days=365) <= published <= reference


def banned_phrases_in(text):
    """띄어쓰기를 지우고 비교한다 (PLAN.md 3.2 check_wording)."""
    squeezed = re.sub(r"\s+", "", text or "")
    return [p for p in load_rule_lines("prohibited_phrases.txt") if re.sub(r"\s+", "", p) in squeezed]
