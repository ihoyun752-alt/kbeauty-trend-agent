# AC1 문장 확인 안내

## 판단 기준

| `judgment`에 적을 값 | 기준 |
|---|---|
| `있음` | 출처가 문장 **전체**를 뒷받침한다 |
| `없음` | 출처가 문장의 **일부만** 뒷받침하거나, 전혀 뒷받침하지 않는다 |

- 일부만 맞으면 `judgment`는 `없음`, `note`에는 `부분적으로 뒷받침됨`이라고 적는다.
- 문장에 **연결된 출처를 모두** 보고 판단한다. 연결된 출처들이 합쳐서 문장 전체를 뒷받침하면 `있음`, 어느 출처에도 없는 내용이 하나라도 있으면 `없음`이다. 연결되지 않은 다른 기사는 쓰지 않는다.
- **유료 기사**는 공개된 부분만 보고 판단한다. 공개된 부분으로 문장 전체가 뒷받침되면 `있음`, 일부만 맞거나 근거가 없으면 `없음`이다. 합친 문장은 열리는 기사들과 유료 기사의 공개된 부분을 합쳐서 본다.
- 링크가 안 열리거나 삭제된 경우만 `확인불가`라고 적고, `eval/human_labels_method.md` 8장과 9장의 교체 후보로 바꾼다.
- 판단은 `eval/human_labels.csv`에 적는다. 아래 번호는 CSV의 문장 순서와 같다(첫 줄은 열 이름이라 1번 문장이 2번째 줄이다). 문장, 링크, 줄 순서는 바꾸지 않는다.
- 출처가 여러 개인 문장(12개)은 에이전트가 기사 여러 개를 합쳐 쓴 것이다. CSV의 `source_url`에는 링크가 ` | `로 나뉘어 들어 있다.
- 검색어는 찾기를 돕는 단어일 뿐이고, 그 단어가 있다고 `있음`인 것은 아니다. 영어 기사는 영어 검색어로 찾는다.
- 선정 방법은 `eval/human_labels_method.md`에 있다.

## 성분 설명

### 1번

> 성분 함유 여부뿐 아니라 효과적이고 안정적인 구현이 중요하게 논의되고 있습니다.

- 출처 1: Marie Claire Korea, 2026-11-02 (한국 출처로 저장)
  - 기사 제목: 2026년 주목할만한 성분에 대하여 – 마리끌레르 코리아 | MarieclaireKorea
  - 링크: <https://www.marieclairekorea.com/beauty/2026/11/actives>
- 출처 2: Cosmetics Business, 2026-05-18 (미국 출처로 저장)
  - 기사 제목: Peptides have become beauty's buzzy ingredient once again. Here's why…
  - 링크: <https://cosmeticsbusiness.com/peptides-have-become-beautys-buzzy-ingredient-once-again> (**유료: 공개된 부분으로 판단**)
- 출처 3: NPR, 2026-09-07 (미국 출처로 저장)
  - 기사 제목: The copper peptide trend has gone from creams to injections — ahead of the science
  - 링크: <https://www.npr.org/2026/09/07/nx-s1-5955552/copper-peptides-skin-aging-health-safe>
- 출처 4: 시사저널e, 2026-09-22 (한국 출처로 저장)
  - 기사 제목: PDRN 다음은 블루펩타이드·아젤라익산···K뷰티, '성분 경쟁' 본격화
  - 링크: <https://www.sisajournal-e.com/news/articleView.html?idxno=423873>
- 문장이 다루는 성분: 펩타이드
- 검색어: 펩타이드, 함유, 안정
- 나온 곳: 성분 설명 / 근거 출처 4곳을 모두 보고 판단

### 2번

> 미세조류는 클린뷰티·비건 트렌드에 맞춰 비동물 유래 소재로 주목받으며, 화장품의 어류derived 해양 성분 의존도를 낮출 수 있는 원료로 관심을 받고 있다.

- 출처 1: KBS, 2026-07-28 (한국 출처로 저장)
  - 기사 제목: 세포 역학적 특성 기반 미세조류 유래 나노소포체 개발 및 피부 항산화 소재로의 응용
  - 링크: <https://www.thekbs.co.kr/news/articleView.html?idxno=14766>
- 출처 2: Future Market Insights, 2026-10-15 (미국 출처로 저장)
  - 기사 제목: Personal Care and Cosmetics Microalgae Market Size, Share, Trends 2036
  - 링크: <https://www.futuremarketinsights.com/reports/microalgae-personal-care-and-cosmetics-sector>
- 출처 3: Personal Care Insights, 2026-10-07 (미국 출처로 저장)
  - 기사 제목: Algiecel scales microalgae production as fish oil supply pressures mount
  - 링크: <https://www.personalcareinsights.com/news/algiecel-microalgae-cosmetics-fish-oil.html>
- 문장이 다루는 성분: 미세조류
- 검색어: 미세조류, 해양, 어류, 비건, 클린뷰티
- 나온 곳: 성분 설명 / 근거 출처 3곳을 모두 보고 판단

### 3번

> 펩타이드는 롱제비티 사이언스 트렌드와 함께 미용 업계에서 다시 주목받는 성분으로, 구리 펩타이드(GHK-Cu) 등을 포함한 다양한 제품이 출시되고 있습니다.

- 출처 1: Cosmetics Business, 2026-05-18 (미국 출처로 저장)
  - 기사 제목: Peptides have become beauty's buzzy ingredient once again. Here's why…
  - 링크: <https://cosmeticsbusiness.com/peptides-have-become-beautys-buzzy-ingredient-once-again> (**유료: 공개된 부분으로 판단**)
- 출처 2: NPR, 2026-09-07 (미국 출처로 저장)
  - 기사 제목: The copper peptide trend has gone from creams to injections — ahead of the science
  - 링크: <https://www.npr.org/2026/09/07/nx-s1-5955552/copper-peptides-skin-aging-health-safe>
- 출처 3: 시사저널e, 2026-09-22 (한국 출처로 저장)
  - 기사 제목: PDRN 다음은 블루펩타이드·아젤라익산···K뷰티, '성분 경쟁' 본격화
  - 링크: <https://www.sisajournal-e.com/news/articleView.html?idxno=423873>
- 출처 4: Marie Claire Korea, 2026-11-02 (한국 출처로 저장)
  - 기사 제목: 2026년 주목할만한 성분에 대하여 – 마리끌레르 코리아 | MarieclaireKorea
  - 링크: <https://www.marieclairekorea.com/beauty/2026/11/actives>
- 문장이 다루는 성분: 펩타이드
- 검색어: peptide, copper peptide, GHK-Cu, longevity, launch
- 나온 곳: 성분 설명 / 근거 출처 4곳을 모두 보고 판단

### 4번

> 동물 유래 대체 성분으로서 재조합 PDRN도 소개되고 있다.

- 출처 1: Cosmetics Business, 2026-11-12 (미국 출처로 저장)
  - 기사 제목: World's first recombinant PDRN powers award-winning skincare innovation
  - 링크: <https://www.cosmeticsbusiness.com/world-s-first-recombinant-pdrn-powers-award-winning-skincare>
- 출처 2: Fashionista, 2026-02-06 (미국 출처로 저장)
  - 기사 제목: Buzzy Beauty Ingredient of the Moment: PDRN
  - 링크: <https://fashionista.com/2026/02/pdrn-skin-care-benefits-products>
- 출처 3: Who What Wear, 2026-11-07 (미국 출처로 저장)
  - 기사 제목: PDRN Is Having a Major Skincare Moment—9 Serums a Facialist Recommends
  - 링크: <https://www.whowhatwear.com/beauty/skin/best-pdrn-serums>
- 문장이 다루는 성분: PDRN
- 검색어: recombinant PDRN, animal-free, salmon
- 나온 곳: 성분 설명 / 근거 출처 3곳을 모두 보고 판단

### 5번

> 엑소좀은 2026년 화장품 성분 출시 활동에서 PDRN, 롱제비티 등과 함께 주도한 성분으로 소개되며, 기능성 스킨케어 및 혁신 뷰티 제품에 사용되는 바이오 성분으로 주목받고 있습니다.

- 출처 1: Cosmetics Business, 2026-12-07 (미국 출처로 저장)
  - 기사 제목: Cosmetics Business reveals the top 6 ingredient trends of 2027
  - 링크: <https://cosmeticsbusiness.com/cosmetics-business-reveals-the-top-6-ingredient-trends> (**유료: 공개된 부분으로 판단**)
- 출처 2: BNB Magazine, 2026-12-01 (한국 출처로 저장)
  - 기사 제목: 역대 최대 규모 ‘2026 K-뷰티엑스포 코리아’, 세계 바이어들이 모였다 — BNB Magazine
  - 링크: <https://www.bnbmag.com/news/dec-2026-k-beauty-expo>
- 출처 3: Cosmetics Business, 2026-09-16 (미국 출처로 저장)
  - 기사 제목: Bench to bottle: Exosomes in skin care – breakthrough science or hype?
  - 링크: <https://www.cosmeticsbusiness.com/bench-to-bottle-exosomes-skin-care-breakthrough-science-hype> (**유료: 공개된 부분으로 판단**)
- 출처 4: ELLE, 2026-11-09 (미국 출처로 저장)
  - 기사 제목: The 83 Most Innovative Beauty Products of 2026
  - 링크: <https://www.elle.com/beauty/makeup-skin-care/a74170745/best-beauty-products-2026>
- 문장이 다루는 성분: 엑소좀
- 검색어: exosome, PDRN, longevity, launch
- 나온 곳: 성분 설명 / 근거 출처 4곳을 모두 보고 판단

### 6번

> 해외 소비자 구매 이유 및 K-뷰티 브라이트닝 핵심 성분으로도 언급됩니다.

- 출처 1: Issue & Insights, 2026-03-06 (한국 출처로 저장)
  - 기사 제목: K-뷰티 트렌드 2026: 클린뷰티·비건 화장품·맞춤형 스킨케어
  - 링크: <https://www.issueinsight.co.kr/news/articleView.html?idxno=2662>
- 출처 2: BeautyMatter, 2026-11-26 (미국 출처로 저장)
  - 기사 제목: BeautyMatter Awards 2026: Best Breakthrough Skincare Finalists
  - 링크: <https://beautymatter.com/articles/the-skincare-products-rewriting-the-rulebook>
- 출처 3: Beauty Packaging, 2026-03-19 (미국 출처로 저장)
  - 기사 제목: Olehenriksen Expands Its Peach Glaze Franchise
  - 링크: <https://www.beautypackaging.com/breaking-news/olehenriksen-expands-its-peach-glaze-franchise/>
- 출처 4: 매일경제, 2026-12-16 (한국 출처로 저장)
  - 기사 제목: 日서 먼저 통한 물광 피부 앰플 … 재생효과 뛰어나
  - 링크: <https://www.mk.co.kr/news/special-edition/12235671>
- 문장이 다루는 성분: niacinamide
- 검색어: 나이아신아마이드, 구매 이유, 브라이트닝
- 나온 곳: 성분 설명 / 근거 출처 4곳을 모두 보고 판단

### 7번

> 연어 등에서 추출되는 PDRN은 스킨케어 세럼 부문에서 트렌딩 검색어로 주목받으며, 올리브영과 아마존에서 관련 제품 수가 크게 증가하고 한국 브랜드가 상위 제품을 차지하고 있습니다.

- 출처 1: Cosmetics Business, 2026-12-09 (미국 출처로 저장)
  - 기사 제목: Google's 2026 trending beauty search terms: sleepmaxxing, PDRN and copper peptides
  - 링크: <https://cosmeticsbusiness.com/google-2026-trending-beauty-search-terms-sleepmaxxing-pdrn> (**유료: 공개된 부분으로 판단**)
- 출처 2: Retail Talk, 2026-09-02 (한국 출처로 저장)
  - 기사 제목: 2026 K-뷰티 트렌드 : Trend
  - 링크: <https://retailtalk.co.kr/Trend?bmode=view&idx=173443001>
- 출처 3: NewBeauty, 2026-12-10 (미국 출처로 저장)
  - 기사 제목: From Exosomes to NAD+, These 18 Skin-Care Brands Are Rewriting Anti-Aging
  - 링크: <https://www.newbeauty.com/view/longevity-skin-care-brands-nb100-2026>
- 문장이 다루는 성분: PDRN
- 검색어: PDRN, serum, salmon, Olive Young, Amazon
- 나온 곳: 성분 설명 / 근거 출처 3곳을 모두 보고 판단

### 8번

> K-뷰티 트렌드 리포트에서 PDRN, 펩타이드 등과 함께 고기능 성분으로 주목받고 있습니다.

- 출처 1: Cosmetics Business, 2026-08-04 (미국 출처로 저장)
  - 기사 제목: Cosmetics Business reveals the top 5 K-beauty trends of 2026 in new report
  - 링크: <https://cosmeticsbusiness.com/cosmetics-business-reveals-the-top-5-k-beauty-1>
- 출처 2: Dermatology Times, 2026-08-22 (미국 출처로 저장)
  - 기사 제목: Social Media Mythbusters: Exosomes in Skin Care
  - 링크: <https://www.dermatologytimes.com/view/social-media-mythbusters-exosomes-in-skin-care>
- 출처 3: STAT News, 2026-12-03 (미국 출처로 저장)
  - 기사 제목: Exosome skin care business is fashionable, growing, and unproven | STAT
  - 링크: <https://www.statnews.com/2026/12/03/exosome-treatments-boom-unapproved-therapy-market-growth>
- 문장이 다루는 성분: 엑소좀
- 검색어: exosome, PDRN, peptide
- 나온 곳: 성분 설명 / 근거 출처 3곳을 모두 보고 판단

### 9번

> PDRN은 연어 유래 및 특허 초저분자 식물성 원료로 제조된 성분으로, 히알루론산, 판테놀, 베타글루칸 등과 함께 보습 및 스킨케어 제품에 배합되는 성분입니다.

- 출처 1: Market Economy News, 2026-11-21 (한국 출처로 저장)
  - 기사 제목: 스킨케어는 연말에도 안티에이징·장벽 케어 전쟁 중 [최기자의 화장품 털기]
  - 링크: <https://www.meconomynews.com/news/articleView.html?idxno=203969>
- 출처 2: Who What Wear, 2026-12-10 (미국 출처로 저장)
  - 기사 제목: I Went to Seoul to Find the Best Korean Moisturisers—These Are the 11 You Can Buy in the UK
  - 링크: <https://www.whowhatwear.com/beauty/skin/best-k-beauty-moisturisers>
- 문장이 다루는 성분: PDRN
- 검색어: PDRN, 연어, 식물성, 히알루론산, 판테놀, 베타글루칸
- 나온 곳: 성분 설명 / 근거 출처 2곳을 모두 보고 판단

### 10번

> 판테놀은 비타민 B5로, 미국에서 잘 알려진 활성 성분이며 자연 유래 D-판테놀 변형 제품이 COSMOS·NATRUE 인증을 받고 있습니다.

- 출처 1: Cosmetics Business, 2026-09-16 (미국 출처로 저장)
  - 기사 제목: Panthenol goes natural: Cosphatec introduces two COSMOS- and NATRUE-compliant variations
  - 링크: <https://cosmeticsbusiness.com/panthenol-goes-natural-cosphatec-introduces-two-cosmos-and>
- 출처 2: knpp.co.kr, 2026-12-12 (한국 출처로 저장)
  - 기사 제목: 글래스 스킨의 시대가 저물고 블룸 스킨이 온다 — 피부 장벽 중심 케어가 2026년 뷰티 판을 바꾸는 이유
  - 링크: <http://knpp.co.kr/news/619995>
- 출처 3: Who What Wear, 2026-12-10 (미국 출처로 저장)
  - 기사 제목: I Went to Seoul to Find the Best Korean Moisturisers—These Are the 11 You Can Buy in the UK
  - 링크: <https://www.whowhatwear.com/beauty/skin/best-k-beauty-moisturisers>
- 문장이 다루는 성분: 판테놀
- 검색어: panthenol, vitamin B5, COSMOS, NATRUE
- 나온 곳: 성분 설명 / 근거 출처 3곳을 모두 보고 판단

## 트렌드·국가 비교

### 11번

> 미국 시장에서 2026년 7월 기준 탑 트렌드 성분으로 PDRN, kojic acid, collagen, rosemary, turmeric를 나열하며 kojic acid를 주요 브라이트닝 성분으로 소개함.

- 출처: BeautyMatter, 2026-12-15 (미국 출처로 저장)
- 기사 제목: A Global Guide to Trending Skincare Ingredients
- 링크: <https://beautymatter.com/articles/whats-hot-in-beauty-ingredients>
- 문장이 다루는 성분: kojic acid
- 검색어: kojic acid, PDRN, collagen, rosemary, turmeric, July
- 나온 곳: 출처 요약

### 12번

> 미국은 in-cosmetics Global 등에서 엑소좀 출시가 다수 이뤄지고 ELLE이 혁신 뷰티 제품으로 소개했으며, 한국은 2026 K-뷰티엑스포에서 PDRN과 함께 바이오 성분으로 소개됨

- 출처 1: Cosmetics Business, 2026-09-16 (미국 출처로 저장)
  - 기사 제목: Bench to bottle: Exosomes in skin care – breakthrough science or hype?
  - 링크: <https://www.cosmeticsbusiness.com/bench-to-bottle-exosomes-skin-care-breakthrough-science-hype> (**유료: 공개된 부분으로 판단**)
- 출처 2: BNB Magazine, 2026-12-01 (한국 출처로 저장)
  - 기사 제목: 역대 최대 규모 ‘2026 K-뷰티엑스포 코리아’, 세계 바이어들이 모였다 — BNB Magazine
  - 링크: <https://www.bnbmag.com/news/dec-2026-k-beauty-expo>
- 출처 3: Cosmetics Business, 2026-12-07 (미국 출처로 저장)
  - 기사 제목: Cosmetics Business reveals the top 6 ingredient trends of 2027
  - 링크: <https://cosmeticsbusiness.com/cosmetics-business-reveals-the-top-6-ingredient-trends> (**유료: 공개된 부분으로 판단**)
- 출처 4: ELLE, 2026-11-09 (미국 출처로 저장)
  - 기사 제목: The 83 Most Innovative Beauty Products of 2026
  - 링크: <https://www.elle.com/beauty/makeup-skin-care/a74170745/best-beauty-products-2026>
- 문장이 다루는 성분: 엑소좀
- 검색어: exosome, in-cosmetics Global, ELLE, Korea, PDRN
- 나온 곳: 한·미 차이 / 근거 출처 4곳을 모두 보고 판단

### 13번

> 글루타치온이 피부 톤 개선과 브라이트닝 효과를 내세워 마케팅되는 성분으로, 건강 당국이 주사제 위험성을 경고하고 있음

- 출처: KSAT, 2026-12-15 (미국 출처로 저장)
- 기사 제목: What is glutathione? Why health officials are warning about the popular IV wellness ingredient
- 링크: <https://www.ksat.com/news/ksat-investigates/2026/12/15/what-is-glutathione-why-federal-health-officials-are-warning-about-the-popular-iv-wellness-ingredient/>
- 문장이 다루는 성분: glutathione
- 검색어: glutathione, injection, IV, brightening, skin tone, FDA
- 나온 곳: 출처 요약

### 14번

> 글루타치온이 피부를 더 밝고 광채나게 보이게 하며 한국 뷰티 제품의 슈퍼스타 성분으로 소개됨.

- 출처: Boots, 2026-11-20 (미국 출처로 저장)
- 기사 제목: Glutathione for the skin: everything you need to know
- 링크: <https://www.boots.com/inspire-me/skincare-advice/ingredients/glutathione-for-skin-guide>
- 문장이 다루는 성분: glutathione
- 검색어: glutathione, Korean, K-beauty, superstar, glow
- 나온 곳: 출처 요약

### 15번

> 엘르 2026-11-09에서 엑소좀, 펩타이드, 지방산을 결합한 보습제를 2026 혁신 뷰티 제품으로 소개함

- 출처: ELLE, 2026-11-09 (미국 출처로 저장)
- 기사 제목: The 83 Most Innovative Beauty Products of 2026
- 링크: <https://www.elle.com/beauty/makeup-skin-care/a74170745/best-beauty-products-2026>
- 문장이 다루는 성분: 엑소좀
- 검색어: exosome, peptide, fatty acid, moisturizer
- 나온 곳: 출처 요약

### 16번

> 구글 2026년 검색 데이터 기준 PDRN이 매트릭실, 구리 펩타이드와 함께 스킨케어 세럼 부문 트렌딩 검색어로 부상했으며, PDRN은 연어 등에서 추출되는 재생 성분으로 인기

- 출처: Cosmetics Business, 2026-12-09 (미국 출처로 저장)
- 기사 제목: Google's 2026 trending beauty search terms: sleepmaxxing, PDRN and copper peptides
- 링크: <https://cosmeticsbusiness.com/google-2026-trending-beauty-search-terms-sleepmaxxing-pdrn> (**유료: 공개된 부분으로 판단**)
- 문장이 다루는 성분: PDRN
- 검색어: PDRN, Matrixyl, copper peptide, serum, salmon
- 나온 곳: 출처 요약

### 17번

> 비타민 C가 브라이트닝 스킨케어 액티브로서 바디 케어 부문으로 확장 중이며, 2026년 소비자 관심이 다크스팟과 불균일한 피부톤 관리에 집중돼 있다고 보도함.

- 출처: Cosmetics Business, 2026-11-26 (미국 출처로 저장)
- 기사 제목: Vitamin C body care: the brightening skin care active is moving below the face
- 링크: <https://cosmeticsbusiness.com/vitamin-c-body-care-the-brightening-skin-care> (**유료: 공개된 부분으로 판단**)
- 문장이 다루는 성분: vitamin C
- 검색어: vitamin C, body care, dark spot, uneven skin tone
- 나온 곳: 출처 요약

### 18번

> 2026 코스모뷰티 서울에서 PDRN이 가장 큰 관심을 끈 성분이며, 시카 결합과 스피큘·마이크로니들 전달 기술이 주요 트렌드로 부상함

- 출처: Korea Textile News, 2026-06-01 (한국 출처로 저장)
- 기사 제목: [현장] ‘2026 코스모뷰티 서울’...“K뷰티 제2의 도약을 보여주다”
- 링크: <https://www.ktnews.com/news/articleView.html?idxno=146325>
- 문장이 다루는 성분: PDRN
- 검색어: PDRN, 시카, 스피큘, 마이크로니들
- 나온 곳: 출처 요약

### 19번

> PDRN이 2026년 최대 K-뷰티 스킨케어 성분 트렌드이며, 수분 공급·조직 복구·탄력·콜라겐 합성·피부 재생에 도움이 된다고 소개한다.

- 출처: Cosmetics Business, 2026-09-15 (미국 출처로 저장)
- 기사 제목: PDRN make-up: How K-beauty's trending skin care ingredient is moving into colour cosmetics
- 링크: <https://cosmeticsbusiness.com/pdrn-make-up-how-k-beauty-s-trending-skin> (**유료: 공개된 부분으로 판단**)
- 문장이 다루는 성분: PDRN
- 검색어: PDRN, hydration, repair, elasticity, collagen, regeneration
- 나온 곳: 출처 요약

### 20번

> 미국에서 판테놀이 보습·진정·재생 효과를 가진 잘 알려진 활성 성분으로, 자연 유래 D-panthenol 변형 제품이 COSMOS·NATRUE 인증을 받아 주목받고 있다

- 출처: Cosmetics Business, 2026-09-16 (미국 출처로 저장)
- 기사 제목: Panthenol goes natural: Cosphatec introduces two COSMOS- and NATRUE-compliant variations
- 링크: <https://cosmeticsbusiness.com/panthenol-goes-natural-cosphatec-introduces-two-cosmos-and>
- 문장이 다루는 성분: 판테놀
- 검색어: panthenol, soothing, moisturising, COSMOS, NATRUE
- 나온 곳: 출처 요약

## 숫자 포함

### 21번

> 2026년 상반기 올리브영 PDRN 제품 수는 전년 대비 115% 증가, 아마존 미국에서는 296% 급증하며 아마존 상위 10개 PDRN 제품을 한국 브랜드가 장악함

- 출처: Retail Talk, 2026-09-02 (한국 출처로 저장)
- 기사 제목: 2026 K-뷰티 트렌드 : Trend
- 링크: <https://retailtalk.co.kr/Trend?bmode=view&idx=173443001>
- 문장이 다루는 성분: PDRN
- 검색어: PDRN, 올리브영, 아마존, 115%, 296%, 상위 10개
- 나온 곳: 출처 요약

### 22번

> 해외 소비자들이 나이아신아마이드 10%, 글루타치온 복합체, CICA 추출물을 구매 이유로 꼽는다고 보도하며 글루타치온을 K-뷰티 브라이트닝 핵심 성분으로 소개함.

- 출처: Issue & Insights, 2026-03-06 (한국 출처로 저장)
- 기사 제목: K-뷰티 트렌드 2026: 클린뷰티·비건 화장품·맞춤형 스킨케어
- 링크: <https://www.issueinsight.co.kr/news/articleView.html?idxno=2662>
- 문장이 다루는 성분: glutathione
- 검색어: 글루타치온, 나이아신아마이드, 10%, CICA, 구매 이유
- 나온 곳: 출처 요약

### 23번

> 구글 2026년 트렌딩 뷰티 검색어에 PDRN과 구리 펩타이드가 포함됐으며, 스킨케어 세럼 트렌드 검색어 중 PDRN이 2위를 차지했다고 보도한다.

- 출처: Cosmetics Business, 2026-12-09 (미국 출처로 저장)
- 기사 제목: Google's 2026 trending beauty search terms: sleepmaxxing, PDRN and copper peptides
- 링크: <https://cosmeticsbusiness.com/google-2026-trending-beauty-search-terms-sleepmaxxing-pdrn> (**유료: 공개된 부분으로 판단**)
- 문장이 다루는 성분: PDRN
- 검색어: PDRN, copper peptide, serum, 순위 목록
- 나온 곳: 출처 요약

### 24번

> 아누아가 K팝 데몬 헌터스와 협업해 세라마이드 배리어 콜라겐 마스크 등 5가지 신제품을 출시한다고 보도한다.

- 출처: WWD, 2026-02-02 (미국 출처로 저장)
- 기사 제목: Anua Taps 'KPop Demon Hunters' for Global Partnership
- 링크: <https://wwd.com/pop-culture/new-fashion-releases/anua-kpop-demon-hunters-partnership-1238532731/>
- 문장이 다루는 성분: 세라마이드
- 검색어: Anua, KPop Demon Hunters, ceramide, collagen mask, five
- 나온 곳: 출처 요약

### 25번

> 미국은 아마존에서 제품 수가 296% 급증했고, 장벽 케어 중심 포뮬레이션이 혁신상을 받았다.

- 출처 1: Retail Talk, 2026-09-02 (한국 출처로 저장)
  - 기사 제목: 2026 K-뷰티 트렌드
  - 링크: <https://retailtalk.co.kr/Trend?bmode=view&idx=173443001>
- 출처 2: Cosmetics Business, 2026-11-12 (미국 출처로 저장)
  - 기사 제목: World's first recombinant PDRN powers award-winning skincare innovation
  - 링크: <https://www.cosmeticsbusiness.com/world-s-first-recombinant-pdrn-powers-award-winning-skincare>
- 출처 3: Korea Textile News, 2026-06-01 (한국 출처로 저장)
  - 기사 제목: [현장] ‘2026 코스모뷰티 서울’...“K뷰티 제2의 도약을 보여주다”
  - 링크: <https://www.ktnews.com/news/articleView.html?idxno=146325>
- 출처 4: Who What Wear, 2026-12-10 (미국 출처로 저장)
  - 기사 제목: I Went to Seoul to Find the Best Korean Moisturisers—These Are the 11 You Can Buy in the UK
  - 링크: <https://www.whowhatwear.com/beauty/skin/best-k-beauty-moisturisers>
- 문장이 다루는 성분: PDRN
- 검색어: PDRN, 아마존, 296%, 장벽, 혁신상
- 나온 곳: 한·미 차이 / 근거 출처 4곳을 모두 보고 판단

### 26번

> 2026 K-뷰티 5대 성분 키워드에 시카(CICA)와 어성초(Heartleaf) 진정·장벽 성분이 스테디셀러로 포함됨

- 출처: Issue & Insights, 2026-03-06 (한국 출처로 저장)
- 기사 제목: K-뷰티 트렌드 2026: 클린뷰티·비건 화장품·맞춤형 스킨케어
- 링크: <https://www.issueinsight.co.kr/news/articleView.html?idxno=2662>
- 문장이 다루는 성분: 어성초
- 검색어: 시카, CICA, 어성초, Heartleaf, 스테디셀러, 5대
- 나온 곳: 출처 요약

### 27번

> 톤28이 구리트라이펩타이드-1(GHK-Cu, 블루펩타이드)를 사용한 안티에이징 라인을 출시해 탄성 복원력·볼륨·탄력 등 5개 지표에서 평균 45.7% 개선 효과를 주장하며 K뷰티 성분 경쟁이 본격화

- 출처: 시사저널e, 2026-09-22 (한국 출처로 저장)
- 기사 제목: PDRN 다음은 블루펩타이드·아젤라익산···K뷰티, '성분 경쟁' 본격화
- 링크: <https://www.sisajournal-e.com/news/articleView.html?idxno=423873>
- 문장이 다루는 성분: 펩타이드
- 검색어: 톤28, 구리트라이펩타이드, GHK-Cu, 블루펩타이드, 45.7%
- 나온 곳: 출처 요약

### 28번

> 알기셀(Algiecel)이 미세조류 생산 능력을 5배 늘려 화장품의 어류derived 해양 성분 의존도를 낮추고 있음

- 출처: Personal Care Insights, 2026-10-07 (미국 출처로 저장)
- 기사 제목: Algiecel scales microalgae production as fish oil supply pressures mount
- 링크: <https://www.personalcareinsights.com/news/algiecel-microalgae-cosmetics-fish-oil.html>
- 문장이 다루는 성분: 미세조류
- 검색어: Algiecel, microalgae, fivefold, five times, fish oil
- 나온 곳: 출처 요약

### 29번

> 메디큐브의 코직애씨드 터메릭 라인이 글로벌 누적 판매량 1200만을 돌파했으며, 칙칙한 피부 톤과 기미, 색소 침착을 관리하는 미백 기능성 성분으로 코직애씨드가 소개됨

- 출처: SENTV, 2026-09-03 (한국 출처로 저장)
- 기사 제목: 메디큐브, ‘코직애씨드 터메릭’ 글로벌 누적 판매량 1200만 돌파
- 링크: <https://www.sentv.co.kr/article/view/sentv202609030154>
- 문장이 다루는 성분: kojic acid
- 검색어: 메디큐브, 코직애씨드, 터메릭, 1200만, 기미, 색소 침착
- 나온 곳: 출처 요약

### 30번

> 해조류 스킨케어 시장이 2025년 2억1580만 달러에서 2035년 4억3460만 달러로 성장하며, 특히 한국과 일본의 마린 스킨케어 친숙도가 성장에 기여하고 있음

- 출처: Vocal Media, 2026-06-18 (미국 출처로 저장)
- 기사 제목: Algae Skincare Products Market Is Growing Quietly — Here's Why
- 링크: <https://vocal.media/futurism/algae-skincare-products-market-is-growing-quietly-here-s-why>
- 문장이 다루는 성분: 미세조류
- 검색어: algae, 215.8 million, 434.6 million, 2025, 2035, Korea, Japan
- 나온 곳: 출처 요약
