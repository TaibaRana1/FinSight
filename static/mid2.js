(() => {
  const tabButtons = document.querySelectorAll("[data-mid2-tab]");
  const errorEl = document.getElementById("mid2-error");
  const readyEl = document.getElementById("mid2-ready");
  const demoNoteEl = document.getElementById("mid2-demo-note");
  const toastEl = document.getElementById("mid2-toast");
  const dropzone = document.getElementById("mid2-dropzone");
  const fileInput = document.getElementById("mid2-audit-file");
  const dropzoneFile = document.getElementById("mid2-dropzone-file");
  const auditStatus = document.getElementById("mid2-audit-status");
  const sampleSelect = document.getElementById("mid2-audit-sample");

  const rootEl = document.getElementById("mid2-root");
  const companySelect = document.getElementById("mid2-company-select");
  const periodSelect = document.getElementById("mid2-period-select");
  const generateBtn = document.getElementById("mid2-generate");
  const viewBtn = document.getElementById("mid2-view");
  const pickerStatus = document.getElementById("mid2-picker-status");
  const writerModeSelect = document.getElementById("mid2-writer-mode");
  const writerStatusEl = document.getElementById("mid2-writer-status");

  let selectedFile = null;
  let toastTimer = null;
  let auditBusy = false;
  let demoBusy = false;
  let generateBusy = false;
  let writerStatus = { llm_available: false, default_writer: "template" };
  // The company-year currently shown, and a token that discards stale responses when the
  // user switches company/year before an earlier request has finished.
  let active = { company: "", period: "" };
  let requestToken = 0;
  let registry = { companies: [] };

  const TAB_IDS = ["dashboard", "report", "claims", "evidence", "verification", "audit"];

  function escapeHtml(value) {
    return String(value ?? "").replace(/[&<>"']/g, (char) => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
    }[char]));
  }

  function statusClass(status) {
    const key = String(status || "").toLowerCase();
    if (key === "supported") return "supported";
    if (key === "contradicted") return "contradicted";
    return "unverifiable";
  }

  function setError(message) {
    errorEl.textContent = message || "";
    errorEl.hidden = !message;
  }

  function showToast(message) {
    if (!toastEl) return;
    toastEl.textContent = message;
    toastEl.classList.add("toast--show");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => toastEl.classList.remove("toast--show"), 3200);
  }

  function showEmptyState(message, missing, title) {
    // No outputs for this company-year: hide the workspace internals (so nothing from a
    // previously viewed company stays on screen) and explain what is missing.
    const empty = document.getElementById("mid2-empty");
    const filesHost = document.getElementById("mid2-empty-files");
    const body = document.getElementById("mid2-workspace-body");
    const header = document.getElementById("mid2-header");
    if (body) body.hidden = true;
    if (header) header.hidden = true;
    if (empty) empty.hidden = false;
    const titleEl = document.getElementById("mid2-empty-title");
    if (titleEl) titleEl.textContent = title || "Report not generated yet";
    const textEl = document.getElementById("mid2-empty-text");
    if (textEl && message) textEl.textContent = message;
    if (filesHost) {
      const names = Array.isArray(missing) ? missing : [];
      filesHost.innerHTML = names
        .map((name) => `<span class="mid2-empty__file">${escapeHtml(name)}</span>`).join("");
    }
  }

  function hideEmptyState() {
    const empty = document.getElementById("mid2-empty");
    const body = document.getElementById("mid2-workspace-body");
    if (empty) empty.hidden = true;
    if (body) body.hidden = false;
  }

  function populateCompany(data) {
    const co = data.company || {};
    const name = co.name || "Company";
    const ticker = co.ticker || "CO";
    const currency = co.currency || "";
    const basis = co.basis || "";
    const p1 = co.period || "";
    const p0 = co.prior_period || "";

    const eyebrow = document.getElementById("mid2-hero-eyebrow");
    if (eyebrow) {
      eyebrow.textContent = [name, p1, currency, basis].filter(Boolean).join(" · ") || "Company report";
    }
    const title = document.getElementById("mid2-workspace-title");
    if (title) title.textContent = `${name} (${ticker}) ${p1} — report & verification audit`;
    const kicker = document.getElementById("mid2-workspace-kicker");
    if (kicker) {
      kicker.textContent = co.legacy_reference
        ? "Curated reference report · retrieved from disk (read-only gold artefact)"
        : `Generated company report · Coverage tier ${co.tier ?? "—"} · Curated financial observations`;
    }
    const badge = document.getElementById("mid2-mode-badge");
    if (badge) badge.textContent = co.legacy_reference ? "Reference report" : "Company report";
    const dossier = document.getElementById("mid2-dossier-link");
    if (dossier) dossier.href = `/dossier?company=${encodeURIComponent(ticker)}&period=${encodeURIComponent(p1)}`;
    const demoCo = document.getElementById("mid2-demo-company");
    if (demoCo) demoCo.textContent = `· ${ticker} ${p1}`;
    const tickerEl = document.getElementById("mid2-company-ticker");
    if (tickerEl) tickerEl.textContent = ticker;
    const nameEl = document.getElementById("mid2-company-name");
    if (nameEl) nameEl.textContent = name;
    const metaEl = document.getElementById("mid2-company-meta");
    if (metaEl) {
      metaEl.textContent = [currency, basis, co.comparison].filter(Boolean).join(" · ") || "—";
    }
    // Entity hint dropdown follows the loaded evidence store — never hardcoded,
    // so the audit tool adapts to whatever company the pipeline outputs describe.
    const entitySelect = document.getElementById("mid2-audit-entity");
    if (entitySelect && ticker && ticker !== "CO") {
      entitySelect.innerHTML = "";
      const auto = document.createElement("option");
      auto.value = "";
      auto.textContent = "Auto-detect";
      const loaded = document.createElement("option");
      loaded.value = ticker;
      loaded.textContent = `${ticker} — loaded evidence store`;
      entitySelect.append(auto, loaded);
    }
    const headlineTitle = document.getElementById("mid2-headline-title");
    if (headlineTitle) headlineTitle.textContent = `${p1 || "Current-year"} headline metrics`;
    const headlineNote = document.getElementById("mid2-headline-note");
    if (headlineNote) {
      headlineNote.textContent = `Computed in Python from ${name}'s annual statements (read-only verification outputs).`;
    }
    const dualTitle = document.getElementById("mid2-dual-title");
    if (dualTitle) {
      dualTitle.textContent = p0
        ? `${p0} ratios — original vs restated`
        : "Prior-year ratios — not available (single-year report)";
    }
    return { name, ticker, p0, p1 };
  }

  const PROVENANCE = ["reported", "derived", "missing", "inconsistent"];

  function provBadge(value) {
    const key = PROVENANCE.includes(value) ? value : "missing";
    return `<span class="mid2-prov mid2-prov--${key}">${escapeHtml(key)}</span>`;
  }

  function pdfLink(url, page) {
    if (!url) return escapeHtml(page ?? "—");
    return `<a href="${escapeHtml(url)}" target="_blank" rel="noopener noreferrer">p.${escapeHtml(page ?? "?")}</a>`;
  }

  function renderHeader(data) {
    const header = document.getElementById("mid2-header");
    if (!header) return;
    const co = data.company || {};
    const h = data.header || {};
    const cov = h.evidence_coverage || {};
    const set = (id, text) => {
      const el = document.getElementById(id);
      if (el) el.textContent = text ?? "—";
    };
    set("mid2-h-company", `${co.name || "—"} (${co.ticker || "—"})${co.sector ? ` · ${co.sector}` : ""}`);
    set("mid2-h-period", co.period);
    set("mid2-h-period-end", co.period_end ? `Year ended ${co.period_end} · ${co.basis || ""}`.trim() : co.basis);
    set("mid2-h-comparison", co.prior_period ? co.comparison : `${co.period} only — no comparative year`);
    set("mid2-h-source", co.data_source);
    set("mid2-h-tier", describeDimensions(co, h.temporal_verification));
    set("mid2-h-verification", h.verification_status);
    set("mid2-h-genmode", (data.report || {}).generation_mode_label || "—");
    set("mid2-h-coverage", cov.slots
      ? `${cov.coverage_pct}% (${cov.available}/${cov.slots} required figures: ${cov.direct_coverage_pct ?? "—"}% reported directly, ${cov.derived_coverage_pct ?? 0}% derived${h.pdf_text_checked ? `; figure digits found on cited page for ${Math.round((h.pdf_text_match_rate ?? 0) * 100)}% of ${h.pdf_text_checked}` : ""})`
      : "—");
    set("mid2-h-derived", (h.derived_fields || []).length ? h.derived_fields.join(", ") : "None");
    const gaps = [...(h.missing_fields || []), ...(h.inconsistent_fields || []).map((f) => `${f} (inconsistent)`)];
    set("mid2-h-missing", gaps.length ? gaps.join(", ") : "None");
    const notes = document.getElementById("mid2-h-notes");
    if (notes) {
      const skipped = (data.trust || {}).checks_not_performed || [];
      notes.hidden = !skipped.length;
      notes.className = "message message--warn";
      notes.textContent = skipped.length ? `Checks not performed: ${skipped.join("; ")}.` : "";
    }
    header.hidden = false;
  }

  const LABEL = {
    complete_reported: "complete (all reported)",
    complete_with_derived: "complete (with derived figures)",
    partial: "partial",
    insufficient: "insufficient",
    two_period: "two periods in report",
    single_period: "single period (no comparative year)",
  };

  function describeDimensions(co, temporal) {
    const parts = [co.legacy_reference ? `Reference (curated), Tier ${co.tier ?? "—"}` : `Tier ${co.tier ?? "—"}`];
    if (co.completeness) parts.push(LABEL[co.completeness] || co.completeness);
    if (co.history) parts.push(LABEL[co.history] || co.history);
    if (temporal) {
      parts.push(temporal.available
        ? `temporal checks: yes${temporal.independent_prior_filing ? " (independent prior filing)" : " (comparative column only)"}`
        : "temporal checks: not available");
    }
    if (co.eligible_report_years) parts.push(`${co.eligible_report_years} eligible report-year(s)`);
    return parts.join(" · ");
  }

  function renderLevels(data) {
    const box = document.getElementById("mid2-levels");
    const lv = data.verification_levels;
    if (!box || !lv) return;
    const src = lv.source || {};
    const calc = lv.calculation || {};
    const claims = lv.claims || {};
    const fmt = (obj) => Object.entries(obj || {}).map(([k, v]) => `${k} ${v}`).join(", ") || "—";
    const modes = Object.entries(claims.modes || {}).map(([mode, c]) =>
      `<li><strong>${escapeHtml(mode)}</strong>: ${c.supported}/${c.claims} supported — ${escapeHtml((claims.mode_descriptions || {})[mode] || "")}</li>`).join("");
    const gen = claims.generation_closed_loop || {};
    box.innerHTML = `
      <div class="mid2-level"><h3>1. Source verification</h3>
        <p>${src.figures ?? 0} reported input figures · page-match grades: ${escapeHtml(fmt(src.grades))} · unit stated on page and consistent: ${src.unit_declared_and_consistent ?? 0}, conflicts: ${src.unit_conflicts ?? 0}</p>
        <p class="mid2-demo__note">${escapeHtml(src.note || "")}</p></div>
      <div class="mid2-level"><h3>2. Calculation verification</h3>
        <p>Ratios recomputed from the cleaned figures and compared with stored metrics: ${escapeHtml(fmt(calc.counts))}</p>
        <p class="mid2-demo__note">Checks the arithmetic only; whether the inputs are right is source verification. "not_computable" means an input is missing, so no ratio was produced or checked.</p></div>
      <div class="mid2-level"><h3>3. Claim verification</h3>
        <ul>${modes}</ul>
        <p class="mid2-demo__note">Generation closed loop: ${gen.supported ?? 0}/${gen.claims ?? 0} supported — ${escapeHtml(gen.description || "")}</p></div>`;
  }

  function renderTrust(data) {
    renderLevels(data);
    const t = data.trust || {};
    const pct = (v) => (v == null ? "—" : `${v}%`);
    const set = (id, text) => {
      const el = document.getElementById(id);
      if (el) el.textContent = text;
    };
    set("mid2-trust-adjusted", pct(t.trust_score));
    set("mid2-trust-support", pct(t.claim_support_pct));
    set("mid2-trust-pdf", pct(t.independent_pdf_pct));
    set("mid2-trust-limited", pct(t.limited_independence_pct));
    set("mid2-trust-unverifiable", pct(t.unverifiable_pct));
    set("mid2-trust-contradicted", pct(t.pdf_contradicted_pct != null ? t.pdf_contradicted_pct : t.contradicted_pct));
    set("mid2-trust-mixed", pct(t.mixed_contradicted_pct));
    const pv = data.pdf_verification;
    const when = pv && pv.checked_at ? new Date(pv.checked_at).toLocaleString() : null;
    set("mid2-pdf-check-note", !pv
      ? "No independent PDF check is recorded for this report (generated before PDF verification existed). Regenerate it to run one."
      : pv.check_mode === "live"
        ? `Original PDF page(s) re-read live just now (${when}).`
        : `Original PDF page(s) were re-read when this report was generated (${when}). These are stored results, not a live re-check.`);
    set("mid2-trust-coverage", pct(t.evidence_coverage_pct));
    set("mid2-trust-direct", pct(t.direct_evidence_coverage_pct));
    set("mid2-trust-label", t.status_label || "—");
    set("mid2-trust-headline", t.headline || "");
    set("mid2-trust-calc", t.calculation ? `Trust Score = ${t.calculation}` : "");
    set("mid2-trust-independence", t.independence_label || "—");
    set("mid2-trust-caveat", t.same_source_caveat || "");
    set("mid2-trust-derived", String(t.derived_inputs ?? 0));
    set("mid2-trust-method", t.methodology || "");
    const list = document.getElementById("mid2-trust-skipped");
    if (list) {
      const missing = t.missing_or_withheld_figures
        ? [`${t.missing_or_withheld_figures} required figure(s) missing or withheld (not verifiable)`] : [];
      const unresolved = (t.unresolved_claims || []).map((c) =>
        `Claim ${c.claim_id || ""} (${c.metric || ""} ${c.period || ""}): ${c.status}${c.reason ? ` — ${c.reason}` : ""}`);
      list.innerHTML = [...(t.checks_not_performed || []).map((x) => `Check not performed: ${x}`), ...missing, ...unresolved]
        .map((item) => `<li>${escapeHtml(item)}</li>`).join("");
    }
  }

  const GRADE_SHORT = {
    strong: "Strong",
    moderate: "Moderate",
    weak: "Weak",
    none: "Not found",
    manually_curated: "Manually curated (not machine-audited)",
    not_applicable: "Derived",
    unchecked: "Not checked",
  };

  function evidenceCell(row) {
    const grade = row.evidence_grade || "unchecked";
    const label = GRADE_SHORT[grade] || grade;
    let unit = "";
    if (row.unit_confirmed === true) unit = `<br><small>Unit confirmed on page (${escapeHtml(row.declared_unit)})</small>`;
    else if (row.unit_confirmed === false) unit = `<br><small>Unit conflict</small>`;
    else if (row.unit_status === "absolute_no_scale_declared") unit = `<br><small>Unit not machine-confirmed: full rupees, no thousand/million scale declared on page</small>`;
    else if (row.unit_status === "not_detected") unit = `<br><small>Unit not confirmed: no unit declaration detected on page</small>`;
    return `<span class="mid2-grade mid2-grade--${escapeHtml(grade)}" title="${escapeHtml(row.evidence_grade_text || "")}">${escapeHtml(label)}</span>${unit}`;
  }

  const MODE_LABEL = {
    independent_pdf: "Confirmed by PDF re-read (primary source)",
    unverifiable: "Unverifiable",
    mixed_evidence: "Contradicted using mixed evidence (PDF + curated financials)",
    independent: "Prior-year filing cross-check (curated financials; PDF not re-read)",
    limited_independence: "Limited independence (same-source check)",
    generation: "Generation closed loop (circular)",
  };
  const modeText = (m) => MODE_LABEL[m] || m || "—";

  function renderDataQuality(data) {
    const body = document.getElementById("mid2-data-quality");
    if (!body) return;
    const rows = data.data_quality || [];
    body.innerHTML = rows.map((row) => `
      <tr>
        <td>${escapeHtml(row.period)}</td>
        <td>${escapeHtml(row.metric)}${row.required ? "" : " <small>(optional)</small>"}</td>
        <td>${escapeHtml(row.value_display)}</td>
        <td>${provBadge(row.provenance)}</td>
        <td>${escapeHtml(row.reason || "—")}</td>
        <td>${escapeHtml(row.label_in_source || "—")}</td>
        <td>${pdfLink(row.pdf_url, row.pdf_page)}</td>
        <td>${evidenceCell(row)}</td>
        <td>${escapeHtml(row.observation_id || "—")}</td>
      </tr>
    `).join("") || `<tr><td colspan="9">No data-quality rows.</td></tr>`;
    const title = document.getElementById("mid2-dq-title");
    if (title) title.textContent = `Data quality & provenance (${rows.length} figures)`;
  }

  function renderExtended(data) {
    const body = document.getElementById("mid2-extended");
    if (!body) return;
    const rows = (data.extended_metrics || []).map((row) => `
      <tr>
        <td>${escapeHtml(row.period)}</td>
        <td>${escapeHtml(row.metric)}</td>
        <td>${row.available ? escapeHtml(row.value_display) : "Unavailable"}</td>
        <td>${escapeHtml(row.formula || "—")}</td>
        <td>${escapeHtml(row.reason || (row.derived_inputs?.length ? `Uses derived ${row.derived_inputs.join(", ")}` : "—"))}</td>
      </tr>`);
    const shown = new Set((data.extended_metrics || []).map((row) => `${row.period}|${row.metric}`));
    const unavailable = (data.metrics_unavailable || [])
      .filter((row) => !shown.has(`${row.period}|${row.metric}`))
      .map((row) => `
      <tr>
        <td>${escapeHtml(row.period || "—")}</td>
        <td>${escapeHtml(row.metric || "—")}</td>
        <td>Unavailable</td>
        <td>—</td>
        <td>${escapeHtml(row.reason || "Input missing")}</td>
      </tr>`);
    body.innerHTML = rows.concat(unavailable).join("") || `<tr><td colspan="5">No extended ratios.</td></tr>`;
  }

  function setTab(tab) {
    tabButtons.forEach((btn) => {
      btn.classList.toggle("mid2-tabs__btn--active", btn.dataset.mid2Tab === tab);
    });
    TAB_IDS.forEach((id) => {
      const panel = document.getElementById(`mid2-tab-${id}`);
      if (panel) panel.hidden = id !== tab;
    });
  }

  function setDemoBusy(busy) {
    demoBusy = busy;
    ["mid2-inject-numeric", "mid2-inject-temporal", "mid2-demo-reset"].forEach((id) => {
      const el = document.getElementById(id);
      if (el) el.disabled = busy;
    });
  }

  function setAuditBusy(busy) {
    auditBusy = busy;
    ["mid2-audit-run", "mid2-audit-sample-run", "mid2-audit-demo"].forEach((id) => {
      const el = document.getElementById(id);
      if (el) el.disabled = busy;
    });
  }

  function renderDashboard(data, ids) {
    const summary = data.summary || {};
    const gen = data.generation_summary || {};
    document.getElementById("mid2-trust").textContent =
      summary.trust_score == null ? "—" : `${summary.trust_score}%`;
    document.getElementById("mid2-supported").textContent = summary.supported ?? 0;
    document.getElementById("mid2-contradicted").textContent = summary.contradicted ?? 0;
    document.getElementById("mid2-unverifiable").textContent = summary.unverifiable ?? 0;

    const genTrust = document.getElementById("mid2-gen-trust");
    if (genTrust) {
      genTrust.textContent = gen.trust_score == null ? "—" : `${gen.trust_score}%`;
      document.getElementById("mid2-gen-supported").textContent = gen.supported ?? 0;
      document.getElementById("mid2-gen-contradicted").textContent = gen.contradicted ?? 0;
      document.getElementById("mid2-gen-unverifiable").textContent = gen.unverifiable ?? 0;
    }

    const regime = document.getElementById("mid2-regime-note");
    if (regime) {
      const generatedAt = data.reference_meta?.generated_at;
      const formula =
        "Trust = supported ÷ total × 100 (claim support rate — not the POC weighted-deduction score).";
      const base = data.independent_verification_available
        ? "Dashboard KPIs use the reference store: prior-year claims are checked against a different filing (independent), current-year claims against the same annual report (limited independence). Generation closed-loop scores (circular) are shown separately."
        : "Reference verification artifact missing — showing generation closed-loop results only (circular, not independent).";
      regime.textContent = generatedAt
        ? `${base} ${formula} Reference store generated_at: ${generatedAt}.`
        : `${base} ${formula}`;
    }

    const headline = data.headline || {};
    const specs = [
      { key: "RevenueGrowth", label: "Revenue growth", suffix: "%" },
      { key: "GrossProfitMargin", label: "Gross margin", suffix: "%" },
      { key: "NetProfitMargin", label: "Net margin", suffix: "%" },
      { key: "DebtToEquity", label: "Debt-to-equity", suffix: "x" },
      { key: "CurrentRatio", label: "Current ratio", suffix: "x" },
    ];
    document.getElementById("mid2-headline-grid").innerHTML = specs.map((spec) => {
      const raw = headline[spec.key];
      const value = raw == null ? "Unavailable" : `${raw}${spec.suffix}`;
      return `
        <article class="mid1-metric">
          <span class="mid1-metric__label">${escapeHtml(spec.label)}</span>
          <strong class="mid1-metric__value">${escapeHtml(value)}</strong>
          <span class="mid1-metric__id">${escapeHtml(ids.ticker)}-${escapeHtml(ids.p1 || "FY")}-${escapeHtml(spec.key)}</span>
        </article>
      `;
    }).join("");

    const dual = data.dual_basis_fy2024 || {};
    const dualGrid = document.getElementById("mid2-dual-basis-grid");
    if (dualGrid) {
      const ratioSpecs = [
        { key: "GrossProfitMargin", label: "Gross margin", suffix: "%" },
        { key: "DebtToEquity", label: "Debt-to-equity", suffix: "x" },
        { key: "CurrentRatio", label: "Current ratio", suffix: "x" },
      ];
      dualGrid.innerHTML = ratioSpecs.flatMap((spec) => {
        return ["original", "restated"].map((basis) => {
          const raw = dual[basis]?.[spec.key]?.rounded;
          const value = raw == null ? "—" : `${raw}${spec.suffix}`;
          return `
            <article class="mid1-metric">
              <span class="mid1-metric__label">${escapeHtml(spec.label)} (${escapeHtml(basis)})</span>
              <strong class="mid1-metric__value">${escapeHtml(value)}</strong>
              <span class="mid1-metric__id">${escapeHtml(ids.p0 || "Prior year")} · ${escapeHtml(basis)}</span>
            </article>
          `;
        });
      }).join("");
    }

    const restEl = document.getElementById("mid2-restatement");
    if (restEl) {
      const rows = data.restatement_diffs || [];
      restEl.innerHTML = rows.map((row) => `
        <tr>
          <td>${escapeHtml(row.period)}</td>
          <td>${escapeHtml(row.metric)}</td>
          <td>${escapeHtml(row.generation_restated)}</td>
          <td>${escapeHtml(row.reference_original)}</td>
          <td>${escapeHtml(row.delta)}</td>
          <td>${escapeHtml(row.status)}</td>
        </tr>
      `).join("") || `<tr><td colspan="6">No restatement differences loaded.</td></tr>`;
      const restTitle = document.getElementById("mid2-restatement-title");
      if (restTitle) restTitle.textContent = `Restatement differences (${rows.length})`;
    }

    document.getElementById("mid2-paths").textContent = JSON.stringify(data.paths || {}, null, 2);
  }

  function renderReport(data) {
    const report = data.report || {};
    document.getElementById("mid2-report-meta").textContent =
      `${report.generation_mode_label || "Generation mode: unknown"} · internal mode ${report.generation_mode || "template"} · ${report.filename || "report.txt"}`
      + (report.mode_note ? ` · ${report.mode_note}` : "");
    document.getElementById("mid2-report-html").innerHTML =
      report.html || "<p class='message'>No report loaded.</p>";
    document.getElementById("mid2-report-raw").textContent = report.text || "";
  }

  function renderClaims(data) {
    document.getElementById("mid2-claims").innerHTML = (data.claims || []).map((row) => `
      <tr>
        <td>${escapeHtml(row.claim_id)}</td>
        <td>${escapeHtml(row.metric)}</td>
        <td>${escapeHtml(row.claimed_display)}</td>
        <td>${escapeHtml(row.period)}</td>
        <td>${escapeHtml(row.value_basis || "—")}</td>
        <td>${escapeHtml(row.source_filing || "—")}</td>
        <td>${escapeHtml(row.comparison_period)}</td>
        <td>${escapeHtml(row.evidence_id)}</td>
        <td class="verdict--${statusClass(row.status)}">${escapeHtml(row.status)}</td>
        <td>${escapeHtml(row.independence_label || modeText(row.verification_mode))}</td>
      </tr>
    `).join("");
  }

  function renderEvidence(data) {
    document.getElementById("mid2-evidence").innerHTML = (data.evidence || []).map((row) => {
      const extra = row.formula
        ? `${row.formula}${row.inputs?.length ? ` · ${row.inputs.join(", ")}` : ""}`
        : "—";
      return `
        <tr>
          <td>${escapeHtml(row.kind)}</td>
          <td>${escapeHtml(row.evidence_id)}</td>
          <td>${escapeHtml(row.metric)}</td>
          <td>${escapeHtml(row.period)}</td>
          <td>${escapeHtml(row.value_display)}</td>
          <td>${escapeHtml(row.source)}</td>
          <td>${pdfLink(row.pdf_url, row.pdf_page)}</td>
          <td>${row.kind === "source_fact" ? provBadge(row.provenance) : "—"}</td>
          <td>${escapeHtml(extra)}</td>
        </tr>
      `;
    }).join("");
  }

  function inputSourcesHtml(row) {
    const srcs = row.input_sources || [];
    if (srcs.length < 2 && row.evidence_basis !== "mixed") return "";
    const fmt = (v) => (v == null ? "—" : Number(v).toLocaleString());
    return `<br><small>Inputs: ${srcs.map((s) => `${escapeHtml(`${s.period} ${s.metric}`)} = ${escapeHtml(fmt(s.value_used_pkr))} from ${escapeHtml(s.source_label)} (${escapeHtml(String(s.status || "").replaceAll("_", " "))})`).join("; ")}</small>`;
  }

  function verificationRowHtml(row) {
    return `
      <tr>
        <td>${escapeHtml(row.claim_id)}</td>
        <td>${escapeHtml(row.metric)}</td>
        <td>${escapeHtml(row.period)}</td>
        <td>${escapeHtml(row.value_basis || "—")}</td>
        <td>${escapeHtml(row.claimed_display)}</td>
        <td>${escapeHtml(row.verified_display)}</td>
        <td>${escapeHtml(row.pdf_value_display || "—")}${row.mixed_value_display ? `<br><small>mixed (PDF + curated financials): ${escapeHtml(row.mixed_value_display)}</small>` : ""}</td>
        <td class="verdict--${statusClass(row.status)}">${escapeHtml(row.status)}</td>
        <td>${escapeHtml(row.independence_label || modeText(row.verification_mode))}</td>
        <td>${(row.pdf_sources || []).length
          ? row.pdf_sources.map((s) => `${escapeHtml(s.file)} ${pdfLink(s.url, s.page)}`).join("<br>")
          : escapeHtml(row.source || "—")}</td>
        <td>${row.temporal_ok ? "Yes" : "No"}</td>
        <td>${escapeHtml((row.evidence_ids || []).join(", "))}</td>
        <td>${escapeHtml(row.pdf_explanation ? `PDF: ${row.pdf_explanation}` : row.reason)}${row.extraction_error_detected ? "<br><strong>Extraction error detected: curated value differs from the PDF.</strong>" : ""}${inputSourcesHtml(row)}</td>
      </tr>
    `;
  }

  function renderVerification(data) {
    document.getElementById("mid2-verification").innerHTML =
      (data.verification || []).map(verificationRowHtml).join("");
    const genBody = document.getElementById("mid2-generation-verification");
    if (genBody) {
      genBody.innerHTML =
        (data.generation_verification || []).map(verificationRowHtml).join("") ||
        `<tr><td colspan="13">No generation verification rows.</td></tr>`;
    }
    const unresolved = document.getElementById("mid2-unresolved");
    if (unresolved) {
      unresolved.innerHTML = (data.unresolved || []).map((row) => `
        <tr>
          <td>${escapeHtml(row.claim_id)}</td>
          <td>${escapeHtml(row.metric)}</td>
          <td>${escapeHtml(row.period)}</td>
          <td>${escapeHtml(row.value_basis || "—")}</td>
          <td class="verdict--${statusClass(row.status)}">${escapeHtml(row.status)}</td>
          <td>${escapeHtml(modeText(row.verification_mode))}</td>
          <td>${escapeHtml(row.reason)}</td>
        </tr>
      `).join("") || `<tr><td colspan="7">None — no contradicted or unverifiable rows.</td></tr>`;
    }
  }

  function renderDemoNote(data) {
    if (!demoNoteEl) return;
    if (data.demo_note) {
      demoNoteEl.hidden = false;
      demoNoteEl.textContent = data.demo_note;
      demoNoteEl.className = "message message--warn";
    } else {
      demoNoteEl.hidden = true;
      demoNoteEl.textContent = "";
    }
  }

  const EXTERNAL_CLASS = {
    "Verified": "verified",
    "Mismatch": "mismatch",
    "Unavailable": "unavailable",
    "Period Mismatch": "period",
    "Insufficient Evidence": "insufficient",
    "Basis Mismatch": "basis",
    "Restated": "restated",
  };

  function externalChip(status) {
    const key = EXTERNAL_CLASS[status] || "unavailable";
    return `<span class="mid2-ext mid2-ext--${key}">${escapeHtml(status || "Unavailable")}</span>`;
  }

  function fmtMissing(value) {
    return value == null || value === "" ? "—" : String(value);
  }

  function independentEvidenceHtml(row) {
    const comps = (row.comparisons || []).filter((c) => c.independent_value != null || c.record);
    if (!comps.length && !row.independent_evidence_id) return "—";
    const parts = comps.map((c) => {
      const rec = c.record || {};
      const url = rec.url || "";
      const label = c.provider_id === "psx_dps" ? "PSX Financials" : (rec.document_id || c.provider || "Source");
      const link = url
        ? `<a href="${escapeHtml(url)}${c.provider_id === "psx_dps" ? "#financials" : ""}" target="_blank" rel="noopener noreferrer">${escapeHtml(label)}</a>`
        : escapeHtml(label);
      const eid = rec.evidence_id || c.independent_evidence_id || "";
      return `<div><code>${escapeHtml(eid || "—")}</code><br>${link}` +
        `<br><small>${escapeHtml(c.status || "")}` +
        (rec.retrieved_at ? ` · retrieved ${escapeHtml(rec.retrieved_at)}` : "") +
        (rec.basis ? ` · ${escapeHtml(rec.basis)}` : "") +
        `</small></div>`;
    });
    if (!parts.length && row.independent_evidence_id) {
      return `<code>${escapeHtml(row.independent_evidence_id)}</code>`;
    }
    return parts.join("");
  }

  function providerChips(row) {
    const comps = row.comparisons || [];
    if (!comps.length) return "—";
    return `<div class="mid2-ext-provider-chips">${comps.map((c) =>
      `${externalChip(c.status)} <small>${escapeHtml(c.provider_id || "")}</small>`
    ).join(" ")}</div>`;
  }

  function renderProviderCards(providers) {
    const host = document.getElementById("mid2-external-providers");
    if (!host) return;
    if (!providers || !providers.length) {
      host.innerHTML = "<p class=\"mid2-demo__note\">No independent providers loaded for this company.</p>";
      return;
    }
    host.innerHTML = providers.map((p) => {
      const avail = p.available
        ? `Available · ${(p.years || []).join(", ") || "years unknown"}`
        : `Unavailable${p.reason ? `: ${p.reason}` : ""}`;
      const when = p.retrieved_at ? new Date(p.retrieved_at).toLocaleString() : null;
      return `<article class="mid2-ext-provider">` +
        `<h4>${escapeHtml(p.name || p.provider_id || "Provider")}</h4>` +
        `<p><strong>${escapeHtml(p.independence_label || p.independence_class || "")}</strong>` +
        ` · ${escapeHtml(p.publisher || "")}</p>` +
        `<p>${escapeHtml(avail)}` +
        (when ? ` · snapshot ${escapeHtml(when)}` : "") +
        (p.content_sha256 ? ` · SHA-256 ${escapeHtml(String(p.content_sha256).slice(0, 12))}…` : "") +
        `</p>` +
        `<p>Basis: ${escapeHtml(p.basis_policy || "—")}. Currency: ${escapeHtml(p.currency_policy || "—")}.</p>` +
        (p.website
          ? `<p><a href="${escapeHtml(p.website)}" target="_blank" rel="noopener noreferrer">${escapeHtml(p.website)}</a></p>`
          : "") +
        `</article>`;
    }).join("");
  }

  function renderCoverageCards(ext, trust) {
    const host = document.getElementById("mid2-external-coverage");
    if (!host) return;
    const counts = ((ext.coverage || {}).report || {}).counts || (ext.summary || {}).counts || {};
    const eff = (trust || {}).external_source || {};
    const cards = [
      ["Report figures", fmtMissing(eff.figures ?? (ext.summary || {}).figures_checked)],
      ["Compared (verified + mismatch + restated)", fmtMissing(eff.compared)],
      ["Verified", fmtMissing(counts.Verified ?? eff.verified)],
      ["Mismatch", fmtMissing(counts.Mismatch ?? eff.mismatched)],
      ["Restated", fmtMissing(counts.Restated ?? eff.restated)],
      ["Basis mismatch", fmtMissing(counts["Basis Mismatch"] ?? eff.basis_mismatch)],
      ["Period mismatch", fmtMissing(counts["Period Mismatch"] ?? eff.period_mismatch)],
      ["Insufficient evidence", fmtMissing(counts["Insufficient Evidence"] ?? eff.insufficient)],
      ["Unavailable", fmtMissing(counts.Unavailable ?? eff.unavailable)],
    ];
    host.innerHTML = cards.map(([label, value]) =>
      `<div class="mid2-ext-cov-card"><strong>${escapeHtml(value)}</strong><span>${escapeHtml(label)}</span></div>`
    ).join("");
  }

  function renderExternal(data) {
    const body = document.getElementById("mid2-external");
    if (!body) return;
    const ext = data.external_verification || {};
    const src = ext.source || {};
    const providers = ext.providers || [];
    const set = (id, html) => {
      const el = document.getElementById(id);
      if (el) el.innerHTML = html;
    };
    const names = providers.length
      ? providers.map((p) => p.name || p.provider_id).filter(Boolean).join("; ")
      : (src.source_name || "none");
    set("mid2-external-source", escapeHtml(names));
    const t = data.trust || {};
    const eff = t.external_source || {};
    let meta;
    if (!src.available && !providers.some((p) => p.available)) {
      meta = src.error
        ? `Unavailable: ${src.error}`
        : "Unavailable: no snapshot of an independent source is stored for this company.";
    } else {
      meta = `Method ${ext.method || "multi_source_v2"}; stored snapshots only (not a live check). ` +
        `Report basis: ${ext.report_basis || data.company?.basis || "—"}. ` +
        `Trust ${t.trust_score_before_external ?? "—"}% before this layer → ${t.trust_score ?? "—"}% after ` +
        `(factor ${eff.factor ?? 1}` +
        (eff.mismatched_unexplained ? `; ${eff.mismatched_unexplained} unexplained mismatch(es)` : "") +
        `).` +
        ((eff.affecting_score || []).length
          ? ` Lowered by: ${(eff.affecting_score || []).map((r) => `${r.metric} ${r.fiscal_year} (${r.basis})`).join(", ")}.`
          : " No figure lowered the score.") +
        ((eff.explained_mismatches || []).length
          ? ` Explained, not penalised: ${(eff.explained_mismatches || []).map((r) => `${r.metric} ${r.fiscal_year} (${r.why})`).join("; ")}.`
          : "");
    }
    set("mid2-external-meta", escapeHtml(meta));
    renderProviderCards(providers);
    renderCoverageCards(ext, t);
    const counts = (ext.summary || {}).counts || {};
    set("mid2-external-counts", Object.keys(EXTERNAL_CLASS)
      .map((s) => `<li>${externalChip(s)} ${escapeHtml(fmtMissing(counts[s] ?? 0))}</li>`).join(""));

    const rows = ext.results || [];
    body.innerHTML = rows.length ? rows.map((r) => {
      const prim = r.primary_source || {};
      const original = r.primary_pdf_url
        ? `<code>${escapeHtml(r.original_evidence_id || "")}</code><br><a href="${escapeHtml(r.primary_pdf_url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(r.primary_pdf_file || "PDF")} p.${escapeHtml(prim.page ?? "?")}</a>`
        : `<code>${escapeHtml(r.original_evidence_id || "—")}</code>`;
      const scope = r.scope === "supplementary"
        ? `<br><small>${escapeHtml(prim.basis || r.basis || "")} figure (not used in this report)</small>` : "";
      const basis = r.basis || prim.basis || "—";
      const claim = r.claim_class_label
        ? `<br><small>${escapeHtml(r.claim_class_label)}</small>` : "";
      const comparability = r.comparability
        ? `<br><small>comparability: ${escapeHtml(r.comparability)}</small>` : "";
      return `<tr class="${r.scope === "supplementary" ? "mid2-ext-row--supp" : ""}">` +
        `<td>${escapeHtml(r.metric || "")}${scope}${comparability}</td>` +
        `<td>${escapeHtml(r.fiscal_year || "")}${r.period_end ? `<br><small>${escapeHtml(r.period_end)}</small>` : ""}</td>` +
        `<td>${escapeHtml(basis)}</td>` +
        `<td>${escapeHtml(r.primary_value_display || "—")}</td>` +
        `<td>${escapeHtml(r.independent_value_display || "—")}</td>` +
        `<td>${escapeHtml(r.difference_display || "—")}</td>` +
        `<td>${escapeHtml(r.pct_difference_display || "—")}</td>` +
        `<td>${externalChip(r.status)}${claim}</td>` +
        `<td>${providerChips(r)}</td>` +
        `<td>${original}</td>` +
        `<td>${independentEvidenceHtml(r)}</td>` +
        `<td>${escapeHtml(r.explanation || "")}</td></tr>`;
    }).join("") : `<tr><td colspan="12">No report figure can be compared with an independent source.</td></tr>`;

    const ratiosBody = document.getElementById("mid2-external-ratios");
    if (ratiosBody) {
      const ratios = ext.ratios || [];
      ratiosBody.innerHTML = ratios.length ? ratios.map((r) => {
        const names = r.inputs || [];
        const statuses = r.input_statuses || [];
        const inputs = names.map((name, i) =>
          `${escapeHtml(typeof name === "string" ? name : (name.metric || ""))}` +
          (statuses[i] ? `: ${externalChip(statuses[i])}` : "")
        ).join("<br>") || "—";
        const independentlyVerified = (r.classification || "").startsWith("Calculated from independently verified");
        const statusLabel = r.status || (independentlyVerified ? "Verified" : null);
        const statusHtml = statusLabel && EXTERNAL_CLASS[statusLabel]
          ? externalChip(statusLabel)
          : `<span class="mid2-ext mid2-ext--unavailable">${escapeHtml(r.classification || "Unavailable")}</span>`;
        const value = r.primary_value_display || r.value_display
          || (r.primary_value == null && r.value == null ? "—" : String(r.primary_value ?? r.value));
        return `<tr><td>${escapeHtml(r.metric || r.ratio || "")}</td>` +
          `<td>${escapeHtml(r.fiscal_year || r.period || "")}</td>` +
          `<td>${escapeHtml(r.basis || "—")}</td>` +
          `<td>${escapeHtml(value)}</td>` +
          `<td>${statusHtml}</td><td>${inputs}</td>` +
          `<td>${escapeHtml(r.explanation || "")}</td></tr>`;
      }).join("") : `<tr><td colspan="7">No independently verifiable ratios for this report.</td></tr>`;
    }

    const metricsBody = document.getElementById("mid2-external-metrics");
    if (metricsBody) {
      const metrics = ext.metric_classification || [];
      metricsBody.innerHTML = metrics.length ? metrics.map((m) =>
        `<tr><td>${escapeHtml(m.metric || "")}` +
        (m.comparability ? `<br><small>${escapeHtml(m.comparability)}</small>` : "") +
        `</td>` +
        `<td>${escapeHtml(m.statement || "")}</td>` +
        `<td>${escapeHtml(m.classification || "")}` +
        (m.definition_note ? `<br><small>${escapeHtml(m.definition_note)}</small>` : "") +
        `</td>` +
        `<td>${escapeHtml((m.providers || []).join(", ") || "—")}</td></tr>`
      ).join("") : `<tr><td colspan="4">No metric classification available.</td></tr>`;
    }

    const missing = ((ext.summary || {}).metrics_without_external_source || []).join(", ");
    const republication = (ext.republication || [])
      .map((r) => `${(r.providers || []).join(" vs ")}: ${r.assessment || ""}` +
        ` (${r.overlapping_figures ?? 0} overlapping figure(s), ${r.agree_while_both_differ_from_annual_report ?? 0} shared departure(s) from the annual report)` +
        (r.possible_common_source ? " — NOT counted as separate corroboration." : "."))
      .join(" ");
    set("mid2-external-note", escapeHtml(
      (ext.independence_note || "") +
      (missing ? ` No independent source is available for: ${missing}.` : "") +
      (republication ? ` Republication check: ${republication}` : "") +
      (src.disclaimer ? ` Source disclaimer: ${src.disclaimer}` : "")));
  }

  function statusCountCells(counts, statuses) {
    return statuses.map((s) => {
      const n = (counts || {})[s];
      return `<td>${n ? escapeHtml(String(n)) : '<span class="mid2-ext-zero">·</span>'}</td>`;
    }).join("");
  }

  function coverageTable(title, rows, statuses) {
    const keys = Object.keys(rows || {});
    if (!keys.length) return "";
    const head = statuses.map((s) => `<th>${externalChip(s)}</th>`).join("");
    const body = keys.map((k) => {
      const total = Object.values(rows[k] || {}).reduce((a, b) => a + b, 0);
      return `<tr><td>${escapeHtml(k)}</td><td>${escapeHtml(String(total))}</td>${statusCountCells(rows[k], statuses)}</tr>`;
    }).join("");
    return `<h4 class="mid2-ext-subtitle">${escapeHtml(title)}</h4><div class="mid1__table-wrap"><table>` +
      `<thead><tr><th></th><th>Figures</th>${head}</tr></thead><tbody>${body}</tbody></table></div>`;
  }

  function historyTable(history) {
    const tickers = Object.keys(history || {});
    if (!tickers.length) return "";
    const providers = [...new Set(tickers.flatMap((t) => Object.keys(history[t] || {})))].sort();
    const head = providers.map((p) => `<th>${escapeHtml(p)}</th>`).join("");
    const body = tickers.map((t) => `<tr><td>${escapeHtml(t)}</td>` + providers.map((p) => {
      const h = (history[t] || {})[p];
      if (!h || !h.available) {
        return `<td><span class="mid2-ext mid2-ext--unavailable">Unavailable</span>` +
          (h && h.reason ? `<br><small>${escapeHtml(h.reason)}</small>` : "") + "</td>";
      }
      return `<td>${escapeHtml((h.years || []).join(", ") || "—")}<br><small>${escapeHtml(String(h.metrics))} metric(s); basis ${escapeHtml((h.basis || []).join(", "))}</small></td>`;
    }).join("") + "</tr>").join("");
    return `<h4 class="mid2-ext-subtitle">Historical coverage per company (years each provider publishes)</h4>` +
      `<div class="mid1__table-wrap"><table><thead><tr><th>Company</th>${head}</tr></thead><tbody>${body}</tbody></table></div>`;
  }

  async function loadIndependentCoverage() {
    const out = document.getElementById("mid2-ext-coverage-out");
    const btn = document.getElementById("mid2-ext-coverage-btn");
    if (!out || !btn) return;
    btn.disabled = true;
    out.hidden = false;
    out.textContent = "Loading cross-company coverage…";
    try {
      const res = await fetch("/api/mid2/independent-coverage");
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || res.statusText);
      const report = data.report_figures || {};
      const all = data.all_figures || {};
      const statuses = Object.keys(EXTERNAL_CLASS);
      const counts = report.counts || {};
      out.innerHTML =
        `<p>${escapeHtml(String(data.reports ?? "—"))} generated reports; ${escapeHtml(String(report.total ?? "—"))} report figures ` +
        `(${escapeHtml(String(all.total ?? "—"))} including other-basis and comparative figures). ` +
        statuses.map((s) => `${externalChip(s)} ${escapeHtml(String(counts[s] || 0))}`).join(" ") + `</p>` +
        `<p class="mid2-demo__note">${escapeHtml(data.note || "")} A "·" cell means no figure has that status.</p>` +
        coverageTable("Report figures by company", report.by_company, statuses) +
        coverageTable("Report figures by year", report.by_year, statuses) +
        coverageTable("Report figures by metric", report.by_metric, statuses) +
        coverageTable("Report figures by basis", report.by_basis, statuses) +
        coverageTable("Provider comparisons (each provider's own verdict, before aggregation)", report.by_provider, statuses) +
        historyTable(data.provider_history);
    } catch (err) {
      out.textContent = `Coverage failed: ${err.message || err}`;
    } finally {
      btn.disabled = false;
    }
  }

  function renderAll(data) {
    hideEmptyState();
    const ids = populateCompany(data);
    renderHeader(data);
    renderTrust(data);
    renderDataQuality(data);
    renderExtended(data);
    renderDashboard(data, ids);
    if (window.renderVisualReport) window.renderVisualReport(data);
    renderReport(data);
    renderClaims(data);
    renderEvidence(data);
    renderVerification(data);
    renderExternal(data);
    renderDemoNote(data);
    const company = data.company || {};
    const demoTag = data.demo_action ? ` · demo:${data.demo_action}` : "";
    readyEl.textContent =
      `Ready: ${company.name || "Company"} · ${company.period || ""} · ${company.currency || ""} · trust ${data.trust?.trust_score ?? "—"}% (claim support ${data.summary?.trust_score ?? "—"}%)${demoTag}`.replace(/ · \s*·/g, " ·");
  }

  function renderAudit(result) {
    const kpis = document.getElementById("mid2-audit-kpis");
    const panel = document.getElementById("mid2-audit-results-panel");
    const saved = document.getElementById("mid2-audit-saved");

    if (!result.ok) {
      kpis.hidden = true;
      panel.hidden = true;
      auditStatus.className = "message message--error";
      auditStatus.textContent = result.error || "Audit failed.";
      return;
    }

    const summary = result.summary || {};
    document.getElementById("mid2-audit-company").textContent = result.entity || "—";
    document.getElementById("mid2-audit-period-out").textContent = result.primary_period || "—";
    document.getElementById("mid2-audit-trust").textContent =
      result.trust_score == null ? "—" : `${result.trust_score}%`;
    document.getElementById("mid2-audit-supported").textContent = summary.supported ?? 0;
    document.getElementById("mid2-audit-contradicted").textContent = summary.contradicted ?? 0;
    document.getElementById("mid2-audit-unverifiable").textContent = summary.unverifiable ?? 0;
    kpis.hidden = false;
    panel.hidden = false;

    document.getElementById("mid2-audit-results").innerHTML = (result.verification || []).map((row) => `
      <tr>
        <td>${escapeHtml(row.claim_id)}</td>
        <td>${escapeHtml(row.metric)}</td>
        <td>${escapeHtml(row.period)}</td>
        <td>${escapeHtml(row.claimed_display)}</td>
        <td>${escapeHtml(row.verified_display)}</td>
        <td class="verdict--${statusClass(row.status)}">${escapeHtml(row.status)}</td>
        <td>${row.temporal_ok ? "Yes" : "No"}</td>
        <td>${escapeHtml((row.evidence_ids || []).join(", "))}</td>
        <td>${escapeHtml(row.reason)}</td>
      </tr>
    `).join("") || `<tr><td colspan="9">No numeric claims extracted.</td></tr>`;

    auditStatus.className = "message";
    auditStatus.textContent =
      `Audited ${result.source_name || "report"} · ${summary.total_claims ?? 0} claims · claim support ${result.trust_score ?? "—"}%`;

    if (result.output_path) {
      saved.hidden = false;
      saved.textContent = `Saved: ${result.output_path}`;
    } else {
      saved.hidden = true;
    }
  }

  function syncUrl() {
    const url = new URL(window.location.href);
    url.searchParams.set("company", active.company);
    url.searchParams.set("period", active.period);
    window.history.replaceState(null, "", url);
  }

  function selectedYear() {
    const company = registry.companies.find((c) => c.ticker === companySelect.value);
    return company ? company.years.find((y) => y.period === periodSelect.value) : null;
  }

  function updatePickerButtons() {
    const year = selectedYear();
    const busy = generateBusy;
    companySelect.disabled = busy;
    periodSelect.disabled = busy || !companySelect.value;
    generateBtn.disabled = busy || !year || year.legacy_reference;
    viewBtn.disabled = busy || !year || !year.generated;
    generateBtn.textContent = year && year.generated ? "Regenerate report" : "Generate report";
  }

  function describeYear(year) {
    if (!year) return "";
    const tier = describeDimensions({ ...year, tier: year.tier }, year.temporal_verification);
    const state = year.generated ? "report saved" : "not generated yet";
    const reasons = (year.reasons || []).length ? ` · ${year.reasons.join("; ")}` : "";
    return `${tier} · ${year.basis || ""} · ${state}${reasons}`;
  }

  async function loadBundle(company = active.company, period = active.period) {
    const token = ++requestToken;
    active = { company, period };
    syncUrl();
    setError("");
    readyEl.textContent = `Loading ${company} ${period}…`;
    try {
      const qs = new URLSearchParams({ company, period });
      const response = await fetch(`/api/mid2/bundle?${qs}`);
      const data = await response.json();
      if (token !== requestToken) return; // a newer selection superseded this request
      if (response.status === 404 && data.not_generated) {
        showEmptyState(
          `${company} ${period} is eligible, but its report has not been generated yet. Click Generate report to build it.`,
          data.missing,
          "Report not generated yet",
        );
        readyEl.textContent = `${company} ${period}: not generated yet.`;
        return;
      }
      if (!response.ok) throw new Error(data.error || `Request failed (${response.status}).`);
      if (data.request && (data.request.company !== company || data.request.period !== period)) {
        throw new Error(`Received ${data.request.company} ${data.request.period}, expected ${company} ${period}.`);
      }
      renderAll(data);
    } catch (error) {
      if (token !== requestToken) return;
      setError(error.message);
      showEmptyState(error.message, [], "Report unavailable");
      readyEl.textContent = "Report unavailable.";
    }
  }

  function fillPeriods(ticker, preferred) {
    const company = registry.companies.find((c) => c.ticker === ticker);
    const years = company ? company.years : [];
    periodSelect.innerHTML = years.map((y) => {
      const scope = y.history === "single_period" ? " · single period" : "";
      const label = `${y.period} · ${y.legacy_reference ? "reference, " : ""}Tier ${y.tier}${scope}${y.generated ? "" : " · not generated"}`;
      return `<option value="${escapeHtml(y.period)}">${escapeHtml(label)}</option>`;
    }).join("");
    const chosen = years.find((y) => y.period === preferred) || years[0];
    if (chosen) periodSelect.value = chosen.period;
    pickerStatus.className = "message";
    pickerStatus.textContent = describeYear(selectedYear());
    updatePickerButtons();
  }

  async function loadCompanies() {
    const params = new URLSearchParams(window.location.search);
    const initialCompany = (rootEl?.dataset.initialCompany || params.get("company") || "").toUpperCase();
    const initialPeriod = (rootEl?.dataset.initialPeriod || params.get("period") || "").toUpperCase();
    try {
      const response = await fetch("/api/companies/eligible");
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || `Request failed (${response.status}).`);
      registry = data;
      companySelect.innerHTML = (data.companies || []).map((c) =>
        `<option value="${escapeHtml(c.ticker)}">${escapeHtml(c.ticker)} — ${escapeHtml(c.name || "")}${c.sector ? ` (${escapeHtml(c.sector)})` : ""}</option>`
      ).join("");
      const counts = data.counts || {};
      const fallback = data.default || { company: "SYS", period: "FY2025" };
      const known = (data.companies || []).find((c) => c.ticker === initialCompany);
      const company = known ? initialCompany : fallback.company;
      companySelect.value = company;
      fillPeriods(company, known ? initialPeriod : fallback.period);
      const excluded = (data.excluded_companies || []).map((c) => c.ticker).join(", ");
      companySelect.title = `${counts.eligible_companies ?? "?"} of ${counts.companies_total ?? "?"} companies eligible`
        + (excluded ? ` · excluded: ${excluded}` : "");
      if (initialCompany && !known) {
        pickerStatus.className = "message message--warn";
        pickerStatus.textContent = `${initialCompany} has no supported year in coverage; showing ${company}.`;
      }
      await loadBundle(companySelect.value, periodSelect.value);
    } catch (error) {
      pickerStatus.className = "message message--error";
      pickerStatus.textContent = `Could not load companies: ${error.message}`;
      await loadBundle("SYS", "FY2025");
    }
  }

  const JOB_POLL_MS = 1000;
  const generateProgress = document.getElementById("mid2-generate-progress");

  function showJobProgress(job) {
    const p = job.progress || {};
    if (generateProgress) {
      generateProgress.hidden = false;
      generateProgress.max = p.total || 6;
      generateProgress.value = p.step || 0;
    }
    const state = job.state === "pending"
      ? "Queued, waiting for a worker"
      : `Step ${p.step || 0}/${p.total || 6}: ${p.label || "…"}`;
    pickerStatus.className = "message";
    pickerStatus.textContent = `Generating ${job.company} ${job.period} · ${state}`;
    readyEl.textContent = `Generating ${job.company} ${job.period}…`;
  }

  async function waitForJob(jobId) {
    // Polls the real job record; progress comes from the pipeline's own stage markers.
    for (;;) {
      const response = await fetch(`/api/reports/jobs/${encodeURIComponent(jobId)}`);
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || `Status request failed (${response.status}).`);
      const job = data.job;
      if (job.state === "completed" || job.state === "failed") return job;
      showJobProgress(job);
      await new Promise((resolve) => setTimeout(resolve, JOB_POLL_MS));
    }
  }

  function jobFailureMessage(job) {
    const tail = (job.output_tail || []).slice(-3).join(" | ");
    const restored = job.outputs_restored === true
      ? " The previously saved report was left unchanged."
      : job.outputs_restored === false
        ? " Restoring the previous outputs failed; a backup was kept on the server."
        : "";
    return `${job.error || "Report generation failed."}${tail ? ` — ${tail}` : ""}${restored}`;
  }

  function selectedUseLlm() {
    return writerModeSelect ? writerModeSelect.value === "ai" : false;
  }

  async function loadWriterStatus() {
    if (!writerModeSelect || !writerStatusEl) return;
    try {
      const response = await fetch("/api/mid2/writer-status");
      const data = await response.json();
      writerStatus = data || writerStatus;
      const ready = !!data.llm_available;
      const aiOption = writerModeSelect.querySelector('option[value="ai"]');
      if (aiOption) aiOption.disabled = !ready;
      writerModeSelect.value = ready && data.default_writer === "ai_groq" ? "ai" : "template";
      writerStatusEl.textContent = ready
        ? `AI Writer available (Groq${data.model ? `: ${data.model}` : ""}). Template Writer remains available offline.`
        : "AI Writer unavailable (set GROQ_API_KEY and install groq). Using Template Writer.";
    } catch (error) {
      writerStatusEl.textContent = `Could not check writer status: ${error.message}`;
      writerModeSelect.value = "template";
      const aiOption = writerModeSelect.querySelector('option[value="ai"]');
      if (aiOption) aiOption.disabled = true;
    }
  }

  async function generateReport() {
    const year = selectedYear();
    if (!year || generateBusy) return;
    const company = companySelect.value;
    const period = periodSelect.value;
    const useLlm = selectedUseLlm();
    if (useLlm && !writerStatus.llm_available) {
      pickerStatus.className = "message message--warn";
      pickerStatus.textContent = "AI Writer is not configured. Choose Template Writer or set GROQ_API_KEY.";
      return;
    }
    generateBusy = true;
    updatePickerButtons();
    pickerStatus.className = "message";
    pickerStatus.textContent = `Submitting ${company} ${period} for generation (${useLlm ? "AI Writer" : "Template Writer"})…`;
    readyEl.textContent = `Generating ${company} ${period}…`;
    setError("");
    let outcome = null;
    try {
      const response = await fetch("/api/reports/jobs", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ company, period, use_llm: useLlm }),
      });
      const data = await response.json();
      let job = data.job;
      if (response.status === 409 && job && (job.state === "pending" || job.state === "running")) {
        showToast(`${company} ${period} is already being generated — following that job.`);
      } else if (!response.ok) {
        throw new Error(data.error || `Request failed (${response.status}).`);
      }
      showJobProgress(job);
      job = await waitForJob(job.job_id);
      if (job.state === "failed") throw new Error(jobFailureMessage(job));
      const result = job.result || {};
      if (!result.legacy_reference) year.generated = true;
      if (companySelect.value === company && periodSelect.value === period) {
        await loadBundle(company, period);
      }
      outcome = {
        cls: "message",
        text: result.legacy_reference
          ? result.message
          : `Generated ${company} ${period} in ${result.elapsed_seconds ?? "?"}s · ${describeYear(year)}`,
      };
      showToast(`Report ready · ${company} ${period}`);
    } catch (error) {
      outcome = { cls: "message message--error", text: error.message };
      if (companySelect.value === company && periodSelect.value === period) setError(error.message);
    } finally {
      generateBusy = false;
      if (generateProgress) generateProgress.hidden = true;
      fillPeriods(companySelect.value, periodSelect.value);
      if (outcome && companySelect.value === company && periodSelect.value === period) {
        pickerStatus.className = outcome.cls;
        pickerStatus.textContent = outcome.text;
      }
    }
  }


  async function loadSamples() {
    try {
      const response = await fetch("/api/mid2/samples");
      const data = await response.json();
      if (!response.ok) return;
      const options = (data.samples || []).map((sample) =>
        `<option value="${escapeHtml(sample.name)}">${escapeHtml(sample.name)}</option>`
      ).join("");
      sampleSelect.innerHTML =
        `<option value="">— optional local sample —</option>${options}`;
    } catch (_) {
      /* samples are optional */
    }
  }

  async function runDemoError(action) {
    if (demoBusy) return;
    setDemoBusy(true);
    setError("");
    try {
      const response = await fetch("/api/mid2/demo-error", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ action, company: active.company, period: active.period }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || `Request failed (${response.status}).`);
      if (data.request && (data.request.company !== active.company || data.request.period !== active.period)) {
        return; // the user switched company while the demo ran
      }
      renderAll(data);
      setTab("verification");
      showToast(action === "numeric" ? "Wrong number injected — check the verification table." : "Temporal error injected — check the verification table.");
    } catch (error) {
      setError(error.message);
    } finally {
      setDemoBusy(false);
    }
  }

  function pickFile(file) {
    if (!file) {
      selectedFile = null;
      dropzoneFile.textContent = "No file selected";
      return;
    }
    if (!/\.pdf$/i.test(file.name)) {
      auditStatus.className = "message message--error";
      auditStatus.textContent = "Only PDF files are supported.";
      return;
    }
    selectedFile = file;
    dropzoneFile.textContent = `${file.name} · ${(file.size / (1024 * 1024)).toFixed(2)} MB`;
    auditStatus.className = "message";
    auditStatus.textContent = "PDF ready. Click Audit uploaded PDF.";
  }

  async function runAudit({ useUpload = false, useSample = false, useDemo = false } = {}) {
    if (auditBusy) return;
    setAuditBusy(true);
    auditStatus.className = "message";
    auditStatus.textContent = "Auditing… this can take a moment for large PDFs.";

    try {
      let response;
      if (useDemo) {
        response = await fetch("/api/mid2/audit", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            demo: true,
            entity: document.getElementById("mid2-audit-entity").value || null,
            period: document.getElementById("mid2-audit-period").value || null,
          }),
        });
      } else if (useSample) {
        const sample = sampleSelect.value;
        if (!sample) throw new Error("Choose a sample filing first.");
        const form = new FormData();
        form.append("sample", sample);
        form.append("entity", document.getElementById("mid2-audit-entity").value || "");
        form.append("period", document.getElementById("mid2-audit-period").value || "");
        response = await fetch("/api/mid2/audit", { method: "POST", body: form });
      } else if (useUpload) {
        if (!selectedFile) throw new Error("Drop or choose a PDF first.");
        const form = new FormData();
        form.append("file", selectedFile, selectedFile.name);
        form.append("entity", document.getElementById("mid2-audit-entity").value || "");
        form.append("period", document.getElementById("mid2-audit-period").value || "");
        response = await fetch("/api/mid2/audit", { method: "POST", body: form });
      } else {
        throw new Error("Nothing to audit.");
      }

      const data = await response.json();
      renderAudit(data);
      if (!data.ok) {
        showToast("Audit finished with errors.");
      } else {
        showToast(`Audit complete · ${data.summary?.supported ?? 0} supported`);
      }
    } catch (error) {
      auditStatus.className = "message message--error";
      auditStatus.textContent = error.message;
    } finally {
      setAuditBusy(false);
    }
  }

  tabButtons.forEach((btn) => {
    btn.addEventListener("click", () => setTab(btn.dataset.mid2Tab));
  });

  document.getElementById("mid2-inject-numeric")?.addEventListener("click", () => runDemoError("numeric"));
  document.getElementById("mid2-inject-temporal")?.addEventListener("click", () => runDemoError("temporal"));
  document.getElementById("mid2-demo-reset")?.addEventListener("click", async () => {
    await loadBundle();
    setTab("verification");
    showToast("Restored original verification results.");
  });
  document.getElementById("mid2-ext-coverage-btn")?.addEventListener("click", loadIndependentCoverage);

  dropzone?.addEventListener("click", () => fileInput.click());
  dropzone?.addEventListener("keydown", (event) => {
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      fileInput.click();
    }
  });
  fileInput?.addEventListener("change", () => pickFile(fileInput.files?.[0]));

  ["dragenter", "dragover"].forEach((name) => {
    dropzone?.addEventListener(name, (event) => {
      event.preventDefault();
      dropzone.classList.add("mid2-dropzone--active");
    });
  });
  ["dragleave", "drop"].forEach((name) => {
    dropzone?.addEventListener(name, (event) => {
      event.preventDefault();
      dropzone.classList.remove("mid2-dropzone--active");
    });
  });
  dropzone?.addEventListener("drop", (event) => {
    pickFile(event.dataTransfer?.files?.[0]);
  });

  document.getElementById("mid2-audit-run")?.addEventListener("click", () => runAudit({ useUpload: true }));
  document.getElementById("mid2-audit-sample-run")?.addEventListener("click", () => runAudit({ useSample: true }));
  document.getElementById("mid2-audit-demo")?.addEventListener("click", () => runAudit({ useDemo: true }));

  companySelect?.addEventListener("change", () => {
    fillPeriods(companySelect.value, "");
    const year = selectedYear();
    if (year) loadBundle(companySelect.value, year.period);
  });
  periodSelect?.addEventListener("change", () => {
    pickerStatus.className = "message";
    pickerStatus.textContent = describeYear(selectedYear());
    updatePickerButtons();
    loadBundle(companySelect.value, periodSelect.value);
  });
  generateBtn?.addEventListener("click", generateReport);
  viewBtn?.addEventListener("click", () => loadBundle(companySelect.value, periodSelect.value));

  loadWriterStatus();
  loadCompanies();
  loadSamples();
})();
