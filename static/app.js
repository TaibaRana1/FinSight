const landing = document.getElementById("landing");
const results = document.getElementById("results");
const companyGrid = document.getElementById("company-grid");
const companySearch = document.getElementById("company-search");
const generateBtn = document.getElementById("generate-btn");
const rerunBtn = document.getElementById("rerun-btn");
const backBtn = document.getElementById("back-btn");
const readyLine = document.getElementById("ready-line");
const landingError = document.getElementById("landing-error");
const modeBadge = document.getElementById("mode-badge");
const reportArticle = document.getElementById("report-article");
const scoreArc = document.getElementById("score-arc");
const scoreNumber = document.getElementById("score-number");
const scoreCaption = document.getElementById("score-caption");
const scoreBreakdown = document.getElementById("score-breakdown");
const temporalList = document.getElementById("temporal-list");
const issueFilters = document.getElementById("issue-filters");
const auditList = document.getElementById("audit-list");
const claimLedger = document.getElementById("claim-ledger");
const toast = document.getElementById("toast");

const ARC_CIRCUMFERENCE = 327;
let companies = [];
let selectedId = null;
let toastTimer = null;

function escapeHtml(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  }[c]));
}

function showToast(message) {
  toast.textContent = message;
  toast.classList.add("toast--show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => toast.classList.remove("toast--show"), 3200);
}

function setLandingError(message) {
  landingError.textContent = message || "";
  landingError.hidden = !message;
}

function selectedCompany() {
  return companies.find((c) => c.id === selectedId) || null;
}

function renderCompanies(filter = "") {
  const q = filter.trim().toLowerCase();
  const filtered = companies.filter((c) => {
    if (!q) return true;
    return [c.name, c.ticker, c.sector].join(" ").toLowerCase().includes(q);
  });

  if (!filtered.length) {
    companyGrid.innerHTML = `<p class="message">No companies match that search.</p>`;
    return;
  }

  companyGrid.innerHTML = filtered.map((c) => `
    <button type="button" class="company-card ${c.id === selectedId ? "company-card--selected" : ""}"
      role="option" aria-selected="${c.id === selectedId}" data-id="${escapeHtml(c.id)}">
      <span class="company-card__ticker">${escapeHtml(c.ticker)}</span>
      <span>
        <span class="company-card__name">${escapeHtml(c.name)}</span>
        <span class="company-card__meta">${escapeHtml(c.sector || "Sample company")}</span>
      </span>
    </button>
  `).join("");

  companyGrid.querySelectorAll(".company-card").forEach((el) => {
    el.addEventListener("click", () => selectCompany(el.dataset.id));
  });
}

function selectCompany(id) {
  selectedId = id;
  const company = selectedCompany();
  generateBtn.disabled = !company;
  readyLine.textContent = company
    ? `Ready: ${company.name} (hardcoded statements, news & market data)`
    : "Select a company to continue.";
  renderCompanies(companySearch.value);
}

async function loadCompanies() {
  try {
    const res = await fetch("/api/companies");
    if (!res.ok) throw new Error("Could not load companies.");
    companies = await res.json();
    selectCompany(companies[0]?.id || null);
  } catch (error) {
    setLandingError(error.message);
    readyLine.textContent = "";
  }
}

function buildReportHtml(reportText, allClaims) {
  const blocks = reportText.trim().split("\n\n");
  const title = blocks.shift();
  let html = `<h1>${escapeHtml(title)}</h1>`;
  const sorted = [...allClaims].sort((a, b) => b.sentence.length - a.sentence.length);

  for (const block of blocks) {
    const lines = block.split("\n");
    const heading = lines.shift();
    let escaped = escapeHtml(lines.join(" "));
    for (const claim of sorted) {
      const needle = escapeHtml(claim.sentence);
      if (needle && escaped.includes(needle)) {
        const span = `<span class="claim-mark claim-mark--${claim.status}" data-claim-id="${claim.id}">${needle}</span>`;
        escaped = escaped.split(needle).join(span);
      }
    }
    html += `<h2>${escapeHtml(heading)}</h2><p>${escaped}</p>`;
  }
  return html;
}

function fmtValue(v, unit) {
  if (v === null || v === undefined) return "—";
  if (unit === "money") return `$${(v / 1_000_000).toLocaleString(undefined, { maximumFractionDigits: 1 })}M`;
  if (unit === "percent") return `${v}%`;
  return `${v}`;
}

function renderLedger(numericClaims, evaluativeClaims) {
  const rows = [];
  for (const c of numericClaims) {
    rows.push({
      id: c.id,
      status: c.status,
      sentence: c.sentence,
      metric: c.metric,
      period: c.evidence?.period_used || c.period || "—",
      detail: renderNumericDetail(c),
    });
  }
  for (const c of evaluativeClaims) {
    rows.push({
      id: c.id,
      status: c.status,
      sentence: c.sentence,
      metric: "evaluative claim",
      period: "—",
      detail: `<p class="reason-note">${escapeHtml(c.reason)}</p>`,
    });
  }

  claimLedger.innerHTML = rows.map((r) => `
    <div class="ledger-row" data-row-id="${r.id}">
      <div class="ledger-row__head" data-toggle="${r.id}">
        <span class="status-chip status-chip--${r.status}">${r.status}</span>
        <span class="ledger-row__sentence">${escapeHtml(r.sentence)}</span>
        <span class="ledger-row__metric">${escapeHtml(r.metric)}</span>
        <span class="ledger-row__period">${escapeHtml(r.period)}</span>
      </div>
      <div class="ledger-row__detail">${r.detail}</div>
    </div>
  `).join("");

  claimLedger.querySelectorAll("[data-toggle]").forEach((el) => {
    el.addEventListener("click", () => {
      const row = el.closest(".ledger-row");
      row.classList.toggle("ledger-row--open");
      highlightClaim(el.dataset.toggle);
    });
  });
}

function renderNumericDetail(c) {
  const claimedFmt = fmtValue(c.value, c.unit);
  const truthFmt = fmtValue(c.true_value, c.unit === "money" ? "money" : c.unit === "percent" ? "percent" : null);
  const valueClass = c.status === "MISMATCH" ? "evidence-field__value--mismatch"
    : c.status === "VERIFIED" ? "evidence-field__value--verified" : "";

  let fields = `
    <div>
      <div class="evidence-field__label">Report claims</div>
      <div class="evidence-field__value">${claimedFmt}</div>
    </div>
    <div>
      <div class="evidence-field__label">Ground truth</div>
      <div class="evidence-field__value ${valueClass}">${truthFmt}</div>
    </div>
    <div>
      <div class="evidence-field__label">Period used</div>
      <div class="evidence-field__value">${escapeHtml(c.evidence?.period_used || "—")}</div>
    </div>
  `;
  if (c.evidence?.computation) {
    fields += `
    <div>
      <div class="evidence-field__label">Computation</div>
      <div class="evidence-field__value">${escapeHtml(c.evidence.computation)}</div>
    </div>`;
  }
  let html = `<div class="evidence-grid">${fields}</div>`;
  if (c.reason) html += `<p class="reason-note">${escapeHtml(c.reason)}</p>`;
  return html;
}

function highlightClaim(claimId) {
  document.querySelectorAll(".claim-mark").forEach((el) => el.classList.remove("claim-mark--active"));
  const el = document.querySelector(`.claim-mark[data-claim-id="${claimId}"]`);
  if (el) {
    el.classList.add("claim-mark--active");
    el.scrollIntoView({ behavior: "smooth", block: "center" });
  }
}

function countTemporal(temporalFlags) {
  return (temporalFlags.claim_flags?.length || 0) + (temporalFlags.news_flags?.length || 0);
}

function renderIssues(data) {
  const mismatches = data.numeric_claims.filter((c) => c.status === "MISMATCH");
  const unverifiable = [
    ...data.numeric_claims.filter((c) => c.status === "UNVERIFIABLE"),
    ...data.evaluative_claims,
  ];
  const temporal = [
    ...data.temporal_flags.claim_flags.map((f) => ({ ...f, kind: "Claim" })),
    ...data.temporal_flags.news_flags.map((f) => ({ ...f, kind: "News" })),
  ];
  const total = mismatches.length + unverifiable.length + temporal.length;

  issueFilters.innerHTML = `
    <span class="filter-chip filter-chip--active">Total ${total}</span>
    <span class="filter-chip">Calc ${mismatches.length}</span>
    <span class="filter-chip">Unsupported ${unverifiable.length}</span>
    <span class="filter-chip">Temporal ${temporal.length}</span>
  `;

  const cards = [];
  for (const c of mismatches) {
    cards.push(`
      <div class="flag flag--high">
        <div class="flag__meta">calculation_error · ${escapeHtml(c.metric)}</div>
        <div>${escapeHtml(c.reason || c.sentence)}</div>
      </div>
    `);
  }
  for (const c of unverifiable) {
    cards.push(`
      <div class="flag">
        <div class="flag__meta">unsupported · ${escapeHtml(c.metric || "evaluative")}</div>
        <div>${escapeHtml(c.reason || c.sentence)}</div>
      </div>
    `);
  }
  for (const f of temporal) {
    cards.push(`
      <div class="flag flag--${f.severity === "high" ? "high" : ""}">
        <div class="flag__meta">${f.kind} · ${escapeHtml(f.severity)} severity${f.news_date ? " · " + escapeHtml(f.news_date) : ""}</div>
        <div>${escapeHtml(f.reason)}</div>
      </div>
    `);
  }

  temporalList.innerHTML = cards.length
    ? cards.join("")
    : `<p class="no-flags">No temporal inconsistencies or conflicts detected in this run.</p>`;
}

function renderAudit(injectedErrors) {
  if (!injectedErrors || injectedErrors.length === 0) {
    auditList.innerHTML = `<p class="no-flags">No demo injection metadata was returned for this run.</p>`;
    return;
  }
  auditList.innerHTML = injectedErrors.map((e) => `
    <div class="audit-item"><b>${escapeHtml(e.error_type || e.type || "injection")}</b><br>${escapeHtml(e.description || JSON.stringify(e))}</div>
  `).join("");
}

function reliabilityLabel(score) {
  const formula = "POC weighted deduction (not Mid-2 claim support %)";
  if (score < 50) return `Low reliability — multiple material issues · ${formula}`;
  if (score < 80) return `Moderate reliability — review flagged claims · ${formula}`;
  return `High reliability — few material issues · ${formula}`;
}

function renderScore(score) {
  const pct = score.score / 100;
  const offset = ARC_CIRCUMFERENCE * (1 - pct);
  let color = "#0F766E";
  if (score.score < 50) color = "#C2413B";
  else if (score.score < 80) color = "#B45309";
  scoreArc.style.stroke = color;
  requestAnimationFrame(() => {
    scoreArc.style.strokeDashoffset = offset;
  });
  animateNumber(scoreNumber, score.score);
  scoreCaption.textContent = reliabilityLabel(score.score);
  scoreBreakdown.innerHTML = score.breakdown.length
    ? score.breakdown.map((b) => `<li><span>${escapeHtml(b.label)} (${b.count})</span><span>−${b.points_deducted}</span></li>`).join("")
    : `<li><span>No deductions this run</span><span>—</span></li>`;
}

function animateNumber(el, target) {
  const start = performance.now();
  const duration = 900;
  function tick(now) {
    const t = Math.min(1, (now - start) / duration);
    const eased = 1 - Math.pow(1 - t, 3);
    el.textContent = Math.round(target * eased);
    if (t < 1) requestAnimationFrame(tick);
  }
  requestAnimationFrame(tick);
}

function showResults() {
  landing.hidden = true;
  results.hidden = false;
  window.scrollTo({ top: 0, behavior: "smooth" });
}

function showLanding() {
  results.hidden = true;
  landing.hidden = false;
  window.scrollTo({ top: 0, behavior: "smooth" });
}

function renderResult(data) {
  const company = data.company;
  const score = data.trust_score;
  const temporalCount = countTemporal(data.temporal_flags);
  const errors = score.mismatch_count + score.unverifiable_count + score.evaluative_count + temporalCount;

  document.getElementById("result-company").textContent = `${company.name} (${company.ticker})`;
  document.getElementById("result-meta").textContent =
    `${company.sector || "Sample"} · Latest filing ${data.latest_period} · fictional sample data · deliberate ~8% revenue inflation in template report`;
  modeBadge.textContent =
    data.generation_mode === "llm"
      ? "LLM report"
      : "Template report · controlled revenue demo";

  document.getElementById("kpi-trust").textContent = Math.round(score.score);
  document.getElementById("kpi-verified").textContent =
    `${score.verified_count}/${score.total_numeric_claims}`;
  document.getElementById("kpi-errors").textContent = errors;
  document.getElementById("kpi-temporal").textContent = temporalCount;

  const allClaims = [...data.numeric_claims, ...data.evaluative_claims];
  reportArticle.innerHTML = buildReportHtml(data.report_text, allClaims);
  reportArticle.querySelectorAll(".claim-mark").forEach((el) => {
    el.addEventListener("click", () => {
      const id = el.dataset.claimId;
      highlightClaim(id);
      const row = claimLedger.querySelector(`.ledger-row[data-row-id="${id}"]`);
      if (row) {
        row.classList.add("ledger-row--open");
        row.scrollIntoView({ behavior: "smooth", block: "center" });
      }
    });
  });

  renderLedger(data.numeric_claims, data.evaluative_claims);
  renderIssues(data);
  renderAudit(data._debug_injected_errors);
  renderScore(score);
  showResults();
  showToast(`Pipeline complete — trust score ${Math.round(score.score)}`);
}

async function generateReport() {
  const company = selectedCompany();
  if (!company) return;

  setLandingError("");
  generateBtn.disabled = true;
  rerunBtn.disabled = true;
  generateBtn.textContent = "Running pipeline…";
  rerunBtn.textContent = "Running…";
  readyLine.textContent = `Running verification for ${company.name}…`;

  try {
    const res = await fetch(`/api/companies/${company.id}/generate`, { method: "POST" });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "Report generation failed.");
    renderResult(data);
  } catch (error) {
    setLandingError(error.message);
    showToast(error.message);
    if (!results.classList.contains("hidden")) {
      /* stay on results if re-run failed */
    } else {
      showLanding();
    }
  } finally {
    generateBtn.disabled = !selectedId;
    rerunBtn.disabled = false;
    generateBtn.textContent = "Generate & verify report";
    rerunBtn.textContent = "Re-run";
    const current = selectedCompany();
    readyLine.textContent = current
      ? `Ready: ${current.name} (hardcoded statements, news & market data)`
      : "Select a company to continue.";
  }
}

companySearch.addEventListener("input", () => renderCompanies(companySearch.value));
generateBtn.addEventListener("click", generateReport);
rerunBtn.addEventListener("click", generateReport);
backBtn.addEventListener("click", showLanding);

loadCompanies();
