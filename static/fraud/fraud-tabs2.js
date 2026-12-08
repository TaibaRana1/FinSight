/* ==========================================================================
   FinSight Fraud Detection — tab renderers (part 2).
   Agents & Validation · Compliance · Ratio Monitor · Smart Audit · Security
   ========================================================================== */
(function () {
  "use strict";

  const App = window.FraudApp;
  const Api = window.FraudApi;
  const esc = window.FS.esc;
  const money = window.FS.fmtMoney;
  const sevBadge = (s) => App.sevBadge(s);
  const chip = (tone, text, mono) => App.chip(tone, text, mono);
  const plainBox = (text, tone, title) => App.plainBox(text, tone, title);
  const regChip = (code) => App.regChip(code);

  const AGENT_ICON_COLORS = {
    rose: "fs-agentcard__icon--rose", amber: "fs-agentcard__icon--amber", teal: "fs-agentcard__icon--teal",
    violet: "fs-agentcard__icon--violet", orange: "fs-agentcard__icon--orange", emerald: "fs-agentcard__icon--emerald",
  };

  const ICONS = {
    ReceiptText: "🧾", Landmark: "🏦", TrendingUp: "📈", FileSearch: "🔍",
    Network: "🕸", ShieldCheck: "🛡", Layers: "▦", MessageSquareWarning: "✉",
  };

  /* ------------------------------ Agents ---------------------------------- */

  function renderAgents(root) {
    const a = App.state.analysis;
    if (!a) {
      root.appendChild(App.el(`<div class="fs-empty"><span class="fs-empty__icon">👥</span><span class="fs-empty__title">No analysis yet</span><p>The agent fleet renders after a run.</p></div>`));
      return;
    }
    const s = App.state;
    const frags = document.createDocumentFragment();

    frags.appendChild(App.el(`<div class="fs-banner" style="margin-bottom:14px">Confidence values are evidence-strength heuristics (evidence count + cross-corpus corroboration), not statistical probabilities — they must not be read as fraud certainty.</div>`));

    const totalFindings = a.agents.reduce((n, ag) => n + ag.findingsCount, 0);
    frags.appendChild(App.el(`<div class="fs-section-title"><h2>Specialised agent fleet</h2>
      <span style="display:flex;gap:7px;flex-wrap:wrap">${chip("primary", `${totalFindings} findings total`, true)}</span></div>`));

    const cards = App.el(`<div class="fraud-grid-3"></div>`);
    a.agents.forEach((ag) => {
      const peak = ag.highestSeverity !== "info" ? App.SEV_LABELS[ag.highestSeverity] : "—";
      const cardEl = App.el(`<div class="fs-agentcard ${ag.status === "alert" ? "fs-agentcard--alert" : ag.status === "watch" ? "fs-agentcard--watch" : ""}">
        <div class="fs-agentcard__head">
          <span class="fs-agentcard__icon ${AGENT_ICON_COLORS[ag.color] || ""}" aria-hidden="true">${ICONS[ag.icon] || "•"}</span>
          <div style="margin-right:auto"><b>${esc(ag.name)}</b><div style="font-size:.72rem;color:var(--fs-muted)">${esc(ag.domain)}</div></div>
          ${chip(ag.status === "alert" ? "alert" : ag.status === "watch" ? "warn" : "ok", esc(ag.status), true)}
        </div>
        <div class="fs-agentcard__stats">
          <div class="fs-agentcard__stat"><b>${ag.findingsCount}</b><span>findings</span></div>
          <div class="fs-agentcard__stat"><b>${Math.round(ag.avgConfidence * 100)}%</b><span>confidence</span></div>
          <div class="fs-agentcard__stat"><b>${esc(peak)}</b><span>peak severity</span></div>
        </div>
        <p class="fs-agentcard__coverage">${esc(ag.coverage)}</p>
        <button type="button" class="fs-btn fs-btn--sm" style="margin-top:10px" data-agent="${esc(ag.id)}">Open findings</button>
      </div>`);
      cardEl.querySelector("[data-agent]").addEventListener("click", () => agentDialog(ag));
      cards.appendChild(cardEl);
    });
    frags.appendChild(cards);

    // cross-validation board
    const cv = a.crossValidation;
    frags.appendChild(App.el(`<div class="fs-section-title"><h2>Cross-agent validation board</h2>
      <span style="display:flex;gap:7px;flex-wrap:wrap">
        ${chip("ok", `${cv.confirmedCount} confirmed`, true)}
        ${chip("warn", `${cv.pendingCount} pending`, true)}
        ${chip("", `${cv.suppressedCount} held below alert level`, true)}
        ${chip("info", `${cv.falsePositiveReduction} filtered`, true)}
      </span></div>`));
    frags.appendChild(App.el(plainBox("A signal becomes a CONFIRMED alert only when at least two independent agents point at the same underlying evidence. Single-agent signals are held for manual review; low/medium findings never escalate. This is the false-positive filter.", "teal", "The ≥2-agent rule")));

    if (!cv.alerts.length) {
      frags.appendChild(App.el(`<div class="fs-empty"><span class="fs-empty__icon">✓</span><span class="fs-empty__title">No escalated alerts</span></div>`));
    } else {
      const board = App.el(`<div style="display:flex;flex-direction:column;gap:10px"></div>`);
      cv.alerts.forEach((al) => {
        const cardEl = App.el(`<div class="fs-cvcard ${al.status === "confirmed" ? "fs-cvcard--confirmed" : ""}">
          <div class="fs-alertcard__top">
            <span class="fs-mono" style="font-size:.72rem;color:var(--fs-muted)">${esc(al.alertId)}</span>
            ${sevBadge(al.severity)}
            ${chip(al.status === "confirmed" ? "ok" : "warn", al.status === "confirmed" ? "Multi-agent confirmed" : "Pending review")}
            ${chip("", esc(al.fraudType), true)}
          </div>
          <p class="fs-alertcard__title">${esc(al.title)}</p>
          ${s.plainMode ? `<p class="fs-alertcard__plain" data-plain>${esc(al.plain || "")}</p>` : ""}
          <div style="display:flex;align-items:center;gap:10px;margin-top:9px;flex-wrap:wrap">
            <div style="display:flex;gap:6px;flex-wrap:wrap;flex:1">
              ${al.confirmingAgents.map((ag) => chip("primary", "✓ " + esc(App.agentShort(ag)))).join(" ")}
            </div>
            <div class="fs-cvcard__conf">
              <div class="fs-progress" style="width:120px"><div class="fs-progress__bar" style="width:${Math.round(al.validatedConfidence * 100)}%;background:${al.status === "confirmed" ? "var(--fs-ok-strong)" : "var(--fs-warn)"}"></div></div>
              <span class="fs-mono" style="font-size:.7rem;color:var(--fs-muted)">${Math.round(al.validatedConfidence * 100)}% conf</span>
            </div>
          </div>
        </div>`);
        cardEl.addEventListener("click", () => alertDetail(al));
        board.appendChild(cardEl);
      });
      frags.appendChild(board);
    }

    root.appendChild(frags);
  }

  function agentDialog(ag) {
    const findings = ag.findings.map((f) => `
      <div class="fs-finding">
        <div class="fs-finding__head">${sevBadge(f.severity)}<span class="fs-mono" style="font-size:.72rem;color:var(--fs-muted)">${esc(f.id)}</span>${chip("info", `conf ${Math.round(f.confidence * 100)}%`, true)}</div>
        <p class="fs-finding__title">${esc(f.title)}</p>
        ${App.state.plainMode && f.plain ? plainBox(f.plain, "teal") : ""}
        <p class="fs-finding__detail">${esc(f.detail)}</p>
        <div class="fs-finding__chips">${(f.regulationRefs || []).map((r) => regChip(r.code)).join(" ")}${(f.evidenceRefs || []).slice(0, 8).map((r) => chip("", esc(r), true)).join(" ")}</div>
      </div>`).join("");
    window.FS.openModal(
      `${ICONS[ag.icon] || "•"} ${esc(ag.name)}`,
      `<div class="fs-finding__head">${chip("primary", esc(ag.domain), false)}${chip("", `${ag.findingsCount} findings`, true)}${chip("info", `avg conf ${Math.round(ag.avgConfidence * 100)}%`, true)}</div>
       <p class="fs-message" style="margin:8px 0 14px">${esc(ag.coverage)}</p>
       ${findings || `<div class="fs-empty"><span class="fs-empty__icon">✓</span><span class="fs-empty__title">No findings</span><p>This agent found nothing on the active corpus.</p></div>`}`
    );
  }

  function alertDetail(al) {
    window.FS.openModal(
      `${esc(al.alertId)} — ${esc(al.title)}`,
      `<div class="fs-finding__head">${sevBadge(al.severity)}${chip(al.status === "confirmed" ? "ok" : "warn", al.status === "confirmed" ? "Multi-agent confirmed" : "Pending review")}${chip("", esc(al.fraudType), true)}${chip("info", `${Math.round(al.validatedConfidence * 100)}% conf`, true)}</div>` +
      (al.plain ? plainBox(al.plain, "teal") : "") +
      `<h4 class="fs-label" style="margin:14px 0 6px">Technical detail</h4><pre style="white-space:pre-wrap;font-family:var(--fs-mono);font-size:.72rem;color:var(--fs-muted);margin:0">${esc(al.detail)}</pre>` +
      `<h4 class="fs-label" style="margin:14px 0 6px">Confirming agents</h4><div class="fs-finding__chips">${al.confirmingAgents.map((ag) => chip("primary", "✓ " + esc(App.agentShort(ag)))).join(" ")}</div>` +
      `<h4 class="fs-label" style="margin:14px 0 6px">U.S. regulation references</h4><div class="fs-finding__chips">${(al.regulationRefs || []).map((r) => regChip(r.code)).join(" ")}</div>` +
      `<h4 class="fs-label" style="margin:14px 0 6px">Evidence references</h4><div class="fs-finding__chips">${(al.evidenceRefs || []).slice(0, 10).map((r) => chip("", esc(r), true)).join(" ")}</div>`
    );
  }

  /* ----------------------------- Compliance ------------------------------- */

  const BODY_TITLES = { SOX: "Sarbanes-Oxley Act", SEC: "SEC — securities rules", GAAP: "GAAP — FASB codification", FINCEN: "FinCEN (anti-money-laundering)" };
  const BODY_CHIP = { SOX: "alert", SEC: "primary", GAAP: "violet", FINCEN: "warn" };

  function renderCompliance(root) {
    const a = App.state.analysis;
    if (!a) {
      root.appendChild(App.el(`<div class="fs-empty"><span class="fs-empty__icon">🏛</span><span class="fs-empty__title">No analysis yet</span><p>Regulatory checks render after a run.</p></div>`));
      return;
    }
    const s = App.state;
    const comp = a.compliance;
    const canSeePenalties = App.hasPermission(s.role, "view_penalties");
    const frags = document.createDocumentFragment();

    frags.appendChild(App.el(`<div class="fraud-grid-4">
      <div class="fs-kpi"><span class="fs-kpi__label">Checks executed</span><b class="fs-kpi__value">${comp.checks.length}</b></div>
      <div class="fs-kpi" style="border-color:rgba(16,185,129,.35)"><span class="fs-kpi__label">Passed</span><b class="fs-kpi__value fs-kpi__value--ok">${comp.passCount}</b></div>
      <div class="fs-kpi" style="border-color:rgba(244,63,94,.35)"><span class="fs-kpi__label">Violations</span><b class="fs-kpi__value fs-kpi__value--bad">${comp.violationCount}</b></div>
      <div class="fs-kpi" style="border-color:rgba(251,191,36,.35)"><span class="fs-kpi__label">Warnings</span><b class="fs-kpi__value fs-kpi__value--warn">${comp.warningCount}</b></div>
    </div>`));

    if (s.role === "analyst") {
      frags.appendChild(App.el(`<div class="fs-banner" style="margin-bottom:14px">Penalty figures are restricted to Admin and Auditor roles in this simulation — switch role to view them.</div>`));
    }

    const plainTone = (status) => status === "violation" ? "rose" : status === "warning" ? "amber" : "emerald";
    const statusIcon = { pass: "✓", violation: "✗", warning: "⚠", not_applicable: "−" };
    const statusChip = { pass: "ok", violation: "alert", warning: "warn", not_applicable: "" };

    ["SOX", "SEC", "GAAP", "FINCEN"].forEach((body) => {
      const checks = comp.checks.filter((c) => c.body === body);
      if (!checks.length) return;
      const sec = App.el(`<div><div class="fs-section-title"><h2>${esc(BODY_TITLES[body])}</h2>${chip(BODY_CHIP[body], body, true)}</div></div>`);
      checks.forEach((c) => {
        const cardEl = App.el(`<div class="fs-checkcard fs-checkcard--${esc(c.status)}">
          <div class="fs-checkcard__head">
            ${chip(BODY_CHIP[body], esc(c.rule), true)}
            <span class="fs-checkcard__title">${esc(c.title)}</span>
            <span class="fs-chip fs-chip--${statusChip[c.status]}" style="${c.status === "pass" ? "" : ""}">${statusIcon[c.status]} ${esc(c.status.replace("_", " "))}</span>
          </div>
          <p class="fs-checkcard__detail">${esc(c.detail)}</p>
          ${s.plainMode ? plainBox(c.plain, plainTone(c.status)) : ""}
          ${canSeePenalties && c.penaltyNote && c.penaltyNote !== "—" && (c.status === "violation" || c.status === "warning") ? `<div class="fs-penalty">⚖ ${esc(c.penaltyNote)}</div>` : ""}
        </div>`);
        sec.appendChild(cardEl);
      });
      frags.appendChild(sec);
    });

    if (comp.violationCount > 0 && canSeePenalties) {
      frags.appendChild(App.el(`<div class="fs-card" style="border-color:rgba(244,63,94,.4);margin-top:14px">
        <h3 class="fs-card__title" style="color:var(--fs-alert)">Aggregate penalty exposure</h3>
        <p class="fs-message" style="margin-top:8px">${esc(comp.totalPenaltyExposure)}</p>
      </div>`));
    }

    frags.appendChild(App.el(plainBox(
      "SOX is the U.S. law on honest books and working controls. SEC rules govern public-company filings. GAAP is the accounting rulebook. FinCEN watches money movement. Each card shows one rule, whether it held, and what it means in plain words.",
      "teal", "What am I looking at?"
    )));

    root.appendChild(frags);
  }

  /* ----------------------------- Ratio Monitor ---------------------------- */

  function renderRatios(root) {
    const a = App.state.analysis;
    if (!a) {
      root.appendChild(App.el(`<div class="fs-empty"><span class="fs-empty__icon">📈</span><span class="fs-empty__title">No analysis yet</span><p>Ratio monitoring renders after a run.</p></div>`));
      return;
    }
    const s = App.state;
    const rat = a.ratios;
    const frags = document.createDocumentFragment();

    const devCount = rat.metrics.filter((m) => m.status !== "normal").length;
    frags.appendChild(App.el(`<div class="fraud-grid-4">
      <div class="fs-kpi"><span class="fs-kpi__label">Metrics monitored</span><b class="fs-kpi__value fs-kpi__value--primary">${rat.metrics.length}</b></div>
      <div class="fs-kpi" style="border-color:rgba(251,191,36,.35)"><span class="fs-kpi__label">Deviations</span><b class="fs-kpi__value fs-kpi__value--warn">${devCount}</b></div>
      <div class="fs-kpi"><span class="fs-kpi__label">Avg deviation</span><b class="fs-kpi__value">${(rat.avgDeviation * 100).toFixed(1)}%</b></div>
      <div class="fs-kpi"><span class="fs-kpi__label">Scope</span><b class="fs-kpi__value" style="font-size:1rem">${esc(rat.scope === "statement_and_ledger" ? "Statements + ledger" : rat.scope === "ledger_hygiene" ? "Ledger only" : "Unavailable")}</b></div>
    </div>`));

    frags.appendChild(App.el(`<div class="fs-banner" style="margin-bottom:14px">${esc(rat.narrative)}</div>`));

    if (rat.scope === "ledger_hygiene" || rat.scope === "unavailable") {
      const ls = rat.ledgerSummary || {};
      const stats = [
        ["Transactions", ls.transactionCount, true],
        ["Total outgoing", ls.totalOutgoingAmount != null ? money(ls.totalOutgoingAmount) : "—", true],
        ["Total incoming", ls.incomingAvailable ? money(ls.totalIncomingAmount) : "Not available — receipts not on this ledger", false],
        ["Average transaction", ls.averageTransactionValue != null ? money(ls.averageTransactionValue) : "—", true],
        ["Duplicate pairs", ls.duplicatePairCount, true],
        ["Duplicate pair rate", (ls.duplicateRate * 100).toFixed(1) + "%", true],
        ["Off-hours share", (ls.offHoursShare * 100).toFixed(1) + "%", true],
        ["Threshold-band share", (ls.thresholdShare * 100).toFixed(1) + "%", true],
      ];
      frags.appendChild(App.el(`<div class="fs-card" style="margin-bottom:14px"><h3 class="fs-card__title">Ledger-derived metrics</h3>
        <div class="fraud-grid-4" style="margin-top:10px;grid-template-columns:repeat(auto-fit,minmax(180px,1fr))">
        ${stats.map(([k, v, ok]) => `<div class="fs-kpi"><span class="fs-kpi__label">${esc(k)}</span><b class="fs-kpi__value" style="font-size:1.05rem;${ok ? "" : "color:var(--fs-muted-2)"}">${esc(String(v))}</b></div>`).join("")}
        </div></div>`));
    }

    if (rat.scope === "unavailable") {
      frags.appendChild(App.el(`<div class="fs-card" style="margin-bottom:14px"><h3 class="fs-card__title">Financial statement ratios (unavailable)</h3>
        <div style="display:flex;flex-direction:column;gap:7px;margin-top:10px">
        ${(rat.unavailableStatementRatios || []).map((m) => chip("", `${esc(m.name)} — ${esc(m.reason)}`)).join(" ")}
        </div>
        ${plainBox("Statement ratios need balance-sheet and income-statement figures. A payment ledger alone cannot produce them, so they are listed as unavailable rather than guessed.", "amber")}
      </div>`));
    }

    // group by category (first-seen order)
    const seen = [];
    const groups = {};
    rat.metrics.forEach((m) => {
      if (!groups[m.category]) { groups[m.category] = []; seen.push(m.category); }
      groups[m.category].push(m);
    });
    const CAT_LABELS = {
      liquidity: "Liquidity — can bills be paid?",
      leverage: "Leverage — pressure from debt",
      profitability: "Profitability — what is kept per dollar",
      revenue_quality: "Revenue quality — is growth real?",
      turnover: "Turnover & ledger hygiene — efficiency",
    };
    seen.forEach((cat) => {
      const sec = App.el(`<div><div class="fs-section-title"><h2>${esc(CAT_LABELS[cat] || cat)}</h2></div></div>`);
      groups[cat].forEach((m) => sec.appendChild(ratioRow(m)));
      frags.appendChild(sec);
    });

    frags.appendChild(App.el(plainBox("Bands come from an illustrative U.S. IT-services mid-cap reference — a sector heuristic for the demo, clearly labelled, not a live market feed.", "teal", "Benchmark source")));
    frags.appendChild(App.el(plainBox("The teal band is the healthy range. The tick marks the sector benchmark. The coloured dot is the company's actual value: green = inside the band, amber = close, red = outside.", "teal", "How to read the bands")));

    root.appendChild(frags);
  }

  function ratioRow(m) {
    const valColor = m.status === "normal" ? "ok" : m.status === "watch" ? "watch" : "bad";
    const markerColor = { normal: "#34d399", watch: "#fbbf24", deviation: "#f43f5e" }[m.status];
    const lo = Math.min(m.lowOk, m.highOk, m.value);
    const hi = Math.max(m.lowOk, m.highOk, m.value);
    const span = hi - lo || 1;
    const leftPct = (v) => ((v - lo) / span) * 100;
    const bandLeft = leftPct(m.lowOk);
    const bandWidth = leftPct(m.highOk) - bandLeft;
    const arrow = m.direction === "within" ? "✓ within band" : m.direction === "above" ? "↗ above band" : "↘ below band";
    const fmtVal = (v) => m.unit === "%" ? `${Number(v).toFixed(2)}%` : m.unit === "x" ? `${Number(v).toFixed(2)}x` : Number(v).toFixed(2);
    return App.el(`<div class="fs-ratio">
      <div class="fs-ratio__head">
        <span class="fs-ratio__name">${esc(m.name)} <span class="fs-chip fs-chip--mono" data-tip="${esc(m.formula)}">ƒ</span></span>
        <span class="fs-ratio__value fs-ratio__value--${valColor}">${fmtVal(m.value)}</span>
        ${chip(valColor === "ok" ? "ok" : valColor === "watch" ? "warn" : "alert", arrow)}
      </div>
      <div class="fs-ratio__track">
        <div class="fs-ratio__band" style="left:${bandLeft.toFixed(1)}%;width:${Math.max(bandWidth, 1).toFixed(1)}%"></div>
        <div class="fs-ratio__tick" style="left:${leftPct(m.benchmark).toFixed(1)}%"></div>
        <div class="fs-ratio__marker" style="left:${leftPct(m.value).toFixed(1)}%;border-color:${markerColor}" title="${esc(m.name)}: ${fmtVal(m.value)}"></div>
      </div>
      <div class="fs-ratio__foot"><span>band ${fmtVal(m.lowOk)} – ${fmtVal(m.highOk)}${m.unit === "%" ? "%" : ""}</span><span>sector benchmark ${fmtVal(m.benchmark)}</span></div>
      ${App.state.plainMode ? plainBox(m.plain, "teal") : ""}
    </div>`);
  }

  /* ------------------------------ Smart Audit ----------------------------- */

  function renderSmartAudit(root) {
    const a = App.state.analysis;
    if (!a) {
      root.appendChild(App.el(`<div class="fs-empty"><span class="fs-empty__icon">🧠</span><span class="fs-empty__title">No analysis yet</span><p>Smart audit renders after a run.</p></div>`));
      return;
    }
    const s = App.state;
    const sa = a.smartAudit;
    const frags = document.createDocumentFragment();
    const row = App.el(`<div class="fraud-row-2" style="align-items:start"></div>`);

    // adaptation card
    row.appendChild(App.el(`<div class="fs-card">
      <div class="fs-card__head"><h3 class="fs-card__title">Report-type adaptation</h3>${chip("primary", esc(sa.cadenceLabel))}</div>
      <p class="fs-message" style="margin-bottom:10px">Next periodic review: <b class="fs-mono">${esc(sa.nextReview)}</b> · history mode: ${esc(sa.historyMode)}</p>
      ${plainBox(sa.adaptationNote, "teal", "Why rules differ per mode")}
      <div class="fraud-grid-2" style="margin-top:10px">
        <div><p class="fs-label" style="color:var(--fs-ok)">Review emphasis (active)</p><div style="display:flex;flex-wrap:wrap;gap:6px">${sa.activeRuleSets.map((r) => chip("ok", esc(r))).join(" ")}</div></div>
        <div><p class="fs-label">Deferred for this mode</p><div style="display:flex;flex-wrap:wrap;gap:6px">${sa.inactiveRuleSets.map((r) => chip("", esc(r))).join(" ")}</div></div>
      </div>
    </div>`));

    // risk history card
    const trend = sa.riskTrend || [];
    let historyInner = "";
    if (trend.length === 0) {
      historyInner = `<div class="fs-empty" style="padding:22px"><span class="fs-empty__icon">🗂</span><span class="fs-empty__title">No historical analysis records available yet</span><p>Every run is recorded in server memory; run the analysis again (or switch report type) to start a trend line.</p></div>`;
    } else if (trend.length === 1) {
      historyInner = `<div class="fs-kpi" style="margin-top:8px"><span class="fs-kpi__label">Latest risk score</span><b class="fs-kpi__value fs-kpi__value--primary" style="font-size:2rem">${trend[0].value}</b><span class="fs-kpi__sub">${esc(trend[0].period)} · ${esc(trend[0].runId)}</span></div>
        ${plainBox("One point is saved so far. Run more analyses to build the trend comparison.", "amber")}`;
    } else {
      const cmp = sa.historyComparison;
      historyInner = App.lineSVG(trend) + (cmp ? `<p class="fs-message fs-mono" style="margin-top:8px">${esc(cmp.text)}</p>` : "");
    }
    row.appendChild(App.el(`<div class="fs-card">
      <div class="fs-card__head"><h3 class="fs-card__title">Risk history</h3>${chip("info", "in-memory · this process", true)}</div>
      <p class="fs-message" style="margin-bottom:8px">${esc(sa.historyNote)}</p>
      ${historyInner}
    </div>`));

    // signal counts card
    const total = ["critical", "high", "medium", "low", "info"].reduce((n, k) => n + (sa.signalCounts[k] || 0), 0) || 1;
    row.appendChild(App.el(`<div class="fs-card">
      <h3 class="fs-card__title">Signal counts</h3>
      <div style="margin-top:12px">
        ${["critical", "high", "medium", "low", "info"].map((sev) => {
          const v = sa.signalCounts[sev] || 0;
          return `<div class="fs-signalbar">
            <span class="fs-signalbar__dot" style="background:${App.SEV_COLORS[sev]}"></span>
            <span class="fs-signalbar__label">${esc(App.SEV_LABELS[sev])}</span>
            <div class="fs-signalbar__track"><div class="fs-signalbar__fill" style="background:${App.SEV_COLORS[sev]};width:${(v / total * 100).toFixed(1)}%"></div></div>
            <span class="fs-signalbar__count">${v}</span>
          </div>`;
        }).join("")}
      </div>
    </div>`));
    frags.appendChild(row);

    // review package card
    const canCompile = App.hasPermission(s.role, "run_analysis");
    const pkg = App.el(`<div class="fs-card" style="margin-top:14px">
      <div class="fs-card__head"><h3 class="fs-card__title">Periodic review package</h3>
        <button type="button" id="sa-compile" class="fs-btn fs-btn--sm fs-btn--primary" ${canCompile ? "" : "disabled"}>Compile package</button></div>
      ${s.role === "auditor" ? `<p class="fs-message" style="margin-bottom:8px">Compilation is disabled for the simulated read-only auditor role.</p>` : ""}
      <div class="fraud-grid-2" style="margin-top:10px;grid-template-columns:repeat(auto-fit,minmax(240px,1fr))">
        ${sa.reviewPackage.map((item) => `<div style="display:flex;gap:8px;align-items:flex-start;border-top:1px solid var(--fs-border);padding-top:8px;font-size:.82rem"><span style="color:var(--fs-primary)">✓</span>${esc(item)}</div>`).join("")}
      </div>
    </div>`);
    pkg.querySelector("#sa-compile").addEventListener("click", async () => {
      try {
        await Api.recordAuditEvent({ action: "REVIEW_PACKAGE", target: `${sa.reportType} cycle`, role: s.role, actor: "web.session" });
        window.FS.toast("Review package checklist recorded to the audit trail.", "ok");
        s.auditCache = null;
      } catch (err) {
        window.FS.toast("Could not record the package: " + err.message, "error");
      }
    });
    frags.appendChild(pkg);

    root.appendChild(frags);
  }

  /* --------------------------- Security & Trail ---------------------------- */

  const PERMISSION_LABELS = null; // server sends labels

  async function fetchAudit() {
    const s = App.state;
    if (s.auditCache && s.auditCache.role === s.role) return s.auditCache.data;
    const json = await Api.auditSnapshot(s.role);
    s.auditCache = { role: s.role, data: json };
    return json;
  }

  function renderSecurity(root) {
    const wrap = App.el(`<div>${App.state.auditCache ? "" : `<div class="fs-skeleton" style="height:180px"></div><div class="fs-skeleton" style="height:120px;margin-top:12px"></div>`}</div>`);
    root.appendChild(wrap);

    fetchAudit().then((snap) => {
      if (App.state.activeTab !== "security") return;
      wrap.innerHTML = securityHTML(snap);
      bindSecurity(wrap, snap);
    }).catch((err) => {
      wrap.innerHTML = `<div class="fs-message--error">Security snapshot failed: ${esc(err.message)}</div>`;
    });
  }

  function securityHTML(snap) {
    const s = App.state;
    const encMeta = snap.encryptionMeta;
    const encOk = encMeta.mode !== "unavailable" && encMeta.selfTestPassed;
    const chain = snap.auditChain;
    const canViewTrail = !snap.auditTrailDenied;
    const frags = [];

    frags.push(`<div class="fs-banner" style="margin-bottom:14px">Security demonstration — not a production security platform. ${esc(snap.controlsNote)}</div>`);

    frags.push(`<div class="fraud-grid-3" style="margin-bottom:14px">
      ${chip(encOk ? "ok" : "warn", encOk ? "AES-256-GCM self-test passed" : "Demo cipher unavailable")}
      ${chip(chain.chainValid ? "ok" : "alert", `In-memory chain ${chain.chainValid ? "valid" : "BROKEN"} · ${chain.length} events`, true)}
      ${chip("info", "Role model: simulated (UI-selected)")}
    </div>`);

    // encryption table
    const encRows = (snap.encryption || []).map((e) => `
      <tr><td class="fs-mono">${esc(e.docId)}</td><td class="fs-mono" style="color:var(--fs-primary);font-size:.72rem">${esc(e.keyFingerprint)}</td>
      <td class="fs-mono" style="font-size:.7rem;color:var(--fs-muted)">${esc(e.ciphertextPreview)}…</td><td class="fs-num">${e.encryptedBytes}</td></tr>`).join("");
    if (encMeta.mode === "unavailable") {
      frags.push(`<div class="fs-card" style="margin-bottom:14px"><h3 class="fs-card__title">Demo document encryption</h3>
        ${plainBox(encMeta.message, "amber", "Encryption demo unavailable")}
      </div>`);
    } else {
      frags.push(`<div class="fs-card" style="margin-bottom:14px"><h3 class="fs-card__title">Demo document encryption</h3>
        <p class="fs-card__note">${esc(encMeta.message)}</p>
        <div class="fs-table-wrap fs-scroll" style="max-height:260px;margin-top:10px"><table>
          <thead><tr><th>Doc</th><th>Key fingerprint</th><th>Ciphertext preview (Base64)</th><th>Bytes</th></tr></thead>
          <tbody>${encRows}</tbody></table></div>
        <p class="fs-message" style="margin-top:8px">Mode: ${esc(encMeta.mode)} · AES-256-GCM · IV 96-bit · persistsDocuments=false</p>
      </div>`);
    }

    // RBAC matrix
    const perms = snap.rbac.permissions || [];
    const roles = App.PERMISSIONS_ROLES;
    const matrixRows = perms.map((p) => `
      <tr><td>${esc(p.label)}<br><span style="font-size:.7rem;color:var(--fs-muted)">${esc(p.note)}</span></td>
      ${roles.map((r) => {
        const has = p.roles.includes(r);
        const current = r === s.role;
        return `<td class="fs-num ${has ? "fs-perm--yes" : "fs-perm--no"}">${has ? "✓" : "🔒"}${current ? ' <span class="fs-chip fs-chip--primary" style="font-size:.6rem">YOU</span>' : ""}</td>`;
      }).join("")}
      </tr>`).join("");
    frags.push(`<div class="fs-card" style="margin-bottom:14px"><h3 class="fs-card__title">Simulated role-based access</h3>
      <p class="fs-card__note">${esc(snap.rbac.note)}</p>
      <div class="fs-table-wrap fs-scroll" style="margin-top:10px"><table>
        <thead><tr><th>Permission</th>${roles.map((r) => `<th>${esc(r)}${r === s.role ? " · YOU" : ""}</th>`).join("")}</tr></thead>
        <tbody>${matrixRows}</tbody></table></div>
    </div>`);

    // audit chain
    const trailRows = canViewTrail
      ? (snap.auditTrail || []).slice(0, 40).map((e) => `
        <tr><td class="fs-mono">${esc(e.id)}</td><td style="font-size:.72rem" class="fs-mono">${esc((e.ts || "").replace("T", " ").slice(0, 19))}</td>
        <td>${esc(e.actor)} ${chip("", esc(e.role), true)}</td><td class="fs-mono" style="color:var(--fs-primary);font-size:.72rem">${esc(e.action)}</td>
        <td style="font-size:.74rem">${esc(e.target)}</td><td class="fs-mono" style="font-size:.68rem;color:var(--fs-primary)">${esc((e.hash || "").slice(0, 18))}…</td></tr>`).join("")
      : "";
    frags.push(`<div class="fs-card"><div class="fs-card__head"><h3 class="fs-card__title">In-memory audit hash chain</h3>
      <button type="button" id="sec-reverify" class="fs-btn fs-btn--sm">Re-verify chain</button></div>
      <p class="fs-message" style="margin-bottom:8px">${esc(chain.note)}</p>
      ${snap.auditTrailDenied ? plainBox("The analyst role cannot view the full audit trail in this simulation. Switch to Admin or Auditor to inspect the chain.", "amber", "Restricted") : ""}
      ${canViewTrail ? `<div class="fs-table-wrap fs-scroll" style="max-height:320px"><table>
        <thead><tr><th>Event</th><th>Timestamp</th><th>Actor</th><th>Action</th><th>Target</th><th>Seal</th></tr></thead>
        <tbody>${trailRows}</tbody></table></div>` : ""}
      <p class="fs-message fs-mono" style="margin-top:8px;font-size:.7rem">chain head: ${esc((chain.headHash || "").slice(0, 24))}… · verified ${esc((chain.verifiedAt || "").replace("T", " ").slice(0, 19))} · ${chain.chainValid ? "INTEGRITY OK (in-memory)" : "INTEGRITY BROKEN"}</p>
    </div>`);

    return frags.join("");
  }

  function bindSecurity(wrap, snap) {
    const btn = wrap.querySelector("#sec-reverify");
    if (btn) {
      btn.addEventListener("click", () => {
        App.state.auditCache = null;
        window.FS.toast("Chain re-verified from the server.", "ok");
        renderSecurity(wrap);
      });
    }
  }

  App.tabs = App.tabs || {};
  App.tabs.agents = renderAgents;
  App.tabs.compliance = renderCompliance;
  App.tabs.ratios = renderRatios;
  App.tabs.audit = renderSmartAudit;
  App.tabs.security = renderSecurity;
})();
