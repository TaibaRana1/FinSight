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

  let selectedFile = null;
  let toastTimer = null;
  let auditBusy = false;
  let demoBusy = false;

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

  function showEmptyState(message) {
    // No verification outputs: hide the (meaningless) workspace internals and
    // show a styled explanation with the exact missing files instead.
    const empty = document.getElementById("mid2-empty");
    const filesHost = document.getElementById("mid2-empty-files");
    const body = document.getElementById("mid2-workspace-body");
    if (body) body.hidden = true;
    if (empty) empty.hidden = false;
    if (filesHost && message) {
      const names = String(message)
        .replace(/^Mid-2 outputs missing:\s*/i, "")
        .split(", ")
        .map((part) => part.trim())
        .filter(Boolean);
      filesHost.innerHTML = names.length
        ? names.map((name) => `<span class="mid2-empty__file">${escapeHtml(name)}</span>`).join("")
        : `<span class="mid2-empty__file">${escapeHtml(message)}</span>`;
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
    const periods = String(co.comparison || "").split(" vs ").map((p) => p.trim());
    const p1 = periods[0] || "";
    const p0 = periods[1] || "";

    const eyebrow = document.getElementById("mid2-hero-eyebrow");
    if (eyebrow) {
      eyebrow.textContent = [name, currency, basis].filter(Boolean).join(" · ") || "Phase 2 · company report";
    }
    const title = document.getElementById("mid2-workspace-title");
    if (title) title.textContent = `${name} — verification audit`;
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
    if (dualTitle) dualTitle.textContent = `${p0 || "Prior-year"} ratios — original vs restated`;
    return { name, ticker, p0, p1 };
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
        ? "Dashboard KPIs use independent verification. Generation closed-loop scores are shown separately."
        : "Independent verification artifact missing — showing generation closed-loop results only.";
      regime.textContent = generatedAt
        ? `${base} ${formula} Independent reference generated_at: ${generatedAt}.`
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
      const value = raw == null ? "—" : `${raw}${spec.suffix}`;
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
      `Generated report · mode ${report.generation_mode || "template"} · ${report.filename || "report.txt"}`;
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
        <td>${escapeHtml(row.verification_mode || "—")}</td>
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
          <td>${escapeHtml(row.pdf_page ?? "—")}</td>
          <td>${escapeHtml(extra)}</td>
        </tr>
      `;
    }).join("");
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
        <td class="verdict--${statusClass(row.status)}">${escapeHtml(row.status)}</td>
        <td>${escapeHtml(row.verification_mode || "—")}</td>
        <td>${row.temporal_ok ? "Yes" : "No"}</td>
        <td>${escapeHtml(row.source)}</td>
        <td>${escapeHtml((row.evidence_ids || []).join(", "))}</td>
        <td>${escapeHtml(row.reason)}</td>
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
        `<tr><td colspan="12">No generation verification rows.</td></tr>`;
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
          <td>${escapeHtml(row.verification_mode || "—")}</td>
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

  function renderAll(data) {
    hideEmptyState();
    const ids = populateCompany(data);
    renderDashboard(data, ids);
    if (window.renderVisualReport) window.renderVisualReport(data);
    renderReport(data);
    renderClaims(data);
    renderEvidence(data);
    renderVerification(data);
    renderDemoNote(data);
    const company = data.company || {};
    const demoTag = data.demo_action ? ` · demo:${data.demo_action}` : "";
    readyEl.textContent =
      `Ready: ${company.name || "Company"} · ${company.currency || ""} · ${company.comparison || ""} · trust ${data.summary?.trust_score ?? "—"}%${demoTag}`.replace(/ · \s*·/g, " ·");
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
      `Audited ${result.source_name || "report"} · ${summary.total_claims ?? 0} claims · trust ${result.trust_score ?? "—"}%`;

    if (result.output_path) {
      saved.hidden = false;
      saved.textContent = `Saved: ${result.output_path}`;
    } else {
      saved.hidden = true;
    }
  }

  async function loadBundle() {
    setError("");
    readyEl.textContent = "Loading verification outputs…";
    try {
      const response = await fetch("/api/mid2/bundle");
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || `Request failed (${response.status}).`);
      renderAll(data);
    } catch (error) {
      setError(error.message);
      showEmptyState(error.message);
      readyEl.textContent = "Verification outputs unavailable.";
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
        body: JSON.stringify({ action }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || `Request failed (${response.status}).`);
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

  loadBundle();
  loadSamples();
})();
