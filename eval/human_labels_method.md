# AC1 사람 확인용 문장 30개: 선정 방법

이 문서의 1~5장은 **문장을 뽑기 전에** 적었다(2026-12-19). 뽑은 뒤에는 6장(선정 결과)만 덧붙인다.
문장이 맞는지 틀린지는 선정에 쓰지 않는다. AI 채점은 하지 않았다.

## 1. 대상 문장 (모집단)
- `eval/results/`에서 `batch`가 `final`인 결과 10개만 쓴다.
- 화면에 보여주는 사실 문장 네 칸: 성분 설명(`ingredient_cards.description.text`), 출처의 자체 요약(`sources.summary`), 콘텐츠 아이디어의 한·미 차이(`kr_us_difference`)와 왜 지금(`why_now`).
- "설명 확인 안 됨"처럼 근거 출처가 없는 글은 뺀다.
- 한 칸에 문장이 여러 개면 마침표 뒤에서 나눠 문장 하나씩을 후보로 삼는다. 글자는 고치지 않는다.
- 문장과 URL이 모두 같은 것은 하나만 남긴다.

## 2. 문장마다 출처 URL 하나 정하기
- 출처 요약: 그 출처의 URL.
- 나머지 칸: 저장된 근거 출처 중 **요약의 글자가 문장과 가장 많이 겹치는 출처** 하나(붙어 있는 두 글자 단위로 비교, 같으면 먼저 저장된 출처). 기사 본문과 대조해 고르지 않는다.
- 근거 출처가 여러 개인 문장은 URL 하나만으로 전체가 뒷받침되지 않을 수 있다. 그래도 빼지 않고 안내 파일에 근거 출처 수를 적는다.

## 3. 종류 나누기 (위에서부터 먼저 맞는 것 하나)
1. **숫자 포함**: 날짜·연도(2026년, 10월 등)와 이름 속 숫자(B5, GHK-1처럼 영문자나 붙임표 뒤의 숫자)를 뺀 뒤에도 숫자가 남는 문장
2. **성분 설명**: 성분 설명 칸에서 나온 문장
3. **트렌드·국가 비교**: 나머지(출처 요약, 한·미 차이, 왜 지금)

## 4. 무작위로 뽑기
- 시드: **20261219** (`random.Random(20261219)`, 한 번만 실행하고 다시 뽑지 않는다)
- 후보를 실행 → 칸 → 저장 순서로 늘어놓고, 성분 설명 → 트렌드·국가 비교 → 숫자 포함 순서로 10개씩 뽑는다.
- 10개보다 적은 종류는 전부 쓰고, 모자란 수만큼 다른 종류의 남은 문장을 한데 모아 무작위로 채운 뒤 6장에 기록한다.

## 5. 실제로 실행한 코드

```python
import json, random, re
from pathlib import Path

SEED, PER_TYPE, TOTAL = 20261219, 10, 30
TYPES = ["성분 설명", "트렌드·국가 비교", "숫자 포함"]


def split(text):
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text or "") if s.strip()]


def has_number(text):
    text = re.sub(r"20\d\d([-./]\d{1,2}){0,2}년?|\d{1,2}월|\d{1,2}일", " ", text)
    text = re.sub(r"[A-Za-z][A-Za-z]*-?\d+|[가-힣]-\d+", " ", text)
    return bool(re.search(r"\d", text))


def pairs(text):
    text = re.sub(r"\s+", "", text.lower())
    return {text[i:i + 2] for i in range(len(text) - 1)}


def population(results_dir):
    found, seen = [], set()

    def add(run, field, ingredient, text, sources):
        for sentence in split(text):
            best = max(sources, key=lambda s: len(pairs(sentence) & pairs(s["summary"] or "")))
            if (sentence, best["url"]) in seen:
                continue
            seen.add((sentence, best["url"]))
            kind = TYPES[2] if has_number(sentence) else TYPES[0] if field == "성분 설명" else TYPES[1]
            found.append({"type": kind, "field": field, "run_id": run["run_id"], "ingredient": ingredient,
                          "claim_text": sentence, "source": best, "source_count": len({s["url"] for s in sources})})

    for path in sorted(Path(results_dir).glob("*.json")):
        run = json.loads(path.read_text(encoding="utf-8"))
        if run.get("batch") != "final":
            continue
        by_id = {s["source_id"]: s for s in run["sources"]}
        for card in run["ingredient_cards"]:
            ids = card["description"]["source_ids"]
            if ids:
                add(run, "성분 설명", card["ingredient"], card["description"]["text"], [by_id[i] for i in ids])
        for s in run["sources"]:
            add(run, "출처 요약", s["ingredient"], s["summary"], [s])
        for idea in run["content_ideas"]:
            sources = [by_id[i] for i in idea["evidence_source_ids"]]
            add(run, "한·미 차이", idea["ingredient"], idea["kr_us_difference"], sources)
            add(run, "왜 지금", idea["ingredient"], idea["why_now"], sources)
    return found


def draw(found):
    rng = random.Random(SEED)
    picked = {}
    for kind in TYPES:
        pool = [i for i, c in enumerate(found) if c["type"] == kind]
        picked[kind] = rng.sample(pool, min(PER_TYPE, len(pool)))
    used = {i for ids in picked.values() for i in ids}
    rest = [i for i in range(len(found)) if i not in used]
    extra = rng.sample(rest, TOTAL - len(used))
    order = [i for kind in TYPES for i in picked[kind]] + extra
    return [found[i] for i in order], len(extra)
```

## 6. 선정 결과 (뽑은 뒤에 덧붙임)
- 1~5장만 있던 때의 이 파일 SHA-256: `8043351f2fe9708e0b90ae6d63aee7ef76888728f47f3b7512c93451723b8b29`

| 종류 | 후보 문장 | 뽑은 문장 |
|---|---|---|
| 성분 설명 | 18 | 10 |
| 트렌드·국가 비교 | 73 | 10 |
| 숫자 포함 | 37 | 10 |
| 합계 | 128 | 30 |

- 다른 종류에서 채운 문장: 0개
- 나온 곳: 성분 설명 10개, 출처 요약 18개, 한·미 차이 2개
- 근거 출처가 여러 곳인 문장: 12개 (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 25번)

## 7. 판단 시작 전 변경 (12/19)
- 12/19 판단 시작 전 결정: 출처를 여러 개 합친 문장은 연결된 모든 출처로 판단한다. 화면에서도 모든 근거 출처를 함께 보여주기 때문이다. 판단 기준(문장 전체를 뒷받침해야 있음)은 바꾸지 않는다.
- 2장의 "URL 하나" 규칙은 이 결정으로 바뀌었다. 출처가 여러 개인 문장 12개(1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 25번)의 `source_url`에 연결된 근거 출처를 모두 ` | `로 구분해 넣었다. 첫 번째 URL은 2장에서 정한 출처다.
- 문장 30개와 순서, 나머지 18개 문장의 URL은 바꾸지 않았다. 사람 판단과 AI 채점은 모두 시작 전이다.
- AI 채점자(`eval/judge.py`)도 같은 문장에는 연결된 모든 출처를 받는다.
