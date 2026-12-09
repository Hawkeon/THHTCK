(() => {
  "use strict";

  const DATA = window.ETL_DATA;
  if (!DATA) {
    document.body.innerHTML = "<p style='padding:24px;color:#fff'>Không tải được data.js</p>";
    return;
  }

  const $ = (selector, root = document) => root.querySelector(selector);
  const $$ = (selector, root = document) => Array.from(root.querySelectorAll(selector));

  const PHASE_ORDER = ["intro", "setup", "extract", "transform", "load", "audit", "ref"];

  const NAV_GROUPS = [
    { id: "intro", title: "Bắt đầu", nodes: ["overview"] },
    { id: "setup", title: "Nền & điều khiển", nodes: ["cli", "lock", "batch", "watermark"] },
    { id: "extract", title: "Extract", nodes: ["sources", "extractStudents", "extractPayments", "staging"] },
    {
      id: "transform",
      title: "Transform & Quality",
      nodes: ["transformStudents", "transformPayments", "rejects", "dqGate", "baseline"]
    },
    { id: "load", title: "Load", nodes: ["transaction", "loadStudents", "loadPayments", "stale"] },
    {
      id: "audit",
      title: "Audit & vận hành",
      nodes: ["idempotency", "artifacts", "finish", "chaos", "ops"]
    },
    { id: "ref", title: "Tra cứu", nodes: ["cheat", "qa"] }
  ];

  const FILE_MAP = {
    overview: ["README.md", "docs/architecture.md", "DEMO_RUNBOOK.md"],
    cli: ["etl/__main__.py", "etl/config.py"],
    lock: ["etl/lock.py", "etl/pipeline.py"],
    batch: ["etl/batch.py"],
    watermark: ["etl/watermark.py", "etl/extract.py", "etl/pipeline.py"],
    sources: ["sql/source/01_schema.sql", "sql/source/02_seed.sql", "data/raw/sinh_vien.csv"],
    extractStudents: ["etl/extract.py", "etl/csv_utils.py"],
    extractPayments: ["etl/extract.py"],
    staging: ["sql/warehouse/01_schema.sql"],
    transformStudents: ["etl/transform.py", "etl/rules.py"],
    transformPayments: ["etl/transform.py", "etl/load.py"],
    rejects: ["etl/load.py", "etl/models.py", "sql/warehouse/01_schema.sql"],
    dqGate: ["etl/dq.py", "config/etl.yaml"],
    baseline: ["etl/verify.py"],
    transaction: ["etl/pipeline.py", "etl/load.py"],
    loadStudents: ["etl/load.py", "sql/warehouse/02_scd2.sql"],
    loadPayments: ["etl/load.py"],
    stale: ["etl/load.py", "etl/pipeline.py"],
    idempotency: ["etl/load.py", "etl/batch.py", "tests/test_idempotency.py"],
    artifacts: ["etl/pipeline.py", "etl/dq.py"],
    finish: ["etl/batch.py", "etl/verify.py", "etl/watermark.py"],
    chaos: ["etl/pipeline.py", "tests/test_chaos.py"],
    ops: ["etl/trace.py", "etl/verify.py", "etl/doctor.py", "etl/retention.py"],
    cheat: ["DEMO_RUNBOOK.md"],
    qa: ["docs/report/bao-cao.md", "docs/evidence/acceptance-report.md"]
  };

  const STEP_FN_HINTS = {
    cli: [["main"], ["load_settings"]],
    lock: [["RunLock.acquire"], ["RunLock.acquire"], ["RunLock.acquire"], ["RunLock.release"]],
    batch: [["create_batch"], ["update_batch_counts"], ["finish_batch"], []],
    watermark: [["ensure_watermark_table"], ["read_watermarks"], ["effective_since"], [], ["batch_source_maxima"], ["upsert_watermarks"]],
    extractStudents: [["_parse_student_csv"], ["_parse_student_csv"], ["_parse_student_csv"], ["_student_record_in_slice"], ["extract_students"], ["extract_students"]],
    extractPayments: [["verify_source_schema"], ["_fetch_payment_records"], ["_fetch_payment_records"], ["extract_payments"]],
    transformStudents: [["_build_student"], ["_build_student"], ["_build_student"], ["deduplicate"], ["_finalize"]],
    transformPayments: [["get_existing_student_ids"], ["_build_payment"], ["_build_payment"], ["_build_payment"]],
    rejects: [["load_rejects"], ["load_rejects"], ["load_rejects"], ["load_rejects"]],
    dqGate: [["build_dq_report"], ["build_dq_report"], ["evaluate_dq_gate"], ["evaluate_dq_gate"]],
    baseline: [["write_checksum_baseline"], ["write_checksum_baseline"], ["write_checksum_baseline"], ["write_checksum_baseline"]],
    transaction: [["_load_dim_fact"], ["_load_dim_fact"], ["_load_dim_fact"], ["_load_dim_fact"]],
    loadStudents: [["_apply_students"], ["_apply_students"], ["_is_stale"], ["_attributes_changed"], ["_transition_timestamp"], ["_apply_students"], ["_apply_students"], ["_apply_students"]],
    loadPayments: [["_apply_payments"], ["_apply_payments"], ["_resolve_student_sk"], ["_apply_payments"], ["_apply_payments"]],
    stale: [["_stale_reject"], ["_stale_reject"], ["_stale_reject"], ["get_stale_rejects"], ["get_stale_rejects"]],
    idempotency: [["load_students / load_payments"], ["_is_stale"], ["load_students / load_payments"], ["load_students / load_payments"]],
    finish: [["finish_batch"], ["verify_batch"], ["finish_batch"], ["finish_batch"], ["finish_batch"]],
    chaos: [["_run (chaos branches)"], ["_run (chaos branches)"], ["_run (chaos branches)"], ["_run (chaos branches)"]],
    ops: [["trace_student / trace_payment"], ["verify_batch"], ["trace_student / trace_payment"], ["trace_student / trace_payment"]]
  };

  const state = {
    node: null,
    tab: "overview",
    tour: -1,
    mode: "full",
    focusFn: null
  };

  const els = {
    nav: document.getElementById("nav"),
    pipeline: document.getElementById("pipeline"),
    mapView: document.getElementById("mapView"),
    detailView: document.getElementById("detailView"),
    detailContent: document.getElementById("detailContent"),
    backBtn: document.getElementById("backBtn"),
    searchInput: document.getElementById("searchInput"),
    searchResults: document.getElementById("searchResults"),
    themeBtn: document.getElementById("themeBtn"),
    menuBtn: document.getElementById("menuBtn"),
    closeSidebar: document.getElementById("closeSidebar"),
    sidebar: document.getElementById("sidebar"),
    scrim: document.getElementById("scrim"),
    tourBtn: document.getElementById("tourBtn"),
    tourBar: document.getElementById("tourBar"),
    tourLabel: document.getElementById("tourLabel"),
    tourPrev: document.getElementById("tourPrev"),
    tourNext: document.getElementById("tourNext"),
    tourExit: document.getElementById("tourExit"),
    modeBanner: document.getElementById("modeBanner"),
    heroStats: document.getElementById("heroStats"),
    repoLink: document.getElementById("repoLink"),
    commitLabel: document.getElementById("commitLabel")
  };

  /* ---------- helpers ---------- */

  function escapeHtml(value) {
    return String(value ?? "").replace(/[&<>"']/g, (char) => ({
      "&": "&amp;",
      "<": "&lt;",
      ">": "&gt;",
      '"': "&quot;",
      "'": "&#39;"
    }[char]));
  }

  function slug(value) {
    return String(value).toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "") || "x";
  }

  function normalizeText(value) {
    return String(value || "")
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .toLowerCase();
  }

  function formatDate(date) {
    if (!(date instanceof Date) || Number.isNaN(date.getTime())) return "—";
    const pad = (n) => String(n).padStart(2, "0");
    return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())} ${pad(date.getHours())}:${pad(date.getMinutes())}:${pad(date.getSeconds())}`;
  }

  function maxDate(a, b) {
    if (!a) return b;
    if (!b) return a;
    return new Date(Math.max(a.getTime(), b.getTime()));
  }

  function dateFromInput(value) {
    if (!value) return null;
    const date = new Date(value);
    return Number.isNaN(date.getTime()) ? null : date;
  }

  function phaseOf(node) {
    return DATA.phases[node.phase] || DATA.phases.ref;
  }

  function nodeFiles(nodeId) {
    const node = DATA.nodes[nodeId];
    const files = new Set(FILE_MAP[nodeId] || []);
    (node?.functions || []).forEach((fn) => {
      if (fn.file) files.add(fn.file);
    });
    return Array.from(files).slice(0, 8);
  }

  function githubUrl(path) {
    return `${DATA.meta.repo}/blob/${DATA.meta.branch}/${path}`;
  }

  function openExternal(url) {
    window.open(url, "_blank", "noopener,noreferrer");
  }

  function bindOnce(element, event, handler) {
    if (!element || element.dataset.bound === "1") return;
    element.dataset.bound = "1";
    element.addEventListener(event, handler);
  }

  /* ---------- search index ---------- */

  const SEARCH_INDEX = [];

  Object.entries(DATA.nodes).forEach(([id, node]) => {
    const files = nodeFiles(id).join(" ");
    const functions = (node.functions || []).map((fn) => fn.name).join(" ");
    SEARCH_INDEX.push({
      type: "node",
      id,
      title: node.title,
      sub: node.short,
      text: normalizeText([node.title, node.short, node.tagline, node.summary, files, functions].join(" "))
    });
    (node.functions || []).forEach((fn) => {
      SEARCH_INDEX.push({
        type: "fn",
        id,
        fn: fn.name,
        title: fn.name,
        sub: `${node.title} · ${fn.file || "hàm"}`,
        text: normalizeText([fn.name, fn.purpose, fn.file, node.title].join(" "))
      });
    });
  });

  function renderSearchResults(query) {
    const q = normalizeText(query).trim();
    if (!q) {
      els.searchResults.hidden = true;
      els.searchResults.innerHTML = "";
      return;
    }

    const matches = SEARCH_INDEX
      .filter((item) => item.text.includes(q))
      .sort((a, b) => (a.type === b.type ? 0 : a.type === "node" ? -1 : 1))
      .slice(0, 12);

    if (!matches.length) {
      els.searchResults.innerHTML = `<div class="search-empty">Không tìm thấy “${escapeHtml(query)}”. Thử “watermark”, “SCD2”, “_is_stale”, “etl_batch”...</div>`;
      els.searchResults.hidden = false;
      return;
    }

    els.searchResults.innerHTML = matches.map((item) => {
      const node = DATA.nodes[item.id];
      const icon = item.type === "fn" ? "ƒ" : node.icon || "•";
      const title = item.type === "fn" ? `${escapeHtml(item.fn)}()` : escapeHtml(item.title);
      return `
        <button class="search-item" type="button" data-search-node="${item.id}" data-search-fn="${item.type === "fn" ? escapeHtml(item.fn) : ""}">
          <span class="si-icon">${escapeHtml(icon)}</span>
          <span class="si-main">
            <span class="si-title">${title}</span>
            <span class="si-sub">${escapeHtml(item.sub)}</span>
          </span>
        </button>`;
    }).join("");

    els.searchResults.hidden = false;
  }

  /* ---------- sidebar ---------- */

  function renderNav() {
    els.nav.innerHTML = NAV_GROUPS.map((group) => {
      const phase = DATA.phases[group.id] || DATA.phases.ref;
      const items = group.nodes
        .filter((id) => DATA.nodes[id])
        .map((id) => {
          const node = DATA.nodes[id];
          const active = state.node === id ? " active" : "";
          return `
            <button class="nav-item${active}" type="button" data-node="${id}" ${active ? 'aria-current="page"' : ""}>
              <span class="ni-icon">${escapeHtml(node.icon || "•")}</span>
              <span class="ni-label">${escapeHtml(node.short || node.title)}</span>
            </button>`;
        })
        .join("");
      if (!items) return "";
      return `
        <div class="nav-group">
          <div class="nav-group-title" style="--phase-color:${phase.color}">
            <i></i><span>${escapeHtml(group.title)}</span>
          </div>
          <div class="nav-list">${items}</div>
        </div>`;
    }).join("");
  }

  /* ---------- map ---------- */

  function renderHeroStats() {
    const metrics = DATA.nodes.overview?.metrics || [];
    els.heroStats.innerHTML = metrics.map((metric) => `
      <span class="hero-stat"><b>${escapeHtml(metric.value)}</b>${escapeHtml(metric.label)}</span>
    `).join("");
  }

  function updateModeBanner() {
    if (!els.modeBanner) return;
    if (state.mode === "incremental") {
      els.modeBanner.innerHTML = "<b>Incremental</b> — đọc từ <code>watermark − overlap</code>; chỉ nạp phần mới; watermark chỉ tiến khi batch SUCCESS. Bấm node Watermark để xem lab.";
    } else {
      els.modeBanner.innerHTML = "<b>Full snapshot</b> — mỗi lần đọc toàn bộ nguồn; idempotency do unique key + source_updated_at + upsert xử lý. Bấm node Watermark để hiểu nhánh incremental.";
    }
  }

  function renderMap() {
    renderHeroStats();
    updateModeBanner();

    els.pipeline.classList.toggle("mode-incremental", state.mode === "incremental");

    els.pipeline.innerHTML = DATA.flow.map((stage, index) => {
      const phase = DATA.phases[stage.phase] || DATA.phases.ref;
      const chips = stage.chips
        .filter((id) => DATA.nodes[id])
        .map((id) => {
          const node = DATA.nodes[id];
          return `<button class="chip" type="button" data-node="${id}" title="${escapeHtml(node.tagline || node.summary || "")}">
            <span class="chip-icon">${escapeHtml(node.icon || "•")}</span>
            <span>${escapeHtml(node.short || node.title)}</span>
          </button>`;
        })
        .join("");

      const modeTag = state.mode === "incremental" && (stage.id === "setup" || stage.id === "extract")
        ? '<span class="mode-tag">incremental</span>'
        : "";

      const connector = index < DATA.flow.length - 1
        ? `<div class="connector" aria-hidden="true"></div>`
        : "";

      return `
        <article class="stage" style="--phase-color:${phase.color}">
          <div class="stage-rail">
            <span class="stage-no">${escapeHtml(stage.no)}</span>
            <span class="stage-icon">${escapeHtml(stage.icon)}</span>
          </div>
          <div class="stage-body">
            <div class="stage-kicker">${escapeHtml(phase.name)}${modeTag}</div>
            <h3>${escapeHtml(stage.title)}</h3>
            <p>${escapeHtml(stage.desc)}</p>
            <div class="chips">${chips}</div>
          </div>
        </article>
        ${connector}`;
    }).join("");
  }

  /* ---------- blocks ---------- */

  function renderCode(lang, title, code) {
    return `
      <div class="code-card">
        <div class="code-top">
          <span>${escapeHtml(lang || "code")}${title ? ` · ${escapeHtml(title)}` : ""}</span>
          <button class="copy-btn" type="button">Copy</button>
        </div>
        <pre><code>${escapeHtml(code)}</code></pre>
      </div>`;
  }

  function renderTable(headers, rows) {
    return `
      <div class="table-wrap">
        <table>
          <thead><tr>${headers.map((h) => `<th>${h}</th>`).join("")}</tr></thead>
          <tbody>
            ${rows.map((row) => `<tr>${row.map((cell) => `<td>${cell}</td>`).join("")}</tr>`).join("")}
          </tbody>
        </table>
      </div>`;
  }

  function renderBlocks(blocks) {
    return (blocks || []).map((block) => {
      switch (block.type) {
        case "p":
          return `<p>${block.text}</p>`;
        case "list":
          return `<ul>${(block.items || []).map((item) => `<li>${item}</li>`).join("")}</ul>`;
        case "code":
          return renderCode(block.lang, block.title, block.code);
        case "table":
          return renderTable(block.headers || [], block.rows || []);
        case "callout": {
          const icons = { info: "i", good: "✓", warn: "!", bad: "×" };
          return `
            <div class="callout ${block.tone || "info"}">
              <div class="callout-icon">${icons[block.tone] || "i"}</div>
              <div>
                <div class="callout-title">${block.title || ""}</div>
                <div class="callout-text">${block.text || ""}</div>
              </div>
            </div>`;
        }
        default:
          return "";
      }
    }).join("");
  }

  /* ---------- detail ---------- */

  function tabsFor(node) {
    const tabs = [{ id: "overview", label: "Tổng quan" }];
    if (node.steps?.length) tabs.push({ id: "steps", label: "Các bước" });
    if (node.functions?.length) tabs.push({ id: "functions", label: "Hàm & biến" });
    if (node.lab) tabs.push({ id: "lab", label: "Thực hành" });
    if (node.missing?.length) tabs.push({ id: "missing", label: "Nếu không có" });
    if (node.related?.length) tabs.push({ id: "related", label: "Liên quan" });
    return tabs;
  }

  function renderSteps(steps, nodeId) {
    if (!steps?.length) return `<p>Chưa có bước chi tiết.</p>`;
    return `
      <div class="timeline">
        ${steps.map((step, index) => {
          const hints = step.functions || (STEP_FN_HINTS[nodeId] || [])[index] || [];
          const fnLinks = hints.map((name) => `
            <button class="fn-link" type="button" data-fn="${escapeHtml(name)}">ƒ ${escapeHtml(name)}()</button>
          `).join("");
          return `
            <details class="step" data-step="${String(index + 1).padStart(2, "0")}" ${index === 0 ? "open" : ""}>
              <summary>${step.title}</summary>
              <div class="step-body">
                <p>${step.body || ""}</p>
                ${step.code ? renderCode(step.lang, null, step.code) : ""}
                ${fnLinks ? `<div class="fn-links">${fnLinks}</div>` : ""}
              </div>
            </details>`;
        }).join("")}
      </div>`;
  }

  function renderFunctions(functions) {
    if (!functions?.length) return `<p>Chưa có hàm chi tiết.</p>`;
    return `
      <div class="fn-toolbar">
        <button class="btn ghost" type="button" id="expandFns">Mở tất cả</button>
      </div>
      ${functions.map((fn) => {
        const variables = fn.variables || [];
        return `
          <details class="fn-card" id="fn-${slug(fn.name)}">
            <summary>
              <span>
                <span class="fn-name">${escapeHtml(fn.name)}</span>
                <span class="fn-file">${escapeHtml(fn.file || "")}</span>
              </span>
            </summary>
            <div class="fn-body">
              <p class="fn-purpose">${fn.purpose || ""}</p>
              <div class="fn-io">
                <div>
                  <h5>Input</h5>
                  ${(fn.inputs || []).map((x) => `<code>${escapeHtml(x)}</code>`).join("<br>")}
                </div>
                <div>
                  <h5>Output</h5>
                  ${(fn.outputs || []).map((x) => `<code>${escapeHtml(x)}</code>`).join("<br>")}
                </div>
              </div>
              ${variables.length ? `
                <table class="var-table">
                  <thead><tr><th>Biến</th><th>Ý nghĩa</th></tr></thead>
                  <tbody>${variables.map((v) => `<tr><td>${escapeHtml(v.name)}</td><td>${v.meaning || ""}</td></tr>`).join("")}</tbody>
                </table>` : ""}
              ${fn.code ? renderCode("python", "snippet", fn.code) : ""}
            </div>
          </details>`;
      }).join("")}`;
  }

  function renderMissing(missing) {
    if (!missing?.length) return `<p>Không có mục “nếu không có”.</p>`;
    return `
      <div class="missing-list">
        ${missing.map((item) => `
          <div class="missing-item">
            <strong>${escapeHtml(item.item)}</strong>
            <span>${item.consequence || ""}</span>
          </div>`).join("")}
      </div>`;
  }

  function renderRelated(ids) {
    const nodes = (ids || []).map((id) => [id, DATA.nodes[id]]).filter(([, node]) => node);
    if (!nodes.length) return `<p>Không có node liên quan.</p>`;
    return `
      <div class="related-grid">
        ${nodes.map(([id, node]) => `
          <button class="related-card" type="button" data-node="${id}">
            <span class="related-icon">${escapeHtml(node.icon || "•")}</span>
            <span>
              <span class="related-title">${escapeHtml(node.title)}</span>
              <span class="related-sub">${escapeHtml(node.short || "")}</span>
            </span>
          </button>`).join("")}
      </div>`;
  }

  function renderDetail() {
    const node = state.node ? DATA.nodes[state.node] : null;
    if (!node) return;

    const phase = phaseOf(node);
    const tabs = tabsFor(node);
    if (!tabs.some((tab) => tab.id === state.tab)) state.tab = "overview";

    const files = nodeFiles(state.node)
      .map((path) => `<a class="file-link" href="${githubUrl(path)}" target="_blank" rel="noreferrer">${escapeHtml(path)} ↗</a>`)
      .join("");

    const metrics = (node.metrics || []).map((metric) => `
      <div class="metric">
        <div class="metric-label">${escapeHtml(metric.label)}</div>
        <div class="metric-value">${escapeHtml(metric.value)}</div>
      </div>`).join("");

    const io = node.io ? `
      <div class="io-grid">
        <div class="io-card">
          <h4>Input</h4>
          <ul>${(node.io.input || []).map((x) => `<li>${x}</li>`).join("")}</ul>
        </div>
        <div class="io-card">
          <h4>Output</h4>
          <ul>${(node.io.output || []).map((x) => `<li>${x}</li>`).join("")}</ul>
        </div>
      </div>` : "";

    let panel = "";
    if (state.tab === "overview") {
      panel = `
        <div class="content-card prose">
          ${renderBlocks(node.overview || [])}
          ${node.pitfalls?.length ? `
            <div class="callout bad">
              <div class="callout-icon">!</div>
              <div>
                <div class="callout-title">Cạm bẫy</div>
                <div class="callout-text"><ul>${node.pitfalls.map((x) => `<li>${x}</li>`).join("")}</ul></div>
              </div>
            </div>` : ""}
        </div>`;
    } else if (state.tab === "steps") {
      panel = `<div class="content-card">${renderSteps(node.steps, state.node)}</div>`;
    } else if (state.tab === "functions") {
      panel = `<div class="content-card">${renderFunctions(node.functions)}</div>`;
    } else if (state.tab === "lab") {
      panel = `<div id="labRoot"></div>`;
    } else if (state.tab === "missing") {
      panel = `<div class="content-card">${renderMissing(node.missing)}</div>`;
    } else if (state.tab === "related") {
      panel = `<div class="content-card">${renderRelated(node.related)}</div>`;
    }

    els.detailContent.innerHTML = `
      <div class="detail-hero" style="--phase-color:${phase.color}">
        <div class="hero-top">
          <div class="hero-icon">${escapeHtml(node.icon || "•")}</div>
          <div class="hero-copy">
            <div class="phase-badge">${escapeHtml(phase.name)}</div>
            <h1>${escapeHtml(node.title)}</h1>
            <p class="tagline">${escapeHtml(node.tagline || "")}</p>
          </div>
        </div>
        <p class="summary">${escapeHtml(node.summary || "")}</p>
        ${files ? `<div class="hero-links">${files}</div>` : ""}
        ${metrics ? `<div class="metrics-grid">${metrics}</div>` : ""}
        ${io}
      </div>

      <div class="tabs" role="tablist">
        ${tabs.map((tab) => `
          <button class="tab${tab.id === state.tab ? " active" : ""}" type="button" data-tab="${tab.id}" role="tab" aria-selected="${tab.id === state.tab}">
            ${tab.label}
          </button>`).join("")}
      </div>

      <div class="tab-panel">${panel}</div>`;

    if (state.tab === "lab" && node.lab) {
      renderLab(node.lab, document.getElementById("labRoot"));
    }

    if (state.tab === "functions") {
      const expand = document.getElementById("expandFns");
      if (expand) {
        expand.addEventListener("click", () => {
          const cards = $$(".fn-card", els.detailContent);
          const openAll = cards.some((card) => !card.open);
          cards.forEach((card) => { card.open = openAll; });
          expand.textContent = openAll ? "Đóng tất cả" : "Mở tất cả";
        });
      }
    }
  }

  function openNode(id, tab = "overview", push = true, opts = {}) {
    const node = DATA.nodes[id];
    if (!node) return;

    if (state.tour >= 0 && !opts.fromTour) exitTour(false);

    state.node = id;
    state.tab = tab || "overview";
    state.focusFn = opts.focusFn || null;

    els.mapView.hidden = true;
    els.detailView.hidden = false;
    renderDetail();
    renderNav();
    closeSidebar();
    window.scrollTo({ top: 0, behavior: "smooth" });
    document.title = `${node.title} · ETL Explorer`;

    if (push) {
      const hash = `#/node/${id}/${state.tab}`;
      if (location.hash !== hash) history.pushState(null, "", hash);
    }

    if (state.focusFn) {
      focusFunction(state.focusFn);
      state.focusFn = null;
    }
  }

  function setTab(tab) {
    if (!state.node) return;
    state.tab = tab;
    renderDetail();
    const hash = `#/node/${state.node}/${tab}`;
    if (location.hash !== hash) history.pushState(null, "", hash);
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  function showMap(push = true) {
    exitTour(false);
    state.node = null;
    state.tab = "overview";
    els.mapView.hidden = false;
    els.detailView.hidden = true;
    renderNav();
    document.title = "ETL Explorer — Chủ đề 02";
    if (push && location.hash !== "#/") history.pushState(null, "", "#/");
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  function focusFunction(name) {
    const target = document.getElementById(`fn-${slug(name)}`);
    if (!target) return;
    state.tab = "functions";
    target.open = true;
    target.classList.add("flash");
    target.scrollIntoView({ behavior: "smooth", block: "center" });
    setTimeout(() => target.classList.remove("flash"), 1400);
  }

  function showFunction(name) {
    if (!state.node) return;
    state.tab = "functions";
    renderDetail();
    const hash = `#/node/${state.node}/functions`;
    if (location.hash !== hash) history.pushState(null, "", hash);
    focusFunction(name);
  }

  /* ---------- labs ---------- */

  function renderLab(type, root) {
    if (!root) return;
    switch (type) {
      case "watermark": return renderWatermarkLab(root);
      case "scd2": return renderScd2Lab(root);
      case "dq": return renderDqLab(root);
      case "idempotency": return renderIdempotencyLab(root);
      case "chaos": return renderChaosLab(root);
      default:
        root.innerHTML = `<div class="content-card">Lab chưa được cấu hình.</div>`;
    }
  }

  function renderWatermarkLab(root) {
    root.innerHTML = `
      <div class="lab">
        <div class="lab-head">
          <div>
            <h2>Lab: watermark &amp; overlap</h2>
            <p>Chọn mode, watermark, overlap và timestamp của một dòng. Xem dòng có được extract không, load xử lý thế nào và watermark sau đó ra sao.</p>
          </div>
          <span class="lab-badge">interactive</span>
        </div>
        <div class="lab-grid">
          <div class="field">
            <label>Mode</label>
            <select id="wmMode">
              <option value="incremental">Incremental</option>
              <option value="full">Full snapshot</option>
            </select>
          </div>
          <div class="field">
            <label>watermark_at</label>
            <input id="wmAt" type="datetime-local" value="2025-01-16T09:00">
          </div>
          <div class="field">
            <label>overlap_seconds</label>
            <input id="wmOverlap" type="number" min="0" step="30" value="300">
          </div>
          <div class="field">
            <label>updated_at của dòng</label>
            <input id="wmRow" type="datetime-local" value="2025-01-16T08:59">
          </div>
          <div class="field">
            <label>Trạng thái đích</label>
            <select id="wmExisting">
              <option value="new">Khóa mới / chưa có</option>
              <option value="older">Đã có, cũ hơn incoming</option>
              <option value="newer" selected>Đã có, mới hơn incoming</option>
            </select>
          </div>
        </div>
        <div class="lab-actions">
          <button class="btn primary" type="button" id="wmRun">Tính</button>
          <button class="btn ghost" type="button" data-preset="late">Late arrival</button>
          <button class="btn ghost" type="button" data-preset="zero">Overlap = 0</button>
          <button class="btn ghost" type="button" data-preset="new">Dòng mới</button>
          <button class="btn ghost" type="button" data-preset="same">Không đổi</button>
        </div>
        <div id="wmOut"></div>
        <div class="lab-explain" id="wmExplain"></div>
      </div>`;

    const out = root.querySelector("#wmOut");
    const explain = root.querySelector("#wmExplain");

    function read(overrides = {}) {
      const mode = root.querySelector("#wmMode").value;
      const wmAt = dateFromInput(root.querySelector("#wmAt").value);
      const overlap = Math.max(0, Number(root.querySelector("#wmOverlap").value) || 0);
      const row = dateFromInput(root.querySelector("#wmRow").value);
      const existing = root.querySelector("#wmExisting").value;
      return { mode, wmAt, overlap, row, existing, ...overrides };
    }

    function run(overrides = {}) {
      const { mode, wmAt, overlap, row, existing } = read(overrides);
      if (!row) {
        out.innerHTML = `<div class="out-card"><div class="out-label">Lỗi</div><div class="out-value bad">Thiếu updated_at của dòng</div></div>`;
        return;
      }

      let since = null;
      let basis = "";
      if (mode === "full") {
        basis = "Full snapshot: since = None, không dùng watermark.";
      } else if (!wmAt) {
        basis = "Chưa có watermark cho nguồn này → full snapshot.";
      } else {
        since = new Date(wmAt.getTime() - overlap * 1000);
        basis = `since = watermark − overlap = ${formatDate(wmAt)} − ${overlap}s = ${formatDate(since)}.`;
      }

      const included = !since || row.getTime() > since.getTime();
      let outcome = "";
      let tone = "";
      let note = "";

      if (!included) {
        outcome = "Không được extract";
        tone = "bad";
        note = "updated_at ≤ since; điều kiện là strict >. Dòng không vào staging.";
      } else if (existing === "new") {
        outcome = "INSERT";
        tone = "good";
        note = "Chưa có business key trong đích → insert (version 1 hoặc fact mới).";
      } else if (existing === "older") {
        outcome = "UPDATE";
        tone = "warn";
        note = "Incoming mới hơn existing → update fact hoặc mở version SCD2 mới.";
      } else {
        outcome = "SKIP + STALE_RECORD";
        tone = "warn";
        note = "Existing mới hơn hoặc bằng → không ghi đè; ghi STALE_RECORD/SKIPPED.";
      }

      let watermarkAfter = wmAt;
      if (included && wmAt) watermarkAfter = maxDate(wmAt, row);
      if (included && !wmAt) watermarkAfter = row;

      out.innerHTML = `
        <div class="lab-output">
          <div class="out-card">
            <div class="out-label">since</div>
            <div class="out-value ${since ? "" : "warn"}">${since ? formatDate(since) : "None (full)"}</div>
            <div class="out-note">${escapeHtml(basis)}</div>
          </div>
          <div class="out-card">
            <div class="out-label">Dòng có được extract?</div>
            <div class="out-value ${included ? "good" : "bad"}">${included ? "CÓ" : "KHÔNG"}</div>
            <div class="out-note">${included ? `${formatDate(row)} > ${since ? formatDate(since) : "None"}` : `${formatDate(row)} ≤ ${formatDate(since)}`}</div>
          </div>
          <div class="out-card">
            <div class="out-label">Kết quả load</div>
            <div class="out-value ${tone}">${outcome}</div>
            <div class="out-note">${escapeHtml(note)}</div>
          </div>
          <div class="out-card">
            <div class="out-label">Watermark sau batch</div>
            <div class="out-value">${watermarkAfter ? formatDate(watermarkAfter) : "Chưa có"}</div>
            <div class="out-note">upsert dùng GREATEST; stale không làm mốc lùi.</div>
          </div>
        </div>`;

      explain.innerHTML = `
        <strong>Vì sao?</strong>
        ${mode === "full" ? "Full bỏ qua watermark; mọi dòng đều được đọc, idempotency do load xử lý." : ""}
        ${mode === "incremental" && !wmAt ? "Nguồn chưa có watermark nên lần này vẫn full; sau SUCCESS mốc mới được ghi." : ""}
        ${mode === "incremental" && wmAt ? `Incremental dùng <code>updated_at &gt; since</code>. Overlap ${overlap}s giúp thấy dòng đến muộn; nếu existing mới hơn, load skip và ghi stale.` : ""}
        ${existing === "newer" ? " Đây là lý do có overlap mà vẫn không ghi đè: <code>_is_stale()</code> chặn." : ""}
      `;
    }

    root.querySelector("#wmRun").addEventListener("click", () => run());
    root.querySelectorAll("[data-preset]").forEach((button) => {
      button.addEventListener("click", () => {
        const preset = button.dataset.preset;
        if (preset === "late") {
          root.querySelector("#wmMode").value = "incremental";
          root.querySelector("#wmAt").value = "2025-01-16T09:00";
          root.querySelector("#wmOverlap").value = "300";
          root.querySelector("#wmRow").value = "2025-01-16T08:59";
          root.querySelector("#wmExisting").value = "newer";
        } else if (preset === "zero") {
          root.querySelector("#wmOverlap").value = "0";
        } else if (preset === "new") {
          root.querySelector("#wmMode").value = "incremental";
          root.querySelector("#wmAt").value = "2025-01-16T09:00";
          root.querySelector("#wmOverlap").value = "0";
          root.querySelector("#wmRow").value = "2025-01-17T10:00";
          root.querySelector("#wmExisting").value = "new";
        } else if (preset === "same") {
          root.querySelector("#wmMode").value = "incremental";
          root.querySelector("#wmAt").value = "2025-01-16T09:00";
          root.querySelector("#wmOverlap").value = "0";
          root.querySelector("#wmRow").value = "2025-01-16T09:00";
          root.querySelector("#wmExisting").value = "older";
        }
        run();
      });
    });

    run();
  }

  function renderScd2Lab(root) {
    const initial = () => ({
      v1: {
        student_sk: 1,
        ma_sv: "SV001",
        email: "an@example.edu.vn",
        valid_from: "2025-01-11 08:00:00",
        valid_to: null,
        is_current: 1,
        version: 1
      },
      v2: null
    });

    let stateLocal = initial();
    root.innerHTML = `
      <div class="lab">
        <div class="lab-head">
          <div>
            <h2>Lab: SCD2 timeline</h2>
            <p>Chạy lần 1, rồi đổi email và chạy lần 2. Xem bản cũ bị đóng, bản mới mở, và fact chọn <code>student_sk</code> theo ngày giao dịch.</p>
          </div>
          <span class="lab-badge">interactive</span>
        </div>
        <div class="lab-actions">
          <button class="btn primary" type="button" id="scdRun1">Chạy lần 1</button>
          <button class="btn" type="button" id="scdUpdate">Đổi email + chạy lần 2</button>
          <button class="btn ghost" type="button" id="scdReset">Reset</button>
        </div>
        <div id="scdOut"></div>
        <div class="lab-explain" id="scdExplain"></div>
      </div>`;

    const out = root.querySelector("#scdOut");
    const explain = root.querySelector("#scdExplain");

    function rows() {
      const list = [stateLocal.v1];
      if (stateLocal.v2) list.push(stateLocal.v2);
      return list;
    }

    function pick(dateText) {
      const at = new Date(`${dateText}T00:00:00`);
      const covering = rows().filter((row) => {
        const from = new Date(row.valid_from.replace(" ", "T"));
        const to = row.valid_to ? new Date(row.valid_to.replace(" ", "T")) : null;
        return from <= at && (!to || at < to);
      });
      if (covering.length) return covering.sort((a, b) => b.version - a.version)[0];
      return rows().sort((a, b) => b.version - a.version)[0];
    }

    function render() {
      const list = rows();
      out.innerHTML = `
        <div class="table-wrap mini-table">
          <table>
            <thead>
              <tr><th>student_sk</th><th>ma_sv</th><th>email</th><th>valid_from</th><th>valid_to</th><th>is_current</th><th>version</th></tr>
            </thead>
            <tbody>
              ${list.map((row) => `
                <tr class="${row.is_current ? "scd-current" : "scd-row-old"}">
                  <td>${row.student_sk}</td>
                  <td>${escapeHtml(row.ma_sv)}</td>
                  <td>${escapeHtml(row.email)}</td>
                  <td>${escapeHtml(row.valid_from)}</td>
                  <td>${row.valid_to ? escapeHtml(row.valid_to) : "NULL"}</td>
                  <td>${row.is_current}</td>
                  <td>${row.version}</td>
                </tr>`).join("")}
            </tbody>
          </table>
        </div>
        <div class="table-wrap mini-table">
          <table>
            <thead><tr><th>Ngày giao dịch</th><th>_resolve_student_sk chọn</th><th>Lý do</th></tr></thead>
            <tbody>
              <tr><td>2025-01-15</td><td>student_sk = ${pick("2025-01-15").student_sk}</td><td>valid_from ≤ ngày &lt; valid_to; giao dịch trước lần đổi</td></tr>
              <tr><td>2025-08-01</td><td>student_sk = ${pick("2025-08-01").student_sk}</td><td>giao dịch sau lần đổi; chọn version mới</td></tr>
            </tbody>
          </table>
        </div>`;

      explain.innerHTML = list.length === 1
        ? "<strong>Lần 1:</strong> chưa có lịch sử → insert version 1, <code>valid_from = source_updated_at</code>, <code>valid_to = NULL</code>, <code>is_current = 1</code>."
        : "<strong>Lần 2:</strong> email đổi + timestamp mới hơn → đóng bản cũ bằng <code>valid_to</code>, <code>is_current = 0</code>; chèn bản mới <code>version = 2</code>, <code>is_current = 1</code>. Fact cũ vẫn trỏ version 1; fact mới trỏ version 2 theo ngày giao dịch.";
    }

    root.querySelector("#scdRun1").addEventListener("click", () => {
      stateLocal = initial();
      render();
    });

    root.querySelector("#scdUpdate").addEventListener("click", () => {
      if (stateLocal.v2) return;
      stateLocal.v1.valid_to = "2025-07-01 09:00:00";
      stateLocal.v1.is_current = 0;
      stateLocal.v2 = {
        student_sk: 52,
        ma_sv: "SV001",
        email: "an.moi@example.edu.vn",
        valid_from: "2025-07-01 09:00:00",
        valid_to: null,
        is_current: 1,
        version: 2
      };
      render();
    });

    root.querySelector("#scdReset").addEventListener("click", () => {
      stateLocal = initial();
      render();
    });

    render();
  }

  function renderDqLab(root) {
    root.innerHTML = `
      <div class="lab">
        <div class="lab-head">
          <div>
            <h2>Lab: DQ gate</h2>
            <p>Kéo validity và đổi policy. Xem chiều nào dưới ngưỡng, và batch có bị dừng trước dim/fact hay không.</p>
          </div>
          <span class="lab-badge">interactive</span>
        </div>
        <div class="lab-grid">
          <div class="field">
            <label>Validity</label>
            <input id="dqValidity" type="range" min="0.50" max="1" step="0.0001" value="0.8167">
          </div>
          <div class="field">
            <label>Policy</label>
            <select id="dqPolicy">
              <option value="warn">warn — chỉ log</option>
              <option value="fail">fail — dừng batch</option>
            </select>
          </div>
        </div>
        <div class="bars" id="dqBars"></div>
        <div id="dqGate"></div>
        <div class="lab-explain">
          <strong>Vì sao?</strong> <code>evaluate_dq_gate()</code> so từng dimension với <code>dq.min_thresholds</code>. Policy <code>fail</code> chỉ dừng khi có ít nhất một breach. Batch mẫu có validity 0.8167 &lt; 0.90.
        </div>
      </div>`;

    const bars = root.querySelector("#dqBars");
    const gate = root.querySelector("#dqGate");
    const range = root.querySelector("#dqValidity");
    const policy = root.querySelector("#dqPolicy");

    function render() {
      const values = {
        completeness: 0.9150,
        validity: Number(range.value),
        uniqueness: 0.9667,
        consistency: 0.9833,
        timeliness: 0.9833
      };
      const minimums = {
        completeness: 0.90,
        validity: 0.90,
        uniqueness: 0.95,
        consistency: 0.95,
        timeliness: 0.95
      };
      const labels = {
        completeness: "Completeness",
        validity: "Validity",
        uniqueness: "Uniqueness",
        consistency: "Consistency",
        timeliness: "Timeliness"
      };

      const breaches = Object.keys(values).filter((key) => values[key] < minimums[key]);
      const failed = policy.value === "fail" && breaches.length > 0;

      bars.innerHTML = Object.keys(values).map((key) => {
        const value = values[key];
        const min = minimums[key];
        const below = value < min;
        return `
          <div class="bar-row">
            <span class="bar-label">${labels[key]}</span>
            <span class="bar-track">
              <span class="bar-fill ${below ? "below" : ""}" style="width:${Math.max(2, value * 100)}%"></span>
              <span class="bar-threshold" style="left:${min * 100}%" title="min ${min}"></span>
            </span>
            <span class="bar-value">${value.toFixed(4)}</span>
          </div>`;
      }).join("");

      gate.innerHTML = `
        <div class="lab-output">
          <div class="out-card">
            <div class="out-label">Breaches</div>
            <div class="out-value ${breaches.length ? "bad" : "good"}">${breaches.length ? breaches.map((b) => labels[b]).join(", ") : "Không có"}</div>
            <div class="out-note">Threshold: completeness/validity 0.90; còn lại 0.95.</div>
          </div>
          <div class="out-card">
            <div class="out-label">Gate result</div>
            <div class="out-value ${failed ? "bad" : "good"}">${failed ? "DỪNG BATCH" : "LOAD TIẾP"}</div>
            <div class="out-note">${failed ? "policy=fail + có breach → DqThresholdError trước dim/fact." : policy.value === "warn" ? "policy=warn → chỉ log, vẫn load." : "policy=fail nhưng không có breach."}</div>
          </div>
        </div>
        <div class="pill-row">
          ${Object.keys(values).map((key) => `<span class="pill ${values[key] < minimums[key] ? "bad" : "good"}">${labels[key]} ${values[key].toFixed(4)}</span>`).join("")}
          <span class="pill ${policy.value === "fail" ? "warn" : ""}">policy ${policy.value}</span>
        </div>`;
    }

    range.addEventListener("input", render);
    policy.addEventListener("change", render);
    render();
  }

  function renderIdempotencyLab(root) {
    root.innerHTML = `
      <div class="lab">
        <div class="lab-head">
          <div>
            <h2>Lab: chạy lại có nhân đôi?</h2>
            <p>Bấm các lần chạy để thấy inserted/updated/skipped thay đổi, nhưng dim/fact không nhân đôi. Không có truncate.</p>
          </div>
          <span class="lab-badge">interactive</span>
        </div>
        <div class="lab-actions">
          <button class="btn primary" type="button" data-idem="run1">Chạy lần 1</button>
          <button class="btn" type="button" data-idem="run2">Chạy lần 2</button>
          <button class="btn" type="button" data-idem="edit">Sửa 1 payment</button>
        </div>
        <div id="idemOut"></div>
        <div class="lab-explain">
          <strong>Vì sao không nhân đôi?</strong> Unique key (<code>ma_sv</code>/<code>ma_giao_dich</code>) + <code>source_updated_at</code> + upsert/SCD2. Lần 2 các bản ghi equal bị skip và ghi <code>STALE_RECORD</code>.
        </div>
      </div>`;

    const out = root.querySelector("#idemOut");
    const states = {
      run1: { title: "Lần 1 — DB sạch", inserted: 98, updated: 0, skipped: 0, stale: 0, dim: 51, fact: 47, status: "SUCCESS" },
      run2: { title: "Lần 2 — cùng dữ liệu", inserted: 0, updated: 0, skipped: 98, stale: 98, dim: 51, fact: 47, status: "SUCCESS" },
      edit: { title: "Sửa 1 payment mới hơn", inserted: 0, updated: 1, skipped: 97, stale: 97, dim: 51, fact: 47, status: "SUCCESS" }
    };

    function render(key) {
      const data = states[key];
      out.innerHTML = `
        <div class="lab-output">
          <div class="out-card">
            <div class="out-label">Batch</div>
            <div class="out-value ${data.status === "SUCCESS" ? "good" : "bad"}">${data.status}</div>
            <div class="out-note">${escapeHtml(data.title)}</div>
          </div>
          <div class="out-card">
            <div class="out-label">inserted</div>
            <div class="out-value">${data.inserted}</div>
            <div class="out-note">dim + fact</div>
          </div>
          <div class="out-card">
            <div class="out-label">updated</div>
            <div class="out-value">${data.updated}</div>
            <div class="out-note">version/fact mới hơn</div>
          </div>
          <div class="out-card">
            <div class="out-label">skipped / stale</div>
            <div class="out-value">${data.skipped} / ${data.stale}</div>
            <div class="out-note">stale = bản ghi không mới hơn</div>
          </div>
          <div class="out-card">
            <div class="out-label">dim / fact</div>
            <div class="out-value">${data.dim} / ${data.fact}</div>
            <div class="out-note">không đổi giữa các lần</div>
          </div>
        </div>
        <div class="table-wrap mini-table">
          <table>
            <thead><tr><th>etl_batch</th><th>inserted</th><th>updated</th><th>skipped</th><th>rejected</th></tr></thead>
            <tbody><tr><td>${data.status}</td><td>${data.inserted}</td><td>${data.updated}</td><td>${data.skipped}</td><td>${data.stale + 22}</td></tr></tbody>
          </table>
        </div>`;
    }

    root.querySelectorAll("[data-idem]").forEach((button) => {
      button.addEventListener("click", () => render(button.dataset.idem));
    });
    render("run1");
  }

  function renderChaosLab(root) {
    root.innerHTML = `
      <div class="lab">
        <div class="lab-head">
          <div>
            <h2>Lab: chaos &amp; rollback</h2>
            <p>Chọn một tình huống lỗi. Xem batch status, error code, và dim/fact có bị thay đổi không.</p>
          </div>
          <span class="lab-badge">interactive</span>
        </div>
        <div class="lab-actions">
          <button class="btn primary" type="button" data-chaos="target_down">target_down</button>
          <button class="btn" type="button" data-chaos="bad_header">bad_header</button>
          <button class="btn" type="button" data-chaos="mid_load">mid_load</button>
        </div>
        <div id="chaosOut"></div>
        <div class="lab-explain">
          <strong>Điểm chèn:</strong> target_down sau <code>load_rejects</code>; bad_header thay CSV fixture; mid_load sau <code>load_students</code>, trước <code>load_payments</code>. Cả ba đều phải để dim/fact không đổi.
        </div>
      </div>`;

    const out = root.querySelector("#chaosOut");
    const states = {
      target_down: {
        status: "FAILED",
        error: "DB_UNAVAILABLE",
        point: "Sau load_rejects, trước _load_dim_fact",
        dim: "51 → 51",
        fact: "47 → 47",
        staging: "không đổi",
        note: "Mô phỏng outage tại ranh giới load; reject transform vẫn durable."
      },
      bad_header: {
        status: "FAILED",
        error: "INVALID_HEADER",
        point: "extract_students dùng data/chaos/bad_header.csv",
        dim: "51 → 51",
        fact: "47 → 47",
        staging: "không đổi",
        note: "Header sai bị phát hiện trước khi insert staging."
      },
      mid_load: {
        status: "FAILED",
        error: "UNKNOWN_ERROR / LoadError",
        point: "Trong transaction, sau load_students",
        dim: "51 → 51",
        fact: "47 → 47",
        staging: "có thể đã ghi batch/staging",
        note: "Transaction rollback cả dim + fact; stale reject của students có thể vẫn còn trên connection riêng."
      }
    };

    function render(key) {
      const data = states[key];
      out.innerHTML = `
        <div class="lab-output">
          <div class="out-card">
            <div class="out-label">Batch status</div>
            <div class="out-value bad">${data.status}</div>
            <div class="out-note">${escapeHtml(data.point)}</div>
          </div>
          <div class="out-card">
            <div class="out-label">Error</div>
            <div class="out-value bad">${escapeHtml(data.error)}</div>
            <div class="out-note">${escapeHtml(data.note)}</div>
          </div>
          <div class="out-card">
            <div class="out-label">dim</div>
            <div class="out-value good">${data.dim}</div>
            <div class="out-note">trước → sau</div>
          </div>
          <div class="out-card">
            <div class="out-label">fact</div>
            <div class="out-value good">${data.fact}</div>
            <div class="out-note">trước → sau</div>
          </div>
          <div class="out-card">
            <div class="out-label">staging</div>
            <div class="out-value">${escapeHtml(data.staging)}</div>
            <div class="out-note">tùy mode</div>
          </div>
        </div>`;
    }

    root.querySelectorAll("[data-chaos]").forEach((button) => {
      button.addEventListener("click", () => render(button.dataset.chaos));
    });
    render("target_down");
  }

  /* ---------- tour ---------- */

  function updateTourBar() {
    if (state.tour < 0) {
      els.tourBar.hidden = true;
      els.tourBtn.textContent = "▶ Tour";
      return;
    }
    const id = DATA.tour[state.tour];
    const node = DATA.nodes[id];
    els.tourBar.hidden = false;
    els.tourLabel.textContent = `${state.tour + 1}/${DATA.tour.length} · ${node?.title || id}`;
    els.tourPrev.disabled = state.tour === 0;
    els.tourNext.disabled = state.tour === DATA.tour.length - 1;
    els.tourBtn.textContent = "■ Tour";
  }

  function openTourNode() {
    const id = DATA.tour[state.tour];
    if (!id) return;
    openNode(id, "overview", true, { fromTour: true });
    updateTourBar();
  }

  function startTour() {
    state.tour = 0;
    openTourNode();
  }

  function exitTour(push = true) {
    const wasActive = state.tour >= 0;
    state.tour = -1;
    updateTourBar();
    if (wasActive && push && state.node) {
      // Keep the current node; just hide the bar.
    }
  }

  function tourNext() {
    if (state.tour < 0) return;
    if (state.tour >= DATA.tour.length - 1) return;
    state.tour += 1;
    openTourNode();
  }

  function tourPrev() {
    if (state.tour <= 0) return;
    state.tour -= 1;
    openTourNode();
  }

  /* ---------- theme / sidebar / search ---------- */

  function applyTheme(theme) {
    document.documentElement.dataset.theme = theme;
    try {
      localStorage.setItem("etl-theme", theme);
    } catch (_) {
      // file:// or privacy mode may block storage
    }
    els.themeBtn.textContent = theme === "light" ? "☾" : "◐";
  }

  function toggleTheme() {
    const next = document.documentElement.dataset.theme === "light" ? "dark" : "light";
    applyTheme(next);
  }

  function openSidebar() {
    els.sidebar.classList.add("open");
    els.scrim.hidden = false;
  }

  function closeSidebar() {
    els.sidebar.classList.remove("open");
    els.scrim.hidden = true;
  }

  function route() {
    const raw = location.hash.replace(/^#\/?/, "");
    const parts = raw.split("/").filter(Boolean);
    if (parts[0] === "node" && parts[1] && DATA.nodes[parts[1]]) {
      openNode(parts[1], parts[2] || "overview", false, { fromHash: true });
    } else {
      showMap(false);
    }
  }

  /* ---------- init ---------- */

  function init() {
    els.repoLink.href = DATA.meta.repo;
    els.commitLabel.textContent = DATA.meta.commit;

    try {
      const saved = localStorage.getItem("etl-theme");
      const preferred = window.matchMedia?.("(prefers-color-scheme: light)").matches ? "light" : "dark";
      applyTheme(saved || preferred);
    } catch (_) {
      applyTheme("dark");
    }

    renderNav();
    renderMap();

    els.searchInput.addEventListener("input", (event) => renderSearchResults(event.target.value));
    els.searchInput.addEventListener("keydown", (event) => {
      if (event.key === "Enter") {
        const first = els.searchResults.querySelector("[data-search-node]");
        if (first) first.click();
      }
      if (event.key === "Escape") {
        els.searchResults.hidden = true;
        els.searchInput.blur();
      }
    });

    els.searchResults.addEventListener("click", (event) => {
      const item = event.target.closest("[data-search-node]");
      if (!item) return;
      const nodeId = item.dataset.searchNode;
      const fn = item.dataset.searchFn || "";
      els.searchResults.hidden = true;
      els.searchInput.value = "";
      if (fn) {
        openNode(nodeId, "functions", true, { focusFn: fn });
      } else {
        openNode(nodeId, "overview");
      }
    });

    document.addEventListener("click", (event) => {
      if (!event.target.closest(".search-wrap")) {
        els.searchResults.hidden = true;
      }
    });

    document.addEventListener("click", (event) => {
      const nodeButton = event.target.closest("[data-node]");
      if (nodeButton) {
        event.preventDefault();
        openNode(nodeButton.dataset.node, "overview");
        return;
      }

      const tabButton = event.target.closest("[data-tab]");
      if (tabButton) {
        event.preventDefault();
        setTab(tabButton.dataset.tab);
        return;
      }

      const fnButton = event.target.closest("[data-fn]");
      if (fnButton) {
        event.preventDefault();
        showFunction(fnButton.dataset.fn);
        return;
      }

      const copyButton = event.target.closest(".copy-btn");
      if (copyButton) {
        event.preventDefault();
        const code = copyButton.closest(".code-card")?.querySelector("pre code")?.textContent || "";
        const done = () => {
          const old = copyButton.textContent;
          copyButton.textContent = "Copied";
          setTimeout(() => { copyButton.textContent = old; }, 1100);
        };
        if (navigator.clipboard && window.isSecureContext) {
          navigator.clipboard.writeText(code).then(done).catch(done);
        } else {
          const ta = document.createElement("textarea");
          ta.value = code;
          ta.style.position = "fixed";
          ta.style.opacity = "0";
          document.body.appendChild(ta);
          ta.select();
          try { document.execCommand("copy"); } catch (_) {}
          ta.remove();
          done();
        }
      }
    });

    document.addEventListener("keydown", (event) => {
      if (event.key === "/" && !["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement?.tagName)) {
        event.preventDefault();
        els.searchInput.focus();
      }
      if (event.key === "Escape") {
        if (!els.searchResults.hidden) {
          els.searchResults.hidden = true;
        } else if (state.node) {
          showMap();
        }
      }
    });

    els.themeBtn.addEventListener("click", toggleTheme);
    els.menuBtn.addEventListener("click", openSidebar);
    els.closeSidebar.addEventListener("click", closeSidebar);
    els.scrim.addEventListener("click", closeSidebar);

    els.backBtn.addEventListener("click", () => showMap());
    els.tourBtn.addEventListener("click", () => {
      if (state.tour >= 0) exitTour();
      else startTour();
    });
    els.tourNext.addEventListener("click", tourNext);
    els.tourPrev.addEventListener("click", tourPrev);
    els.tourExit.addEventListener("click", () => exitTour());

    $$("[data-mode]").forEach((button) => {
      button.addEventListener("click", () => {
        state.mode = button.dataset.mode;
        $$("[data-mode]").forEach((item) => item.classList.toggle("active", item.dataset.mode === state.mode));
        renderMap();
      });
    });

    els.nav.addEventListener("click", () => {
      if (window.innerWidth <= 1024) closeSidebar();
    });

    window.addEventListener("popstate", route);

    // Brand link back to map
    document.querySelectorAll('a[href="#/"]').forEach((link) => {
      link.addEventListener("click", (event) => {
        event.preventDefault();
        showMap();
      });
    });

    route();
  }

  init();
})();
