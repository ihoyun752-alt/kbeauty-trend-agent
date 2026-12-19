"""에이전트 반복 구조 (PLAN.md 3.3, REQUIREMENTS.md 2장).

- 매 반복마다 LLM이 도구 설명을 보고 다음 도구를 고른다. 검색·읽기·검사·저장의 순서와 횟수는 코드가 정하지 않는다.
- 코드가 하는 일: 도구 실행, 한도 관리(성분 5 / 검색 30 / 도구 70), 멈춤 판단(R34), 규칙 검사,
  분류(classify_ingredient), 방향(pick_direction), 콘텐츠 검사(validate_content_idea).
- 도구를 고른 이유는 LLM이 도구 인자 "reason"으로 직접 적는다. 코드는 이유를 지어내지 않는다.
- plan_changed는 코드가 직전 관찰(제외된 출처, 한쪽 나라 자료 없음 등)을 보고 기록한다.
"""

import argparse
import copy
import json
import re
import sys
import time
from datetime import datetime
from pathlib import Path

import model_api
import tools

ROOT = Path(__file__).resolve().parent
MEMORY_DIR = ROOT / "memory"
RESULTS_DIR = ROOT / "eval" / "results"

# 잠정 한도 (PLAN.md 4.2)
MAX_INGREDIENTS = 5
MIN_CANDIDATES = 3      # 미국 출처 2곳 이상인 저장된 후보가 이만큼 있어야 R34 멈춤 조건을 확인한다 (12/19)
MAX_SEARCHES = 30       # 12/19 조정: 20 → 30
MAX_TOOL_CALLS = 70     # 12/18 조정: 50 → 70
MAX_NUDGES = 3          # LLM이 도구 없이 멈추려 할 때 다시 안내하는 최대 횟수
MAX_REWRITES = 2        # 콘텐츠 문구 다시 쓰기 최대 횟수
GRACE_ROUNDS = 3        # 검색 뒤 멈춤 판단을 미루는 최대 반복 수 (검사·저장 기회)
LAST_CHANCE_CALLS = 3   # 도구 호출이 이만큼 이하로 남으면 검색하지 않고 검사·저장에 쓰게 한다
LAST_CHANCE_MESSAGE = "남은 도구 호출이 {left}회뿐이다. 새 검색은 하지 않는다. 남은 기회로 결과를 검사하고 저장하라."
THRESHOLDS = {"many": 2}  # 나라별 2곳 이상 = 많음 (잠정)

INSUFFICIENT = "근거 부족"
CAT_KR_COMMON = "한국에서는 흔하지만 미국에서 뜨는 성분"
CAT_US_FIRST = "미국에서 먼저 뜨는 성분"
CAT_BOTH = "양쪽 모두 유명한 성분"

# R28 분류별 콘텐츠 방향
DIRECTIONS = {
    CAT_KR_COMMON: "미국에서 주목받는 한국 성분",
    CAT_US_FIRST: "미국에서 먼저 주목받는 성분 미리 보기",  # 12/19 요구사항 변경
    CAT_BOTH: "같이 쓰면 좋은 조합, 제품 고르는 법 등 새로운 관점",
    INSUFFICIENT: None,
}

# 이름이 바뀐 방향. 지난 기록의 옛 이름도 같은 방향으로 보고 중복·완료 주제를 가려낸다.
RENAMED_DIRECTIONS = {"곧 한국에도 올 성분 미리 알기": DIRECTIONS[CAT_US_FIRST]}

# PLAN.md 4.1 분류 해석 한계 (결과 설명에 함께 표시)
NOTES = {
    CAT_US_FIRST: "조사한 자료 안에서 미국 출처는 충분하고 한국 출처는 적었다는 뜻이다. 한국 시장에서 관심이 없다거나 미국에서 먼저 유행했다고 단정하지 않는다.",
    CAT_BOTH: "조사 자료에서 양국 모두 확인된다는 뜻이며, 소비자 인지도나 판매량을 입증하지 않는다.",
    CAT_KR_COMMON: "'한국에서 흔하다'는 한국 출처 수에 기반한 제한적 판단이며, 소비자 인지도나 시장 전체 보편성을 입증하지 않는다.",
}
FLAG_NO_BODY = "본문 확인 불가"
FLAG_NO_LOCAL = "미국 현지 출처 없음(KOTRA·한국 매체뿐)"

TOPIC_IDS = {
    "미국·한국의 전반적인 스킨케어 신흥 성분(K-뷰티 성분 포함)": "T1",
    "피부 장벽 및 진정 성분 트렌드": "T2",
    "안티에이징 및 피부 탄력 성분 트렌드": "T3",
    "브라이트닝 및 피부 톤 관리 성분 트렌드": "T4",
    "클린뷰티 및 자연 유래 성분 트렌드": "T5",
}

EXPERIENCE_WORDS = ["내돈내산", "직접 써봤", "써본 후기", "직접 사서"]  # R33
# 한국 출시 여부·시기를 단정하는 표현. 한국 출처가 적다는 것만으로는 근거가 없다 (R32)
KR_ABSENCE_PHRASES = ["상륙 전", "아직 한국에 없", "한국에는 없", "곧 한국에", "한국에도 곧"]
BUZZ_EVIDENCE_WORDS = ["품절", "인기", "sold out", "sell out", "sells out", "viral", "best-selling", "bestseller", "best seller"]

SYSTEM_PROMPT = """너는 미국과 한국의 스킨케어 성분 트렌드를 실제 웹 자료로 조사하는 리서치 에이전트다.
목표: 근거가 확실한 미국·한국 성분 트렌드를 찾는다. 분류와 콘텐츠 작성은 조사가 끝난 뒤 프로그램이 따로 한다. 너는 조사만 한다.
오늘 날짜: {today}. 최근 12개월 이내 자료만 근거가 된다(오늘 날짜 기준).

[행동 방식]
- 매번 관찰(검색 결과, 읽은 본문, 검사 결과, 남은 한도)을 보고 다음에 쓸 도구를 스스로 고른다. 정해진 순서는 없다.
- 도구를 부를 때마다 reason 인자에 "왜 지금 이 도구를 고르는지"를 직전 관찰을 근거로 한 줄로 적는다.
- 후보 성분은 최대 5개다. 검색 결과에 실제로 나온 성분만 후보로 삼는다. 출처를 저장한 성분만 후보로 세며, 미국 출처가 서로 다른 2곳 이상인 후보가 3개 이상이어야 조사를 마칠 수 있다.
- 후보 성분은 원료 회사의 상표명이 아니라 소비자가 아는 성분 이름으로 고른다(예: PDRN, 스피큘, 세라마이드).
- 같은 성분은 실행 내내 한 이름으로 적고, 영어·한국어 표기처럼 다른 이름은 save_source의 aliases에 적는다(예: 스피큘 ↔ spicule).
- search_news를 부를 때 target_ingredients에 이 검색으로 확인하려는 후보 성분을 적는다(처음 넓게 탐색할 때는 빈 목록).
- 후보 성분마다 미국(영어 검색어)과 한국(한국어 검색어)을 각각 한 번 이상 검색한다.
- 1~2등급 출처가 부족하면 search_news의 grade_1_2_only를 true로 해서 1~2등급 매체 안에서만 검색할 수 있다. 쓸지 말지는 네가 정한다.
- 출처는 check_source를 통과한 것만 save_source로 저장한다. 성분 이름(또는 aliases)이 그 기사의 검색 요약이나 read_page 본문에 실제로 나와야 저장된다. "날짜 확인 필요"가 나오면 read_page로 본문의 게시일을 확인할 수 있다. 제외된 출처는 버리고 다른 자료를 찾는다.
- 트렌드로 인정되려면 성분마다 서로 다른 출처 2곳 이상, 그중 1곳 이상은 1~2등급이어야 한다. 부족하면 더 찾는다.
- 할 일이 끝났다고 판단하면 도구를 부르지 말고 "조사 완료"라고만 답한다. 멈출지는 프로그램이 최종 판단한다.

[관찰 항목]
- 미국 자료가 해당 성분을 한국 또는 K-뷰티와 연결해 소개하는지 확인한다. 미국 시장 출처를 저장할 때 kbeauty_context를 적는다:
  yes = 본문을 확인했고 성분을 한국·K-뷰티와 직접 연결해 소개함 / no = 본문을 충분히 확인했고 그런 연결이 없음을 확인함 /
  unable_to_verify = 본문을 읽지 못했거나 관련 부분이 잘려 판단할 수 없음.
  충분히 확인 = read_page 결과가 잘리지 않았거나, 잘렸더라도 해당 성분이 나오는 부분은 모두 읽은 경우.
  kbeauty_context를 yes나 no로 적으려면 read_page로 본문을 읽어야 한다. 읽지 않은 출처의 yes·no는 프로그램이 확인 불가로 바꾼다.
  본문을 충분히 읽지 못했다면 연결 내용이 보이지 않아도 no로 적지 않는다. 한국 시장 출처는 kbeauty_context를 null로 둔다.
- 보도자료로 보이는 자료(브랜드 자체 사이트, 보도자료 배포 사이트, 협찬·광고 글)는 근거에서 뺀다. 목록으로 모두 막을 수 없으므로 직접 판단한다.
- 검색·읽기 결과에 없는 사실이나 출처를 만들지 않는다. 링크·제목·날짜는 도구 결과에 나온 그대로만 쓴다. 자기 지식만으로 최신 트렌드를 추측하지 않는다.

[출처 규칙]
- country는 기사가 다루는 시장이다. 미국 시장을 다룬 KOTRA 자료나 한국 매체 기사는 US로 적는다. 같은 매체의 영어판이라도 한국 시장을 다룬 기사는 KR이다. 미국·한국 외 시장을 다룬 기사는 쓰지 않는다.
- summary는 출처 내용을 직접 쓴 한 줄 요약이다. 원문 문장을 그대로 옮기지 않는다. 자료마다 내용이나 수치가 다르면 한쪽만 고르지 말고 차이를 적는다.
- 사용자 메모는 참고만 하고 트렌드의 근거로 쓰지 않는다.
"""

def build_system_prompt(today=None):
    """시스템 프롬프트에 실행 날짜(오늘)를 자동으로 넣는다."""
    return SYSTEM_PROMPT.format(today=(today or datetime.now().date()).isoformat())


WRITER_PROMPT = """너는 한국 인스타그램 릴스 콘텐츠 기획을 돕는다. 주어진 근거 출처 요약만 사용한다.
반드시 지킬 것:
- 방향(direction)은 주어진 그대로 쓴다.
- 필수 항목: titles(썸네일·제목 문구 후보 2~3개), hook(첫 3초 자막이나 대사 한 줄), audience(대상), kr_us_difference(한국·미국 차이 포인트), why_now(왜 지금인지), evidence_source_ids(근거 출처 id 목록, 주어진 id만).
- 짧고 SNS 말투를 써도 된다. 단, 문구 속 사실은 근거와 일치해야 한다. 숫자를 쓰면 근거 있는 성분 개수와 같아야 한다. "미국에서 찾는"은 미국 출처가 있을 때만, "대란"은 미국 출처에 인기·품절 근거가 있을 때만 쓴다.
- 한국 출처가 적다는 것은 한국에 없다는 뜻이 아니다. 한국 출시 여부나 시기를 단정하지 않는다.
- 치료, 완치, 진정, 피부재생, 100% 효과 같은 효능 과장 표현을 쓰지 않는다. "내돈내산"처럼 실제 구매 경험을 말하는 표현을 쓰지 않는다.
- 근거에 없는 사실을 만들지 않는다.
JSON 객체 하나만 답한다. 다른 글은 쓰지 않는다."""

DESCRIBER_PROMPT = """너는 성분 설명을 쓴다. 주어진 출처 요약에 있는 내용만으로 1~2문장을 쓴다.
- 성분의 효과를 단정하지 않는다. 효능 과장 표현(치료, 완치, 진정, 피부재생 등)을 쓰지 않는다.
- 출처 요약에 설명할 근거가 없으면 text를 "설명 확인 안 됨"으로 둔다.
JSON 객체 하나만 답한다: {"text": "...", "source_ids": ["..."]}"""


# ---------- 기록장 ----------

def _read_json(path, default):
    if not Path(path).exists():
        return default
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _write_json(path, data):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def load_memory(memory_dir=MEMORY_DIR):
    """리서치 시작 시 기록장을 먼저 읽는다 (R12). research_log와 user_notes를 idea_id로 합친다."""
    memory_dir = Path(memory_dir)
    log = _read_json(memory_dir / "research_log.json", {"runs": []})
    notes = _read_json(memory_dir / "user_notes.json", {"ideas": [], "memos": []})
    status = {item["idea_id"]: item["status"] for item in notes.get("ideas", [])}
    ideas = []
    for run in log.get("runs", []):
        for idea in run.get("content_ideas", []):
            direction = RENAMED_DIRECTIONS.get(idea.get("direction"), idea.get("direction"))
            ideas.append({**idea, "direction": direction, "status": status.get(idea["idea_id"], "보관")})
    done_topics = sorted({(i["ingredient"], i["direction"]) for i in ideas if i["status"] == "완료"})
    return {
        "runs": log.get("runs", []),
        "ideas": ideas,
        "memos": notes.get("memos", []),
        "done_topics": [list(t) for t in done_topics],
    }


def validate_json_record(record, kind):
    """JSON 데이터의 필수 필드·자료 형식 검증 (PLAN.md 2.1). 반환: {passed, errors}."""
    required = {
        "research_log": {"run_id": str, "date": str, "topic": str, "sources": list, "ingredient_cards": list, "content_ideas": list},
        "user_notes": {"ideas": list, "memos": list},
        "fixture": {"_test_data": bool},
    }[kind]
    errors = []
    for key, expected_type in required.items():
        if key not in record:
            errors.append(f"{key} 없음")
        elif not isinstance(record[key], expected_type):
            errors.append(f"{key} 형식 오류")
    if kind == "fixture" and record.get("_test_data") is not True:
        errors.append("_test_data가 true가 아님")
    return {"passed": not errors, "errors": errors}


def save_research_record(result, memory_dir=MEMORY_DIR):
    """research_log.json에 외부 출처 기록과 에이전트 생성 콘텐츠 아이디어를 날짜별로 저장한다 (R8, R45, R46).
    새 idea_id에만 user_notes.json에 '보관' 상태 기본값을 만든다. 기존 상태·메모는 덮어쓰지 않는다."""
    memory_dir = Path(memory_dir)
    log_path = memory_dir / "research_log.json"
    notes_path = memory_dir / "user_notes.json"
    log = _read_json(log_path, {"runs": []})
    notes = _read_json(notes_path, {"ideas": [], "memos": []})

    run = {
        "run_id": result["run_id"],
        "date": result["started_at"][:10],
        "topic": result["topic"],
        "sources": result["sources"],
        "ingredient_cards": [
            {k: card[k] for k in ("ingredient", "category", "us_count", "kr_count", "r25_met", "kbeauty_context")}
            for card in result["ingredient_cards"]
        ],
        "content_ideas": result["content_ideas"],
    }
    check = validate_json_record(run, "research_log")
    if not check["passed"]:
        raise ValueError(f"research_log 형식 오류: {check['errors']}")
    log["runs"].append(run)

    known = {item["idea_id"] for item in notes["ideas"]}
    for idea in result["content_ideas"]:
        if idea["idea_id"] not in known:
            notes["ideas"].append({"idea_id": idea["idea_id"], "status": "보관"})
    check = validate_json_record(notes, "user_notes")
    if not check["passed"]:
        raise ValueError(f"user_notes 형식 오류: {check['errors']}")

    _write_json(log_path, log)
    _write_json(notes_path, notes)
    return str(log_path)


def update_idea_status(idea_id, status, memory_dir=MEMORY_DIR):
    """사용자 관리 데이터: 아이디어 상태 변경 (R11)."""
    if status not in ("보관", "만들 예정", "완료"):
        raise ValueError("상태는 보관 / 만들 예정 / 완료 중 하나")
    path = Path(memory_dir) / "user_notes.json"
    notes = _read_json(path, {"ideas": [], "memos": []})
    for item in notes["ideas"]:
        if item["idea_id"] == idea_id:
            item["status"] = status
            break
    else:
        notes["ideas"].append({"idea_id": idea_id, "status": status})
    _write_json(path, notes)
    return {"idea_id": idea_id, "status": status}


def add_memo(target_type, target_id, memo, memory_dir=MEMORY_DIR):
    """사용자 관리 데이터: 성분·아이디어 메모 (R10). 트렌드 근거로 쓰지 않는다 (R12)."""
    if target_type not in ("성분", "아이디어"):
        raise ValueError("target_type은 성분 / 아이디어 중 하나")
    path = Path(memory_dir) / "user_notes.json"
    notes = _read_json(path, {"ideas": [], "memos": []})
    entry = {"target_type": target_type, "target_id": target_id, "memo": memo, "date": datetime.now().date().isoformat()}
    notes["memos"].append(entry)
    _write_json(path, notes)
    return entry


# ---------- 분류·방향·검사 (코드) ----------

def classify_ingredient(counts, r25_met, thresholds=THRESHOLDS, us_sources=()):
    """PLAN.md 4.1 초기 분류 규칙 (순서 1~6)과 K-뷰티 맥락 집계(0~5번).
    counts의 US에는 KOTRA·한국 매체의 미국 시장 기사도 포함된다. K-뷰티 맥락 집계는 미국 현지 출처만 대상이다.
    us_sources에는 추가 확인 절차가 끝난 뒤의 최종 kbeauty_context가 들어 있다고 본다."""
    many = thresholds.get("many", 2)
    out = {
        "category": None,
        "insufficient_reason": None,
        "kr_data_shortage": counts.get("KR", 0) < many,
        "interpretation_note": None,
        "kbeauty_context": None,
        "kbeauty_flag_reason": None,
    }
    if not r25_met:
        out.update(category=INSUFFICIENT, insufficient_reason="R25 미충족")
        return out
    if counts.get("US", 0) < many:
        out.update(category=INSUFFICIENT, insufficient_reason="시장 비교 근거 부족")
        return out
    if counts.get("KR", 0) < many:
        out.update(category=CAT_US_FIRST, interpretation_note=NOTES[CAT_US_FIRST])
        return out

    local = [s for s in us_sources if s.get("source_origin") == "us_local"]
    values = [s.get("kbeauty_context") for s in local]
    if not local:
        context, flag = "unable_to_verify", FLAG_NO_LOCAL
    elif "yes" in values:
        context, flag = "yes", None
    elif all(v == "no" for v in values):
        context, flag = "no", None
    else:
        context, flag = "unable_to_verify", FLAG_NO_BODY

    if context == "yes":
        out.update(category=CAT_KR_COMMON, interpretation_note=NOTES[CAT_KR_COMMON])
    else:
        out.update(category=CAT_BOTH, interpretation_note=NOTES[CAT_BOTH])
    out.update(kbeauty_context=context, kbeauty_flag_reason=flag)
    return out


def pick_direction(category):
    """분류별 방향 규칙표 (R28). 근거 부족이면 None (R7)."""
    return DIRECTIONS.get(category)


def mark_insufficient(trends):
    """한도 도달 시 R25 미충족 성분을 근거 부족으로 표시 (R35). 기준을 낮추지 않는다."""
    for trend in trends.values():
        if not trend.get("r25_met"):
            trend["insufficient"] = True
    return trends


def _idea_texts(idea):
    texts = list(idea.get("titles") or [])
    for key in ("hook", "audience", "kr_us_difference", "why_now"):
        texts.append(idea.get(key) or "")
    return texts


def validate_content_idea(idea, evidence, past_ideas):
    """콘텐츠 아이디어 검사 (R29, R32, R33, R28). 반환: {passed, failed_items}."""
    failed = []
    titles = idea.get("titles") or []
    if not 2 <= len([t for t in titles if str(t).strip()]) <= 3:
        failed.append("제목 후보는 2~3개여야 함")
    for key, label in (("hook", "첫 3초 훅"), ("audience", "대상"), ("kr_us_difference", "한국·미국 차이"), ("why_now", "왜 지금")):
        if not str(idea.get(key) or "").strip():
            failed.append(f"빈 항목: {label}")

    evidence_ids = {e.get("source_id") for e in evidence}
    cited = idea.get("evidence_source_ids") or []
    if not cited:
        failed.append("근거 출처가 연결되지 않음")
    elif any(sid not in evidence_ids for sid in cited):
        failed.append("근거 출처 id가 실제 출처와 맞지 않음")

    for text in _idea_texts(idea):
        found = tools.check_wording(text)["found"]
        if found:
            failed.append(f"금지 표현: {', '.join(found)}")
        common = tools.find_common_expressions(text)
        if common:
            failed.append(f"흔한 표현: {', '.join(common)}")
        for word in EXPERIENCE_WORDS:
            if word in text:
                failed.append(f"구매 경험 표현: {word}")

    hook_texts = " ".join(list(titles) + [idea.get("hook") or ""])
    ingredient_count = len({e.get("ingredient") for e in evidence if e.get("ingredient")}) or 1
    for number in re.findall(r"(\d+)\s*(?:가지|개)", hook_texts):
        if int(number) != ingredient_count:
            failed.append(f"후킹 문구 숫자({number})가 근거 있는 성분 수({ingredient_count})와 다름")
    us_evidence = [e for e in evidence if e.get("country") == "US"]
    if "미국에서 찾는" in hook_texts and not us_evidence:
        failed.append("'미국에서 찾는'에 미국 출처 근거가 없음")
    if "대란" in hook_texts and not any(
        any(w in (e.get("summary") or "").lower() for w in BUZZ_EVIDENCE_WORDS) for e in us_evidence
    ):
        failed.append("'대란'에 미국 기사의 인기·품절 근거가 없음")

    for phrase in KR_ABSENCE_PHRASES:
        if re.sub(r"\s+", "", phrase) in re.sub(r"\s+", "", hook_texts):
            failed.append(f"사실 확인 실패: '{phrase}' — 한국 출시 여부나 시기를 단정하는 표현")

    if idea.get("category") in DIRECTIONS and idea.get("direction") != pick_direction(idea.get("category")):
        failed.append("분류와 방향이 규칙표와 다름")

    key = (idea.get("ingredient"), idea.get("direction"))
    for past in past_ideas:
        if past.get("idea_id") == idea.get("idea_id"):
            continue
        if (past.get("ingredient"), past.get("direction")) == key:
            if past.get("status") == "완료":
                failed.append("완료 주제와 같은 아이디어 (성분·방향 같음)")
            else:
                failed.append("이전 아이디어와 중복 (성분·방향 같음)")
            break
    return {"passed": not failed, "failed_items": failed}


# ---------- LLM 글쓰기 (설명·콘텐츠) ----------

def _parse_json(text):
    match = re.search(r"\{.*\}", text or "", flags=re.DOTALL)
    if not match:
        return None
    try:
        return json.loads(match.group(0))
    except json.JSONDecodeError:
        return None


def _ask_json(system, user, errors):
    try:
        reply = model_api.chat([{"role": "system", "content": system}, {"role": "user", "content": user}])
    except model_api.ModelError as error:
        errors.append(f"글쓰기 모델 실패: {error}")
        return None
    errors.extend(reply["errors"])
    return _parse_json(reply["message"].get("content"))


def _evidence_text(evidence):
    return "\n".join(
        f"- id={e['source_id']} | {e['country']} | {e.get('source_name')} | {e.get('date')} | 요약: {e.get('summary')}"
        for e in evidence
    )


def describe_ingredient(ingredient, evidence, errors=None):
    """성분 설명 1~2문장 (R4, R44). 근거가 없으면 '설명 확인 안 됨'. 효과 단정 금지, 금지 표현 검사."""
    errors = errors if errors is not None else []
    fallback = {"text": "설명 확인 안 됨", "source_ids": []}
    if not evidence:
        return fallback
    ids = {e["source_id"] for e in evidence}
    user = f"성분: {ingredient}\n출처 요약:\n{_evidence_text(evidence)}"
    for _ in range(1 + MAX_REWRITES):
        data = _ask_json(DESCRIBER_PROMPT, user, errors)
        if not data or not isinstance(data.get("text"), str):
            continue
        source_ids = [sid for sid in data.get("source_ids") or [] if sid in ids]
        if data["text"].strip() == "설명 확인 안 됨":
            return fallback
        found = tools.check_wording(data["text"])["found"]
        if source_ids and not found:
            return {"text": data["text"].strip(), "source_ids": source_ids}
        user += f"\n\n이전 답이 규칙에 맞지 않았다: {'금지 표현 ' + ', '.join(found) if found else '출처 id 없음'}. 다시 써라."
    return fallback


def write_content_idea(ingredient, category, direction, evidence, memos, done_topics, feedback=None, errors=None):
    """콘텐츠 아이디어 필수 5항목을 LLM이 쓴다 (R30, R31). 완료 주제 제외, 메모는 방향만 참고 (R12, R28)."""
    errors = errors if errors is not None else []
    user = (
        f"성분: {ingredient}\n분류: {category}\n방향(그대로 사용): {direction}\n"
        f"근거 출처:\n{_evidence_text(evidence)}\n"
        f"완료한 주제(다시 추천하지 않음): {done_topics or '없음'}\n"
        f"사용자 메모(참고만, 근거 아님): {memos or '없음'}\n"
        '답 형식: {"titles": ["", ""], "hook": "", "audience": "", "kr_us_difference": "", "why_now": "", "evidence_source_ids": [""]}'
    )
    if feedback:
        user += f"\n\n이전 답이 검사에서 걸렸다. 고쳐서 다시 써라: {feedback}"
    data = _ask_json(WRITER_PROMPT, user, errors) or {}
    return {
        "ingredient": ingredient,
        "category": category,
        "direction": direction,
        "titles": [str(t) for t in (data.get("titles") or [])][:3],
        "hook": str(data.get("hook") or ""),
        "audience": str(data.get("audience") or ""),
        "kr_us_difference": str(data.get("kr_us_difference") or ""),
        "why_now": str(data.get("why_now") or ""),
        "evidence_source_ids": [str(s) for s in (data.get("evidence_source_ids") or [])],
    }


# ---------- 도구 실행과 멈춤 판단 ----------

def _agent_tool_schemas():
    """tools.TOOL_SCHEMAS를 복사해 모든 도구에 reason(고른 이유)을, search_news에 target_ingredients를 더한다.
    이 두 인자는 기록용이며 도구 함수에는 넘기지 않는다. target_ingredients는 R34 검색 확인에만 쓰고 후보 자리를 차지하지 않는다."""
    schemas = copy.deepcopy(tools.TOOL_SCHEMAS)
    for schema in schemas:
        params = schema["function"]["parameters"]
        params.setdefault("properties", {})["reason"] = {
            "type": "string",
            "description": "왜 지금 이 도구를 고르는지 한 줄. 직전 관찰을 근거로 쓴다.",
        }
        params.setdefault("required", []).append("reason")
        if schema["function"]["name"] == "search_news":
            params["properties"]["target_ingredients"] = {
                "type": "array",
                "items": {"type": "string"},
                "description": "이 검색으로 확인하려는 후보 성분 이름 목록. 처음 넓게 탐색할 때는 빈 목록.",
            }
    return schemas


def new_state(topic, memory):
    return {
        "topic": topic,
        "memory": memory,
        "seen_urls": {},
        "url_texts": {},  # URL별 검색 요약·읽은 본문 (성분 이름 확인용, 저장하지 않음)
        "saved_sources": [],
        "checked": {},
        "candidates": [],  # 출처를 저장한 성분만
        "aliases": {},     # 후보 성분 → 같은 성분의 다른 이름
        "searched": {},
        "tool_calls": 0,
        "searches": 0,
        "trace": [],
        "last_observation": None,
        "grace_rounds": 0,
        "read_urls": set(),
    }


def _clean_aliases(value):
    items = [value] if isinstance(value, str) else (value or [])
    return [str(a).strip() for a in items if str(a).strip()]


def _candidate_names(state, ingredient):
    """후보 성분과 그 다른 이름들의 비교 열쇠."""
    return {tools.name_key(n) for n in (ingredient, *state.get("aliases", {}).get(ingredient, []))}


def _resolve_ingredient(state, ingredient, aliases):
    """같은 성분이 두 이름으로 나뉘지 않게, 이번 후보나 지난 기록에 이미 있으면 그 이름을 쓴다."""
    keys = {tools.name_key(n) for n in (ingredient, *aliases)}
    for candidate in state["candidates"]:
        if keys & _candidate_names(state, candidate):
            return candidate
    for past in sorted(tools._past_ingredients(state["memory"])):
        if tools.name_key(past) in keys:
            return past
    return ingredient


def _searched_in(state, ingredient, country):
    """이 후보를(다른 이름 포함) 그 나라에서 검색한 적이 있는가."""
    names = _candidate_names(state, ingredient)
    return any(done.get(country) for name, done in state["searched"].items() if tools.name_key(name) in names)


def _trends(state):
    past = {"runs": state["memory"]["runs"]}
    return tools.compare_trends(state["saved_sources"], past)


def _plan_change_trigger(state, name, args):
    """직전 관찰 때문에 계획이 바뀌었는지 코드가 판단한다. 바뀌었으면 그 관찰을, 아니면 None."""
    last = state["last_observation"]
    if last:
        if last["tool"] == "check_source" and last["status"] != tools.STATUS_PASS and name in ("search_news", "read_page"):
            return f"직전 검사 결과 '{last['status']}' ({last.get('reason')})"
        if last["tool"] == "search_news" and last.get("count") == 0 and name == "search_news":
            return "직전 검색 결과 0건"
        if last["tool"] == "save_source" and not last.get("saved") and name in ("search_news", "read_page", "check_source"):
            return f"직전 저장 거부 ({last.get('reason')})"
    if name == "search_news":
        country = args.get("country")
        other = "KR" if country == "US" else "US"
        for ingredient in args.get("target_ingredients") or []:
            have = {s["country"] for s in state["saved_sources"] if s["ingredient"] == ingredient}
            if other in have and country not in have:
                return f"{ingredient}: {other} 자료만 있고 {country} 자료가 없음"
    return None


def _summary(name, result):
    if "error" in result and result.get("error") and name != "read_page":
        return f"오류: {result['error']}"
    if name == "search_news":
        return f"검색 결과 {len(result['results'])}건"
    if name == "read_page":
        if result.get("error"):
            return f"읽기 실패 ({result['error']})"
        return f"본문 {len(result['text'])}자, 잘림 {result['truncated']}, 게시일 {result['published_date']}"
    if name == "check_source":
        return f"{result['status']} (등급 {result.get('grade')}, {result.get('reason')})"
    if name == "save_source":
        return f"저장 {result['source_id']}" if result.get("saved") else f"저장 안 함 ({result.get('reason')})"
    if name == "compare_trends":
        return ", ".join(f"{k}: 미국 {v['us_count']}·한국 {v['kr_count']}·R25 {'충족' if v['r25_met'] else '미충족'}" for k, v in result["trends"].items()) or "저장된 출처 없음"
    if name == "check_wording":
        return "통과" if result.get("passed") else f"금지 표현 {result.get('found')}"
    return "완료"


def _short_args(args):
    parts = []
    for key, value in args.items():
        if key in ("summary", "kbeauty_context_note"):
            continue
        text = json.dumps(value, ensure_ascii=False) if not isinstance(value, str) else value
        parts.append(f"{key}={text[:80]}")
    return ", ".join(parts)


def execute_tool(name, args, reason, state):
    """도구 하나를 실행하고 실행 기록(trace)에 '어떤 도구를 왜' 한 줄을 남긴다 (R15).
    reason은 LLM이 쓴 그대로 기록한다. 한도·저장 조건 같은 규칙은 코드가 검사한다.
    search_news·read_page 결과의 링크와 날짜를 실행 상태에 기록한다 (save_source 링크·날짜 확인용)."""
    args = dict(args or {})
    targets = args.pop("target_ingredients", None) or []
    trigger = _plan_change_trigger(state, name, {**args, "target_ingredients": targets})
    observation = {"tool": name}

    if state["tool_calls"] >= MAX_TOOL_CALLS:
        result = {"error": f"도구 호출 한도({MAX_TOOL_CALLS}회) 도달"}
    elif name not in tools.TOOL_FUNCTIONS:
        result = {"error": f"없는 도구: {name}"}
    elif name == "search_news" and state["searches"] >= MAX_SEARCHES:
        result = {"error": f"검색 한도({MAX_SEARCHES}회) 도달"}
    elif name == "search_news" and MAX_TOOL_CALLS - state["tool_calls"] <= LAST_CHANCE_CALLS:
        left = MAX_TOOL_CALLS - state["tool_calls"]
        result = {"error": "검색하지 않음", "message": LAST_CHANCE_MESSAGE.format(left=left)}
    else:
        state["tool_calls"] += 1
        try:
            result = _run_tool(name, args, targets, state, observation)
        except (TypeError, ValueError, KeyError, RuntimeError) as error:
            result = {"error": f"{type(error).__name__}: {str(error)[:200]}"}

    state["last_observation"] = observation
    state["trace"].append(
        {
            "seq": len(state["trace"]) + 1,
            "time": datetime.now().isoformat(timespec="seconds"),
            "tool": name,
            "reason": reason,
            "args_summary": _short_args({**args, **({"target_ingredients": targets} if targets else {})}),
            "result_summary": _summary(name, result),
            "plan_changed": trigger is not None,
            "plan_change_trigger": trigger,
        }
    )
    result["remaining"] = {
        "searches": MAX_SEARCHES - state["searches"],
        "tool_calls": MAX_TOOL_CALLS - state["tool_calls"],
        "candidates": f"{len(state['candidates'])}/{MAX_INGREDIENTS}",
    }
    left = MAX_TOOL_CALLS - state["tool_calls"]
    if 0 < left <= LAST_CHANCE_CALLS:
        result["remaining"]["note"] = LAST_CHANCE_MESSAGE.format(left=left)
    return result


def _add_url_text(state, url, text):
    state["url_texts"][url] = f"{state['url_texts'].get(url, '')}\n{text or ''}"


def _run_tool(name, args, targets, state, observation):
    if name == "search_news":
        state["searches"] += 1
        for t in targets:  # 검색했다는 기록만 남긴다. 후보 자리는 출처를 저장할 때 차지한다
            state["searched"].setdefault(t, {"US": False, "KR": False})[args.get("country")] = True
        results = tools.search_news(args["query"], args["country"], grade_1_2_only=bool(args.get("grade_1_2_only")))
        for item in results:
            if item.get("url"):
                _add_url_text(state, item["url"], item.get("snippet"))
            if item.get("url") and item["url"] not in state["seen_urls"]:
                state["seen_urls"][item["url"]] = {"date": item.get("date"), "date_source": "search_result" if item.get("date") else None}
        observation["count"] = len(results)
        return {"results": results}

    if name == "read_page":
        page = tools.read_page(args["url"])
        if not page.get("error"):
            state["read_urls"].add(args["url"])
            _add_url_text(state, args["url"], page.get("text"))
        if page.get("published_date"):
            state["seen_urls"][args["url"]] = {"date": page["published_date"], "date_source": "page_body"}
        elif not page.get("error"):
            state["seen_urls"].setdefault(args["url"], {"date": None, "date_source": None})
        return page

    if name == "check_source":
        url = args["url"]
        known = state["seen_urls"].get(url, {})
        date = known.get("date") or args.get("date")  # 실행 상태에 날짜가 있으면 코드가 채운 날짜를 쓴다
        result = tools.check_source(url, date, args.get("source_name", ""))
        state["checked"][url] = result
        observation.update(status=result["status"], reason=result.get("reason"))
        return result

    if name == "save_source":
        url = args.get("url")
        checked = state["checked"].get(url)
        if not checked or checked["status"] != tools.STATUS_PASS:
            observation.update(saved=False, reason="check_source를 통과하지 않은 출처")
            return {"saved": False, "source_id": None, "reason": "check_source를 통과하지 않은 출처는 저장하지 않음"}
        aliases = _clean_aliases(args.get("aliases"))
        given = (args.get("ingredient") or "").strip()
        if not given:
            observation.update(saved=False, reason="성분 이름 없음")
            return {"saved": False, "source_id": None, "reason": "성분 이름이 비어 있음"}
        ingredient = _resolve_ingredient(state, given, aliases)
        is_new = ingredient not in state["candidates"]
        if is_new and len(state["candidates"]) >= MAX_INGREDIENTS:
            observation.update(saved=False, reason="후보 성분 한도 초과")
            return {"saved": False, "source_id": None, "reason": f"후보 성분 한도({MAX_INGREDIENTS}개) 초과"}
        out = tools.save_source(
            ingredient=ingredient,
            country=args["country"],
            url=url,
            title=args.get("title", ""),
            date=args.get("date"),
            source_name=args.get("source_name", ""),
            grade=checked["grade"],  # 등급은 check_source 결과를 쓴다
            summary=args.get("summary", ""),
            kbeauty_context=args.get("kbeauty_context"),
            kbeauty_context_note=args.get("kbeauty_context_note"),
            aliases=[given, *aliases],
            state=state,
        )
        if out["saved"]:
            if is_new:
                state["candidates"].append(ingredient)
            known = state["aliases"].setdefault(ingredient, [])
            known += [n for n in (given, *aliases) if n != ingredient and n not in known]
        observation.update(saved=out["saved"], reason=out.get("reason"))
        return {"saved": out["saved"], "source_id": out["source_id"], "ingredient": ingredient, "reason": out.get("reason")}

    if name == "compare_trends":
        return {"trends": _trends(state)}

    if name == "check_wording":
        return tools.check_wording(args["text"])

    raise ValueError(f"처리하지 않는 도구: {name}")


def _r34_status(state):
    """R34: 후보 성분마다 미국·한국을 각각 1번 이상 검색했고, 각 성분이 R25를 채웠는가."""
    if not state["candidates"]:
        return False, "후보 성분이 아직 없음"
    trends = _trends(state)
    missing = []
    for ingredient in state["candidates"]:
        for country in ("US", "KR"):
            if not _searched_in(state, ingredient, country):
                missing.append(f"{ingredient}: {country} 검색 안 함")
        if not trends.get(ingredient, {}).get("r25_met"):
            missing.append(f"{ingredient}: R25 미충족")
    return (not missing), "; ".join(missing)


def _research_complete(state):
    """미국 출처 2곳 이상인 저장된 후보가 MIN_CANDIDATES개 이상일 때만 R34를 확인한다. 반환: (충족 여부, 부족한 점).
    미국 출처가 2곳보다 적으면 분류가 '근거 부족'이 되기 때문이다 (PLAN.md 4.1 순서 2)."""
    need = THRESHOLDS["many"]
    trends = _trends(state)
    us_counts = {name: trends.get(name, {}).get("us_count", 0) for name in state["candidates"]}
    ready = sum(count >= need for count in us_counts.values())
    if ready < MIN_CANDIDATES:
        detail = ", ".join(f"{name} {count}곳" for name, count in us_counts.items()) or "저장된 후보 없음"
        return False, f"미국 출처 {need}곳 이상인 후보가 {ready}개 ({MIN_CANDIDATES}개 이상 필요. 현재 미국 출처: {detail})"
    return _r34_status(state)


def should_stop(state):
    """멈추는 조건 (R34): 후보 성분마다 미국·한국 각 1번 이상 검색 + 각 성분 R25 충족, 또는 한도 도달.
    R34 조건은 미국 출처 2곳 이상인 저장된 후보가 MIN_CANDIDATES개 이상일 때만 확인한다 (한도 도달은 후보 수와 관계없이 멈춤).
    검색 바로 다음에는 멈추지 않는다(grace_rounds > 0). 마지막 검색 결과를 검사·저장할 기회를 한 번 준다.
    도구 호출 한도(MAX_TOOL_CALLS)에 닿으면 더 할 수 있는 일이 없으므로 바로 멈춘다."""
    if state["tool_calls"] >= MAX_TOOL_CALLS:
        return True
    if state.get("grace_rounds", 0) > 0:
        return False
    if state["searches"] >= MAX_SEARCHES:
        return True
    return _research_complete(state)[0]


def _update_grace(state, executed_tools):
    """검색 뒤 처리 기회(grace)를 관리한다.
    - 이번 반복에 검색이 실행됐으면 grace를 새로 연다(최대 GRACE_ROUNDS번 반복).
    - grace 중 저장(save_source)이나 비교(compare_trends)를 했으면 처리 기회를 쓴 것으로 보고 닫는다.
    - 그 밖에는 한 번 줄인다(검사·읽기만 계속하면 GRACE_ROUNDS번 뒤 닫힘)."""
    if "search_news" in executed_tools:
        state["grace_rounds"] = GRACE_ROUNDS
    elif state.get("grace_rounds", 0) > 0:
        if {"save_source", "compare_trends"} & set(executed_tools):
            state["grace_rounds"] = 0
        else:
            state["grace_rounds"] -= 1


def _stop_reason(state):
    if state["searches"] >= MAX_SEARCHES or state["tool_calls"] >= MAX_TOOL_CALLS:
        return "limit_reached"
    if _research_complete(state)[0]:
        return "r34_met"
    return "llm_stopped"


# ---------- 한 번 실행 ----------

def _memory_brief(memory):
    past = sorted(tools._past_ingredients(memory))
    memos = [m["memo"] for m in memory["memos"]][:10]
    return (
        f"지난 기록의 성분: {past or '없음'}\n"
        f"완료한 주제(성분, 방향): {memory['done_topics'] or '없음'}\n"
        f"사용자 메모(참고만, 근거 아님): {memos or '없음'}"
    )


def _tool_message(call_id, result):
    text = json.dumps(result, ensure_ascii=False)
    return {"role": "tool", "tool_call_id": call_id, "content": text[:12000]}


def _research_loop(state, errors, used_models):
    schemas = _agent_tool_schemas()
    messages = [
        {"role": "system", "content": build_system_prompt()},
        {
            "role": "user",
            "content": (
                f"리서치 주제: {state['topic']}\n"
                f"한도: 후보 성분 {MAX_INGREDIENTS}개, 검색 {MAX_SEARCHES}회, 도구 호출 {MAX_TOOL_CALLS}회\n"
                f"{_memory_brief(state['memory'])}\n"
                "조사를 시작하라."
            ),
        },
    ]
    nudges = 0
    for _ in range(MAX_TOOL_CALLS + MAX_NUDGES + 10):
        if should_stop(state):
            return
        try:
            reply = model_api.chat(messages, tools=schemas)
        except model_api.ModelError as error:
            errors.append(f"모델 실패로 조사 중단: {error}")
            return
        errors.extend(reply["errors"])
        used_models.add(reply["model"])
        message = reply["message"]
        calls = message.get("tool_calls") or []
        assistant = {"role": "assistant", "content": message.get("content") or ""}
        if calls:
            assistant["tool_calls"] = calls
        messages.append(assistant)

        if not calls:
            state["grace_rounds"] = 0
            met, missing = _research_complete(state)
            if met or nudges >= MAX_NUDGES:
                return
            nudges += 1
            messages.append(
                {
                    "role": "user",
                    "content": f"아직 멈추는 조건이 채워지지 않았다: {missing}. 남은 검색 {MAX_SEARCHES - state['searches']}회, 남은 도구 호출 {MAX_TOOL_CALLS - state['tool_calls']}회. 관찰을 보고 다음 도구를 골라라.",
                }
            )
            continue

        executed = []
        for call in calls:
            function = call.get("function", {})
            try:
                args = json.loads(function.get("arguments") or "{}")
            except json.JSONDecodeError:
                args = {}
            reason = args.pop("reason", None)
            searches_before = state["searches"]
            result = execute_tool(function.get("name"), args, reason, state)
            messages.append(_tool_message(call.get("id"), result))
            name = function.get("name")
            if name != "search_news" or state["searches"] > searches_before:
                executed.append(name)
        _update_grace(state, executed)


def _build_cards(state):
    trends = _trends(state)
    if state["searches"] >= MAX_SEARCHES or state["tool_calls"] >= MAX_TOOL_CALLS:
        mark_insufficient(trends)
    cards = []
    for ingredient in state["candidates"]:
        trend = trends.get(ingredient)
        sources = [s for s in state["saved_sources"] if s["ingredient"] == ingredient]
        if trend is None:
            trend = {"us_count": 0, "kr_count": 0, "r25_met": False, "status_vs_past": "new"}
        result = classify_ingredient(
            counts={"US": trend["us_count"], "KR": trend["kr_count"]},
            r25_met=trend["r25_met"],
            thresholds=THRESHOLDS,
            us_sources=[s for s in sources if s["country"] == "US"],
        )
        cards.append(
            {
                "ingredient": ingredient,
                "us_count": trend["us_count"],
                "kr_count": trend["kr_count"],
                "r25_met": trend["r25_met"],
                **result,
                "status_vs_past": trend["status_vs_past"],
                "description": None,
                "source_ids": [s["source_id"] for s in sources if tools._to_date(s.get("date"))],
            }
        )
    return cards


def _comparison(cards, ideas, sources):
    common, differences = [], []
    for card in cards:
        if card["category"] == INSUFFICIENT:
            continue
        text = f"{card['ingredient']}: 미국 출처 {card['us_count']}곳, 한국 출처 {card['kr_count']}곳에서 확인"
        if card["category"] == CAT_BOTH:
            common.append({"text": text, "source_ids": card["source_ids"]})
        else:
            suffix = " (한국 자료 부족)" if card["kr_data_shortage"] else ""
            differences.append({"text": f"{text}{suffix} — {card['category']}", "source_ids": card["source_ids"]})
    for idea in ideas:
        if idea.get("kr_us_difference"):
            differences.append({"text": f"{idea['ingredient']}: {idea['kr_us_difference']}", "source_ids": idea["evidence_source_ids"]})
    return {"common": common, "differences": differences}


def run_agent(topic, run_number=1, memory_dir=MEMORY_DIR, results_dir=RESULTS_DIR, save=True, batch=None):
    """한 번 실행 흐름 전체 (REQUIREMENTS.md 2.7). 결과는 PLAN.md 3.8 형식. batch는 실행 묶음 이름(예: final)."""
    started = datetime.now()
    clock = time.monotonic()
    memory = load_memory(memory_dir)
    state = new_state(topic, memory)
    errors, used_models = [], set()

    _research_loop(state, errors, used_models)
    stop_reason = _stop_reason(state)

    cards = _build_cards(state)
    by_id = {s["source_id"]: s for s in state["saved_sources"]}
    for card in cards:
        evidence = [by_id[sid] for sid in card["source_ids"]]
        card["description"] = describe_ingredient(card["ingredient"], evidence, errors) if card["category"] != INSUFFICIENT else {"text": "설명 확인 안 됨", "source_ids": []}

    ideas, rejected = [], []
    done = {tuple(t) for t in memory["done_topics"]}
    run_id = f"{started.strftime('%Y-%m-%dT%H-%M-%S')}_{TOPIC_IDS.get(topic, 'custom')}_{run_number}"
    for card in cards:
        direction = pick_direction(card["category"])
        if direction is None or (card["ingredient"], direction) in done:
            continue
        evidence = [by_id[sid] for sid in card["source_ids"]]
        memos = [m["memo"] for m in memory["memos"] if m.get("target_id") == card["ingredient"]]
        feedback, rewrites = None, 0
        while True:
            idea = write_content_idea(card["ingredient"], card["category"], direction, evidence, memos, memory["done_topics"], feedback, errors)
            idea["idea_id"] = f"{run_id}_{card['ingredient']}"
            check = validate_content_idea(idea, evidence, memory["ideas"] + ideas)
            if check["passed"] or rewrites >= MAX_REWRITES:
                break
            rewrites += 1
            feedback = "; ".join(check["failed_items"])
        idea["validation"] = {"passed": check["passed"], "rewrites": rewrites, "failed_items": check["failed_items"]}
        (ideas if check["passed"] else rejected).append(idea)

    result = {
        "schema_version": 1,
        "run_id": run_id,
        "topic_id": TOPIC_IDS.get(topic, "custom"),
        "topic": topic,
        "run_number": run_number,
        "batch": batch,
        "started_at": started.isoformat(timespec="seconds"),
        "finished_at": datetime.now().isoformat(timespec="seconds"),
        "models": {"main": model_api.MAIN_MODEL, "used": sorted(used_models)},
        "limits": {"max_ingredients": MAX_INGREDIENTS, "max_searches": MAX_SEARCHES, "max_tool_calls": MAX_TOOL_CALLS},
        "measurements": {
            "tool_calls": state["tool_calls"],
            "searches": state["searches"],
            "duration_sec": round(time.monotonic() - clock, 1),
            "insufficient_count": sum(c["category"] == INSUFFICIENT for c in cards),
            "stop_reason": stop_reason,
            "wording_false_positive_count": None,
        },
        "trace": state["trace"],
        "sources": state["saved_sources"],
        "ingredient_cards": cards,
        "content_ideas": ideas,
        "rejected_ideas": rejected,
        "comparison": _comparison(cards, ideas, state["saved_sources"]),
        "errors": errors,
    }
    if save:
        results_dir = Path(results_dir)
        _write_json(results_dir / f"{run_id}.json", result)
        save_research_record(result, memory_dir)
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description="미국·한국 스킨케어 성분 트렌드 리서치 에이전트")
    parser.add_argument("topic", help="리서치 주제")
    parser.add_argument("--run-number", type=int, default=1)
    options = parser.parse_args(argv)
    result = run_agent(options.topic, run_number=options.run_number)
    m = result["measurements"]
    print(f"실행 {result['run_id']}: 도구 {m['tool_calls']}회, 검색 {m['searches']}회, {m['duration_sec']}초, 멈춘 이유 {m['stop_reason']}")
    for card in result["ingredient_cards"]:
        print(f"- {card['ingredient']}: {card['category']}")
    print(f"콘텐츠 아이디어 {len(result['content_ideas'])}개, 결과 파일 eval/results/{result['run_id']}.json")


if __name__ == "__main__":
    sys.exit(main())
