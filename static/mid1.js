const landing = document.getElementById("mid1-landing");
const results = document.getElementById("mid1-results");
const companyGrid = document.getElementById("mid1-company-grid");
const companySearch = document.getElementById("mid1-search");
const sourceSelect = document.getElementById("mid1-source");
const periodSelect = document.getElementById("mid1-period");
const useLlm = document.getElementById("mid1-use-llm");
const generateButton = document.getElementById("mid1-generate");
const rerunButton = document.getElementById("mid1-rerun");
const backButton = document.getElementById("mid1-back");
const verifyButton = document.getElementById("mid1-verify");
const numericButton = document.getElementById("mid1-inject-number");
const temporalButton = document.getElementById("mid1-inject-period");
const reportInput = document.getElementById("mid1-report");
const statusMessage = document.getElementById("mid1-status");
const errorMessage = document.getElementById("mid1-error");
const modeBadge = document.getElementById("mid1-mode");
const resultMode = document.getElementById("mid1-result-mode");
const readyLine = document.getElementById("mid1-ready");
const warnings = document.getElementById("mid1-warnings");
const toast = document.getElementById("mid1-toast");

let companies = [];
let selectedTicker = null;
let companyData = null;
let demoActions = { numeric: false, temporal: false };
let toastTimer = null;

const FINANCE_METRICS = [
  { key: "Revenue", label: "Revenue", kind: "money" },
  { key: "RevenueGrowth", label: "Revenue growth", kind: "percent" },
  { key: "GrossMargin", label: "Gross profit margin", kind: "percent" },
  { key: "NetMargin", label: "Net profit margin", kind: "percent" },
  { key: "DebtToEquity", label: "Debt-to-equity", kind: "ratio" },
  { key: "CurrentRatio", label: "Current ratio", kind: "ratio" },
  { key: "EPS", label: "EPS (basic)", kind: "eps" },
  { key: "NetIncome", label: "Net income", kind: "money" },
];

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, (char) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  }[char]));
}

async function api(url, options = {}) {
  const response = await fetch(url, {
    ...options,
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
  });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || `Request failed (${response.status}).`);
  return data;
}

function showToast(message) {
  toast.textContent = message;
  toast.classList.add("toast--show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => toast.classList.remove("toast--show"), 3200);
}

function setError(message) {
  errorMessage.textContent = message || "";
  errorMessage.hidden = !message;
}

function selectedCompany() {
  return companies.find((c) => c.ticker === selectedTicker) || null;
}

function setBusy(busy, message = "") {
  generateButton.disabled = busy || !companyData;
  rerunButton.disabled = busy || !companyData;
  verifyButton.disabled = busy || !reportInput.value.trim();
  numericButton.disabled = busy || !demoActions.numeric;
  temporalButton.disabled = busy || !demoActions.temporal;
  if (message !== undefined) statusMessage.textContent = message;
}

function showLanding() {
  results.hidden = true;
  landing.hidden = false;
  window.scrollTo({ top: 0, behavior: "smooth" });
}

function showResults() {
  landing.hidden = true;
  results.hidden = false;
  window.scrollTo({ top: 0, behavior: "smooth" });
}

function invalidateReport() {
  reportInput.value = "";
  modeBadge.hidden = true;
  document.getElementById("mid1-trust").textContent = "—";
  document.getElementById("mid1-supported").textContent = "0";
  document.getElementById("mid1-contradicted").textContent = "0";
  document.getElementById("mid1-coverage").textContent = "0%";
  document.getElementById("mid1-temporal").textContent = "0";
  document.getElementById("mid1-evidence-flags").textContent = "0";
  document.getElementById("mid1-highlighted").textContent = "Generated claims will be highlighted here.";
  document.getElementById("mid1-claims").innerHTML = "";
  renderDecision(null);
  demoActions = { numeric: false, temporal: false };
  verifyButton.disabled = true;
  numericButton.disabled = true;
  temporalButton.disabled = true;
}

function syncSourceOptions() {
  const selected = selectedCompany();
  const sampleOpt = sourceSelect.querySelector('[value="sample"]');
  const finqaOpt = sourceSelect.querySelector('[value="finqa"]');
  sampleOpt.disabled = !selected?.sample_available;
  finqaOpt.disabled = !selected?.finqa_available;
  if (sourceSelect.value === "sample" && sampleOpt.disabled) {
    sourceSelect.value = selected?.finqa_available ? "finqa" : "sec";
  }
  if (sourceSelect.value === "finqa" && finqaOpt.disabled) {
    sourceSelect.value = selected?.sample_available ? "sample" : "sec";
  }
}

function renderCompanies(filter = "") {
  const q = filter.trim().toLowerCase();
  const filtered = companies.filter((c) => {
    if (!q) return true;
    return `${c.name} ${c.ticker}`.toLowerCase().includes(q);
  });

  if (!filtered.length) {
    const rawQuery = filter.trim().toUpperCase();
    const psxHint = rawQuery
      ? ` Open <a href="/dossier?company=${encodeURIComponent(rawQuery)}">Company Intelligence (/dossier)</a> to inspect PSX registry coverage.`
      : ` Open <a href="/dossier">Company Intelligence (/dossier)</a> for PSX registry companies.`;
    companyGrid.innerHTML = `
      <div class="reporting-notice reporting-notice--warn" role="status">
        <strong>${escapeHtml(rawQuery || "Requested company")} is not in the sample US report set.</strong>
        Sample financial reports are available for
        <strong>AAPL, MSFT, GOOGL</strong> only. For PSX company intelligence, use Company Intelligence.
        Results are based on the prepared sample dataset.${psxHint}
      </div>
    `;
    return;
  }

  companyGrid.innerHTML = filtered.map((c) => {
    const meta = [
      c.sample_available ? "sample" : null,
      c.finqa_available ? "finqa" : null,
      "sec",
    ].filter(Boolean).join(" · ");
    return `
      <button type="button" class="company-card ${c.ticker === selectedTicker ? "company-card--selected" : ""}"
        role="option" aria-selected="${c.ticker === selectedTicker}" data-ticker="${escapeHtml(c.ticker)}">
        <span class="company-card__ticker">${escapeHtml(c.ticker)}</span>
        <span>
          <span class="company-card__name">${escapeHtml(c.name)}</span>
          <span class="company-card__meta">${escapeHtml(meta)}</span>
        </span>
      </button>
    `;
  }).join("");

  companyGrid.querySelectorAll(".company-card").forEach((el) => {
    el.addEventListener("click", () => selectCompany(el.dataset.ticker));
  });
}

async function selectCompany(ticker) {
  selectedTicker = ticker;
  syncSourceOptions();
  renderCompanies(companySearch.value);
  await loadCompanyData();
}

async function loadCompanyData() {
  if (!selectedTicker) return;
  setError("");
  invalidateReport();
  companyData = null;
  periodSelect.disabled = true;
  generateButton.disabled = true;
  statusMessage.textContent = "Loading and validating the selected data source…";
  readyLine.textContent = "";
  try {
    const query = new URLSearchParams({ source: sourceSelect.value });
    companyData = await api(`/api/mid1/companies/${selectedTicker}/data?${query}`);
    const periods = companyData.periods || [];
    periodSelect.innerHTML = periods
      .map((period) => `<option value="${escapeHtml(period)}">${escapeHtml(period)}</option>`)
      .join("");
    if (!periods.length) throw new Error("No revenue periods are available in this source.");
    const preferred = periods.includes("FY2024") ? "FY2024" : periods[periods.length - 1];
    periodSelect.value = preferred;
    periodSelect.disabled = false;
    renderWarnings(companyData.checks);
    renderEvidence(companyData.facts);
    renderMetrics(preferred);
    const company = selectedCompany();
    statusMessage.textContent = `Loaded ${companyData.facts.length} evidence records from ${sourceSelect.value}.`;
    readyLine.textContent = `Ready: ${company?.name || selectedTicker} · ${sourceSelect.value} · ${preferred}`;
    generateButton.disabled = false;
  } catch (error) {
    companyData = null;
    renderMetrics(null);
    statusMessage.textContent = "";
    readyLine.textContent = "";
    setError(error.message);
  }
}

function renderWarnings(checks) {
  const items = checks?.warnings || [];
  warnings.innerHTML = items.map((warning) => `<p>${escapeHtml(warning)}</p>`).join("");
  warnings.hidden = items.length === 0;
}

function formatMetricValue(fact, kind) {
  if (!fact) return "—";
  const v = Number(fact.value);
  if (!Number.isFinite(v)) return "—";
  if (kind === "percent") return `${v.toFixed(2)}%`;
  if (kind === "ratio") return `${v.toFixed(2)}x`;
  if (kind === "eps") return `$${v.toFixed(2)}`;
  if (kind === "money") {
    // SEC / EDGAR facts arrive in raw USD — scale by magnitude, not a fixed unit.
    const abs = Math.abs(v);
    if (abs >= 1e12) return `$${(v / 1e12).toFixed(2)}T`;
    if (abs >= 1e9) return `$${(v / 1e9).toFixed(2)}B`;
    if (abs >= 1e6) return `$${(v / 1e6).toFixed(2)}M`;
    if (abs >= 1e3) return `$${(v / 1e3).toFixed(1)}K`;
    return `$${v.toLocaleString(undefined, { maximumFractionDigits: 2 })}`;
  }
  return String(v);
}

function renderMetrics(period) {
  const landing = document.getElementById("mid1-metrics-landing");
  const landingGrid = document.getElementById("mid1-metrics-landing-grid");
  const resultsGrid = document.getElementById("mid1-metrics-results-grid");
  if (!companyData?.facts?.length || !period) {
    if (landing) landing.hidden = true;
    if (landingGrid) landingGrid.innerHTML = "";
    if (resultsGrid) resultsGrid.innerHTML = "";
    return;
  }

  const byMetric = {};
  for (const fact of companyData.facts) {
    if (fact.period === period) byMetric[fact.metric] = fact;
  }

  const html = FINANCE_METRICS.map((m) => {
    const fact = byMetric[m.key];
    const missing = !fact;
    return `
      <article class="mid1-metric ${missing ? "mid1-metric--missing" : ""}">
        <span class="mid1-metric__label">${escapeHtml(m.label)}</span>
        <strong class="mid1-metric__value">${escapeHtml(formatMetricValue(fact, m.kind))}</strong>
        <span class="mid1-metric__id">${escapeHtml(fact?.id || "not available in this source")}</span>
      </article>
    `;
  }).join("");

  if (landingGrid) landingGrid.innerHTML = html;
  if (landing) landing.hidden = false;
  if (resultsGrid) resultsGrid.innerHTML = html;
}

function renderEvidence(facts) {
  document.getElementById("mid1-evidence").innerHTML = (facts || []).map((fact) => `
    <tr>
      <td>${escapeHtml(fact.id)}</td>
      <td>${escapeHtml(fact.metric)}</td>
      <td>${escapeHtml(fact.value)}</td>
      <td>${escapeHtml(fact.unit)}</td>
      <td>${escapeHtml(fact.period)}</td>
      <td>${escapeHtml(fact.source)}</td>
    </tr>
  `).join("");
}

function renderDecision(decision) {
  const panel = document.getElementById("mid1-decision");
  if (!panel || !decision) {
    if (panel) panel.hidden = true;
    return;
  }
  panel.hidden = false;
  panel.className = `mid1-decision mid1-decision--${decision.level || "warn"}`;
  document.getElementById("mid1-decision-action").textContent = decision.action || "WAIT";
  document.getElementById("mid1-decision-headline").textContent = decision.headline || "";
  document.getElementById("mid1-decision-detail").textContent = decision.detail || "";
}

function renderVerification(verification, reportText, decision = null) {
  const verificationResults = verification.results || [];
  const counts = verification.counts || {};
  demoActions.numeric = verificationResults.some((result) => result.claim.metric === "RevenueGrowth");
  demoActions.temporal = periodSelect.value.startsWith("FY")
    && verificationResults.some((result) => result.claim.metric === "Revenue" && result.claim.period?.startsWith("FY"));

  document.getElementById("mid1-trust").textContent =
    verification.trust_score === null ? "N/A" : `${verification.trust_score}%`;
  document.getElementById("mid1-supported").textContent =
    `${counts.TrustworthySupported || 0} / ${counts.Supported || 0}`;
  document.getElementById("mid1-contradicted").textContent = counts.Contradicted || 0;
  document.getElementById("mid1-coverage").textContent = `${Math.round((verification.coverage || 0) * 100)}%`;
  document.getElementById("mid1-temporal").textContent = counts.TemporalFlags || 0;
  document.getElementById("mid1-evidence-flags").textContent = counts.EvidenceFlags || 0;
  renderDecision(decision);

  let position = 0;
  let highlighted = "";
  for (const result of [...verificationResults].sort((a, b) => a.claim.start - b.claim.start)) {
    const claim = result.claim;
    if (claim.start < position || claim.start < 0 || claim.end > reportText.length) continue;
    highlighted += escapeHtml(reportText.slice(position, claim.start));
    const evidenceFlag = (result.issues || []).some((issue) => issue.startsWith("EVIDENCE:"));
    const state = result.temporal_flag || result.verdict === "Contradicted" || evidenceFlag
      ? "contradicted" : result.verdict === "Supported" ? "supported" : "unverifiable";
    highlighted += `<mark class="claim-highlight claim-highlight--${state}" title="${escapeHtml(result.verdict)}">${escapeHtml(reportText.slice(claim.start, claim.end))}</mark>`;
    position = claim.end;
  }
  highlighted += escapeHtml(reportText.slice(position));
  document.getElementById("mid1-highlighted").innerHTML = highlighted || "No numeric claims were extracted.";

  document.getElementById("mid1-claims").innerHTML = verificationResults.map((result) => {
    const claim = result.claim;
    const evidenceFlag = (result.issues || []).some((issue) => issue.startsWith("EVIDENCE:"));
    const state = result.temporal_flag || result.verdict === "Contradicted" || evidenceFlag
      ? "contradicted" : result.verdict === "Supported" ? "supported" : "unverifiable";
    const value = result.expected === null ? "—" : `${result.expected} ${claim.unit}`;
    const issues = [...(result.issues || [])];
    if (result.temporal_flag && !issues.some((issue) => issue.startsWith("TEMPORAL:"))) {
      issues.push("Temporal period mismatch.");
    }
    return `<tr>
      <td>${escapeHtml(claim.text)}</td>
      <td>${escapeHtml(claim.metric || "—")}</td>
      <td>${escapeHtml(claim.period || "—")}</td>
      <td class="verdict--${state}">${escapeHtml(result.verdict)}</td>
      <td>${escapeHtml(value)}</td>
      <td>${escapeHtml(result.evidence_id || "—")}</td>
      <td>${escapeHtml(issues.join("; ") || "—")}</td>
    </tr>`;
  }).join("");

  verifyButton.disabled = !reportInput.value.trim();
  numericButton.disabled = !demoActions.numeric;
  temporalButton.disabled = !demoActions.temporal;
}

function updateResultMeta(period, mode) {
  const company = selectedCompany();
  document.getElementById("mid1-result-company").textContent =
    `${company?.name || selectedTicker} (${selectedTicker})`;
  document.getElementById("mid1-result-meta").textContent =
    `${sourceSelect.value} source · Period ${period} · ${companyData?.facts?.length || 0} evidence records`;
  const modeLabel = mode === "llm" ? "AI Writer (Groq)" : "Template Writer";
  resultMode.textContent = modeLabel;
  modeBadge.textContent = modeLabel;
  modeBadge.hidden = false;
}

async function verifyReport() {
  const text = reportInput.value;
  if (!text.trim()) return;
  setError("");
  setBusy(true, "Verifying claims against the evidence store…");
  try {
    const data = await api(`/api/mid1/companies/${selectedTicker}/verify`, {
      method: "POST",
      body: JSON.stringify({ source: sourceSelect.value, report_text: text }),
    });
    renderVerification(data.verification, text, data.decision);
    statusMessage.textContent = "Verification complete. Each verdict links to the selected source data.";
    const action = data.decision?.action || "WAIT";
    showToast(`Verification complete — ${action} (support ${data.verification.trust_score ?? "N/A"}%)`);
  } catch (error) {
    setError(error.message);
    statusMessage.textContent = "";
    showToast(error.message);
  } finally {
    setBusy(false, statusMessage.textContent);
  }
}

async function generateReport() {
  setError("");
  setBusy(true, "Generating and verifying the report…");
  generateButton.textContent = "Running pipeline…";
  rerunButton.textContent = "Running…";
  try {
    const data = await api(`/api/mid1/companies/${selectedTicker}/generate`, {
      method: "POST",
      body: JSON.stringify({
        source: sourceSelect.value,
        period: periodSelect.value,
        use_llm: useLlm.checked,
      }),
    });
    reportInput.value = data.report_text;
    updateResultMeta(data.period, data.generation_mode);
    renderWarnings(data.checks);
    renderMetrics(data.period);
    renderVerification(data.verification, data.report_text, data.decision);
    statusMessage.textContent = `Report generated for ${data.ticker} ${data.period}; verification complete.`;
    showResults();
    const action = data.decision?.action || "WAIT";
    showToast(`Report ready — ${action} (support ${data.verification.trust_score ?? "N/A"}%)`);
  } catch (error) {
    setError(error.message);
    statusMessage.textContent = "";
    showToast(error.message);
  } finally {
    generateButton.textContent = "Generate report";
    rerunButton.textContent = "Re-run";
    setBusy(false, statusMessage.textContent);
  }
}

async function injectError(action) {
  setError("");
  setBusy(true, "Applying the deliberate demo error…");
  try {
    const data = await api(`/api/mid1/companies/${selectedTicker}/demo-error`, {
      method: "POST",
      body: JSON.stringify({
        source: sourceSelect.value,
        report_text: reportInput.value,
        action,
      }),
    });
    reportInput.value = data.report_text;
    await verifyReport();
  } catch (error) {
    setError(error.message);
    statusMessage.textContent = "";
    showToast(error.message);
  } finally {
    setBusy(false, statusMessage.textContent);
  }
}

async function initialize() {
  try {
    const data = await api("/api/mid1/companies");
    companies = data.companies;
    useLlm.disabled = !data.llm_available;
    useLlm.checked = data.llm_available;
    document.getElementById("mid1-llm-status").textContent = data.llm_available
      ? "AI Writer (Groq) ready."
      : "AI Writer unavailable; Template Writer works offline.";

    companySearch.addEventListener("input", () => renderCompanies(companySearch.value));
    sourceSelect.addEventListener("change", loadCompanyData);
    periodSelect.addEventListener("change", () => {
      invalidateReport();
      renderMetrics(periodSelect.value);
      const company = selectedCompany();
      if (company && periodSelect.value) {
        readyLine.textContent =
          `Ready: ${company.name} · ${sourceSelect.value} · ${periodSelect.value}`;
      }
    });
    generateButton.addEventListener("click", generateReport);
    rerunButton.addEventListener("click", generateReport);
    backButton.addEventListener("click", showLanding);
    verifyButton.addEventListener("click", verifyReport);
    numericButton.addEventListener("click", () => injectError("numeric"));
    temporalButton.addEventListener("click", () => injectError("temporal"));
    reportInput.addEventListener("input", () => {
      verifyButton.disabled = !reportInput.value.trim();
      demoActions = { numeric: false, temporal: false };
      numericButton.disabled = true;
      temporalButton.disabled = true;
    });

    const ctx = window.__MID1_CONTEXT__ || {};
    const requested = (ctx.company_id || "").toUpperCase();
    const preferred =
      (ctx.supported && requested && companies.find((c) => c.ticker === requested)) ||
      companies.find((c) => c.ticker === "AAPL") ||
      companies[0];
    if (preferred) await selectCompany(preferred.ticker);
    else {
      statusMessage.textContent = "No companies available.";
      renderCompanies();
    }
  } catch (error) {
    setError(error.message);
    statusMessage.textContent = "";
  }
}

initialize();
