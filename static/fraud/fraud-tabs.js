/* ==========================================================================
   FinSight Fraud Detection — tab renderers (part 1).
   Overview · Claim Verification · Unstructured Pipeline · Structured Pipeline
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

  const findingDialog = (f, extraHtml) => {
    const evidence = (f.evidenceRefs || []).slice(0, 10).map((r) => chip("", esc(r), true)).join(" ");
    const regs = (f.regulationRefs || []).map((r) => regChip(r.code)).join(" ");
    window.FS.openModal(
      esc(f.title),
      `<div class="fs-finding__head">${sevBadge(f.severity)}${chip("", esc(f.fraudType), true)}${chip("info", `conf ${Math.round((f.confidence || 0) * 100)}%`, true)}</div>` +
      (f.plain ? plainBox(f.plain, "teal") : "") +
      `<h4 class="fs-label" style="margin:14px 0 6px">Technical detail</h4><p class="fs-finding__detail">${esc(f.detail)}</p>` +
      (extraHtml || "") +
      (regs ? `<h4 class="fs-label" style="margin:14px 0 6px">U.S. regulation references</h4><div class="fs-finding__chips">${regs}</div>` : "") +
      (evidence ? `<h4 class="fs-label" style="margin:14px 0 6px">Evidence references</h4><div class="fs-finding__chips">${evidence}</div>` : "")
    );
  };

  /* ------------------------------- Overview ------------------------------- */

  function renderOverview(root) {
    const a = App.state.analysis;
    if (!a) {
      root.appendChild(App.el(`<div class="fs-empty"><span class="fs-empty__icon">🛡</span><span class="fs-empty__title">Pipeline idle</span>
        <p>Run the analysis from the header to compute the dual-pipeline fraud assessment. In ledger mode, upload a CSV first — the demo corpus is never silently substituted.</p></div>`));
      return;
    }
    const s = App.state;
    const risk = a.risk;
    const counts = a.smartAudit.signalCounts;
    const frags = document.createDocumentFragment();

    // top chip row
    const chips = [
      chip("primary", esc(a.graphSourceLabel), false),
      chip("", a.transactionSource === "ledger" ? "Uploaded ledger transactions" : "Demo corpus transactions", false),
      chip(a.entity === "UPLOAD" ? "warn" : "", esc(a.entityName), false),
    ];
    if (a.graphSource === "ledger") {
      chips.push(chip("", `${a.transactions.length.toLocaleString()} txs`, true));
    }
    frags.appendChild(App.el(`<div class="fraud-grid-2" style="margin-bottom:14px"><div style="display:flex;gap:7px;flex-wrap:wrap;align-items:center">${chips.join(" ")}</div></div>`));

    // row 1
    const row1 = App.el(`<div class="fraud-grid-score"></div>`);

    // Card A — gauge
    const bandTone = App.bandTone(risk.band);
    const cardA = App.el(`<div class="fs-card fraud-card--span">
      <h3 class="fs-card__title">Weighted fraud-risk score</h3>
      <div id="ov-gauge">${App.gaugeSVG(risk.total, risk.bandColor)}</div>
      <div style="display:flex;justify-content:center;margin:8px 0 4px">${chip(bandTone, `${risk.band} risk`, false)}</div>
      ${plainBox(risk.plain, bandTone === "ok" || bandTone === "warn" ? "emerald" : "rose")}
      <div class="fs-message fs-mono" style="margin-top:10px;font-size:.72rem;background:rgba(255,255,255,.03);border:1px solid var(--fs-border);border-radius:8px;padding:8px 10px">${esc(risk.formula)}</div>
      <div class="fs-plain fs-plain--teal plain-explain" style="margin-top:10px"><p class="fs-plain__tag">ⓘ How to read this</p><p>The score blends what rule-based agents found (70%), broken regulation checks (20%), and unusual financial ratios (10%). It summarises evidence intensity — it is not proof of fraud by itself.</p></div>
    </div>`);

    // Card B — score composition
    const compColors = { pipeline: "#2dd4bf", compliance: "#8b5cf6", ratios: "#f59e0b" };
    const weightBars = risk.components.map((c) => `
      <div class="fs-weightbar">
        <div class="fs-weightbar__head"><span>${esc(c.label)}</span><span class="fs-weightbar__weight">weight ${Math.round(c.weight * 100)}%</span></div>
        <div class="fs-weightbar__track"><div class="fs-weightbar__fill" style="background:${compColors[c.key]}" data-w="${Math.min(c.rawScore, 100).toFixed(1)}"></div></div>
        <div class="fs-weightbar__foot"><span>sub-risk <span class="fs-mono">${c.rawScore.toFixed(1)}</span></span><span>contributes <span class="fs-mono" style="color:${compColors[c.key]}">+${c.contribution.toFixed(1)}</span></span></div>
        <p style="margin:7px 0 0;font-size:.74rem;color:var(--fs-muted);line-height:1.5">${esc(c.detail)}</p>
      </div>`).join("");

    const bd = risk.breakdown;
    const bdRows = [
      ["Finding volume", bd.findingVolume], ["Severity", bd.severity], ["Confidence", bd.confidence],
      ["Corroboration", bd.corroboration], ["Structured anomaly", bd.structuredAnomaly],
      ["Compliance", bd.compliance], ["Ratios", bd.ratios],
    ].map(([k, v]) => `<div style="display:flex;justify-content:space-between;gap:10px;font-size:.76rem;color:var(--fs-muted);border-top:1px solid var(--fs-border);padding-top:6px"><span>${esc(k)}</span><span class="fs-mono">+${Number(v).toFixed(1)}</span></div>`).join("");

    const cardB = App.el(`<div class="fs-card">
      <div class="fs-card__head"><h3 class="fs-card__title">How the score is built</h3>${chip("", "weights 70 / 20 / 10", true)}</div>
      <div class="fraud-grid-3" style="margin-bottom:6px">${weightBars}</div>
      <h4 class="fs-label" style="margin:14px 0 8px">Score breakdown (points toward the 0–100 total)</h4>
      <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));column-gap:22px">${bdRows}</div>
    </div>`);

    // Card C — signal mix
    const mixEntries = ["critical", "high", "medium", "low", "info"]
      .map((sev) => ({ label: App.SEV_LABELS[sev], value: counts[sev] || 0, color: App.SEV_COLORS[sev] }))
      .filter((e) => e.value > 0);
    const critHigh = (counts.critical || 0) + (counts.high || 0);
    const cardC = App.el(`<div class="fs-card">
      <h3 class="fs-card__title">Signal mix</h3>
      <p class="fs-card__note">All ${sumFindings(a)} agent findings by severity</p>
      ${mixEntries.length ? App.donutSVG(mixEntries, "findings") : `<div class="fs-empty" style="padding:20px"><span class="fs-empty__icon">○</span><span>No findings this run</span></div>`}
      ${plainBox("The mix is driven by what the agents found, then by broken regulation checks, then by unusual financial ratios.", "teal", "Why this shape?")}
      <div class="fraud-grid-2" style="margin-top:12px">
        <div class="fs-kpi" style="border-color:rgba(244,63,94,.35)"><span class="fs-kpi__label">Critical + high</span><b class="fs-kpi__value fs-kpi__value--bad">${critHigh}</b><span class="fs-kpi__sub">need triage first</span></div>
        <div class="fs-kpi" style="border-color:rgba(16,185,129,.35)"><span class="fs-kpi__label">Signals filtered</span><b class="fs-kpi__value fs-kpi__value--ok">${esc(a.crossValidation.falsePositiveReduction)}</b><span class="fs-kpi__sub">reduced by the cross-agent rule</span></div>
      </div>
    </div>`);

    row1.appendChild(cardA);
    row1.appendChild(cardB);
    row1.appendChild(cardC);
    frags.appendChild(row1);

    // row 2 — pipelines
    const pipeIcon = { structured: "▦", graph: "🕸", llm: "✉", agents: "👥", claims: "🔍" };
    const pipes = a.pipelines.map((p) => `
      <div class="fs-pipecard ${p.status === "alert" ? "fs-pipecard--alert" : p.status === "warn" ? "fs-pipecard--warn" : ""}">
        <div class="fs-pipecard__icon" aria-hidden="true">${pipeIcon[p.id] || "•"}</div>
        ${chip(p.status === "alert" ? "alert" : p.status === "warn" ? "warn" : p.status === "ok" ? "ok" : "", esc(p.status))}
        <p class="fs-pipecard__name">${esc(p.name)}</p>
        <p class="fs-pipecard__summary">${esc(p.summary)}</p>
      </div>`).join("");
    frags.appendChild(App.el(`<div><div class="fs-section-title"><h2>Dual-pipeline execution</h2></div><div class="fraud-grid-4" style="grid-template-columns:repeat(auto-fit,minmax(220px,1fr))">${pipes}</div></div>`));

    // row 3 — top alerts
    const alerts = (a.crossValidation.alerts || []).slice(0, 4);
    if (alerts.length) {
      const alertCards = alerts.map((al) => `
        <button type="button" class="fs-alertcard" data-alert="${esc(al.alertId)}" style="border-left-color:${App.SEV_COLORS[al.severity]}">
          <div class="fs-alertcard__top">${sevBadge(al.severity)}
            ${al.status === "confirmed" ? chip("ok", `Multi-agent confirmed ×${al.confirmingAgents.length}`) : chip("warn", "Pending review")}
            ${chip("", esc(al.fraudType), true)}
          </div>
          <p class="fs-alertcard__title">${esc(al.title)}</p>
          ${s.plainMode ? `<p class="fs-alertcard__plain" data-plain>${esc(al.plain || "")}</p>` : ""}
          <div class="fs-alertcard__foot">
            ${al.confirmingAgents.map((ag) => chip("primary", "✓ " + esc(App.agentShort(ag)))).join(" ")}
            <span class="fs-mono" style="margin-left:auto;font-size:.72rem;color:var(--fs-muted)">conf ${Math.round(al.validatedConfidence * 100)}%</span>
          </div>
        </button>`).join("");
      const row3 = App.el(`<div><div class="fs-section-title"><h2>Top validated alerts</h2><span class="fs-message">Click a card for the full evidence trail</span></div>
        <div class="fraud-row-2">${alertCards}</div>
        <button type="button" class="fs-btn" id="ov-goto-agents" style="margin-top:12px">See full cross-validation in the Agents tab →</button></div>`);
      row3.addEventListener("click", (e) => {
        const btn = e.target.closest("[data-alert]");
        if (btn) {
          const al = (a.crossValidation.alerts || []).find((x) => x.alertId === btn.dataset.alert);
          if (al) alertDialog(al);
          return;
        }
        if (e.target.closest("#ov-goto-agents")) App.gotoTab("agents");
      });
      frags.appendChild(row3);
    } else {
      frags.appendChild(App.el(`<div class="fs-empty"><span class="fs-empty__icon">✓</span><span class="fs-empty__title">No escalated alerts</span><p>No critical or high findings were raised this run. Medium/low signals stay in the agent tabs.</p></div>`));
    }

    root.appendChild(frags);
    App.animateGauge(cardA);
    requestAnimationFrame(() => {
      cardB.querySelectorAll("[data-w]").forEach((f) => { f.style.width = f.dataset.w + "%"; });
    });

    function sumFindings(analysis) {
      return (analysis.agents || []).reduce((acc, ag) => acc + ag.findingsCount, 0);
    }
  }

  function alertDialog(al) {
    const evidence = (al.evidenceRefs || []).slice(0, 10).map((r) => chip("", esc(r), true)).join(" ");
    window.FS.openModal(
      esc(al.title),
      `<div class="fs-finding__head">${sevBadge(al.severity)}${chip(al.status === "confirmed" ? "ok" : "warn", al.status === "confirmed" ? "Multi-agent confirmed" : "Pending review")}${chip("", esc(al.fraudType), true)}${chip("info", `validated conf ${Math.round(al.validatedConfidence * 100)}%`, true)}</div>` +
      (al.plain ? plainBox(al.plain, "teal") : "") +
      `<h4 class="fs-label" style="margin:14px 0 6px">Technical detail</h4><pre class="fs-finding__detail" style="white-space:pre-wrap;font-family:var(--fs-mono);font-size:.72rem;margin:0">${esc(al.detail)}</pre>` +
      `<h4 class="fs-label" style="margin:14px 0 6px">Corroborating agents</h4><div class="fs-finding__chips">${al.confirmingAgents.map((ag) => chip("primary", "✓ " + esc(App.agentShort(ag)))).join(" ")}</div>` +
      (evidence ? `<h4 class="fs-label" style="margin:14px 0 6px">Evidence references</h4><div class="fs-finding__chips">${evidence}</div>` : "") +
      `<h4 class="fs-label" style="margin:14px 0 6px">U.S. regulation references</h4><div class="fs-finding__chips">${(al.regulationRefs || []).map((r) => regChip(r.code)).join(" ")}</div>`
    );
  }

  /* --------------------------- Claim Verification ------------------------- */

  function renderClaims(root) {
    const a = App.state.analysis;
    if (!a) {
      root.appendChild(App.el(`<div class="fs-empty"><span class="fs-empty__icon">🔍</span><span class="fs-empty__title">No analysis yet</span><p>Claim verification runs together with the main analysis.</p></div>`));
      return;
    }
    const cv = a.claimVerification;
    const s = App.state;

    if (!cv.available) {
      root.appendChild(App.el(`<div class="fs-card">
        <h3 class="fs-card__title">Reference claim support rate (demo SYS snapshot)</h3>
        <div style="display:flex;align-items:center;gap:22px;flex-wrap:wrap;margin-top:12px">
          <b class="fs-mono" style="font-size:3rem;color:var(--fs-muted-2)">—</b>
          <div>
            <p class="fs-message">${esc(cv.unavailableReason)}</p>
            <div style="display:flex;gap:7px;margin-top:9px">${chip("", "0 claims", true)}${chip("", "Demo claim register not applied")}</div>
          </div>
        </div>
        ${plainBox("The demo statement claims belong to the built-in demo corpus. Uploaded ledgers are not silently enriched with demo claims — claim verification needs the matching financial statements.", "amber", "Why is this empty?")}
      </div>`));
      return;
    }

    const frags = document.createDocumentFragment();
    const row = App.el(`<div class="fraud-row-2"></div>`);
    row.appendChild(App.el(`<div class="fs-card">
      <h3 class="fs-card__title">Reference claim support rate (demo SYS snapshot)</h3>
      <p class="fs-card__note">supported ÷ total × 100 (${cv.supported}/${cv.totalClaims})</p>
      <b class="fs-mono" style="font-size:3.4rem;color:var(--fs-ok);display:block;margin:8px 0 2px">${cv.trustScore}%</b>
      <div style="display:flex;gap:7px;flex-wrap:wrap">
        ${chip("ok", `${cv.supported} supported`)}
        ${cv.contradicted ? chip("alert", `${cv.contradicted} contradicted`) : ""}
        ${cv.unverifiable ? chip("warn", `${cv.unverifiable} unverifiable`) : ""}
      </div>
      ${plainBox("17 of 17 demo claims match the cited annual-report evidence store (consistency with cited pages). That is reference-store agreement — not an independent audit, and not proof that the accounting is correct.", "emerald", "What does 100% mean?")}
    </div>`));

    row.appendChild(App.el(`<div class="fs-card">
      <h3 class="fs-card__title">Demo corpus headline metrics (FY2025)</h3>
      <div class="fraud-grid-3" style="margin-top:10px">
        ${cv.headline.map((h) => `<div class="fs-kpi"><span class="fs-kpi__label">${esc(h.label)}</span><b class="fs-kpi__value fs-kpi__value--primary" style="font-size:1.25rem">${esc(h.value)}</b><span class="fs-kpi__sub">${esc(h.plain)}</span></div>`).join("")}
      </div>
    </div>`));
    frags.appendChild(row);

    // integrity + restatement
    const integ = (cv.integrityChecks || []).map((c) => chip(c.ok ? "ok" : "alert", `${c.ok ? "✓" : "✗"} ${esc(c.label)}`)).join(" ");
    const rest = cv.restatement;
    const restRows = rest && rest.fields ? rest.fields.map((f) =>
      `<tr><td class="fs-mono">${esc(f.period)}</td><td>${esc(f.metric)}</td><td class="fs-num">${Number(f.restated).toLocaleString("en-US")}</td><td class="fs-num">${Number(f.original).toLocaleString("en-US")}</td><td class="fs-num">${Number(f.delta).toLocaleString("en-US")}</td></tr>`
    ).join("") : "";
    frags.appendChild(App.el(`<div class="fraud-row-2">
      <div class="fs-card"><h3 class="fs-card__title">Source integrity checks</h3><div style="display:flex;flex-direction:column;gap:7px;margin-top:10px">${integ}</div></div>
      <div class="fs-card"><h3 class="fs-card__title">Restatement lineage (verification outputs)</h3>
        <p class="fs-card__note">${esc(rest ? rest.decision : "")}</p>
        ${restRows ? `<div class="fs-table-wrap fs-scroll" style="margin-top:10px"><table><thead><tr><th>Period</th><th>Metric</th><th>Restated</th><th>Original</th><th>Delta</th></tr></thead><tbody>${restRows}</tbody></table></div>` : ""}
      </div>
    </div>`));

    // claim register
    const verdictChip = (status) => `<span class="fs-verdict fs-verdict--${(status || "").toLowerCase()}">${esc(status)}</span>`;
    const rows = cv.claims.map((c) =>
      `<tr><td class="fs-mono">${esc(c.claimId)}</td><td>${esc(c.metric)}</td><td class="fs-num">${esc(c.claimedValue)}</td><td class="fs-num">${esc(c.verifiedValue)}</td><td class="fs-mono">${esc(c.period)}</td><td>${verdictChip(c.status)}</td><td class="fs-mono" style="font-size:.72rem">${esc(c.evidenceId)}</td><td class="fs-num">${c.pdfPage || "—"}</td></tr>`
    ).join("");
    frags.appendChild(App.el(`<div>
      <div class="fs-section-title"><h2>Claim register</h2><span class="fs-message">checked against demo report pages 198–199 (reference store) · ${cv.totalClaims} claims</span></div>
      <div class="fs-table-wrap fs-scroll" style="max-height:440px"><table>
      <thead><tr><th>ID</th><th>Metric</th><th>Claimed</th><th>Verified</th><th>Period</th><th>Status</th><th>Evidence</th><th>Page</th></tr></thead>
      <tbody>${rows}</tbody></table></div>
    </div>`));

    // formulas
    const formulas = Object.entries(cv.formulas || {}).map(([k, v]) =>
      `<div style="border-top:1px solid var(--fs-border);padding-top:7px;font-size:.78rem;color:var(--fs-muted);display:flex;justify-content:space-between;gap:10px;flex-wrap:wrap"><span class="fs-mono">${esc(k)}</span><span class="fs-mono">${esc(v)}</span></div>`
    ).join("");
    frags.appendChild(App.el(`<div class="fs-card" style="margin-top:14px"><h3 class="fs-card__title">Computation transparency</h3><p class="fs-card__note">Exact formulas the Python metrics engine used — no black boxes.</p><div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));column-gap:24px;margin-top:10px">${formulas}</div></div>`));

    root.appendChild(frags);
  }

  /* -------------------------- Unstructured Pipeline ----------------------- */

  function docKindIcon(kind) {
    return { invoice: "#", email: "✉", contract: "§", disclosure: "¶", memo: "✎" }[kind] || "•";
  }

  function renderUnstructured(root) {
    const a = App.state.analysis;
    if (!a) {
      root.appendChild(App.el(`<div class="fs-empty"><span class="fs-empty__icon">✉</span><span class="fs-empty__title">No analysis yet</span><p>The unstructured pipeline renders after a run.</p></div>`));
      return;
    }
    const s = App.state;
    const frags = document.createDocumentFragment();

    /* ---- 1. optional document scan ---- */
    const scan = s.llmScan;
    const docKindMap = {};
    (a.documents || []).forEach((d) => { docKindMap[d.id] = d.kind; });
    const docCount = (a.documents || []).length;
    const scanChips = [
      chip("", `${docCount} document${docCount === 1 ? "" : "s"}`, true),
    ];
    if (scan) {
      scanChips.push(
        chip(scan.source === "heuristic" ? "info" : scan.source === "failed" ? "alert" : scan.source === "no_documents" ? "" : "warn",
          scan.source === "heuristic" ? "Rule-based scan (not AI)" : scan.source === "no_documents" ? "Nothing to scan" : esc(scan.source), false),
        chip("", `${scan.analyses.reduce((n, x) => n + x.cues.length, 0)} cues`, true)
      );
    }
    const scanCard = App.el(`<div class="fs-card" style="margin-bottom:14px">
      <div class="fs-card__head">
        <div><h3 class="fs-card__title">Optional document contextual scan</h3>
          <p class="fs-card__note">Scans invoice/email/contract text for fraud cues. Deterministic rule-based detector — clearly labelled, never presented as AI output.</p></div>
        <div style="display:flex;gap:7px;flex-wrap:wrap;align-items:center">${scanChips.join(" ")}
          <button type="button" id="unstr-run-scan" class="fs-btn fs-btn--sm fs-btn--primary" ${s.llmLoading || !docCount ? "disabled" : ""}>${s.llmLoading ? "Scanning…" : scan ? "Re-run document scan" : "Run document scan"}</button>
        </div>
      </div>
      ${plainBox("This scan is a separate, optional lens. Its results never change the risk score — the agents read the documents directly with their own rules.", "amber", "Does this affect the score?")}
      <div id="unstr-scan-results">${scan ? App.docScanResultsHTML(scan, docKindMap) : (s.llmLoading ? scanSkeleton() : `<p class="fs-message">No scan has been run yet. The risk pipeline already reads these documents; this separate scan adds cue-level highlights.</p>`)}</div>
    </div>`);

    scanCard.querySelector("#unstr-run-scan").addEventListener("click", async () => {
      const st = App.state;
      st.llmLoading = true;
      st.llmScan = null;
      App.render(); // re-render this tab with skeleton state
      try {
        const payload = { graphSource: st.graphSource, role: st.role };
        if (st.graphSource === "ledger") payload.docs = (st.analysis && st.analysis.documents) || [];
        const json = await Api.scanDocs(payload);
        st.llmScan = json;
        window.FS.toast(json.message || "Document scan complete — does not affect risk score.", "ok");
      } catch (err) {
        window.FS.toast("Document scan failed: " + err.message, "error");
      } finally {
        st.llmLoading = false;
        App.render();
      }
    });
    scanCard.addEventListener("click", (e) => {
      const cueBtn = e.target.closest("[data-doc-dialog]");
      if (cueBtn && scan) {
        const doc = scan.analyses.find((x) => x.docId === cueBtn.dataset.docDialog);
        if (doc) docDialog(doc);
      }
    });
    frags.appendChild(scanCard);

    /* ---- 2. graph mapping ---- */
    const anomalies = a.graph.anomalies || [];
    const graphCard = App.el(`<div class="fs-card">
      <div class="fs-card__head">
        <div><h3 class="fs-card__title">Graph relationship mapping</h3>
          <p class="fs-card__note">Employees, vendors and bank accounts mapped by payment, approval and flagged relationships.</p></div>
        <div style="display:flex;gap:7px;flex-wrap:wrap">${chip("primary", esc(a.graphSourceLabel))}${chip(anomalies.length ? "alert" : "ok", `${anomalies.length} anomalies`, true)}</div>
      </div>
      <div class="fraud-row-2" style="align-items:start">
        <div class="fraud-viz-card" id="unstr-graph"></div>
        <div>
          <h4 class="fs-label" style="margin-bottom:8px">Graph anomalies</h4>
          <div id="unstr-anomalies" style="display:flex;flex-direction:column;gap:9px;max-height:420px;overflow-y:auto" class="fs-scroll"></div>
        </div>
      </div>
    </div>`);

    const built = App.graphSVG(a.graph);
    graphCard.querySelector("#unstr-graph").innerHTML = built.svg + built.legend;
    graphCard.querySelector("#unstr-graph svg").addEventListener("click", (e) => {
      const g = e.target.closest("[data-node]");
      if (!g) return;
      const nd = built.byId[g.dataset.node];
      if (nd) {
        window.FS.openModal(esc(nd.label), `<div class="fs-finding__head">${chip("primary", esc(nd.type), true)}</div><p class="fs-finding__detail">${esc(nd.detail || "")}</p>`);
      }
    });

    const anomList = graphCard.querySelector("#unstr-anomalies");
    if (!anomalies.length) {
      anomList.innerHTML = `<div class="fs-empty" style="padding:16px"><span class="fs-empty__icon">✓</span><span class="fs-empty__title">No graph anomalies</span></div>`;
    } else {
      anomalies.forEach((an) => {
        const color = an.severity === "critical" ? App.SEV_COLORS.critical : App.SEV_COLORS[an.severity] || App.SEV_COLORS.info;
        const cardEl = App.el(`<div class="fs-alertcard" style="border-left-color:${color};cursor:default">
          <div class="fs-alertcard__top"><span class="fs-mono" style="font-size:.68rem;color:var(--fs-muted);text-transform:uppercase">${esc(an.kind)}</span>${sevBadge(an.severity)}</div>
          <p class="fs-alertcard__title" style="font-size:.82rem">${esc(an.title)}</p>
          <p class="fs-alertcard__plain">${esc(an.explanation)}</p>
          <div class="fs-alertcard__foot">${regChip(an.regulationRef)}</div>
        </div>`);
        anomList.appendChild(cardEl);
      });
    }
    frags.appendChild(graphCard);
    root.appendChild(frags);
  }

  function scanSkeleton() {
    return `<div class="fraud-grid-3">${Array.from({ length: 3 }).map(() => '<div class="fs-skeleton" style="height:120px"></div>').join("")}</div>`;
  }

  App.docScanResultsHTML = function (scan, docKindMap) {
    const sevColor = (sev) => App.SEV_COLORS[sev] || App.SEV_COLORS.info;
    const sentimentTone = { "evasive+urgent": "alert", urgent: "alert", evasive: "warn", normal: "" };
    const cards = scan.analyses.map((an) => {
      const cueCount = an.cues.length;
      const firstCues = an.cues.slice(0, 2).map((cue) =>
        `<div class="fs-doccard__cue"><span class="dot" style="background:${sevColor(cue.severity)}"></span><span class="fs-mono" style="font-size:.7rem">${esc(cue.cueType)}</span><span>${esc(cue.explanation.slice(0, 76))}${cue.explanation.length > 76 ? "…" : ""}</span></div>`
      ).join("");
      return `<div class="fs-doccard">
        <div class="fs-doccard__head">
          <span class="fs-doccard__icon" aria-hidden="true">${docKindIcon(docKindMap ? docKindMap[an.docId] : "")}</span>
          <span class="fs-doccard__title">${esc(an.docId)}</span>
          ${chip(sentimentTone[an.sentimentFlag] || "", esc(an.sentimentFlag || "normal"), true)}
        </div>
        <p class="fs-doccard__route">${esc(an.summary)}</p>
        ${cueCount ? firstCues + (cueCount > 2 ? `<p class="fs-message" style="margin-top:6px">+${cueCount - 2} more cue(s)</p>` : "") : `<p class="fs-message" style="margin-top:6px">Reads clean — no fraud cues.</p>`}
        <button type="button" class="fs-btn fs-btn--sm" style="margin-top:9px" data-doc-dialog="${esc(an.docId)}">Open document</button>
      </div>`;
    }).join("");
    return `<div class="fraud-grid-3" style="margin-top:10px">${cards}</div>`;
  };

  function docDialog(an) {
    const cues = an.cues.map((cue) => `
      <div class="fs-finding">
        <div class="fs-finding__head">${sevBadge(cue.severity)}${chip("", esc(cue.cueType), true)}${chip("info", `conf ${Math.round(cue.confidence * 100)}% · ${esc(cue.source)}`, true)}</div>
        <p class="fs-finding__detail">"${esc(cue.excerpt)}"</p>
        <p class="fs-finding__detail" style="margin-top:5px">${esc(cue.explanation)}</p>
        <div class="fs-finding__chips">${regChip(cue.regulationRef)}</div>
      </div>`).join("");
    window.FS.openModal(
      `Document scan — ${esc(an.docId)}`,
      `<div class="fs-finding__head">${chip(an.sentimentFlag === "normal" ? "ok" : an.sentimentFlag.includes("urgent") ? "alert" : "warn", esc(an.sentimentFlag || "normal"), true)}${chip("", `${an.cues.length} cues`, true)}</div>` +
      `<h4 class="fs-label" style="margin:12px 0 6px">Detected cues</h4>${cues || `<p class="fs-message">No fraud cues detected by the rule-based detector.</p>`}` +
      `<h4 class="fs-label" style="margin:12px 0 6px">Detector</h4><p class="fs-message">${esc(an.modelLabel)}</p>`
    );
  }

  /* --------------------------- Structured Pipeline ------------------------ */

  function explainNoise(p) {
    const amt = p.amount;
    if (amt >= 20000) return "severe outlier — far outside the ledger's normal amount clusters";
    if (p.isWeekend || p.hourOfDay >= 20) return "outside business hours — approved when oversight is thin";
    if (amt >= 9000 && amt < 10000) return "just under the $10,000 approval threshold";
    if (amt >= 12000) return "large-value payment isolated from all dense payment groups";
    return "isolated from all dense payment groups";
  }

  function renderStructured(root) {
    const a = App.state.analysis;
    if (!a) {
      root.appendChild(App.el(`<div class="fs-empty"><span class="fs-empty__icon">▦</span><span class="fs-empty__title">No analysis yet</span><p>DBSCAN clustering renders after a run.</p></div>`));
      return;
    }
    const s = App.state;
    const dbs = a.structured;
    const frags = document.createDocumentFragment();

    frags.appendChild(App.el(`<div class="fraud-grid-4">
      <div class="fs-kpi"><span class="fs-kpi__label">Neighbourhood ε (eps) <i class="fs-info-dot" data-tip="How close two payments must be in the amount/timing feature space to be considered neighbours.">i</i></span><b class="fs-kpi__value">${dbs.eps}</b></div>
      <div class="fs-kpi"><span class="fs-kpi__label">Minimum cluster size</span><b class="fs-kpi__value">${dbs.minPts}</b></div>
      <div class="fs-kpi"><span class="fs-kpi__label">Clusters discovered</span><b class="fs-kpi__value fs-kpi__value--primary">${(dbs.clusters || []).length}</b></div>
      <div class="fs-kpi" style="border-color:rgba(244,63,94,.35)"><span class="fs-kpi__label">Noise = anomalies</span><b class="fs-kpi__value fs-kpi__value--bad">${dbs.noiseCount}/${(dbs.points || []).length}</b><span class="fs-kpi__sub">payments fitting no cluster</span></div>
    </div>`));

    const row = App.el(`<div class="fraud-row-2" style="align-items:start">
      <div class="fs-card">
        <div class="fs-card__head"><div><h3 class="fs-card__title">Feature-space scatter</h3>
          <p class="fs-card__note">Each dot is one payment: horizontal = amount scale, vertical = timing risk. Red dashes mark the off-hours zone.</p></div>
          ${chip("primary", esc(a.graphSourceLabel))}</div>
        <div class="fraud-viz-card">${App.scatterSVG(dbs)}</div>
        ${plainBox("DBSCAN groups payments that sit close together in amount/timing space. Points with too few neighbours are labelled noise — statistically unusual, which deserves a look, but not proof of fraud.", "teal", "What is DBSCAN?")}
      </div>
      <div class="fs-card" style="border-color:rgba(244,63,94,.3)">
        <div class="fs-card__head"><h3 class="fs-card__title">Noise register — flagged payments</h3>${chip("alert", `${dbs.noiseCount} flagged`, true)}</div>
        ${plainBox("Every red point here becomes a medium-severity finding in the payment agent's list. Unusual ≠ fraudulent.", "rose")}
        <div id="structured-noise" class="fs-scroll" style="max-height:340px;overflow-y:auto"></div>
      </div>
    </div>`);

    const noiseWrap = row.querySelector("#structured-noise");
    const noisePoints = (dbs.points || []).filter((p) => p.isNoise);
    if (!noisePoints.length) {
      noiseWrap.innerHTML = `<div class="fs-empty" style="padding:16px"><span class="fs-empty__icon">✓</span><span class="fs-empty__title">No noise points</span><p>Every payment fit into a density cluster.</p></div>`;
    } else {
      noisePoints.forEach((p) => {
        const rowEl = App.el(`<button type="button" class="fraud-noise-row">
          <span class="fraud-noise-row__id">${esc(p.id)}</span>
          <span class="fraud-noise-row__meta"><b>${money(p.amount)}</b> · ${esc(p.vendorName)} · ${esc(p.date || "—")} · ${p.isWeekend ? "weekend" : "weekday"} @ ${p.hourOfDay}:00<br><span style="color:var(--fs-alert)">${explainNoise(p)}</span></span>
        </button>`);
        rowEl.addEventListener("click", () => {
          window.FS.openModal(
            `Density outlier — ${esc(p.id)}`,
            `<div class="fs-finding__head">${sevBadge("medium")}${chip("", esc(p.vendorName))}${chip("info", money(p.amount), true)}${chip("", esc(p.date || "—"), true)}</div>
             <p class="fs-finding__detail">${esc(explainNoise(p))}.</p>
             ${plainBox(`A payment to ${p.vendorName} for ${money(p.amount)} sits outside the normal clusters for this ledger. Unusual does not mean fraudulent — it means the amount/timing pattern deserves a closer look.`, "rose")}`
          );
        });
        noiseWrap.appendChild(rowEl);
      });
    }
    frags.appendChild(row);

    // cluster profiles
    const clusters = (dbs.clusters || []).map((c) => `
      <div style="display:flex;align-items:center;gap:9px;border-top:1px solid var(--fs-border);padding:8px 2px;font-size:.82rem">
        <span class="fraud-legend__dot" style="background:${App.CLUSTER_COLORS[c.clusterId % App.CLUSTER_COLORS.length]}"></span>
        <span style="flex:1">${esc(c.label)}</span>
        <span class="fs-mono" style="color:var(--fs-muted)">${c.size} pts · avg ${money(c.avgAmount)}</span>
      </div>`).join("");
    frags.appendChild(App.el(`<div class="fs-card" style="margin-top:14px"><h3 class="fs-card__title">Cluster profiles</h3><div style="margin-top:8px">${clusters || '<p class="fs-message">No clusters.</p>'}</div></div>`));

    root.appendChild(frags);
  }

  App.tabs = App.tabs || {};
  App.tabs.overview = renderOverview;
  App.tabs.claims = renderClaims;
  App.tabs.unstructured = renderUnstructured;
  App.tabs.structured = renderStructured;
})();
