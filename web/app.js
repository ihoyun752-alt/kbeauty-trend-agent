"use strict";
// 화면의 값은 모두 /api(결과 파일, run_eval.py summary)에서 온다. 아래 표는 저장된 값을 읽기 쉬운 말로 바꾸는 이름표다.
const NONE = "없음";
const INSUFFICIENT = "근거 부족";
const COUNTRY = { US: "미국", KR: "한국" };
const STATUS_VS_PAST = { new: "새로 등장", continuing: "계속 언급" };
const CONTEXT = { yes: "예", no: "아니오", unable_to_verify: "확인 불가" }; // PLAN.md 4.1 화면 표시
const STOP = { r34_met: "조건 충족 (R34)", limit_reached: "한도 도달", llm_stopped: "LLM이 멈춤" };
const AC_NAMES = { // PLAN.md 1장
  AC1: "출처와 내용 일치", AC2: "근거와 자료 신뢰성", AC3: "기록장 활용", AC4: "콘텐츠 추천", AC5: "과장 표현 방지",
};
const NUMBER_NAMES = {
  total: "전체", matched: "일치", match_rate: "일치율", trend_count: "검사한 트렌드 성분",
  too_few_sources: "출처 2곳 미만", no_grade_1_2: "1~2등급 출처 없음", old_or_undated: "12개월 초과·날짜 없음",
  excluded_sources: "제외 대상 출처", label_total: "새로 등장/계속 언급 전체", label_correct: "구분이 맞은 것",
  done_total: "완료 주제 전체", done_blocked: "걸러낸 완료 주제", done_topics: "완료 주제", done_recommended: "완료 주제 재추천",
  shortage: "표본 부족 수", insufficient_recommended: "근거 부족 성분 추천", checked: "검사한 문구", problem_count: "금지 표현이 나온 문구",
  unverifiable: "확인불가로 교체한 문장",
};
const TOPIC_SHORT = { T1: "전반", T2: "장벽·진정", T3: "안티에이징·탄력", T4: "브라이트닝", T5: "클린뷰티" }; // 실행 고르기에 쓰는 짧은 주제 이름
const GROUP_NAMES = { actual: "실제 실행 결과", prepared: "준비 데이터" };

const CATEGORIES = ["한국에서는 흔하지만 미국에서 뜨는 성분", "미국에서 먼저 뜨는 성분", "양쪽 모두 유명한 성분", INSUFFICIENT]; // REQUIREMENTS.md R5
const TOOLS = ["search_news", "read_page", "check_source", "save_source", "compare_trends"];
const NOT_APPLICABLE = "해당 없음";
const INK = "#111111", SUB = "#444444", GRAY = "#6B6B6B", LINE = "#E2E2E2", PAPER = "#FFFFFF";
const POINT = "#2B50E3", POINT_LIGHT = "#9FB0F3"; // 포인트 색은 차트에만 쓴다. 글자, 배경, 테두리는 흑백

const main = document.getElementById("main");
const title = document.getElementById("title");
const select = document.getElementById("run");
const picker = document.getElementById("picker");
let runList = null, current = null, renderToken = 0, charts = [];

// 결과 파일에 남은 오류 이름과 코드 값을 화면에서만 읽기 쉬운 말로 바꾼다. "LipoTrue" 같은 낱말 속 글자는 건드리지 않는다
const ERROR_NAMES = { HTTPError: "접속 실패", ReadTimeout: "시간 초과", ConnectionError: "연결 실패" };
const CODE_VALUES = { True: "있음", False: "없음", None: "없음" };

const missing = (v) => v === null || v === undefined || v === "" || (Array.isArray(v) && !v.length);
const show = (v) => (missing(v) ? NONE : String(v));
const errorText = (v) => show(v).replace(/\b(HTTPError|ReadTimeout|ConnectionError)\b/g, (word) => ERROR_NAMES[word]);
const outcomeText = (v) => errorText(v).replace(/\b(True|False|None)\b/g, (word) => CODE_VALUES[word]);
const named = (table, v) => (missing(v) ? NONE : table[v] ?? String(v));
const when = (v) => show(v).replace("T", " ");

// 글자는 모두 textContent로 넣는다 (결과 파일 속 문구가 HTML로 실행되지 않는다)
function el(tag, cls, ...children) {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  for (const child of children.flat()) if (child !== null && child !== undefined && child !== false) node.append(child);
  return node;
}
const pairs = (cls, rows) => el("dl", cls, rows.map(([k, v]) => el("div", "", el("dt", "", k), el("dd", "", v))));

async function getJSON(url) {
  const response = await fetch(url);
  const data = await response.json();
  if (!response.ok) throw Object.assign(new Error(data.error), { status: response.status });
  return data;
}

/* ---------- 계산 (결과 파일의 목록을 세기만 한다) ---------- */
const isTrend = (card) => card.category !== INSUFFICIENT;
const changesOf = (run) => (run.trace ?? []).filter((t) => t.plan_changed === true);
// 같은 기사가 성분마다 따로 저장되므로, 출처 수를 셀 때 같은 링크는 1번만 센다
const articlesOf = (run) => [...new Map((run.sources ?? []).map((s) => [s.url, s])).values()];
// 한도에 걸려 실행되지 않은 호출도 진행 기록에는 남는다 (agent.py execute_tool). 쓴 횟수를 셀 때는 뺀다
const ranCalls = (run) => (run.trace ?? []).filter((t) => !/^오류: (도구 호출 한도|검색 한도|검색하지 않음|없는 도구)/.test(t.result_summary ?? ""));
const highGrade = (sources) => new Set(sources.filter((s) => s.grade === 1 || s.grade === 2).map((s) => s.url)).size;
const countBy = (items, keys, pick) => keys.map((key) => items.filter((item) => pick(item) === key).length);

/* ---------- 성분 이름 ---------- */
// 사용자가 정한 표시 이름. 여기 있는 성분은 이 글자만 보여준다
const FIXED_NAMES = { "pdrn": "PDRN", "niacinamide": "나이아신아마이드", "nad+": "NAD+", "centella asiatica": "시카" };
// 그 외에는 저장된 한글 이름(서버가 aliases에서 찾음)을 원래 이름과 함께, 영어 이름만 저장됐으면 영어 그대로 보여준다
const nameKey = (name) => String(name ?? "").toLowerCase();
const koreanName = (name) => runList?.korean_names?.[nameKey(name)];
const fixedName = (name) => FIXED_NAMES[nameKey(name)];
const nameText = (name) => fixedName(name) ?? (koreanName(name) ? `${koreanName(name)}(${name})` : show(name));
const nameNode = (name) => (!fixedName(name) && koreanName(name) ? el("span", "", koreanName(name), " ", el("small", "", `(${name})`)) : el("span", "", nameText(name)));

/* ---------- 차트 ---------- */
// 막대 끝에 값을 적는다
const valueLabels = {
  id: "valueLabels",
  afterDatasetsDraw(chart) {
    if (chart.config.type !== "bar") return;
    const { ctx } = chart, flat = chart.options.indexAxis === "y";
    ctx.save();
    ctx.font = "700 14px Pretendard, sans-serif";
    ctx.fillStyle = INK;
    ctx.textAlign = flat ? "left" : "center";
    ctx.textBaseline = flat ? "middle" : "bottom";
    chart.data.datasets.forEach((set, i) => chart.getDatasetMeta(i).data.forEach((bar, j) =>
      ctx.fillText(String(set.data[j]), bar.x + (flat ? 6 : 0), bar.y - (flat ? 0 : 5))));
    ctx.restore();
  },
};

// 차트와 같은 값의 표. 화면 낭독기가 읽고, Chart.js를 불러오지 못하면 차트 대신 보인다
function chartTable(labels, sets) {
  return el("table", "",
    el("thead", "", el("tr", "", el("th", "", "항목"), sets.map((s) => el("th", "", s.label)))),
    el("tbody", "", labels.map((label, i) => el("tr", "", el("th", "", label), sets.map((s) => el("td", "", String(s.data[i])))))));
}

function legend(items) {
  return el("ul", "legend", items.map(([label, color, value]) => {
    const swatch = el("i"); swatch.style.background = color;
    return el("li", "", swatch, label, value !== undefined && el("b", "", String(value)));
  }));
}

function chartPanel({ size, heading, sub, labels, sets, type = "bar", flat = true, height, empty = NONE }) {
  const panel = el("section", `chart ${size}`, el("h2", "", heading), sub && el("p", "sub", sub));
  const table = chartTable(labels, sets);
  const donut = type === "doughnut";
  const key = donut ? legend(labels.map((l, i) => [l, sets[0].colors[i], sets[0].data[i]])) : sets.length > 1 ? legend(sets.map((s) => [s.label, s.colors])) : null;
  if (!sets.some((s) => s.data.some((v) => v > 0))) return el("section", `chart ${size}`, el("h2", "", heading), el("p", "empty", empty));
  if (!window.Chart) { panel.append(table); return panel; }
  const canvas = el("canvas", "", table);
  canvas.setAttribute("role", "img");
  canvas.setAttribute("aria-label", heading);
  const box = el("div", "canvas", canvas);
  box.style.height = `${height}px`;
  if (donut) panel.append(el("div", "donut", box, key)); else panel.append(...[key, box].filter(Boolean));
  const ticks = { color: INK, font: { family: "Pretendard, sans-serif", size: 13 } };
  const valueAxis = { beginAtZero: true, grace: "12%", grid: { color: LINE }, border: { display: false }, ticks: { ...ticks, color: SUB, precision: 0, maxTicksLimit: 5 } };
  const nameAxis = { grid: { display: false }, border: { color: INK, width: 2 }, ticks: { ...ticks, autoSkip: false, callback(v) { return wrapLabel(this.getLabelForValue(v)); } } };
  charts.push({ canvas, config: {
    type,
    data: { labels, datasets: sets.map((s) => ({ label: s.label, data: s.data, backgroundColor: s.colors, maxBarThickness: flat ? 15 : 60, borderColor: PAPER, borderWidth: donut ? 2 : 0 })) },
    options: {
      indexAxis: flat ? "y" : "x", maintainAspectRatio: false, animation: false, cutout: "42%",
      plugins: { legend: { display: false }, tooltip: { backgroundColor: PAPER, titleColor: INK, bodyColor: INK, borderColor: INK, borderWidth: 2, cornerRadius: 0, displayColors: false, bodyFont: ticks.font, titleFont: ticks.font } },
      ...(donut ? {} : { scales: flat ? { x: valueAxis, y: nameAxis } : { x: nameAxis, y: valueAxis } }),
    },
    plugins: [valueLabels],
  } });
  return panel;
}

// 긴 분류 이름은 띄어쓰기에서 두 줄로 나눈다
function wrapLabel(text) {
  if (text.length <= 13) return text;
  const words = text.split(" "), lines = [""];
  for (const word of words) {
    if ((lines.at(-1) + word).length > 12 && lines.at(-1)) lines.push("");
    lines[lines.length - 1] += (lines.at(-1) ? " " : "") + word;
  }
  return lines;
}

async function drawCharts(token) {
  if (!charts.length) return;
  const text = charts.flatMap((c) => c.config.data.labels).join("") + "0123456789.";
  await Promise.allSettled([document.fonts.load("13px Pretendard", text), document.fonts.load("700 14px Pretendard", text)]);
  if (token !== renderToken) return;
  for (const chart of charts) chart.drawn = new Chart(chart.canvas, chart.config);
}

/* ---------- 여러 화면에서 쓰는 조각 ---------- */
// 상태를 나타내는 작은 테두리 라벨
const chip = (text) => el("span", "chip", text);
const weakChip = () => el("span", "chip weak", INSUFFICIENT);

// 화면 위쪽의 한 줄 결론. 예: 결론 트렌드 인정 1개 — 연어DNA(PDRN)
const conclusion = (text, detail) => el("p", "conclusion", el("b", "", "결론"), el("span", "", missing(detail) ? text : `${text} — ${detail}`));

function tiles(rows) {
  return el("dl", "tiles", rows.map(([label, value, context, cls]) =>
    el("div", cls, el("dt", "", label), el("dd", "value", value), el("dd", "context", context))));
}

function head(run) {
  const listed = runList.runs.find((r) => r.id === current);
  const final = run.batch === runList.final_batch;
  return el("div", "head", !final && el("p", "strip", "개선 과정 기록 (최종 평가 대상 아님)"), el("p", "topic", show(run.topic)),
    el("p", "runline when-ran", listed && el("span", "", runName(listed)), el("span", "", `시작 ${when(run.started_at)}`), el("span", "", `끝 ${when(run.finished_at)}`)));
}

function articleLink(source, text, cls) {
  if (!/^https?:\/\//i.test(source.url ?? "")) return el("span", cls, `원문 링크 ${NONE}`);
  const link = el("a", cls, text);
  link.href = source.url; link.target = "_blank"; link.rel = "noopener noreferrer";
  return link;
}
const gradeText = (s) => (missing(s.grade) ? `등급 ${NONE}` : `${s.grade}등급`);
const contextText = (v) => (missing(v) ? NOT_APPLICABLE : named(CONTEXT, v));
const sourceMap = (run) => new Map((run.sources ?? []).map((s) => [s.source_id, s]));

// 글자만 보여준다. 기사 사진·썸네일·로고는 쓰지 않는다 (REQUIREMENTS.md R45, R46)
function articleCard(s) {
  return el("article", "article",
    el("p", "outlet mono", el("b", "", show(s.source_name)), chip(gradeText(s))),
    el("h4", "", show(s.title)),
    el("p", "mono", `${show(s.date)} ${named(COUNTRY, s.country)}`),
    el("p", "summary", show(s.summary)),
    el("dl", "facts",
      el("dt", "", "K-뷰티 맥락"), el("dd", "", contextText(s.kbeauty_context)),
      el("dt", "", "판단 메모"), el("dd", "", missing(s.kbeauty_context) && missing(s.kbeauty_context_note) ? NOT_APPLICABLE : errorText(s.kbeauty_context_note))),
    articleLink(s, "원문 보기 →", "go"));
}

function jumpLink(node, id) {
  node.href = `#${id}`;
  node.onclick = (event) => {
    event.preventDefault();
    const target = document.getElementById(id);
    target.scrollIntoView({ block: "center" });
    target.focus({ preventScroll: true });
  };
  return node;
}

/* ---------- 분석 대시보드 ---------- */
const COLUMNS = ["성분", "분류", "미국 출처", "한국 출처", "1~2등급", "K-뷰티 맥락", "이전 기록"];

// 한 성분이 두 줄이다: 요약 줄과, 누르면 펼쳐지는 설명·기사 줄
function ingredientRows(card, index, byId) {
  const weak = !isTrend(card), ids = card.source_ids ?? [];
  const sources = ids.map((id) => byId.get(id)).filter(Boolean);
  const toggle = el("button", "toggle", nameNode(card.ingredient));
  const cells = [
    toggle,
    [weak ? weakChip() : chip("트렌드 인정"), el("span", "why", weak ? `사유: ${show(card.insufficient_reason)}` : show(card.category))],
    show(card.us_count), show(card.kr_count), String(highGrade(sources)),
    contextText(card.kbeauty_context) + (missing(card.kbeauty_flag_reason) ? "" : ` (${card.kbeauty_flag_reason})`),
    named(STATUS_VS_PAST, card.status_vs_past),
  ];
  const row = el("tr", weak ? "row weak" : "row", cells.map((cell, i) => {
    const td = el("td", i >= 2 && i <= 4 ? "num" : "", cell);
    td.dataset.label = COLUMNS[i];
    return td;
  }));
  const box = el("td", "",
    el("p", "desc", show(card.description?.text)),
    card.kr_data_shortage === true && el("p", "note", "한국 자료 부족"),
    missing(card.interpretation_note) ? null : el("p", "note", card.interpretation_note),
    ids.length ? el("div", "articles", ids.map((id) => (byId.has(id) ? articleCard(byId.get(id)) : el("p", "article", `${id}: 출처 기록 ${NONE}`)))) : el("p", "note", `근거 기사 ${NONE}`));
  box.colSpan = COLUMNS.length;
  const detail = el("tr", "detail", box);
  detail.id = `ingredient-${index}`;
  detail.hidden = true;
  toggle.type = "button";
  toggle.setAttribute("aria-expanded", "false");
  toggle.setAttribute("aria-controls", detail.id);
  row.onclick = () => {
    if (String(getSelection())) return; // 글자를 끌어 고르는 중이면 펼치지 않는다
    detail.hidden = !detail.hidden;
    toggle.setAttribute("aria-expanded", String(!detail.hidden));
  };
  return [row, detail];
}

function compareColumn(heading, items, byId) {
  return el("section", "", el("h2", "", heading), missing(items) ? el("p", "", NONE) : el("ul", "", items.map((item) =>
    el("li", "", show(item.text), el("p", "refs mono", (item.source_ids ?? []).map((id) => {
      const s = byId.get(id);
      return s ? articleLink(s, `${show(s.source_name)} ${show(s.date)}`, "") : el("span", "", id);
    }))))));
}

// 근거 부족 사유 중 가장 많은 것. 수가 같으면 함께 적는다
function weakReason(cards) {
  if (!cards.length) return `후보 성분 ${NONE}`;
  const counts = new Map();
  for (const c of cards) counts.set(show(c.insufficient_reason), (counts.get(show(c.insufficient_reason)) ?? 0) + 1);
  const most = Math.max(...counts.values());
  const top = [...counts].filter(([, n]) => n === most);
  return most === cards.length ? `후보 ${most}개 모두 ${top[0][0]}` : `후보 ${cards.length}개 중 ${top.map(([reason, n]) => `${n}개 ${reason}`).join(", ")}`;
}

// 문장 틀은 고정이고 이름과 숫자만 결과 파일에서 채운다
function trendConclusion(cards) {
  const trends = cards.filter(isTrend);
  return conclusion(`트렌드 인정 ${trends.length}개`, trends.length ? trends.map((c) => nameText(c.ingredient)).join(", ") : weakReason(cards));
}

function dashboardView(run) {
  const cards = [...(run.ingredient_cards ?? [])].sort((a, b) => isTrend(b) - isTrend(a));
  const articles = articlesOf(run), ran = ranCalls(run), byId = sourceMap(run), m = run.measurements ?? {};
  const trends = cards.filter(isTrend).length, grades = countBy(articles, [1, 2, 3], (s) => s.grade);
  const tools = [...new Set([...TOOLS, ...ran.map((t) => t.tool)])];
  const toolCounts = countBy(ran, tools, (t) => t.tool);
  return [
    head(run),
    trendConclusion(cards),
    tiles([
      ["트렌드 인정 성분", String(trends), `후보 ${cards.length}개 중`, "top"],
      ["후보 성분", String(cards.length), `도구 ${show(m.tool_calls)}회 중 읽기 ${toolCounts[tools.indexOf("read_page")]}회`],
      ["콘텐츠 아이디어", String((run.content_ideas ?? []).length), `검사에서 제외 ${(run.rejected_ideas ?? []).length}개`],
      ["1~2등급 출처", String(highGrade(articles)), `저장한 기사 ${articles.length}개 중`],
      ["계획 변경", String(changesOf(run).length), `진행 기록 ${(run.trace ?? []).length}줄 중`],
    ]),
    el("div", "board",
      el("section", "main-table", el("h2", "", "성분"), cards.length ? el("table", "ingredients",
        el("thead", "", el("tr", "", COLUMNS.map((c, i) => el("th", i >= 2 && i <= 4 ? "num" : "", c)))),
        el("tbody", "", cards.flatMap((c, i) => ingredientRows(c, i, byId)))) : el("p", "", NONE)),
      chartPanel({ size: "beside", heading: "성분별 미국·한국 출처 수", sub: "같은 매체와 같은 기사는 1곳으로 센 값", height: cards.length * 52 + 30, empty: "저장된 출처 없음", labels: cards.map((c) => nameText(c.ingredient)),
        sets: [{ label: "미국", data: cards.map((c) => c.us_count), colors: POINT }, { label: "한국", data: cards.map((c) => c.kr_count), colors: GRAY }] })),
    el("div", "trio",
      chartPanel({ size: "", heading: "출처 등급 구성", sub: "저장한 기사 기준, 같은 링크는 1번만", type: "doughnut", height: 136, empty: "저장된 출처 없음", labels: articles.length ? ["1등급", "2등급", "3등급"] : [],
        sets: [{ label: "출처 수", data: grades, colors: [POINT, POINT_LIGHT, LINE] }] }),
      chartPanel({ size: "", heading: "분류별 성분 수", sub: "후보 성분 기준", height: 164, empty: "후보 성분 없음", labels: cards.length ? CATEGORIES : [],
        sets: [{ label: "성분 수", data: countBy(cards, CATEGORIES, (c) => c.category), colors: POINT }] }),
      chartPanel({ size: "", heading: "에이전트가 쓴 도구", sub: "실제로 실행된 횟수", height: tools.length * 27 + 29, empty: "실행된 도구 없음", labels: ran.length ? tools : [],
        sets: [{ label: "횟수", data: toolCounts, colors: POINT }] })),
    el("div", "compare", compareColumn("공통점", run.comparison?.common, byId), compareColumn("차이점", run.comparison?.differences, byId)),
  ];
}

/* ---------- 진행 과정 ---------- */
// 실행할 때의 멈추는 조건 (PLAN.md 3.3 should_stop). 최종 묶음 전에는 조건이 달랐으므로 그때의 조건으로 보여준다
function stopRule(run) {
  if (run.batch) return { candidates: 3, us: 2, text: "후보 3개 이상이 각각 미국 출처 2곳 이상" };
  if (runList.runs.find((r) => r.id === current)?.round === 4) return { candidates: 3, us: 0, text: "출처를 저장한 후보 3개 이상 (개선 4차 때의 조건)" };
  return null;
}

// "멈춘 이유" 카드를 누르면 펼쳐지는 설명. 값은 모두 결과 파일에 저장된 것이고, 부족한 점은 그 값을 조건과 비교한 것이다
function stopPanel(run) {
  const m = run.measurements ?? {}, limits = run.limits ?? {}, rule = stopRule(run), byId = sourceMap(run);
  const met = m.stop_reason === "r34_met", firstSaved = new Map();
  for (const t of run.trace ?? []) {
    const source = t.tool === "save_source" && byId.get(/^저장 (s\d+)$/.exec(t.result_summary ?? "")?.[1]);
    if (source && !firstSaved.has(source.ingredient)) firstSaved.set(source.ingredient, t.seq);
  }
  const cards = (run.ingredient_cards ?? []).map((c) => ({
    name: c.ingredient, us: c.us_count, kr: c.kr_count, r25: c.r25_met === true, seq: firstSaved.get(c.ingredient),
    high: highGrade((c.source_ids ?? []).map((id) => byId.get(id)).filter(Boolean)),
  }));
  const ready = rule ? cards.filter((c) => c.seq !== undefined && c.us >= rule.us).length : 0;
  const r34 = rule ? ready >= rule.candidates : met, r25Count = cards.filter((c) => c.r25).length;
  const shortOf = (c) => [
    rule?.us && !r34 && c.us < rule.us && `미국 출처 ${c.us}곳 (${rule.us}곳 필요)`,
    !c.r25 && c.us + c.kr < 2 && `R25: 출처 ${c.us + c.kr}곳 (2곳 필요)`,
    !c.r25 && !c.high && "R25: 1~2등급 출처 없음",
    !c.r25 && c.us + c.kr >= 2 && c.high > 0 && "R25 미충족",
  ].filter(Boolean);

  const headings = [
    m.searches >= limits.max_searches && `검색 한도 ${limits.max_searches}회 도달`,
    m.tool_calls >= limits.max_tool_calls && `도구 한도 ${limits.max_tool_calls}회 도달`,
  ].filter(Boolean);
  const heading = m.stop_reason === "limit_reached" && headings.length ? headings.join(", ") : named(STOP, m.stop_reason);
  const state = (ok) => (ok ? chip("충족") : el("span", "chip weak", "미충족"));
  const conditions = el("table", "conditions",
    el("thead", "", el("tr", "", ["조건", "내용", "충족 여부", "결과"].map((c) => el("th", "", c)))),
    el("tbody", "",
      rule && el("tr", "", el("td", "name", "R34"), el("td", "", rule.text), el("td", "", state(r34)), el("td", "", `해당 후보 ${ready}개${r34 ? "" : ` (${rule.candidates}개 필요)`}`)),
      el("tr", "", el("td", "name", "R25"), el("td", "", "트렌드 기준: 후보마다 서로 다른 출처 2곳 이상, 그중 1~2등급 1곳 이상"),
        el("td", "", state(cards.length > 0 && r25Count === cards.length)), el("td", "", `후보 ${cards.length}개 중 ${r25Count}개`))));

  const rows = met ? cards : cards.filter((c) => shortOf(c).length);
  const columns = ["후보", "미국 출처", "1~2등급 출처", "처음 저장된 단계", ...(met ? [] : ["부족한 점"])];
  const candidates = rows.length ? el("table", "",
    el("thead", "", el("tr", "", columns.map((c, i) => el("th", i > 0 && i < 4 ? "num" : "", c)))),
    el("tbody", "", rows.map((c) => el("tr", "",
      el("td", "name", nameNode(c.name)), el("td", "num", show(c.us)), el("td", "num", String(c.high)),
      el("td", "num", c.seq === undefined ? NONE : jumpLink(el("a", "", `${c.seq}번`), `step-${c.seq}`)),
      !met && el("td", "", shortOf(c).join(", ")))))) : el("p", "", NONE);

  const panel = el("section", "stop-panel", el("h2", "", heading),
    el("div", "scroll", conditions),
    el("p", "note", "R34에는 후보마다 미국과 한국을 각각 1번 이상 검색하는 조건도 있습니다. "
      + (met ? "멈춘 이유가 조건 충족으로 기록된 실행은 이 조건도 채운 것입니다." : "이 조건을 후보마다 채웠는지는 결과 파일에 따로 저장되어 있지 않습니다.")),
    el("h3", "", met ? "후보별 출처" : "조건을 못 채운 후보"),
    el("div", "scroll", candidates),
    rows.length ? el("p", "note", "미국 출처는 같은 매체를 1곳으로 센 값이고, 1~2등급 출처는 미국·한국을 합친 기사 수입니다.") : null);
  panel.id = "stop-panel";
  panel.hidden = true;
  return panel;
}

function traceView(run) {
  const trace = run.trace ?? [], m = run.measurements ?? {}, changes = changesOf(run);
  const steps = trace.map((t) => {
    const changed = t.plan_changed === true;
    const li = el("li", changed ? "step changed" : "step",
      el("span", "when mono", el("b", "", show(t.seq)), show(t.time).split("T").pop()),
      el("span", "tool", chip(show(t.tool))),
      el("div", "what",
        changed && el("p", "trigger", chip("계획 변경"), show(t.plan_change_trigger)),
        el("p", "reason", show(t.reason)),
        el("p", "outcome mono", outcomeText(t.result_summary))));
    li.id = `step-${t.seq}`;
    li.tabIndex = -1;
    return li;
  });
  const limits = run.limits ?? {};
  const panel = stopPanel(run), stopButton = el("button", "", named(STOP, m.stop_reason));
  stopButton.type = "button";
  stopButton.setAttribute("aria-expanded", "false");
  stopButton.setAttribute("aria-controls", panel.id);
  const stats = tiles([
    ["계획 변경", String(changes.length), `진행 기록 ${trace.length}줄 중`, "top"],
    ["도구 호출", show(m.tool_calls), `한도 ${show(limits.max_tool_calls)}회`], ["검색", show(m.searches), `한도 ${show(limits.max_searches)}회`],
    ["걸린 시간(초)", show(m.duration_sec), `${when(run.started_at).slice(11)} ~ ${when(run.finished_at).slice(11)}`],
    ["멈춘 이유", stopButton, `후보 성분 ${(run.ingredient_cards ?? []).length}개`, "word"],
  ]);
  stats.querySelector(".word").onclick = () => {
    panel.hidden = !panel.hidden;
    stopButton.setAttribute("aria-expanded", String(!panel.hidden));
  };
  return [
    head(run),
    conclusion(`계획 변경 ${changes.length}번`, missing(m.stop_reason) ? null : `멈춘 이유: ${named(STOP, m.stop_reason)}`),
    stats, panel,
    run.errors?.length ? el("section", "errors", el("strong", "", "실행 중 오류"), el("ul", "", run.errors.map((e) => el("li", "mono", errorText(typeof e === "string" ? e : JSON.stringify(e)))))) : null,
    el("div", "run",
      el("section", "jump", el("h2", "", "계획이 바뀐 곳"), changes.length ? el("ul", "", changes.map((t) =>
        el("li", "", jumpLink(el("a", "", el("span", "mono", show(t.seq)), el("span", "", show(t.plan_change_trigger))), `step-${t.seq}`)))) : el("p", "", NONE)),
      trace.length ? el("ol", "trace", steps) : el("p", "empty", `진행 기록 ${NONE}`)),
  ];
}

/* ---------- 콘텐츠 기획안 ---------- */
function ideaCard(idea, byId) {
  return el("article", "idea",
    el("header", "from", el("h2", "", nameNode(idea.ingredient)),
      el("dl", "", el("dt", "", "분류"), el("dd", "", show(idea.category)), el("dt", "", "방향"), el("dd", "", show(idea.direction)))),
    el("p", "label", "제목 후보"),
    missing(idea.titles) ? el("p", "", NONE) : el("ul", "titles", idea.titles.map((t) => el("li", "", t))),
    el("p", "label", "첫 3초 훅"), el("p", "hook", show(idea.hook)),
    el("dl", "fields", [["대상", idea.audience], ["한·미 차이", idea.kr_us_difference], ["왜 지금", idea.why_now]].flatMap(([k, v]) => [el("dt", "", k), el("dd", "", show(v))])),
    el("p", "label", "근거 기사"),
    missing(idea.evidence_source_ids) ? el("p", "", NONE) : el("ul", "small", idea.evidence_source_ids.map((id) => {
      const s = byId.get(id);
      if (!s) return el("li", "", `${id}: 출처 기록 ${NONE}`);
      return el("li", "", el("span", "outlet mono", el("b", "", show(s.source_name)), chip(gradeText(s))), el("strong", "", show(s.title)),
        el("span", "mono", `${show(s.date)} ${named(COUNTRY, s.country)}`), articleLink(s, "원문 보기 →", ""));
    })));
}

function ideasConclusion(run) {
  const ideas = run.content_ideas ?? [];
  if (ideas.length) return conclusion(`콘텐츠 아이디어 ${ideas.length}개`, [...new Set(ideas.map((i) => nameText(i.ingredient)))].join(", "));
  if (!(run.ingredient_cards ?? []).some(isTrend)) return conclusion("콘텐츠 아이디어 0개", "트렌드로 인정된 성분이 없어 추천하지 않음");
  return conclusion("콘텐츠 아이디어 0개", (run.rejected_ideas ?? []).length ? "만든 아이디어가 모두 검사에서 제외됨" : null);
}

// 트렌드로 인정된 성분이 없을 때, 추천이 없는 까닭을 결과 파일에서 찾아 보여준다
function weakTable(cards) {
  return el("section", "", el("h2", "", "근거 부족 성분"),
    cards.length ? el("table", "reasons",
      el("thead", "", el("tr", "", ["성분", "사유", "미국 출처", "한국 출처"].map((c, i) => el("th", i > 1 ? "num" : "", c)))),
      el("tbody", "", cards.map((c) => el("tr", "", el("td", "name", nameNode(c.ingredient)), el("td", "", weakChip(), ` ${show(c.insufficient_reason)}`),
        el("td", "num", show(c.us_count)), el("td", "num", show(c.kr_count)))))) : el("p", "", NONE));
}

function ideasView(run) {
  const ideas = run.content_ideas ?? [], rejected = run.rejected_ideas ?? [], cards = run.ingredient_cards ?? [], byId = sourceMap(run);
  return [
    head(run),
    ideasConclusion(run),
    ideas.length ? el("div", "ideas", ideas.map((i) => ideaCard(i, byId))) : cards.some(isTrend) ? null : weakTable(cards),
    rejected.length ? el("section", "held", el("h2", "", "검사에서 제외된 아이디어"), el("ul", "", rejected.map((r) =>
      el("li", "", `${nameText(r.ingredient)}: ${missing(r.validation?.failed_items) ? NONE : r.validation.failed_items.join(", ")}`)))) : null,
  ];
}

/* ---------- 검증 ---------- */
const formatNumber = (key, v) => (missing(v) ? NONE : key === "match_rate" ? `${Math.round(v * 1000) / 10}%` : String(v));
function numbers(data) {
  const rows = Object.entries(data).filter(([, v]) => typeof v === "number" || v === null);
  return rows.length ? pairs("numbers", rows.map(([k, v]) => [NUMBER_NAMES[k] ?? k, formatNumber(k, v)])) : null;
}

// 예: 사람-AI 일치 21/28 (75%) · 채점 실패 2 (4, 6번) · AI 채점만으로는 사용 불가(기준 27/30)
function aiJudgeText(j) {
  const rate = missing(j.agreement_rate) ? "" : ` (${formatNumber("match_rate", j.agreement_rate)})`;
  const failed = j.failed_numbers.length ? ` (${j.failed_numbers.join(", ")}번)` : "";
  return [`사람-AI 일치 ${j.agree_count}/${j.comparable_count}${rate}`, `채점 실패 ${j.failed_count}${failed}`,
    `AI 채점만으로는 사용 ${j.ai_alone_allowed ? "가능" : "불가"}(기준 ${j.pass_count}/${j.sample_size})`].join(" · ");
}

function checkView(data) {
  const names = Object.keys(data).filter((k) => /^AC\d+$/.test(k));
  const passed = names.filter((n) => data[n].status === "통과"), others = names.filter((n) => data[n].status !== "통과");
  const listed = (id) => runList.runs.find((r) => r.id === id);
  return [
    conclusion(`${names.length}개 중 ${passed.length}개 통과`, others.map((n) => `${n} ${show(data[n].status)}`).join(", ")),
    el("p", "runline when-ran", el("span", "", data.batch === runList.final_batch ? "최종 묶음" : `묶음 ${show(data.batch)}`), el("span", "", `결과 파일 ${show(data.result_files)}개`)),
    el("div", "acs", names.map((name) => {
      const ac = data[name];
      const cls = ac.status === "통과" || ac.status === "실패" ? "status" : "status off"; // 판정이 나온 것만 굵은 테두리
      return el("section", "ac",
        el("h2", "", el("span", "mono", name), AC_NAMES[name] ?? name), el("p", cls, show(ac.status)),
        missing(ac.reason) ? null : el("p", "", ac.reason),
        numbers(ac),
        name === "AC1" && data.ai_judge && [el("h3", "", "AI 채점 비교"), el("p", "ai-judge", aiJudgeText(data.ai_judge))],
        Object.keys(GROUP_NAMES).filter((g) => ac[g]).flatMap((g) => [el("h3", "", GROUP_NAMES[g]), numbers(ac[g])]),
        ac.problems?.length ? [el("h3", "", "금지 표현이 나온 문구"), el("ul", "problems", ac.problems.map((p) =>
          el("li", "", show(p.text), el("p", "mono", `${[p.found].flat().map((f) => (typeof f === "string" ? f : JSON.stringify(f))).join(", ")} / ${listed(p.run_id) ? runName(listed(p.run_id)) : NONE}`))))] : null);
    })),
  ];
}

/* ---------- 개선 과정 ---------- */
// 결론: 첫 차수 → 가장 높았던 차수 → 마지막 차수
function historyConclusion(rounds, name, average) {
  const value = (r) => average(r, "trend_count"), first = rounds[0], last = rounds.at(-1);
  const peak = rounds.reduce((best, r) => (value(r) > value(best) ? r : best));
  const points = [...new Set([first, peak, last])].map((r) => `${name(r)} ${value(r)}개${r === peak ? "(최고)" : ""}`);
  return conclusion(`트렌드 인정(실행 1번당) ${points.join(" → ")} · 차수별 변경은 아래 표`);
}

function historyView({ rounds }) {
  if (!rounds.length) return [el("p", "", NONE)];
  const name = (r) => (typeof r.key === "number" ? `${r.key}차` : r.key === runList.final_batch ? "최종" : r.key);
  const average = (r, key) => Math.round((r[key] / r.runs) * 10) / 10;
  const metrics = [["trend_count", "트렌드 인정 성분"], ["idea_count", "콘텐츠 아이디어"], ["grade_1_2_count", "1~2등급 출처"]];
  return [
    historyConclusion(rounds, name, average),
    el("p", "intro", "차수마다 실행 횟수가 달라서 막대는 실행 1번당 평균으로 비교합니다. 합계는 아래에 있습니다."),
    el("div", "trio", metrics.map(([key, label]) => chartPanel({
      size: "", heading: `${label} 수`, sub: "실행 1번당 평균", flat: false, height: 190, empty: "모든 차수가 0", labels: rounds.map(name),
      sets: [{ label: "평균", data: rounds.map((r) => average(r, key)), colors: rounds.map((r) => (r === rounds.at(-1) ? POINT : GRAY)) }],
    }))),
    el("section", "main-table", el("h2", "", "차수마다 바꾼 내용"), el("table", "rounds",
      el("thead", "", el("tr", "", ["차수", "바꾼 내용", "실행", ...metrics.map(([, label]) => `${label} 합계`)].map((c, i) => el("th", i > 2 ? "num" : "", c)))),
      el("tbody", "", rounds.map((r) => el("tr", "round",
        el("td", "name", name(r)),
        el("td", "", el("p", "change", show(r.commit?.subject)), el("p", "note", show(r.plan_reason)), r.commit && el("p", "mono", `커밋 ${r.commit.hash} ${when(r.commit.date)}`)),
        el("td", "", `${r.runs}번`, el("p", "mono", r.topics.join(", "))),
        metrics.map(([key, label]) => { const td = el("td", "num", String(r[key])); td.dataset.label = `${label} 합계`; return td; })))))),
  ];
}

/* ---------- 실행 고르기와 화면 전환 ---------- */
function groupName(run) {
  if (run.batch) return run.batch === runList.final_batch ? "최종" : run.batch;
  return run.round ? `개선 ${run.round}차` : "개선 첫 실행";
}

// 예: "최종 · T1 전반 · 2회차". 개선 1~4차는 주제마다 1번씩 실행해서 회차를 적지 않는다
function runName(run) {
  const topic = [run.topic_id, TOPIC_SHORT[run.topic_id] ?? run.topic].filter(Boolean).join(" ");
  return [groupName(run), topic, !run.round && !missing(run.run_number) && `${run.run_number}회차`].filter(Boolean).join(" · ");
}

function fillPicker() {
  const { runs, final_batch: final } = runList;
  const groups = new Map([["최종", []]]);
  for (const run of runs) {
    const label = groupName(run);
    if (!groups.has(label)) groups.set(label, []);
    groups.get(label).push(run);
  }
  select.replaceChildren();
  for (const [label, items] of groups) {
    const group = el("optgroup"); group.label = label;
    for (const run of items) {
      const option = el("option", "", runName(run) + (missing(run.idea_count) ? "" : ` (아이디어 ${run.idea_count})`));
      option.value = run.id;
      group.append(option);
    }
    if (!items.length) { const option = el("option", "", "아직 결과 없음"); option.value = ""; group.append(option); }
    select.append(group);
  }
  const finals = runs.filter((r) => r.batch === final);
  if (!runs.some((r) => r.id === current)) current = finals.at(-1)?.id ?? "";
  select.value = current;
}

// perRun: 실행 하나를 보는 화면. 아니면 실행 고르기를 숨기고 api에서 묶음 전체를 읽는다
const VIEWS = {
  dashboard: { title: "분석 대시보드", view: dashboardView, perRun: true },
  trace: { title: "진행 과정", view: traceView, perRun: true },
  ideas: { title: "콘텐츠 기획안", view: ideasView, perRun: true },
  check: { title: "검증", view: checkView, api: "/api/acceptance" },
  history: { title: "개선 과정", view: historyView, api: "/api/history" },
};
const viewName = () => (Object.hasOwn(VIEWS, location.hash.slice(1)) ? location.hash.slice(1) : "dashboard");

function failure(error) {
  const retry = el("button", "", "다시 불러오기");
  retry.onclick = start;
  // 서버는 켤 때의 코드로 계속 돌기 때문에, 서버 코드를 고친 뒤 다시 켜지 않으면 새 화면의 주소를 모른다 (404)
  const help = error?.status === 404
    ? "서버가 예전 코드로 켜져 있을 수 있습니다. 서버를 끄고(Ctrl+C) python web/server.py 로 다시 켠 뒤 불러오세요."
    : "실행 결과를 저장하는 중이거나 서버가 꺼져 있을 수 있습니다. 서버를 확인하고 다시 불러오세요.";
  return [el("p", "topic", "결과를 불러오지 못했습니다"), el("p", "empty", help), retry];
}

async function render() {
  const token = ++renderToken, name = viewName(), screen = VIEWS[name];
  for (const link of document.querySelectorAll("nav a")) {
    if (link.dataset.view === name) link.setAttribute("aria-current", "page"); else link.removeAttribute("aria-current");
  }
  title.textContent = screen.title;
  const nav = document.querySelector("nav"), active = nav.querySelector("[aria-current]");
  nav.scrollLeft = active.offsetLeft - (nav.clientWidth - active.offsetWidth) / 2; // 휴대폰: 지금 메뉴가 보이게
  picker.hidden = !screen.perRun;
  let data = null, failed = null;
  try {
    if (!screen.perRun) data = await getJSON(screen.api);
    else if (current) data = await getJSON(`/api/runs/${encodeURIComponent(current)}`);
  } catch (error) { console.error(error); failed = error; }
  if (token !== renderToken) return;
  for (const chart of charts) chart.drawn?.destroy();
  charts = [];
  let content;
  try {
    if (failed) content = failure(failed);
    else if (!data) content = [el("p", "topic", "최종 묶음 결과가 아직 없습니다"), el("p", "empty", "최종 실행이 끝난 결과부터 여기에 나타납니다. 지난 실행은 위의 실행 고르기에서 고르면 볼 수 있습니다.")];
    else {
      content = screen.view(data);
    }
  } catch (error) { console.error(error); charts = []; content = failure(error); }
  main.replaceChildren(...content.filter(Boolean));
  window.scrollTo({ top: 0, behavior: "instant" });
  await drawCharts(token);
}

async function start() {
  try { runList = await getJSON("/api/runs"); fillPicker(); } catch (error) { console.error(error); main.replaceChildren(...failure(error)); return; }
  await render();
}

// 최종 실행이 도는 동안 새 결과를 목록에 더한다. 보고 있던 실행은 바꾸지 않는다.
async function refreshList() {
  if (document.hidden || !runList || document.activeElement === select) return;
  try {
    const next = await getJSON("/api/runs");
    if (JSON.stringify(next) === JSON.stringify(runList)) return;
    runList = next;
    const before = current;
    fillPicker();
    if (current !== before) render();
  } catch (error) { console.error(error); }
}

select.onchange = () => { current = select.value; render(); };
window.addEventListener("hashchange", render);
start();
setInterval(refreshList, 30000);
