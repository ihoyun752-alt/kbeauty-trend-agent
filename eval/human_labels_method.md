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

## 8. 확인 불가 처리 (12/19 판단 시작 전 결정)
- **확인 불가 기준**: 확인 불가는 링크가 안 열리거나, 유료 벽이거나, 삭제된 경우만 해당한다. 기사가 열리는데 내용이 없으면 확인 불가가 아니라 `없음`이다. 합친 문장은 연결된 출처 중 하나라도 확인 불가면 그 문장 전체를 확인 불가로 처리한다.
- **교체 방법**: 확인 불가 문장은 `judgment`에 `확인불가`라고 적고, 같은 시드(20261219)로 뽑은 순서에서 같은 종류의 다음 문장으로 바꾼다. 판단한 문장이 30개가 되게 한다.
- 확인 불가 문장의 줄은 지우지 않고, 교체 문장은 CSV 맨 아래에 줄을 더해 적는다.
- 아래 후보를 종류별로 1순위부터 차례로 쓴다. 교체한 문장도 확인 불가면 그다음 순위로 넘어간다.
- 후보는 4장과 같은 시드로 각 종류를 10개에서 멈추지 않고 15개까지 이어 뽑았을 때의 11~15번째다. 앞 10개가 이미 뽑은 문장과 같은 것을 확인했다. 문장이 맞는지 틀린지와 링크가 열리는지는 보지 않았다.
- 출처가 여러 개인 후보는 연결된 출처를 모두 적었다(7장). CSV에 옮길 때 ` | `로 구분한다.

### 교체 후보: 성분 설명

**1순위** (성분 설명, 성분: PDRN)

> PDRN은 피부 장벽 지원, 수분 공급, 질감 및 탄력 개선에 주목받는 성분입니다.

- Who What Wear, 2026-11-07: <https://www.whowhatwear.com/beauty/skin/best-pdrn-serums>
- Fashionista, 2026-02-06: <https://fashionista.com/2026/02/pdrn-skin-care-benefits-products>
- Cosmetics Business, 2026-11-12: <https://www.cosmeticsbusiness.com/world-s-first-recombinant-pdrn-powers-award-winning-skincare>

**2순위** (성분 설명, 성분: 스피큘)

> VT 리들샷과 유니즈랩 스피큘 멜팅볼 등 최신 K-뷰티 제품의 사례로 제시되고 있습니다.

- 코스인코리아닷컴, 2026-10-17: <https://www.cosinkorea.com/news/article.html?no=58529>
- Cosmetics Business, 2026-08-04: <https://cosmeticsbusiness.com/cosmetics-business-reveals-the-top-5-k-beauty-1>
- Cosmetics Business, 2026-03-03: <https://cosmeticsbusiness.com/cosmetics-business-reveals-the-top-5-skin-care-2>
- Good Housekeeping, 2026-07-31: <https://www.goodhousekeeping.com/what-to-buy/beauty-products/a73276167/spicule-skincare>

**3순위** (성분 설명, 성분: 미세조류)

> 관련 퍼스널 케어 및 화장품 시장은 성장세를 보이고 있으며, 미세조류 유래 소재를 활용한 연구도 진행 중이다.

- Future Market Insights, 2026-10-15: <https://www.futuremarketinsights.com/reports/microalgae-personal-care-and-cosmetics-sector>
- Personal Care Insights, 2026-10-07: <https://www.personalcareinsights.com/news/algiecel-microalgae-cosmetics-fish-oil.html>
- KBS, 2026-07-28: <https://www.thekbs.co.kr/news/articleView.html?idxno=14766>

**4순위** (성분 설명, 성분: niacinamide)

> 나이아신아마이드는 스팟 트리트먼트, 클렌저, 앰플 등 다양한 뷰티 제품에 배합되며, 해당 제품 설명에서 피부 결 정돈, 피지 조절, 브라이트닝 등을 내세우는 성분으로 소개됩니다.

- BeautyMatter, 2026-11-26: <https://beautymatter.com/articles/the-skincare-products-rewriting-the-rulebook>
- Beauty Packaging, 2026-03-19: <https://www.beautypackaging.com/breaking-news/olehenriksen-expands-its-peach-glaze-franchise/>
- Issue & Insights, 2026-03-06: <https://www.issueinsight.co.kr/news/articleView.html?idxno=2662>
- 매일경제, 2026-12-16: <https://www.mk.co.kr/news/special-edition/12235671>

**5순위** (성분 설명, 성분: 스피큘)

> 스피큘은 해면골격에서 유래한 미세 바늘 구조를 가진 성분으로, K-뷰티의 차세대 고기능성 소재 및 떠오르는 성분 트렌드로 소개됩니다.

- Good Housekeeping, 2026-07-31: <https://www.goodhousekeeping.com/what-to-buy/beauty-products/a73276167/spicule-skincare>
- Cosmetics Business, 2026-08-04: <https://cosmeticsbusiness.com/cosmetics-business-reveals-the-top-5-k-beauty-1>
- Cosmetics Business, 2026-03-03: <https://cosmeticsbusiness.com/cosmetics-business-reveals-the-top-5-skin-care-2>
- 코스인코리아닷컴, 2026-10-17: <https://www.cosinkorea.com/news/article.html?no=58529>

### 교체 후보: 트렌드·국가 비교

**1순위** (출처 요약, 성분: 미세조류)

> 미세조류 유래 나노소포체를 피부 항산화 소재로 개발하는 연구가 진행 중이며, 클린뷰티·비건 트렌드에 맞춰 비동물 유래 미세조류 소재가 주목받고 있음

- KBS, 2026-07-28: <https://www.thekbs.co.kr/news/articleView.html?idxno=14766>

**2순위** (출처 요약, 성분: 베타글루칸)

> 케어드가 오트(Oat)를 핵심 성분으로 한 신규 라인을 선보였으며, 콜로이달 오트밀과 베타글루칸, PDRN을 활용해 민감 피부의 장벽 회복과 영양 공급에 초점을 맞춤

- 뷰티경제, 2026-10-12: <https://www.thebk.co.kr/news/articleView.html?idxno=312144>

**3순위** (출처 요약, 성분: 펩타이드)

> 프로 콜라겐 원료 시장에서 임상 근거를 갖춘 저분자 펩타이드 수요가 증가하고 있으며, 피부 탄력 개선에 대한 임상 근거가 주요 트렌드라고 분석한다.

- IndexBox, 2026-11-29: <https://www.indexbox.io/ko/blog/pro-collagen-ingredient-market-forecast-to-2035-demand-accelerates-on-clinical-claim-substantiation-and-premium-peptide-formulations>

**4순위** (출처 요약, 성분: 엑소좀)

> 2026년 K-뷰티 트렌드 리포트에서 PDRN, 엑소좀, 펩타이드 등 고기능 성분이 K-뷰티의 임상적 혁신을 소비자 제품으로 연결하며 글로벌 시장에서 주목받고 있음

- Cosmetics Business, 2026-08-04: <https://cosmeticsbusiness.com/cosmetics-business-reveals-the-top-5-k-beauty-1>

**5순위** (왜 지금, 성분: 스피큘)

> 코스메틱스 비즈니스와 굿하우스키핑 등 미국 매체가 2026년 트렌드 보고서·기사에서 스피큘을 K-뷰티 주목 성분으로 잇달아 다룸

- Cosmetics Business, 2026-08-04: <https://cosmeticsbusiness.com/cosmetics-business-reveals-the-top-5-k-beauty-1>
- Cosmetics Business, 2026-03-03: <https://cosmeticsbusiness.com/cosmetics-business-reveals-the-top-5-skin-care-2>
- Good Housekeeping, 2026-07-31: <https://www.goodhousekeeping.com/what-to-buy/beauty-products/a73276167/spicule-skincare>
- 코스인코리아닷컴, 2026-10-17: <https://www.cosinkorea.com/news/article.html?no=58529>

### 교체 후보: 숫자 포함

**1순위** (한·미 차이, 성분: niacinamide)

> 미국은 스팟 트리트먼트(4%)와 클렌저(2%) 같은 단일 제품 소개가 중심이라면, 한국 보도에는 TXA·글루타치온·시카 등 복합 성분과 10% 니아신아마이드 배합이 부각됩니다.

- Issue & Insights, 2026-03-06: <https://www.issueinsight.co.kr/news/articleView.html?idxno=2662>
- BeautyMatter, 2026-11-26: <https://beautymatter.com/articles/the-skincare-products-rewriting-the-rulebook>
- Beauty Packaging, 2026-03-19: <https://www.beautypackaging.com/breaking-news/olehenriksen-expands-its-peach-glaze-franchise/>
- 매일경제, 2026-12-16: <https://www.mk.co.kr/news/special-edition/12235671>

**2순위** (출처 요약, 성분: PDRN)

> Anua PDRN Hyaluronic Acid 100 Moisturising Cream includes salmon-derived PDRN to repair the skin barrier; article highlights Korean moisturisers as barrier-centric with soothing ingredients

- Who What Wear, 2026-12-10: <https://www.whowhatwear.com/beauty/skin/best-k-beauty-moisturisers>

**3순위** (출처 요약, 성분: 펩타이드)

> 펩타이드를 활용한 2026년 신제품 8개를 소개하며, 펩타이드 인기가 지속적으로 상승하고 있다고 보도한다.

- Cosmetics Business, 2026-05-29: <https://cosmeticsbusiness.com/best-peptide-beauty-launches-2026>

**4순위** (출처 요약, 성분: 엑소좀)

> 미국 내 K-뷰티 스킨케어 검색 관심도 데이터를 주간 제공하며, 12개 세럼 성분 중 엑소좀의 검색 관심도는 전년 대비 -5.3점 하락했다.

- Altameet, 2026-12-10: <https://altameet.com/k-beauty-trend-index>

**5순위** (출처 요약, 성분: niacinamide)

> 해외 소비자들이 나이아신아마이드 10%, 글루타치온 복합체, CICA 추출물을 구매 이유로 꼽는다고 보도하며 나이아신아마이드를 K-뷰티 브라이트닝 핵심 성분으로 소개함.

- Issue & Insights, 2026-03-06: <https://www.issueinsight.co.kr/news/articleView.html?idxno=2662>
