/* ==========================================================================
   FinSight Fraud Detection — app core.
   State, controls, run-analysis flow, ledger upload parsing, SVG builders.
   Tab renderers live in fraud-tabs.js.
   ========================================================================== */
(function () {
  "use strict";

  const App = (window.FraudApp = window.FraudApp || {});
  const Api = window.FraudApi;
  const esc = window.FS.esc;
  const money = window.FS.fmtMoney;

  /* ------------------------------ constants ------------------------------ */

  App.TABS = [
    { id: "overview", label: "Overview", icon: "🛡" },
    { id: "claims", label: "Claim Verification", icon: "🔍" },
    { id: "unstructured", label: "Unstructured Pipeline", icon: "✉" },
    { id: "structured", label: "Structured Pipeline", icon: "▦" },
    { id: "agents", label: "Agents & Validation", icon: "👥" },
    { id: "compliance", label: "Compliance", icon: "🏛" },
    { id: "ratios", label: "Ratio Monitor", icon: "📈" },
    { id: "audit", label: "Smart Audit", icon: "🧠" },
    { id: "security", label: "Security & Trail", icon: "🔒" },
  ];

  App.STAGES = [
    "Ingest evidence",
    "DBSCAN clustering",
    "Graph mapping",
    "Agent fleet",
    "Cross-validation",
    "Risk score",
  ];

  App.SEV_COLORS = { critical: "#f43f5e", high: "#fb923c", medium: "#fbbf24", low: "#2dd4bf", info: "#94a3b8" };
  App.SEV_LABELS = { critical: "Critical", high: "High", medium: "Medium", low: "Low", info: "Info" };
  App.SEV_RANK = { critical: 0, high: 1, medium: 2, low: 3, info: 4 };

  App.CLUSTER_COLORS = ["#2dd4bf", "#a78bfa", "#fb923c", "#e879f9", "#34d399", "#60a5fa", "#facc15"];
  App.NODE_COLORS = { company: "#2dd4bf", vendor: "#fb923c", employee: "#a78bfa", account: "#94a3b8" };

  App.PERMISSIONS_ROLES = ["admin", "analyst", "auditor"];

  App.REG_DESCRIPTIONS = {
    "SOX §302": "Officers must personally certify that financial reports do not contain material misstatements.",
    "SOX §404(a)-(b)": "Management and auditors must assess internal controls over financial reporting (ICFR).",
    "SOX §802": "Criminal penalties — up to 20 years — for destroying or altering records to impede an official proceeding.",
    "SOX §906": "Knowing false certification: up to $1M fine / 10 years. Willful: up to $5M / 20 years.",
    "SOX §404 / ASC 850-10": "Internal-controls assessment plus related-party disclosure duties.",
    "SOX §404 / FinCEN 31 CFR 1020.320": "Control failure coupled with suspicious money-movement reporting duties.",
    "SEC Rule 10b-5": "Prohibits fraudulent or misleading statements in connection with buying or selling securities.",
    "SEC SAB 101/104": "SEC staff guidance: revenue must be realised or realizable and EARNED before it is booked.",
    "SEC Reg S-X 17 CFR 210": "Form and content rules for financial statements in SEC filings.",
    "SEC SAB 101 / SAB 104": "Revenue must be realised or realizable and earned before it is booked.",
    "GAAP ASC 606": "Revenue from Contracts with Customers — the five-step model.",
    "GAAP ASC 606-10": "Revenue from Contracts with Customers — the five-step model.",
    "GAAP ASC 850": "Related-Party Disclosures — material insider-linked transactions must be disclosed.",
    "GAAP ASC 850-10-50": "Related-party disclosure requirements.",
    "GAAP ASC 450": "Losses that are probable and estimable must be accrued.",
    "FinCEN 31 CFR 1020.320": "Suspicious Activity Reports must be filed for suspected money movement.",
    "ACFE Fraud Tree — Billing Schemes": "Taxonomy of billing fraud: shell companies, invoice splitting, duplicate billing.",
    "ASC 850-10-50 / SOX §302": "Related-party disclosure duties plus officer certification accuracy.",
    "SOX §404 / ACFE fraud tree — Billing Schemes": "Control assessment plus the billing-scheme taxonomy.",
    "SOX §404 — vendor concentration monitoring": "Vendor concentration monitoring under internal-controls review.",
  };

  /* -------------------------------- state -------------------------------- */

  App.state = {
    analysis: null,
    reportType: "10-K",
    role: "admin",
    graphSource: "planted",
    plainMode: true,
    running: false,
    stage: -1,
    llmScan: null,
    llmLoading: false,
    error: null,
    activeTab: "overview",
    ledgerUpload: null, // {fileName, byteSize, totalRows, valid, rejected, duplicateIds, parseMs}
    ledgerTxs: [],
    auditCache: null, // security snapshot cache
  };

  /* ----------------------------- tiny helpers ---------------------------- */

  const $ = (sel) => document.querySelector(sel);

  function el(html) {
    const t = document.createElement("template");
    t.innerHTML = html.trim();
    if (t.content.children.length > 1 && window.console) {
      console.warn("App.el() called with multiple root elements — only the first is returned.");
    }
    return t.content.firstElementChild;
  }

  App.el = el;
  App.$ = $;

  App.sevBadge = function (severity) {
    return `<span class="fs-sev fs-sev--${severity}">${App.SEV_LABELS[severity] || severity}</span>`;
  };

  App.chip = function (tone, text, mono) {
    return `<span class="fs-chip fs-chip--${tone}${mono ? " fs-chip--mono" : ""}">${text}</span>`;
  };

  App.plainBox = function (text, tone, title) {
    if (!text) return "";
    return `<div class="fs-plain fs-plain--${tone || "teal"}"><p class="fs-plain__tag">ⓘ ${esc(title || "In plain English")}</p><p>${esc(text)}</p></div>`;
  };

  App.regChip = function (code) {
    const desc = App.REG_DESCRIPTIONS[code] || "Referenced U.S. regulation.";
    return `<span class="fs-chip fs-chip--violet" data-tip="${esc(desc)}">${esc(code)}</span>`;
  };

  App.agentShort = function (id) {
    return (id || "").replace(/_agent$/, "").replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
  };

  App.bandTone = function (band) {
    return band === "Critical" ? "alert" : band === "High" ? "warn" : band === "Moderate" ? "warn" : "ok";
  };

  App.signalCountsArray = function (analysis) {
    const counts = (analysis.smartAudit && analysis.smartAudit.signalCounts) || {};
    return App.TABS.length >= 0 ? ["critical", "high", "medium", "low", "info"].map((s) => ({ sev: s, value: counts[s] || 0 })) : [];
  };

  /* --------------------------- stage strip ------------------------------- */

  function renderStages() {
    const wrap = $("#fraud-stages");
    if (App.state.stage < 0) {
      wrap.hidden = true;
      wrap.innerHTML = "";
      return;
    }
    wrap.hidden = false;
    wrap.innerHTML = App.STAGES.map((label, i) => {
      const cls = i < App.state.stage ? "fraud-stage--done" : i === App.state.stage ? "fraud-stage--active" : "";
      const mark = i < App.state.stage ? "✓" : i === App.state.stage ? '<span class="fs-btn__spin" style="display:inline-block">⟳</span>' : '<span class="fraud-stage__idx">•</span>';
      const arrow = i < App.STAGES.length - 1 ? '<span class="fraud-stage__arrow">→</span>' : "";
      return `<span class="fraud-stage ${cls}">${mark} ${esc(label)}</span>${arrow}`;
    }).join("");
  }

  App.setStage = function (stage) {
    App.state.stage = stage;
    renderStages();
  };

  /* --------------------------- risk chip --------------------------------- */

  function renderRiskChip() {
    const chipEl = $("#fraud-risk-chip");
    const a = App.state.analysis;
    if (!a || !a.risk) {
      chipEl.hidden = true;
      return;
    }
    const r = a.risk;
    chipEl.hidden = false;
    chipEl.innerHTML =
      `<span style="color:var(--fs-muted);font-size:.72rem;letter-spacing:.08em;text-transform:uppercase">Risk</span> ` +
      `<span class="fs-mono" style="color:${r.bandColor};font-size:1.05rem;font-weight:600">${r.total.toFixed(1)}</span>` +
      `<span class="fs-chip fs-chip--${App.bandTone(r.band)}">${r.band} risk</span>` +
      `<span class="fs-chip">${esc(a.graphSourceLabel)}</span>`;
  }

  /* --------------------------- header meta ------------------------------- */

  function renderMeta() {
    const meta = $("#fraud-meta");
    const a = App.state.analysis;
    if (!a) {
      meta.textContent = App.state.error ? "Last run failed — see the message above." : "No analysis has been run yet.";
      return;
    }
    meta.textContent = `run ${a.runId} · generated ${a.generatedAt.replace("T", " ").replace("Z", " UTC")} · fingerprint ${a.inputFingerprint || "—"}`;
  }

  App.renderChrome = function () {
    renderRiskChip();
    renderMeta();
  };

  /* ------------------------------ status --------------------------------- */

  App.setStatus = function (html, tone) {
    const box = $("#fraud-status");
    if (!html) {
      box.hidden = true;
      box.innerHTML = "";
      return;
    }
    box.hidden = false;
    box.innerHTML = `<div class="${tone === "error" ? "fs-message--error" : tone === "warn" ? "fs-message--warn" : "fs-banner"}">${html}</div>`;
  };

  /* --------------------------- run analysis ------------------------------ */

  App.canRun = function () {
    return window.FS && App.hasPermission(App.state.role, "run_analysis");
  };

  App.hasPermission = function (role, permissionId) {
    // client mirror of the server RBAC matrix
    const matrix = {
      run_analysis: ["admin", "analyst"],
      view_risk_score: ["admin", "analyst", "auditor"],
      view_alerts: ["admin", "analyst", "auditor"],
      view_penalties: ["admin", "auditor"],
      view_ledger: ["admin", "analyst"],
      manage_ledger_uploads: ["admin", "analyst"],
      view_audit_trail: ["admin", "auditor"],
      view_analysis_history: ["admin", "analyst", "auditor"],
      manage_roles: ["admin"],
    };
    return (matrix[permissionId] || []).includes(role);
  };

  App.runAnalysis = async function (announce) {
    const s = App.state;
    if (s.running) return;
    if (!App.hasPermission(s.role, "run_analysis")) {
      window.FS.toast(`Read-only role — the ${s.role} role cannot trigger analyses. Switch to Admin or Analyst.`, "error");
      return;
    }
    if (s.graphSource === "ledger" && s.ledgerTxs.length === 0) {
      s.analysis = null;
      s.error = null;
      App.setStatus(
        "Ledger mode needs data first. Upload a CSV payment ledger above, then run the analysis. The demo corpus is not used as a fallback — your ledger stays your ledger.",
        "warn"
      );
      App.renderChrome();
      App.render();
      return;
    }

    s.running = true;
    s.error = null;
    App.setStatus("");
    const runBtn = $("#fraud-run");
    runBtn.disabled = true;
    $("#fraud-run-label").textContent = "Analyzing…";
    $("#fraud-run-icon").innerHTML = '<span class="fs-btn__spin" style="display:inline-block">⟳</span>';

    App.setStage(0);
    const stageTimer = setInterval(() => {
      App.setStage(Math.min(s.stage + 1, App.STAGES.length));
    }, 420);

    const started = Date.now();
    try {
      const payload = {
        reportType: s.reportType,
        role: s.role,
        graphSource: s.graphSource,
      };
      if (s.graphSource === "ledger") payload.transactions = s.ledgerTxs;
      const json = await Api.analyze(payload);
      // let the stage animation finish for a coherent feel
      const elapsed = Date.now() - started;
      if (elapsed < 2600) await new Promise((r) => setTimeout(r, 2600 - elapsed));
      s.analysis = json.result;
      window.FS.toast(
        `Risk ${json.result.risk.total} (${json.result.risk.band}) · ${json.result.graphSourceLabel} · ` +
          `${json.result.crossValidation.confirmedCount} multi-agent confirmed alerts · run ${json.result.runId}`,
        "ok"
      );
      App.setStage(App.STAGES.length);
    } catch (err) {
      if (err.payload && err.payload.idle) {
        s.analysis = null;
        App.setStatus(esc(err.message), "warn");
      } else {
        s.error = err.message;
        App.setStatus("Analysis failed: " + esc(err.message), "error");
        window.FS.toast("Analysis failed: " + err.message, "error");
      }
    } finally {
      clearInterval(stageTimer);
      s.running = false;
      runBtn.disabled = false;
      $("#fraud-run-label").textContent = "Run analysis";
      $("#fraud-run-icon").textContent = "▶";
      setTimeout(() => App.setStage(-1), 350);
      App.renderChrome();
      App.render();
    }
  };

  /* ------------------------ ledger CSV parsing --------------------------- */

  const LEDGER_LIMIT_BYTES = 8 * 1024 * 1024;
  const LEDGER_LIMIT_ROWS = 25000;

  const LEDGER_CSV_TEMPLATE =
    "id,vendorId,vendorName,amount,date,category,department,approver,hourOfDay,isWeekend\n" +
    "TX-2001,V-9001,Example Vendor LLC,1250.50,2025-01-15,Services,Operations,j.doe,10,false\n" +
    "TX-2002,V-9002,Second Vendor Inc,860,2025-01-18,Supplies,Procurement,a.smith,14,false\n";

  function parseLedgerText(text) {
    const started = performance.now();
    const lines = text.split(/\r?\n/).filter((l) => l.trim().length > 0);
    if (!lines.length) return { ok: false, message: "The file is empty." };
    if (lines.length - 1 > LEDGER_LIMIT_ROWS) {
      return { ok: false, message: `File exceeds the ${LEDGER_LIMIT_ROWS.toLocaleString()} row limit (${(lines.length - 1).toLocaleString()} rows). Refused entirely — never truncated.` };
    }
    const header = lines[0].split(",").map((h) => h.trim().toLowerCase());
    const idx = (name) => header.indexOf(name);
    const idCol = idx("id");
    const vendorCol = idx("vendorid");
    const amountCol = idx("amount");
    if (idCol < 0 || vendorCol < 0 || amountCol < 0) {
      return { ok: false, message: "Missing required columns. The header must contain at least: id, vendorId, amount." };
    }
    const nameCol = idx("vendorname");
    const dateCol = idx("date");
    const catCol = idx("category");
    const deptCol = idx("department");
    const apprCol = idx("approver");
    const hourCol = idx("hourofday");
    const wkndCol = idx("isweekend");

    const valid = [];
    const rejected = [];
    const seenIds = new Set();
    const duplicateIds = [];

    for (let r = 1; r < lines.length; r++) {
      const cells = lines[r].split(",").map((c) => c.trim());
      const rowNumber = r + 1;
      const id = cells[idCol] || "";
      const vendorId = cells[vendorCol] || "";
      const amountRaw = cells[amountCol] || "";
      const amount = Number(amountRaw);

      if (!id && !vendorId && !amountRaw) { rejected.push({ rowNumber, reason: "empty_row", message: "Row is empty." }); continue; }
      if (!id) { rejected.push({ rowNumber, reason: "missing_id", message: "Missing transaction id." }); continue; }
      if (seenIds.has(id)) { duplicateIds.push(id); rejected.push({ rowNumber, reason: "duplicate_id", message: `Duplicate transaction id ${id}.` }); continue; }
      if (!vendorId) { rejected.push({ rowNumber, reason: "missing_vendor_id", message: "Missing vendorId." }); continue; }
      if (!amountRaw || !Number.isFinite(amount)) { rejected.push({ rowNumber, reason: "invalid_amount", message: `Amount "${amountRaw}" is not a number.` }); continue; }

      seenIds.add(id);
      let hourOfDay = hourCol >= 0 ? parseInt(cells[hourCol], 10) : NaN;
      if (!Number.isFinite(hourOfDay) || hourOfDay < 0 || hourOfDay > 23) hourOfDay = 12;
      let isWeekend = false;
      if (wkndCol >= 0) {
        const w = (cells[wkndCol] || "").toLowerCase();
        isWeekend = w === "true" || w === "1" || w === "yes";
      }
      valid.push({
        id,
        vendorId,
        vendorName: nameCol >= 0 && cells[nameCol] ? cells[nameCol] : vendorId,
        amount,
        date: dateCol >= 0 && cells[dateCol] ? cells[dateCol] : "",
        category: catCol >= 0 && cells[catCol] ? cells[catCol] : "",
        department: deptCol >= 0 && cells[deptCol] ? cells[deptCol] : "",
        approver: apprCol >= 0 && cells[apprCol] ? cells[apprCol] : "",
        hourOfDay,
        isWeekend,
      });
    }

    return {
      ok: valid.length > 0,
      totalRows: lines.length - 1,
      valid,
      rejected,
      duplicateIds: [...new Set(duplicateIds)],
      parseMs: Math.round(performance.now() - started),
    };
  }

  App.handleLedgerFile = async function (file) {
    if (!file) return;
    if (!App.hasPermission(App.state.role, "manage_ledger_uploads")) {
      window.FS.toast("The auditor role cannot upload ledgers. Switch to Admin or Analyst.", "error");
      return;
    }
    if (file.size > LEDGER_LIMIT_BYTES) {
      App.renderLedgerError(`File is ${(file.size / 1048576).toFixed(1)} MB — the limit is 8 MB. Refused entirely.`);
      return;
    }
    const progress = $("#fraud-ledger-progress");
    const bar = $("#fraud-ledger-bar");
    const phase = $("#fraud-ledger-phase");
    progress.hidden = false;
    bar.style.width = "20%";
    phase.textContent = "Reading file…";
    App.renderLedgerError("");

    const text = await file.text();
    bar.style.width = "65%";
    phase.textContent = "Validating rows…";
    await new Promise((r) => setTimeout(r, 60));

    const result = parseLedgerText(text);
    bar.style.width = "100%";
    setTimeout(() => { progress.hidden = true; bar.style.width = "0%"; }, 500);

    if (!result.ok && (!result.valid || result.valid.length === 0)) {
      App.renderLedgerError(result.message || "No valid rows found in the file.");
      App.state.ledgerUpload = null;
      App.state.ledgerTxs = [];
      App.renderLedgerPanel();
      return;
    }

    App.state.ledgerUpload = {
      fileName: file.name,
      byteSize: file.size,
      totalRows: result.totalRows,
      validCount: result.valid.length,
      rejectedCount: result.rejected.length,
      duplicateIds: result.duplicateIds,
      parseMs: result.parseMs,
      rejectedSample: result.rejected.slice(0, 40),
    };
    App.state.ledgerTxs = result.valid;
    window.FS.toast(`${result.valid.length} valid rows parsed from ${file.name}.`, "ok");
    App.renderLedgerPanel();
    App.renderLedgerPreview(result.valid);
    $("#fraud-ledger-analyze").disabled = false;
  };

  App.renderLedgerError = function (message) {
    const box = $("#fraud-ledger-error");
    if (!message) { box.hidden = true; box.innerHTML = ""; return; }
    box.hidden = false;
    box.innerHTML = esc(message);
  };

  App.renderLedgerPanel = function () {
    const s = App.state;
    const panel = $("#fraud-ledger-panel");
    panel.hidden = s.graphSource !== "ledger";
    const summary = $("#fraud-ledger-summary");
    if (!s.ledgerUpload) {
      summary.hidden = true;
      summary.innerHTML = "";
      $("#fraud-ledger-analyze").disabled = true;
      $("#fraud-ledger-preview").hidden = true;
      return;
    }
    const u = s.ledgerUpload;
    summary.hidden = false;
    summary.innerHTML = [
      App.chip("primary", esc(u.fileName), true),
      App.chip("", `${(u.byteSize / 1024).toFixed(1)} KB`, true),
      App.chip("", `${u.totalRows.toLocaleString()} rows`, true),
      App.chip(u.validCount ? "ok" : "alert", `${u.validCount.toLocaleString()} valid`, true),
      App.chip(u.rejectedCount ? "warn" : "", `${u.rejectedCount.toLocaleString()} rejected`, true),
      u.duplicateIds.length ? App.chip("warn", `${u.duplicateIds.length} duplicate ids`, true) : "",
      App.chip("", `${u.parseMs} ms`, true),
      App.hasPermission(s.role, "view_ledger") ? App.chip("", "analyzed statelessly · rows are not persisted server-side", false) : "",
    ].join(" ");
    $("#fraud-ledger-analyze").disabled = s.ledgerTxs.length === 0 || s.running;
  };

  App.renderLedgerPreview = function (rows) {
    if (!App.hasPermission(App.state.role, "view_ledger")) return;
    const wrap = $("#fraud-ledger-preview");
    const sample = rows.slice(0, 8);
    wrap.hidden = false;
    wrap.innerHTML = `
      <p class="fs-label" style="margin-top:14px">Preview (first ${sample.length} of ${rows.length.toLocaleString()} valid rows)</p>
      <div class="fs-table-wrap fs-scroll" style="max-height:240px"><table>
        <thead><tr><th>id</th><th>vendorId</th><th>vendor</th><th>amount</th><th>date</th><th>approver</th></tr></thead>
        <tbody>${sample.map((t) => `<tr><td class="fs-mono">${esc(t.id)}</td><td class="fs-mono">${esc(t.vendorId)}</td><td>${esc(t.vendorName)}</td><td class="fs-num">${money(t.amount)}</td><td class="fs-mono">${esc(t.date || "—")}</td><td class="fs-mono">${esc(t.approver || "—")}</td></tr>`).join("")}</tbody>
      </table></div>
      ${rows.length > 8 ? `<p class="fs-message" style="margin-top:6px">… and ${(rows.length - 8).toLocaleString()} more rows.</p>` : ""}
    `;
  };

  /* ------------------------------ tab shell ------------------------------ */

  App.setTab = function (tabId, push) {
    if (!App.TABS.some((t) => t.id === tabId)) tabId = "overview";
    App.state.activeTab = tabId;
    document.querySelectorAll("#fraud-tabs .fs-tab").forEach((btn) => {
      btn.classList.toggle("is-active", btn.dataset.tab === tabId);
      btn.setAttribute("aria-selected", btn.dataset.tab === tabId ? "true" : "false");
    });
    if (push !== false) {
      try { history.replaceState(null, "", "/fraud/" + tabId); } catch (e) { /* noop */ }
    }
    App.render();
  };

  App.gotoTab = function (tabId) {
    App.setTab(tabId);
    $("#fraud-content").scrollIntoView({ behavior: "smooth", block: "start" });
  };

  App.render = function () {
    const content = $("#fraud-content");
    const s = App.state;
    const renderer = App.tabs && App.tabs[s.activeTab];
    if (!renderer) { content.innerHTML = ""; return; }
    content.innerHTML = "";
    try {
      renderer(content);
    } catch (err) {
      content.innerHTML = `<div class="fs-message--error">This section failed to render: ${esc(err.message)}</div>`;
      if (window.console && console.error) console.error(err);
    }
    // plain-language visibility
    content.classList.toggle("plain-off", !s.plainMode);
  };

  /* --------------------------- SVG builders ------------------------------ */

  App.gaugeSVG = function (score, bandColor) {
    const R = 92, CX = 110, CY = 105;
    const clamped = Math.min(Math.max(score, 0), 100);
    const needleA = Math.PI * (1 - clamped / 100);
    const nx = CX + (R - 14) * Math.cos(needleA);
    const ny = CY - (R - 14) * Math.sin(needleA);
    const arcLen = (clamped / 100) * Math.PI * R;
    return `
    <div class="fraud-gauge">
      <svg viewBox="0 0 220 128" role="img" aria-label="Weighted fraud risk score ${clamped.toFixed(1)} out of 100">
        <path d="M ${CX - R} ${CY} A ${R} ${R} 0 0 1 ${CX + R} ${CY}" fill="none" stroke="rgba(255,255,255,0.08)" stroke-width="16" stroke-linecap="round"/>
        <path d="M ${CX - R} ${CY} A ${R} ${R} 0 0 1 ${CX + R} ${CY}" fill="none" stroke="url(#fsGaugeGrad)" stroke-width="16" stroke-linecap="round"
          stroke-dasharray="0 1000" data-target-arc="${arcLen.toFixed(1)}"/>
        <defs>
          <linearGradient id="fsGaugeGrad" x1="0" y1="0" x2="1" y2="0">
            <stop offset="0%" stop-color="#10b981"/>
            <stop offset="55%" stop-color="#f59e0b"/>
            <stop offset="100%" stop-color="${bandColor}"/>
          </linearGradient>
        </defs>
        <line x1="${CX}" y1="${CY}" x2="${nx}" y2="${ny}" stroke="${bandColor}" stroke-width="3" stroke-linecap="round" opacity="0" data-gauge-needle="1"/>
        <circle cx="${CX}" cy="${CY}" r="5" fill="${bandColor}"/>
      </svg>
      <div class="fraud-gauge__num" style="color:${bandColor}">${clamped.toFixed(1)}</div>
      <div class="fraud-gauge__caption">/ 100 risk</div>
      <div class="fraud-gauge__scale"><span>0 · Low</span><span>100 · Critical</span></div>
    </div>`;
  };

  App.animateGauge = function (root) {
    root.querySelectorAll("[data-target-arc]").forEach((p) => {
      const target = Number(p.dataset.targetArc);
      requestAnimationFrame(() => {
        p.style.transition = "stroke-dasharray 1.1s cubic-bezier(0.22,1,0.36,1)";
        p.setAttribute("stroke-dasharray", `${target} 1000`);
      });
    });
    root.querySelectorAll("[data-gauge-needle]").forEach((l) => {
      setTimeout(() => { l.style.transition = "opacity .4s ease"; l.setAttribute("opacity", "1"); }, 850);
    });
  };

  App.donutSVG = function (entries, centerLabel) {
    // entries: [{label, value, color}]
    const total = entries.reduce((s, e) => s + e.value, 0) || 1;
    const R = 60, C = 80, SW = 22;
    let offset = 0;
    const segs = entries.map((e) => {
      const frac = e.value / total;
      const len = frac * 2 * Math.PI * R;
      const seg = `<circle cx="${C}" cy="${C}" r="${R}" fill="none" stroke="${e.color}" stroke-width="${SW}"
        stroke-dasharray="${len.toFixed(1)} ${(2 * Math.PI * R - len).toFixed(1)}" stroke-dashoffset="${(-offset).toFixed(1)}"
        transform="rotate(-90 ${C} ${C})" stroke-linecap="butt"><title>${esc(e.label)}: ${e.value} findings</title></circle>`;
      offset += len;
      return seg;
    }).join("");
    const legend = entries.map((e) =>
      `<span class="fraud-legend__item"><span class="fraud-legend__dot" style="background:${e.color}"></span>${esc(e.label)} (${e.value})</span>`
    ).join("");
    return `
      <div style="position:relative;width:160px;margin:0 auto">
        <svg viewBox="0 0 160 160" role="img" aria-label="Signal mix donut">${segs}</svg>
        <div style="position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center;pointer-events:none">
          <b class="fs-mono" style="font-size:1.35rem">${entries.reduce((s, e) => s + e.value, 0)}</b>
          <span style="font-size:.62rem;color:var(--fs-muted);letter-spacing:.09em;text-transform:uppercase">${esc(centerLabel || "findings")}</span>
        </div>
      </div>
      <div class="fraud-legend" style="justify-content:center">${legend}</div>`;
  };

  App.scatterSVG = function (structured) {
    const W = 560, H = 330, PAD_L = 44, PAD_R = 16, PAD_T = 14, PAD_B = 34;
    const x = (v) => PAD_L + v * (W - PAD_L - PAD_R);
    const y = (v) => H - PAD_B - v * (H - PAD_T - PAD_B);
    const gridLines = [0, 0.25, 0.5, 0.75, 1].map((v) =>
      `<line x1="${PAD_L}" y1="${y(v)}" x2="${W - PAD_R}" y2="${y(v)}" stroke="var(--fs-grid-line)" stroke-width="1"/>` +
      `<text x="${PAD_L - 6}" y="${y(v) + 3}" text-anchor="end" font-size="9" fill="rgba(148,163,184,0.8)">${v.toFixed(2)}</text>`
    ).join("");
    const xTicks = [0, 0.25, 0.5, 0.75, 1].map((v) =>
      `<text x="${x(v)}" y="${H - PAD_B + 12}" text-anchor="middle" font-size="9" fill="rgba(148,163,184,0.8)">${v.toFixed(2)}</text>`
    ).join("");

    const clusters = structured.clusters || [];
    const points = (structured.points || []).map((p) => {
      const color = p.isNoise ? "#f43f5e" : App.CLUSTER_COLORS[p.clusterId % App.CLUSTER_COLORS.length];
      const cx = x(p.x), cy = y(p.y);
      return `<circle cx="${cx.toFixed(1)}" cy="${cy.toFixed(1)}" r="${p.isNoise ? 5 : 4}" fill="${color}" ${p.isNoise ? 'fill-opacity="0.9"' : 'fill-opacity="0.75"'}>
        <title>${esc(p.id)} · ${esc(p.vendorName)} · ${money(p.amount)} · timing risk ${p.y.toFixed(2)}${p.isNoise ? " · NOISE — fits no cluster" : ` · cluster ${p.clusterId}`}</title></circle>`;
    }).join("");

    const legend = clusters.map((c) =>
      `<span class="fraud-legend__item"><span class="fraud-legend__dot" style="background:${App.CLUSTER_COLORS[c.clusterId % App.CLUSTER_COLORS.length]}"></span>${esc(c.label)} (${c.size})</span>`
    ).join("") + `<span class="fraud-legend__item"><span class="fraud-legend__dot" style="background:#f43f5e"></span>Noise / anomaly (${structured.noiseCount})</span>`;

    return `
      <svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Feature-space scatter of payments">
        ${gridLines}
        <line x1="${PAD_L}" y1="${y(0.55)}" x2="${W - PAD_R}" y2="${y(0.55)}" stroke="#f43f5e" stroke-width="1.2" stroke-dasharray="5 4" opacity="0.8"/>
        <text x="${W - PAD_R - 4}" y="${y(0.55) - 5}" text-anchor="end" font-size="9" fill="#f43f5e">off-hours zone</text>
        <line x1="${PAD_L}" y1="${H - PAD_B}" x2="${W - PAD_R}" y2="${H - PAD_B}" stroke="rgba(148,163,184,0.4)" stroke-width="1"/>
        <line x1="${PAD_L}" y1="${PAD_T}" x2="${PAD_L}" y2="${H - PAD_B}" stroke="rgba(148,163,184,0.4)" stroke-width="1"/>
        ${xTicks}
        <text x="${(PAD_L + W - PAD_R) / 2}" y="${H - 4}" text-anchor="middle" font-size="9" fill="rgba(148,163,184,0.8)">normalized log-amount →</text>
        <text x="12" y="${(PAD_T + H - PAD_B) / 2}" text-anchor="middle" font-size="9" fill="rgba(148,163,184,0.8)" transform="rotate(-90 12 ${(PAD_T + H - PAD_B) / 2})">timing risk →</text>
        ${points}
      </svg>
      <div class="fraud-legend">${legend}</div>`;
  };

  App.lineSVG = function (trend) {
    if (!trend || trend.length < 2) return "";
    const W = 560, H = 220, PAD_L = 40, PAD_R = 14, PAD_T = 16, PAD_B = 30;
    const n = trend.length;
    const x = (i) => PAD_L + (i / (n - 1)) * (W - PAD_L - PAD_R);
    const y = (v) => H - PAD_B - (Math.min(Math.max(v, 0), 100) / 100) * (H - PAD_T - PAD_B);
    const grid = [0, 25, 50, 75, 100].map((v) =>
      `<line x1="${PAD_L}" y1="${y(v)}" x2="${W - PAD_R}" y2="${y(v)}" stroke="var(--fs-grid-line)"/>` +
      `<text x="${PAD_L - 6}" y="${y(v) + 3}" text-anchor="end" font-size="9" fill="rgba(148,163,184,0.8)">${v}</text>`
    ).join("");
    const pts = trend.map((p, i) => `${x(i).toFixed(1)},${y(p.value).toFixed(1)}`).join(" ");
    const dots = trend.map((p, i) =>
      `<circle cx="${x(i).toFixed(1)}" cy="${y(p.value).toFixed(1)}" r="4" fill="#f43f5e"><title>${p.value} / 100 · risk · ${esc(p.runId || "")} · ${esc(p.period || "")}</title></circle>`
    ).join("");
    const labels = trend.map((p, i) =>
      i % Math.ceil(n / 7) === 0 || i === n - 1
        ? `<text x="${x(i).toFixed(1)}" y="${H - PAD_B + 12}" text-anchor="middle" font-size="8" fill="rgba(148,163,184,0.8)">${esc(p.period || i + 1)}</text>`
        : ""
    ).join("");
    return `
      <svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Risk history trend">
        ${grid}
        <polyline points="${pts}" fill="none" stroke="#f43f5e" stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round"/>
        ${dots}${labels}
      </svg>`;
  };

  App.graphSVG = function (graph) {
    const W = 760, H = 440;
    const nodes = graph.nodes || [];
    const byId = {};
    nodes.forEach((nd) => { byId[nd.id] = nd; });

    // deterministic band layout: employees top, company below, vendors mid, accounts bottom
    const employees = nodes.filter((n) => n.type === "employee");
    const vendors = nodes.filter((n) => n.type === "vendor");
    const accounts = nodes.filter((n) => n.type === "account");
    const company = nodes.find((n) => n.type === "company");

    const pos = {};
    const spread = (arr, y, x0, x1) => {
      const n = arr.length;
      arr.forEach((nd, i) => {
        pos[nd.id] = { x: n === 1 ? (x0 + x1) / 2 : x0 + (i / (n - 1)) * (x1 - x0), y };
      });
    };
    spread(employees, 62, 120, 640);
    if (company) pos[company.id] = { x: 380, y: 158 };
    spread(vendors, 268, 100, 660);
    spread(accounts, 380, 170, 590);

    const flagged = {};
    (graph.anomalies || []).forEach((a) => {
      const ringColor = a.kind === "cycle" || a.kind === "shared_account" ? "#f43f5e" : a.kind === "related_party" ? "#a78bfa" : "#fb923c";
      (a.nodeIds || []).forEach((id) => {
        if (!flagged[id]) flagged[id] = { color: ringColor, kinds: [] };
        flagged[id].kinds.push(a.id);
      });
    });

    const edgeColor = (e) => {
      if (e.kind === "shared_account") return "#f43f5e";
      if (e.kind === "related_party") return "#a78bfa";
      if (byId[e.source] && byId[e.target] && byId[e.source].type === "vendor" && byId[e.target].type === "vendor") return "#fb923c";
      return "rgba(148,163,184,0.35)";
    };
    const edgeDash = (e) => {
      if (e.kind === "shared_account") return "6 4";
      if (e.kind === "related_party") return "2 4";
      if (byId[e.source] && byId[e.target] && byId[e.source].type === "vendor" && byId[e.target].type === "vendor") return "8 4";
      return "";
    };

    const edges = (graph.edges || []).map((e) => {
      const a = pos[e.source], b = pos[e.target];
      if (!a || !b) return "";
      const color = edgeColor(e);
      const flaggedEdge = (flagged[e.source] && flagged[e.target] && flagged[e.source].color === flagged[e.target].color) ? flagged[e.source].color : null;
      return `<line x1="${a.x.toFixed(1)}" y1="${a.y.toFixed(1)}" x2="${b.x.toFixed(1)}" y2="${b.y.toFixed(1)}"
        stroke="${flaggedEdge || color}" stroke-width="${flaggedEdge ? 2 : 1.4}" ${edgeDash(e) ? `stroke-dasharray="${edgeDash(e)}"` : ""} opacity="${flaggedEdge ? 0.95 : 0.8}">
        <title>${esc(e.id)} · ${esc(e.kind)} · ${esc(e.detail || "")}</title></line>`;
    }).join("");

    const nodeSvg = nodes.map((nd) => {
      const p = pos[nd.id];
      if (!p) return "";
      const r = nd.type === "company" ? 26 : nd.type === "vendor" ? 15 : nd.type === "employee" ? 13 : 10;
      const color = App.NODE_COLORS[nd.type] || "#94a3b8";
      const flag = flagged[nd.id];
      const ring = flag ? `<circle cx="${p.x}" cy="${p.y}" r="${r + 5}" fill="none" stroke="${flag.color}" stroke-width="1.6" stroke-dasharray="3 3" class="fs-node-ring"><title>Flagged: ${esc(flag.kinds.join(", "))}</title></circle>` : "";
      const labelY = nd.type === "company" ? p.y - r - 8 : p.y + r + 12;
      const label = `<text x="${p.x}" y="${labelY}" text-anchor="middle" font-size="9.5" fill="rgba(237,241,246,0.85)">${esc(nd.label.length > 26 ? nd.label.slice(0, 25) + "…" : nd.label)}</text>`;
      const tip = `${esc(nd.label)} (${nd.type}) · ${esc(nd.detail || "")}${flag ? " · FLAGGED: " + esc(flag.kinds.join(", ")) : ""}`;
      return `${ring}<g class="fs-graph-node" data-node="${esc(nd.id)}" style="cursor:pointer">
        <circle cx="${p.x.toFixed(1)}" cy="${p.y.toFixed(1)}" r="${r}" fill="${color}" fill-opacity="0.2" stroke="${color}" stroke-width="1.6"><title>${tip}</title></circle>
        <circle cx="${p.x.toFixed(1)}" cy="${p.y.toFixed(1)}" r="${Math.max(2.5, r * 0.28)}" fill="${color}"/>
        ${label}</g>`;
    }).join("");

    const legend = `
      <div class="fraud-graph-legend">
        <span><span class="node" style="background:${App.NODE_COLORS.company}"></span>Company</span>
        <span><span class="node" style="background:${App.NODE_COLORS.employee}"></span>Employee</span>
        <span><span class="node" style="background:${App.NODE_COLORS.vendor}"></span>Vendor</span>
        <span><span class="node" style="background:${App.NODE_COLORS.account}"></span>Bank account</span>
        <span><span class="sw" style="border-top-style:dashed;border-color:#f43f5e"></span>Shared account (flag)</span>
        <span><span class="sw" style="border-top-style:dashed;border-color:#a78bfa"></span>Related party (flag)</span>
        <span><span class="sw" style="border-top-style:dashed;border-color:#fb923c"></span>Vendor-to-vendor payment (cycle watch)</span>
        <span><span class="sw" style="border-color:rgba(148,163,184,0.6)"></span>Payment / approval flow</span>
      </div>`;

    return { svg: `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Relationship graph">${edges}${nodeSvg}</svg>`, legend, byId, pos };
  };

  /* ------------------------------ boot ----------------------------------- */

  App.init = function () {
    // tabs strip
    const tabsEl = $("#fraud-tabs");
    tabsEl.innerHTML = App.TABS.map(
      (t) => `<button type="button" class="fs-tab" data-tab="${t.id}" role="tab" aria-selected="false">
        <span aria-hidden="true" style="font-size:.78rem">${t.icon}</span>${esc(t.label)}</button>`
    ).join("");
    tabsEl.addEventListener("click", (e) => {
      const btn = e.target.closest("[data-tab]");
      if (btn) App.setTab(btn.dataset.tab);
    });

    // controls
    $("#fraud-report-type").addEventListener("change", (e) => {
      App.state.reportType = e.target.value;
      if (App.state.analysis) App.runAnalysis(false);
    });
    $("#fraud-role").addEventListener("change", async (e) => {
      App.state.role = e.target.value;
      App.state.auditCache = null;
      window.FS.toast(`Role switched to ${App.state.role} (simulated). Permissions in every tab reflect this role.`, "ok");
      try {
        await Api.recordAuditEvent({ action: "ROLE_SWITCH", target: App.state.role, role: App.state.role, actor: "web.session" });
      } catch (err) { /* trail recording is best-effort */ }
      App.renderLedgerPanel();
      App.render();
    });
    $("#fraud-graph-source").addEventListener("change", (e) => {
      const next = e.target.value === "ledger" ? "ledger" : "planted";
      App.state.graphSource = next;
      App.state.analysis = null;
      App.state.error = null;
      App.setStatus("");
      if (next === "ledger") {
        window.FS.toast("Ledger mode: upload a CSV payment ledger to analyze your own data.", "ok");
      } else if (App.canRun()) {
        App.runAnalysis(false);
      }
      App.renderLedgerPanel();
      App.renderChrome();
      App.render();
    });
    $("#fraud-plain-mode").addEventListener("change", (e) => {
      App.state.plainMode = e.target.checked;
      App.render();
    });
    $("#fraud-run").addEventListener("click", () => App.runAnalysis(true));

    // ledger upload wiring
    $("#fraud-ledger-choose").addEventListener("click", () => $("#fraud-ledger-file").click());
    $("#fraud-ledger-file").addEventListener("change", (e) => {
      if (e.target.files && e.target.files[0]) App.handleLedgerFile(e.target.files[0]);
      e.target.value = "";
    });
    $("#fraud-ledger-template").addEventListener("click", () => {
      const blob = new Blob([LEDGER_CSV_TEMPLATE], { type: "text/csv" });
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = "finsight-ledger-template.csv";
      a.click();
      URL.revokeObjectURL(a.href);
    });
    $("#fraud-ledger-clear").addEventListener("click", () => {
      App.state.ledgerUpload = null;
      App.state.ledgerTxs = [];
      App.state.analysis = null;
      App.renderLedgerError("");
      App.renderLedgerPanel();
      App.renderChrome();
      App.render();
      window.FS.toast("Ledger cleared. Findings from previous uploads are discarded.", "ok");
    });
    $("#fraud-ledger-analyze").addEventListener("click", () => {
      if (App.state.ledgerTxs.length) App.runAnalysis(true);
    });

    // deep link (/fraud/<tab>)
    const path = window.location.pathname.replace(/\/+$/, "");
    const m = path.match(/\/fraud\/([a-z-]+)$/);
    if (m) App.state.activeTab = m[1];

    App.renderLedgerPanel();
    App.renderChrome();
    App.setTab(App.state.activeTab, false);

    // auto-run the demo corpus on first load
    if (App.canRun()) App.runAnalysis(false);
  };

  document.addEventListener("DOMContentLoaded", App.init);
})();
