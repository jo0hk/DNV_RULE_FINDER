/*
 * app.js — 화면 동작
 *
 *   문장 입력 → /api/search → 출처 카드(+ 연결된 표) 표시 → /api/answer → 답변 + 계산 패널 표시
 *   (서버가 계산을 먼저 하고 그 결과를 답변에 넣는다. 계산 질문이면 같은 결과를 계산 패널에도 보여 준다)
 *   (검색은 바로 끝나고 LLM 답변은 몇 초 걸리므로, 출처를 먼저 보여 준다)
 */
const $ = (id) => document.getElementById(id);

const HANGUL = /[ㄱ-ㅎㅏ-ㅣ가-힣]/;
const ENGLISH_ONLY = "English only. Please enter the sentence in English.";
const HISTORY_KEY = "dnv-rule-finder-history";
const HISTORY_MAX = 15;
const EXAMPLES = [
  "Emergency towing arrangement SWL changed to 1,000 kN for a 60,000 dwt oil tanker",
  "Bilge plate thickness modified to be thinner than the adjacent bottom plate",
  "Inner bottom plate below a vertically corrugated bulkhead without lower stool is not Z-grade steel",
  "Non-destructive testing omitted after weld repair of a copper alloy casting",
  "Required net plate thickness: longitudinally stiffened bottom plating, 120 kN/m2, panel 3200 x 780 mm, A32 steel, no hull girder stress, AC-I",
  "Section modulus of a T-profile side longitudinal with fixed ends: spacing 750 mm, span 3.2 m, 150 kN/m2 on the plate side, D36, AC-I, no hull girder stress",
];

// 서버 주소. 화면과 서버가 같은 주소면 빈 값이고, 화면만 따로 올렸으면 config.js에 적은 주소다
const API_BASE = (window.API_BASE || "").replace(/\/+$/, "");

let llm = null;          // 서버가 쓰는 LLM 이름. 없으면 검색 결과만 보여 준다
let pdfAvailable = false;   // 서버에 원문 PDF가 있는지. 없으면 "Open PDF" 링크를 숨긴다
let statusRequest = null;   // 진행 중이거나 성공한 /api/health 요청
let controller = null;   // 진행 중인 요청. 새 문장을 보내면 취소한다
let answerText = "";     // Copy 버튼이 복사할 답변 원문


// ---------- 서버 호출 ----------
async function api(path, body, signal) {
  const options = body
    ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body), signal }
    : { signal };
  let response;
  try {
    response = await fetch(API_BASE + path, options);
  } catch (error) {
    if (error.name === "AbortError") throw error;
    throw new Error("Cannot reach the server. Check that it is still running.");
  }
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    const detail = data && typeof data.detail === "string" ? data.detail : `Request failed (${response.status}).`;
    throw new Error(detail);
  }
  return data;
}


// ---------- 글자 처리 ----------
function escapeHtml(text) {
  return String(text).replace(/[&<>"']/g, (c) => (
    { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]
  ));
}

/* LLM이 $L \ge 90$ 처럼 LaTeX로 쓴 짧은 수식을 글자로 바꾼다 (기호, 아래·위 첨자 정도만) */
const TEX_SYMBOLS = {
  ge: "≥", geq: "≥", le: "≤", leq: "≤", neq: "≠", times: "×", cdot: "·", approx: "≈", pm: "±",
  alpha: "α", beta: "β", gamma: "γ", delta: "δ", sigma: "σ", tau: "τ", rho: "ρ", phi: "φ", Delta: "Δ",
};
function texToText(tex) {
  return tex
    .replace(/\\(?:text|mathrm|mathit|mathbf|operatorname)\{([^{}]*)\}/g, "$1")
    .replace(/\\([A-Za-z]+)/g, (match, name) => TEX_SYMBOLS[name] ?? name)
    .replace(/_\{([^{}]*)\}|_([A-Za-z0-9])/g, (m, a, b) => `<sub>${a ?? b}</sub>`)
    .replace(/\^\{([^{}]*)\}|\^([A-Za-z0-9])/g, (m, a, b) => `<sup>${a ?? b}</sup>`)
    .replace(/[{}]/g, "");
}

/* 한 줄 안의 **굵게**, *기울임*, `코드`, $수식$, [1] 같은 출처 번호를 HTML로 바꾼다 */
function inline(text, count) {
  return escapeHtml(text)
    .replace(/`([^`]+)`/g, "<code>$1</code>")
    .replace(/\$([^$\n]+?)\$/g, (match, tex) => `<span class="math">${texToText(tex)}</span>`)
    .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
    .replace(/(^|[^*\w])\*(?!\s)([^*]+?)\*(?!\*)/g, "$1<em>$2</em>")
    .replace(/\[(\d{1,2})\]/g, (match, n, offset, whole) => {
      // "Sec.4 [2]"처럼 조항 번호로 쓰인 것은 출처 번호가 아니다
      const isClause = /(Sec|App)\.\s?\w+\s$/.test(whole.slice(Math.max(0, offset - 14), offset));
      if (isClause || n < 1 || n > count) return match;
      return `<button type="button" class="cite" data-n="${n}" title="Show source ${n}">${n}</button>`;
    });
}

/* LLM 답변(간단한 마크다운)을 HTML로 바꾼다. 제목, 번호·글머리 목록, 문단만 다룬다 */
function renderAnswer(text, count) {
  const blocks = [];
  let last = null;     // 바로 앞 블록. 이어지는 줄을 여기에 붙인다
  for (const raw of text.replace(/\r/g, "").split("\n")) {
    const line = raw.replace(/\t/g, "    ");
    if (!line.trim()) { last = null; continue; }

    const heading = line.match(/^\s{0,3}#{1,6}\s+(.*)$/);
    const item = line.match(/^(\s*)(\d{1,2}[.)]|[-*•])\s+(.*)$/);
    if (heading) {
      blocks.push({ type: "h3", lines: [heading[1]] });
      last = null;
    } else if (item) {
      const numbered = /\d/.test(item[2]);
      last = {
        type: "item", lines: [item[3]],
        depth: Math.min(3, Math.floor(item[1].length / 2)),
        marker: numbered ? item[2] : "",
      };
      blocks.push(last);
    } else if (last && (last.type === "p" || /^\s/.test(line))) {
      last.lines.push(line.trim());
    } else {
      last = { type: "p", lines: [line.trim()] };
      blocks.push(last);
    }
  }

  return blocks.map((block) => {
    const body = block.lines.map((line) => inline(line, count)).join("<br>");
    if (block.type === "h3") return `<h3>${body}</h3>`;
    if (block.type === "p") return `<p>${body}</p>`;
    const numbered = block.marker ? " numbered" : "";
    return `<div class="item d${block.depth}${numbered}">`
         + `<span class="marker">${escapeHtml(block.marker)}</span><div>${body}</div></div>`;
  }).join("");
}

/* 화면 표시용 숫자: 유효숫자 4자리 (계산 자체는 서버에서 반올림 없이) */
function fmt(value) {
  if (typeof value !== "number") return escapeHtml(value);
  if (value === 0) return "0";
  return String(Number(value.toPrecision(4)));
}

function unit(text) {
  return text && text !== "-" ? ` ${escapeHtml(text)}` : "";
}

function skeleton(lines) {
  return `<div class="skeleton">${"<span></span>".repeat(lines)}</div>`;
}


// ---------- 구조화된 표 (표·텍스트 결합 RAG) ----------
function renderTable(table) {
  const head = table.columns.map((c) => `<th>${escapeHtml(c)}</th>`).join("");
  const body = table.rows.map((row) => `<tr>${row.map((c) => `<td>${escapeHtml(c)}</td>`).join("")}</tr>`).join("");
  const notes = table.notes.length
    ? `<ul class="table-notes">${table.notes.map((n) => `<li>${escapeHtml(n)}</li>`).join("")}</ul>` : "";
  return `<figure class="rule-table">
      <figcaption>${escapeHtml(table.title || "Table")} <span>PDF p.${escapeHtml(table.pages.join("-"))}</span></figcaption>
      <div class="table-scroll"><table><thead><tr>${head}</tr></thead><tbody>${body}</tbody></table></div>${notes}
    </figure>`;
}


// ---------- 출처 카드 ----------
function renderSources(sources) {
  const list = $("sources");
  list.innerHTML = "";
  $("source-count").textContent = sources.length;

  for (const source of sources) {
    const parts = source.path.split(" > ").map(escapeHtml);
    const leaf = parts.pop();
    const path = [...parts, `<b>${leaf}</b>`].join("<i>›</i>");
    const href = `${API_BASE}/api/pdf/${encodeURIComponent(source.file)}#page=${source.pdf_page}`;
    const pdfLink = pdfAvailable
      ? `<a class="link" href="${href}" target="_blank" rel="noopener" title="${escapeHtml(source.file)}">Open PDF</a>`
      : "";

    const card = document.createElement("li");
    card.className = "source";
    card.id = `source-${source.number}`;
    card.innerHTML = `
      <div class="source-head">
        <span class="badge">${source.number}</span>
        <div>
          <div class="ref">${escapeHtml(source.ref)}</div>
          <div class="path">${path}</div>
        </div>
      </div>
      <p class="excerpt">${escapeHtml(source.text)}</p>
      <div class="tables" hidden>${(source.tables || []).map(renderTable).join("")}</div>
      <div class="source-foot">
        <span class="meta">Edition ${escapeHtml(source.edition)} · p.${escapeHtml(source.page)}</span>
        <button type="button" class="link toggle">Show more</button>
        ${(source.tables || []).length ? `<button type="button" class="link table-toggle">Tables (${source.tables.length})</button>` : ""}
        ${pdfLink}
      </div>`;
    list.appendChild(card);

    // 발췌문이 5줄 안에 다 들어오면 "Show more"가 필요 없다
    const excerpt = card.querySelector(".excerpt");
    const toggle = card.querySelector(".toggle");
    toggle.hidden = excerpt.scrollHeight <= excerpt.clientHeight + 2;
    toggle.addEventListener("click", () => {
      toggle.textContent = card.classList.toggle("open") ? "Show less" : "Show more";
    });

    // 연결된 표: 병합 칸이 채워진 구조화된 표를 펼쳐 본다
    const tableToggle = card.querySelector(".table-toggle");
    if (tableToggle) {
      const box = card.querySelector(".tables");
      tableToggle.addEventListener("click", () => {
        box.hidden = !box.hidden;
        tableToggle.textContent = box.hidden ? `Tables (${source.tables.length})` : "Hide tables";
      });
    }
  }
}

function sourcesLoading() {
  $("source-count").textContent = "";
  $("sources").innerHTML = `<li class="source">${skeleton(4)}</li>`.repeat(3);
}

/* 답변의 [n]을 눌렀을 때: 해당 출처 카드로 이동하고 잠깐 강조한다 */
function focusSource(number) {
  const card = $(`source-${number}`);
  if (!card) return;
  card.scrollIntoView({ behavior: "smooth", block: "nearest" });
  card.classList.remove("flash");
  void card.offsetWidth;            // 애니메이션을 처음부터 다시 돌리기 위해
  card.classList.add("flash");
}


// ---------- 계산 패널 ----------
function renderCalc(data) {
  const panel = $("calc-panel");
  if (!data || !data.is_calculation) {          // 계산 질문이 아니면 패널을 숨긴다
    panel.hidden = true;
    return;
  }
  panel.hidden = false;
  if (data.status !== "calculated") {
    const missing = data.missing && data.missing.length
      ? `<p class="calc-missing">Missing: ${data.missing.map((m) => `<code>${escapeHtml(m)}</code>`).join(" ")}</p>` : "";
    $("calc-body").innerHTML = `<div class="box info"><strong>Not calculated</strong>${escapeHtml(data.reason || "")}${missing}
      <p class="calc-hint">Add the missing values to your sentence and check again.</p></div>`;
    return;
  }
  const r = data.result;
  const inputs = Object.entries(r.inputs)
    .map(([k, v]) => `<span class="chip"><b>${escapeHtml(k)}</b> ${fmt(v)}</span>`).join("");
  const steps = r.steps.map((s) => `<tr>
      <td class="sym">${escapeHtml(s.symbol)}</td><td>${escapeHtml(s.expression)}</td>
      <td class="mono">${escapeHtml(s.substituted)}</td><td class="num">${fmt(s.value)}${unit(s.unit)}</td>
      <td class="ref-cell">${escapeHtml(s.ref.replace("DNV-RU-SHIP ", ""))}</td></tr>`).join("");
  const notes = r.notes.map((n) => `<li>${escapeHtml(n)}</li>`).join("");
  $("calc-body").innerHTML = `
    <div class="calc-top">
      <div><div class="calc-title">${escapeHtml(r.title)}</div><div class="ref">${escapeHtml(r.ref)}</div></div>
      <div class="calc-value">${escapeHtml(r.symbol)} = <strong>${fmt(r.value)}</strong>${unit(r.unit)}</div>
    </div>
    <div class="chips">${inputs}</div>
    <div class="table-scroll"><table class="steps">
      <thead><tr><th>Step</th><th>Formula</th><th>Substituted</th><th>Value</th><th>Reference</th></tr></thead>
      <tbody>${steps}</tbody></table></div>
    <ul class="calc-notes">${notes}</ul>
    <p class="calc-hint">The language model only picked the formula and read the values from your sentence.
      The numbers were computed by Python code transcribed from the DNV rules and checked against the PDF.</p>`;
}


// ---------- 질문 기록 (이 브라우저에만 저장) ----------
function loadHistory() {
  try {
    const saved = JSON.parse(localStorage.getItem(HISTORY_KEY));
    return Array.isArray(saved) ? saved.filter((q) => typeof q === "string") : [];
  } catch {
    return [];
  }
}

function saveHistory(items) {
  try {
    localStorage.setItem(HISTORY_KEY, JSON.stringify(items));
  } catch {
    // 저장이 막혀 있으면(사생활 보호 모드 등) 기록 없이 쓴다
  }
}

function renderHistory(items) {
  const list = $("history");
  list.innerHTML = "";
  for (const question of items) {
    const row = document.createElement("li");
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = question;
    button.title = question;
    button.addEventListener("click", () => submit(question));
    row.appendChild(button);
    list.appendChild(row);
  }
  $("history-empty").hidden = items.length > 0;
  $("clear-history").hidden = items.length === 0;
}

function remember(question) {
  const items = [question, ...loadHistory().filter((q) => q !== question)].slice(0, HISTORY_MAX);
  saveHistory(items);
  renderHistory(items);
}


// ---------- 화면 상태 ----------
function showNotice(message) {
  $("notice").textContent = message;
  $("notice").hidden = !message;
}

function setBusy(busy) {
  $("submit").disabled = busy;
  $("submit").textContent = busy ? "Checking…" : "Check rules";
}

function showResult(question) {
  $("page").classList.add("has-result");
  $("examples").hidden = true;
  $("result").hidden = false;
  $("asked").textContent = question;
  $("copy").hidden = true;
  $("calc-panel").hidden = true;
  answerText = "";
}

function reset() {
  if (controller) controller.abort();
  setBusy(false);
  showNotice("");
  $("page").classList.remove("has-result");
  $("examples").hidden = false;
  $("result").hidden = true;
  $("question").value = "";
  resize();
  $("question").focus();
}

function resize() {
  const box = $("question");
  box.style.height = "auto";
  box.style.height = `${Math.min(box.scrollHeight, 220)}px`;
}


// ---------- 문장 하나 처리 ----------
async function run(question) {
  showNotice("");
  if (!question) return;
  if (HANGUL.test(question)) {
    showNotice(ENGLISH_ONLY);
    return;
  }

  if (controller) controller.abort();
  const mine = controller = new AbortController();

  setBusy(true);
  showResult(question);
  sourcesLoading();
  $("answer").innerHTML = skeleton(6);

  try {
    // 서버 상태(LLM 유무 등)를 아직 못 받았으면 먼저 기다린다. 쉬던 서버가 깨어나는 중일 수 있다
    await ensureStatus();
    if (mine.signal.aborted) return;

    // (1) 검색: 출처부터 보여 준다
    const found = await api("/api/search", { question }, mine.signal);
    renderSources(found.sources);
    remember(question);

    if (!llm) {
      $("answer").innerHTML = `<div class="box info"><strong>Search results only</strong>
        No LLM API key is configured, so no written answer is generated. The retrieved excerpts are
        listed under Sources. Add a key to <code>.env</code> and restart the server to get an answer.</div>`;
      return;
    }

    // (2) 답변: 서버가 계산을 하고, LLM이 발췌문과 계산 결과를 읽고 쓰는 동안 기다린다
    $("answer").innerHTML = `<p class="waiting">Reading the excerpts and writing the answer…</p>${skeleton(6)}`;
    const data = await api("/api/answer", { question }, mine.signal);

    // 답변의 [n]이 화면의 출처 번호와 어긋나지 않게, 검색 결과가 달라졌으면 다시 그린다
    const key = (sources) => sources.map((s) => `${s.ref}|${s.pdf_page}`).join("\n");
    if (key(data.sources) !== key(found.sources)) renderSources(data.sources);

    answerText = data.answer;
    $("answer").innerHTML = renderAnswer(data.answer, data.sources.length);
    renderCalc(data.calc);       // 계산 질문이 아니거나 계산이 실패했으면 패널을 띄우지 않는다
    $("copy").hidden = false;
    $("copy").textContent = "Copy";
  } catch (error) {
    if (error.name === "AbortError") return;
    if (!$("sources").querySelector(".ref")) {      // 검색 단계에서 실패했으면 출처 칸도 비운다
      $("sources").innerHTML = "";
      $("source-count").textContent = "";
    }
    $("answer").innerHTML = `<div class="box error"><strong>Something went wrong</strong>${escapeHtml(error.message)}</div>`;
  } finally {
    if (controller === mine) setBusy(false);
  }
}

function submit(question) {
  $("question").value = question;
  resize();
  run(question.trim());
}


// ---------- 처음 한 번 ----------
async function loadStatus() {
  const status = $("status");
  status.className = "status";
  $("status-main").textContent = "Connecting…";
  $("status-sub").textContent = "";
  // 공개 서버는 안 쓸 때 꺼져 있다가 첫 요청에 켜지므로, 응답이 늦으면 깨우는 중이라고 알려 준다
  const waking = setTimeout(() => {
    $("status-main").textContent = "Waking up the server…";
    $("status-sub").textContent = "This can take up to a minute.";
  }, 4000);
  try {
    const health = await api("/api/health");
    llm = health.llm;
    pdfAvailable = Boolean(health.pdf);
    $("status-main").textContent = `${health.chunks.toLocaleString("en-US")} chunks indexed`;
    $("status-sub").textContent = llm ? `LLM: ${llm}` : "Search only (no LLM API key)";
    status.className = `status ${llm ? "ok" : "warn"}`;
    return true;
  } catch (error) {
    $("status-main").textContent = "Server not reachable";
    $("status-sub").textContent = "";
    status.className = "status err";
    return false;
  } finally {
    clearTimeout(waking);
  }
}

/* 서버 상태를 한 번만 받아 온다. 실패했으면 다음에 부를 때 다시 시도한다 */
function ensureStatus() {
  if (!statusRequest) {
    statusRequest = loadStatus().then((ok) => {
      if (!ok) statusRequest = null;
      return ok;
    });
  }
  return statusRequest;
}

function init() {
  for (const example of EXAMPLES) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "example";
    button.textContent = example;
    button.addEventListener("click", () => submit(example));
    $("example-list").appendChild(button);
  }

  $("form").addEventListener("submit", (event) => {
    event.preventDefault();
    run($("question").value.trim());
  });
  $("question").addEventListener("input", resize);
  $("question").addEventListener("keydown", (event) => {
    // 엔터로 보내기. 한글 조합 중(isComposing)의 엔터는 보내지 않는다
    if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
      event.preventDefault();
      $("form").requestSubmit();
    }
  });

  $("new-check").addEventListener("click", reset);
  $("clear-history").addEventListener("click", () => {
    saveHistory([]);
    renderHistory([]);
  });

  $("copy").addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(answerText);
      $("copy").textContent = "Copied";
    } catch {
      $("copy").textContent = "Copy failed";
    }
  });

  // 답변의 [n]: 누르면 출처 카드로 이동, 올려 두면 카드에 테두리 표시
  $("answer").addEventListener("click", (event) => {
    const cite = event.target.closest(".cite");
    if (cite) focusSource(cite.dataset.n);
  });
  for (const [type, on] of [["mouseover", true], ["mouseout", false]]) {
    $("answer").addEventListener(type, (event) => {
      const cite = event.target.closest(".cite");
      const card = cite && $(`source-${cite.dataset.n}`);
      if (card) card.classList.toggle("active", on);
    });
  }

  renderHistory(loadHistory());
  ensureStatus();
  $("question").focus();
}

init();
