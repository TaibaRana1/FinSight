/**
 * CCAI frontend router and views — consumes Flask /api/ccai only.
 */
(function () {
  "use strict";

  var viewEl = document.getElementById("ccai-view");
  var statusEl = document.getElementById("ccai-status");
  var roleSelect = document.getElementById("ccai-role-select");
  var CORPUS_LABELS = {
    phase13_unified: "Phase 13 — Multi-Detector",
    phase14_peer: "Phase 14 — Peer Anomaly",
    phase17_experimental: "Phase 17 — Experimental",
  };

  function esc(value) {
    return String(value == null ? "" : value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function fmt(value) {
    if (value === null || value === undefined || value === "") {
      return '<span class="ccai-null">missing</span>';
    }
    return esc(value);
  }

  function fmtNum(value) {
    if (value === null || value === undefined || Number.isNaN(value)) {
      return '<span class="ccai-null">missing</span>';
    }
    return esc(Number(value).toLocaleString());
  }

  /** Phase 4.1 M2 — never coerce null analysis to zero; label comparative rows. */
  function fmtObservationValue(o) {
    var sem = o.value_semantics || {};
    var status = sem.status || "";
    if (status === "analysis_value_present" || (o.analysis_value_pkr != null && o.analysis_value_pkr !== "")) {
      return (
        '<span class="ccai-mono" title="' +
        esc(sem.note || "analysis_value_pkr") +
        '">' +
        fmtNum(o.analysis_value_pkr) +
        '</span> <span class="ccai-muted">analysis PKR</span>'
      );
    }
    if (status === "missing" || o.is_missing) {
      return '<span class="ccai-null" title="' + esc(sem.note || "") + '">missing</span>';
    }
    if (status === "comparative_no_analysis_pkr" || String(o.observation_id || "").indexOf("_CMP_") >= 0) {
      return (
        '<span class="ccai-null" title="' +
        esc(sem.note || "Comparative period — no analysis PKR") +
        '">comparative (no analysis PKR)</span>' +
        (o.observed_value_numeric != null
          ? ' <span class="ccai-muted">observed ' + fmtNum(o.observed_value_numeric) + "</span>"
          : "")
      );
    }
    if (o.observed_value_numeric != null) {
      return (
        '<span class="ccai-null" title="' +
        esc(sem.note || "") +
        '">no analysis PKR</span> <span class="ccai-muted">observed ' +
        fmtNum(o.observed_value_numeric) +
        "</span>"
      );
    }
    return '<span class="ccai-null">no numeric value</span>';
  }

  function evidenceCell(f) {
    var link = f.observation_linkage || {};
    if (f.corpus === "phase14_peer" && !link.linked && !f.evidence_available) {
      return (
        '<span class="ccai-pill ccai-pill--warn" title="' +
        esc(link.note || link.limitation || "Standalone Phase 14 rows lack source_observation_ids") +
        '">OIDs absent (historical)</span>'
      );
    }
    if (f.evidence_available || link.linked) {
      return '<span class="ccai-pill ccai-pill--ok">OIDs linked</span>';
    }
    return '<span class="ccai-pill">unavailable</span>';
  }

  var COMPARE_METRICS = [
    "revenue",
    "total_assets",
    "gross_profit",
    "operating_cash_flow",
    "inventory",
    "cost_of_sales",
  ];
  var MIN_COMPARE_COMPANIES = 2;
  var MIN_PEER_POOL_WARN = 3;

  function corpusPill(corpus, experimental) {
    var label = CORPUS_LABELS[corpus] || corpus || "unknown";
    var cls = experimental || corpus === "phase17_experimental" ? "ccai-pill--exp" : "ccai-pill--info";
    return '<span class="ccai-pill ' + cls + '">' + esc(label) + "</span>";
  }

  function setStatus(kind, message) {
    if (!message) {
      statusEl.hidden = true;
      statusEl.textContent = "";
      statusEl.className = "ccai-status";
      return;
    }
    statusEl.hidden = false;
    statusEl.className = "ccai-status ccai-status--" + (kind || "info");
    statusEl.textContent = message;
  }

  function setLoading(msg) {
    viewEl.innerHTML = '<div class="ccai-loading">' + esc(msg || "Loading…") + "</div>";
  }

  function parseRoute() {
    var path = window.location.pathname.replace(/\/+$/, "") || "/";
    var qs = new URLSearchParams(window.location.search);
    var periodParam = (qs.get("period") || "").trim().toUpperCase();
    var companyParam = (qs.get("company") || qs.get("ticker") || "").trim().toUpperCase();
    if (path === "/ccai") {
      if (companyParam) {
        return { name: "company", params: { ticker: companyParam, period: periodParam } };
      }
      return { name: "dashboard", params: {} };
    }
    var parts = path.split("/").filter(Boolean); // ["ccai", ...]
    if (parts[0] !== "ccai") return { name: "dashboard", params: {} };
    if (parts[1] === "companies" && parts[2]) {
      return { name: "company", params: { ticker: decodeURIComponent(parts[2]).toUpperCase(), period: periodParam } };
    }
    if (parts[1] === "companies") return { name: "companies", params: {} };
    if (parts[1] === "findings" && parts[2]) {
      return {
        name: "finding",
        params: {
          findingId: decodeURIComponent(parts[2]),
          corpus: new URLSearchParams(window.location.search).get("corpus") || "",
        },
      };
    }
    if (parts[1] === "findings") return { name: "findings", params: {} };
    if (parts[1] === "evidence" && parts[2]) {
      return { name: "evidence", params: { evidenceId: decodeURIComponent(parts[2]) } };
    }
    if (parts[1] === "observations") return { name: "observations", params: {} };
    if (parts[1] === "compare") return { name: "compare", params: {} };
    if (parts[1] === "coverage") return { name: "coverage", params: {} };
    if (parts[1] === "limitations") return { name: "limitations", params: {} };
    return { name: "dashboard", params: {} };
  }

  function navigate(href, replace) {
    if (replace) history.replaceState({}, "", href);
    else history.pushState({}, "", href);
    render();
  }

  function markNav(active) {
    document.querySelectorAll(".ccai-nav").forEach(function (el) {
      el.classList.toggle("is-active", el.getAttribute("data-nav") === active);
    });
  }

  function pageHead(title, subtitle, actionsHtml) {
    return (
      '<div class="ccai-page-head">' +
      "<div><h2>" +
      esc(title) +
      "</h2><p>" +
      esc(subtitle) +
      "</p></div>" +
      (actionsHtml || "") +
      "</div>"
    );
  }

  function barChart(items, maxVal, fillClass) {
    var max = maxVal || Math.max.apply(null, items.map(function (i) { return i.value; }).concat([1]));
    return (
      '<div class="ccai-bar-list">' +
      items
        .map(function (item) {
          var pct = Math.max(2, Math.round((item.value / max) * 100));
          return (
            '<div class="ccai-bar-row">' +
            "<span>" +
            esc(item.label) +
            '</span><div class="ccai-bar-track"><div class="ccai-bar-fill ' +
            (fillClass || "") +
            '" style="width:' +
            pct +
            '%"></div></div>' +
            '<span class="ccai-bar-count">' +
            esc(item.value) +
            "</span></div>"
          );
        })
        .join("") +
      "</div>"
    );
  }

  async function renderDashboard() {
    markNav("dashboard");
    setLoading("Loading research overview…");
    var coverage = await CcaiApi.coverage();
    var health = await CcaiApi.health();
    var d = coverage.data;
    var counts = d.finding_counts_by_corpus || {};
    var companies = d.company_coverage || [];
    var industries = {};
    companies.forEach(function (c) {
      // industry not on coverage rows — fetch companies for industry chart
    });
    var companyRes = await CcaiApi.companies();
    (companyRes.data.companies || []).forEach(function (c) {
      var ind = c.industry || "unknown";
      industries[ind] = (industries[ind] || 0) + 1;
    });
    var industryItems = Object.keys(industries)
      .sort()
      .map(function (k) { return { label: k, value: industries[k] }; });

    var findingsPreview = await CcaiApi.findings({
      corpus: "phase13_unified",
      page: 1,
      page_size: 6,
      sort_by: "year",
      sort_order: "desc",
    });

    var healthOk = health.data && health.data.status === "ok";
    viewEl.innerHTML =
      pageHead(
        "Research dashboard",
        "Read-only overview of frozen Phase 13–19 cross-company anomaly research (not a live re-computation). Corpora are listed separately and must not be summed as unique anomalies."
      ) +
      '<div class="ccai-kpis">' +
      kpi("CCAI-selectable companies", d.ccai_selectable_count, "of " + d.research_universe_count + " research universe") +
      kpi("Phase 13 findings", counts.phase13_unified, "Multi-detector corpus") +
      kpi("Phase 14 peer findings", counts.phase14_peer, "Expanded peer corpus") +
      kpi("Phase 17 experimental", counts.phase17_experimental, "Overlay only") +
      kpi("Observations", d.observation_count, "Stage B corrected") +
      kpi("Quarantined records", d.quarantine_count, "Not promoted") +
      kpi("API health", healthOk ? "OK" : "Degraded", "Derived indexes + sources") +
      "</div>" +
      '<div class="ccai-grid-2">' +
      '<section class="ccai-card"><h3>Finding distribution by corpus</h3>' +
      '<p class="ccai-card__meta">Separate research corpora — not a unique total.</p>' +
      barChart(
        [
          { label: "Phase 13", value: counts.phase13_unified || 0 },
          { label: "Phase 14 peer", value: counts.phase14_peer || 0 },
          { label: "Phase 17 exp.", value: counts.phase17_experimental || 0 },
        ],
        null,
        ""
      ) +
      "</section>" +
      '<section class="ccai-card"><h3>Industry coverage</h3>' +
      '<p class="ccai-card__meta">CCAI-selectable issuers by industry.</p>' +
      barChart(industryItems) +
      "</section>" +
      "</div>" +
      '<section class="ccai-card"><h3>Notable Phase 13 findings</h3>' +
      '<p class="ccai-card__meta">Sample from the multi-detector corpus (newest years first).</p>' +
      findingsTable(findingsPreview.data.findings || [], false) +
      '<p style="margin:10px 0 0"><a class="ccai-btn" href="/ccai/findings">Open findings explorer</a></p>' +
      "</section>" +
      '<section class="ccai-card" style="margin-top:14px"><h3>Experimental research indicators</h3>' +
      "<ul class='ccai-list'>" +
      "<li>Phase 17 findings are experimental overlays and do not rewrite canonical gates.</li>" +
      "<li>Evidence page checks are not a visual PDF audit.</li>" +
      "<li>Severity is a heuristic label, not fraud probability.</li>" +
      "</ul>" +
      '<p style="margin:10px 0 0"><a href="/ccai/limitations">Read full research limitations</a></p>' +
      "</section>";
  }

  function kpi(label, value, hint) {
    return (
      '<article class="ccai-kpi"><span class="ccai-kpi__label">' +
      esc(label) +
      '</span><strong class="ccai-kpi__value">' +
      (typeof value === "number" ? esc(value.toLocaleString()) : esc(value)) +
      '</strong><span class="ccai-kpi__hint">' +
      esc(hint || "") +
      "</span></article>"
    );
  }

  function findingsTable(rows, showPager) {
    if (!rows.length) return '<div class="ccai-empty">No findings match the current filters.</div>';
    return (
      '<div class="ccai-table-wrap"><table class="ccai-table"><thead><tr>' +
      "<th>Finding ID</th><th>Company</th><th>Year</th><th>Basis</th><th>Type</th><th>Corpus</th><th>Evidence</th><th>Flags</th>" +
      "</tr></thead><tbody>" +
      rows
        .map(function (f) {
          var href =
            "/ccai/findings/" +
            encodeURIComponent(f.finding_id) +
            (f.corpus ? "?corpus=" + encodeURIComponent(f.corpus) : "");
          return (
            "<tr>" +
            '<td class="ccai-mono"><a href="' +
            esc(href) +
            '">' +
            esc(f.finding_id) +
            "</a></td>" +
            "<td>" +
            esc(f.company_name || f.ticker) +
            ' <span class="ccai-muted">(' +
            esc(f.ticker) +
            ")</span></td>" +
            "<td>" +
            fmt(f.reporting_year) +
            "</td><td>" +
            fmt(f.reporting_basis) +
            "</td><td>" +
            fmt(f.finding_type) +
            "</td><td>" +
            corpusPill(f.corpus, f.experimental) +
            "</td><td>" +
            evidenceCell(f) +
            "</td><td>" +
            (f.experimental ? '<span class="ccai-pill ccai-pill--exp">experimental</span> ' : "") +
            (f.severity ? '<span class="ccai-pill ccai-pill--warn">' + esc(f.severity) + "</span>" : "") +
            "</td></tr>"
          );
        })
        .join("") +
      "</tbody></table></div>"
    );
  }

  async function renderCompanies() {
    markNav("companies");
    setLoading("Loading companies…");
    var qs = new URLSearchParams(window.location.search);
    var params = {
      industry: qs.get("industry") || "",
      year: qs.get("year") || "",
      basis: qs.get("basis") || "",
      finding_availability: qs.get("finding_availability") || "",
    };
    var res = await CcaiApi.companies({
      industry: params.industry || undefined,
      year: params.year || undefined,
      basis: params.basis || undefined,
      finding_availability: params.finding_availability || undefined,
    });
    var rows = res.data.companies || [];
    var q = (qs.get("q") || "").trim().toLowerCase();
    if (q) {
      rows = rows.filter(function (c) {
        return (
          String(c.display_name || "").toLowerCase().indexOf(q) >= 0 ||
          String(c.ticker || "").toLowerCase().indexOf(q) >= 0
        );
      });
    }
    var industries = Array.from(
      new Set((res.data.companies || []).map(function (c) { return c.industry; }).filter(Boolean))
    ).sort();
    // Re-fetch unfiltered for industry options if filtered empty
    if (!industries.length) {
      var all = await CcaiApi.companies();
      industries = Array.from(
        new Set((all.data.companies || []).map(function (c) { return c.industry; }).filter(Boolean))
      ).sort();
    }

    viewEl.innerHTML =
      pageHead("Companies explorer", "CCAI-selectable research issuers from the Phase 2 registry facade.") +
      '<form class="ccai-filters" id="companies-filter">' +
      filterField("q", "Search", qs.get("q") || "", "text") +
      filterSelect("industry", "Industry", industries, params.industry) +
      filterField("year", "Year", params.year, "number") +
      filterField("basis", "Basis", params.basis, "text") +
      filterSelect(
        "finding_availability",
        "Findings",
        [
          { value: "", label: "Any" },
          { value: "true", label: "Has findings" },
          { value: "false", label: "No findings" },
        ],
        params.finding_availability,
        true
      ) +
      '<div class="ccai-btn-row"><button class="ccai-btn ccai-btn--primary" type="submit">Apply</button>' +
      '<button class="ccai-btn" type="button" id="companies-reset">Reset</button></div></form>' +
      '<div class="ccai-table-wrap"><table class="ccai-table"><thead><tr>' +
      "<th>Company</th><th>Ticker</th><th>Industry</th><th>Years</th><th>Bases</th><th>Findings</th><th>Status</th>" +
      "</tr></thead><tbody>" +
      (rows.length
        ? rows
            .map(function (c) {
              return (
                "<tr><td><a href=\"/ccai/companies/" +
                esc(c.ticker) +
                '">' +
                esc(c.display_name) +
                "</a></td><td class=\"ccai-mono\">" +
                esc(c.ticker) +
                "</td><td>" +
                fmt(c.industry) +
                "</td><td class=\"ccai-mono\">" +
                esc((c.available_years || []).join(", ") || "—") +
                "</td><td>" +
                esc((c.available_reporting_bases || []).join(", ") || "—") +
                "</td><td>" +
                (c.finding_availability
                  ? '<span class="ccai-pill ccai-pill--ok">yes</span>'
                  : '<span class="ccai-pill">no</span>') +
                "</td><td>" +
                (c.research_status && c.research_status.phase17_experimental
                  ? '<span class="ccai-pill ccai-pill--exp">phase17</span>'
                  : '<span class="ccai-pill ccai-pill--ok">research</span>') +
                "</td></tr>"
              );
            })
            .join("")
        : '<tr><td colspan="7"><div class="ccai-empty">No companies match these filters.</div></td></tr>') +
      "</tbody></table></div>" +
      '<p class="ccai-muted" style="margin-top:8px">' +
      rows.length +
      " companies shown (API selectable set excludes ADMM shell / PSO catalogue-only).</p>";

    bindFilterForm("companies-filter", "/ccai/companies");
    document.getElementById("companies-reset").onclick = function () {
      navigate("/ccai/companies");
    };
  }

  function filterField(name, label, value, type) {
    return (
      "<label>" +
      esc(label) +
      '<input name="' +
      esc(name) +
      '" type="' +
      esc(type || "text") +
      '" value="' +
      esc(value || "") +
      '"></label>'
    );
  }

  function filterSelect(name, label, options, value, objectMode) {
    var opts = objectMode
      ? options
      : [{ value: "", label: "Any" }].concat(
          options.map(function (o) { return { value: o, label: o }; })
        );
    return (
      "<label>" +
      esc(label) +
      '<select name="' +
      esc(name) +
      '">' +
      opts
        .map(function (o) {
          return (
            '<option value="' +
            esc(o.value) +
            '"' +
            (String(value || "") === String(o.value) ? " selected" : "") +
            ">" +
            esc(o.label) +
            "</option>"
          );
        })
        .join("") +
      "</select></label>"
    );
  }

  function bindFilterForm(id, basePath) {
    var form = document.getElementById(id);
    if (!form) return;
    form.addEventListener("submit", function (ev) {
      ev.preventDefault();
      var fd = new FormData(form);
      var q = new URLSearchParams();
      fd.forEach(function (v, k) {
        if (String(v).trim() !== "") q.set(k, String(v).trim());
      });
      var href = basePath + (q.toString() ? "?" + q.toString() : "");
      navigate(href);
    });
  }

  async function renderCompany(ticker, period) {
    markNav("companies");
    setLoading("Loading company " + ticker + "…");
    var navCtx = (window.__CCAI__ && window.__CCAI__.navContext) || null;
    var res;
    try {
      res = await CcaiApi.company(ticker);
    } catch (err) {
      if (err && (err.status === 404 || err.code === "COMPANY_NOT_FOUND" || err.code === "NOT_FOUND")) {
        var msg =
          (navCtx && navCtx.modules && navCtx.modules.ccai && navCtx.modules.ccai.message) ||
          "CCAI peer analysis is not integrated for " + ticker + ". Use Tier A companies in Company Intelligence.";
        setStatus("warn", msg);
        viewEl.innerHTML =
          '<div class="ccai-card"><h2>Company not covered in CCAI</h2>' +
          '<p class="reporting-notice reporting-notice--warn">' +
          esc(msg) +
          '</p><p><a href="/dossier?company=' +
          encodeURIComponent(ticker) +
          '">Open ' +
          esc(ticker) +
          ' in Company Intelligence (/dossier)</a> · <a href="/ccai">CCAI overview</a></p></div>';
        return;
      }
      throw err;
    }
    var c = res.data;
    var counts = c.finding_counts_by_corpus || {};
    var periodUpper = (period || "").trim().toUpperCase();
    var periodYear = /^\d{4}$/.test(periodUpper.replace(/^FY/, "")) ? Number(periodUpper.replace(/^FY/, "")) : null;
    var availableYears = c.available_years || [];
    var periodSupported = !periodYear || availableYears.indexOf(periodYear) !== -1;
    var findings = await CcaiApi.findings({
      ticker: ticker,
      year: periodSupported && periodYear ? periodYear : undefined,
      page_size: 20,
      sort_by: "year",
      sort_order: "desc",
    });
    var contextNotice = "";
    if (periodUpper && periodUpper !== "ALL") {
      if (periodSupported) {
        contextNotice =
          '<div class="reporting-notice reporting-notice--info">Context: <strong>' +
          esc(ticker) +
          " · " +
          esc(periodUpper) +
          '</strong> · <a href="/ccai/companies/' +
          encodeURIComponent(ticker) +
          '">Show all years</a> · <a href="/dossier?company=' +
          encodeURIComponent(ticker) +
          "&period=" +
          encodeURIComponent(periodUpper) +
          '">Return to Dossier</a></div>';
      } else {
        contextNotice =
          '<div class="reporting-notice reporting-notice--warn">Period <strong>' +
          esc(periodUpper) +
          "</strong> is outside CCAI coverage for " +
          esc(ticker) +
          " (available years: " +
          esc(availableYears.join(", ") || "none") +
          '). <a href="/dossier?company=' +
          encodeURIComponent(ticker) +
          '">Return to Dossier</a></div>';
      }
    } else {
      contextNotice =
        '<div class="reporting-notice reporting-notice--info">Viewing individual CCAI research browser for <strong>' +
        esc(ticker) +
        '</strong> · <a href="/dossier?company=' +
        encodeURIComponent(ticker) +
        '">Open consolidated Financial Intelligence Dossier</a></div>';
    }
    viewEl.innerHTML =
      pageHead(
        c.display_name || ticker,
        "Research overview for " + ticker + " · industry " + (c.industry || "n/a")
      ) +
      contextNotice +
      '<div class="ccai-detail-grid">' +
      dl("Ticker", c.ticker) +
      dl("Industry", c.industry) +
      dl("Peer sector", c.peer_sector) +
      dl("Years", (c.available_years || []).join(", ")) +
      dl("Reporting bases", (c.available_reporting_bases || []).join(", ")) +
      dl("Enterprise mapping", (c.enterprise_tenant_association && c.enterprise_tenant_association.status) || "unmapped") +
      "</div>" +
      '<div class="ccai-grid-2">' +
      '<section class="ccai-card"><h3>Findings by corpus</h3>' +
      barChart([
        { label: "Phase 13", value: counts.phase13_unified || 0 },
        { label: "Phase 14", value: counts.phase14_peer || 0 },
        { label: "Phase 17", value: counts.phase17_experimental || 0 },
      ]) +
      "</section>" +
      '<section class="ccai-card"><h3>Observation coverage</h3>' +
      "<p>Count: <strong>" +
      fmtNum(c.observation_coverage && c.observation_coverage.count) +
      "</strong></p>" +
      "<p>Bases: " +
      esc(((c.observation_coverage && c.observation_coverage.reporting_bases) || []).join(", ") || "—") +
      "</p>" +
      "<p>Years: " +
      esc(((c.observation_coverage && c.observation_coverage.years) || []).join(", ") || "—") +
      "</p>" +
      "<p>Evidence rows linked to company findings: " +
      fmtNum(c.evidence_coverage && c.evidence_coverage.evidence_row_count_for_company_findings) +
      "</p></section></div>" +
      '<section class="ccai-card"><h3>Related findings</h3>' +
      findingsTable(findings.data.findings || []) +
      "</section>" +
      '<section class="ccai-card" style="margin-top:14px"><h3>Research notice</h3>' +
      "<p>" +
      esc((c.disclaimer || "") + " " + ((c.research_limitations && c.research_limitations.banner) || "")) +
      "</p></section>";
  }

  function dl(dt, dd) {
    return "<div class=\"ccai-dl\"><dt>" + esc(dt) + "</dt><dd>" + fmt(dd) + "</dd></div>";
  }

  async function renderFindings() {
    markNav("findings");
    setLoading("Loading findings…");
    var qs = new URLSearchParams(window.location.search);
    var params = {
      ticker: qs.get("ticker") || "",
      industry: qs.get("industry") || "",
      year: qs.get("year") || "",
      basis: qs.get("basis") || "",
      corpus: qs.get("corpus") || "",
      finding_type: qs.get("finding_type") || "",
      severity: qs.get("severity") || "",
      experimental: qs.get("experimental") || "",
      page: qs.get("page") || "1",
      page_size: qs.get("page_size") || "20",
      sort_by: qs.get("sort_by") || "finding_id",
      sort_order: qs.get("sort_order") || "asc",
    };
    var res = await CcaiApi.findings({
      ticker: params.ticker || undefined,
      industry: params.industry || undefined,
      year: params.year || undefined,
      basis: params.basis || undefined,
      corpus: params.corpus || undefined,
      finding_type: params.finding_type || undefined,
      severity: params.severity || undefined,
      experimental: params.experimental || undefined,
      page: params.page,
      page_size: params.page_size,
      sort_by: params.sort_by,
      sort_order: params.sort_order,
    });
    var meta = res.meta || {};
    var p14meta = meta.phase14_observation_linkage;
    var p14banner =
      params.corpus === "phase14_peer" && p14meta
        ? '<div class="ccai-banner" role="note" style="margin-bottom:12px">Phase 14 observation linkage: <strong>' +
          esc(p14meta.observation_ids_linked) +
          "</strong> of <strong>" +
          esc(p14meta.total) +
          "</strong> findings have source observation IDs. " +
          esc(p14meta.conclusion || "") +
          " Unsupported findings are not marked verified.</div>"
        : "";
    viewEl.innerHTML =
      pageHead(
        "Financial findings explorer",
        "Browse Phase 13, Phase 14, and Phase 17 corpora separately. Experimental rows are labelled."
      ) +
      p14banner +
      '<form class="ccai-filters" id="findings-filter">' +
      filterField("ticker", "Ticker", params.ticker) +
      filterField("industry", "Industry", params.industry) +
      filterField("year", "Year", params.year, "number") +
      filterField("basis", "Basis", params.basis) +
      filterSelect(
        "corpus",
        "Corpus",
        [
          { value: "", label: "All (tagged)" },
          { value: "phase13_unified", label: "Phase 13 multi-detector" },
          { value: "phase14_peer", label: "Phase 14 peer" },
          { value: "phase17_experimental", label: "Phase 17 experimental" },
        ],
        params.corpus,
        true
      ) +
      filterField("finding_type", "Finding type", params.finding_type) +
      filterField("severity", "Severity", params.severity) +
      filterSelect(
        "experimental",
        "Experimental",
        [
          { value: "", label: "Any" },
          { value: "true", label: "Yes" },
          { value: "false", label: "No" },
        ],
        params.experimental,
        true
      ) +
      filterSelect(
        "sort_by",
        "Sort by",
        ["finding_id", "ticker", "year", "severity", "corpus", "finding_type"].map(function (v) {
          return { value: v, label: v };
        }),
        params.sort_by,
        true
      ) +
      filterSelect(
        "sort_order",
        "Order",
        [
          { value: "asc", label: "asc" },
          { value: "desc", label: "desc" },
        ],
        params.sort_order,
        true
      ) +
      '<input type="hidden" name="page" value="1">' +
      '<div class="ccai-btn-row"><button class="ccai-btn ccai-btn--primary" type="submit">Apply</button></div></form>' +
      findingsTable(res.data.findings || []) +
      pager(meta, params, "/ccai/findings");

    bindFilterForm("findings-filter", "/ccai/findings");
  }

  function pager(meta, params, basePath) {
    var page = Number(meta.page || 1);
    var totalPages = Number(meta.total_pages || 1);
    var total = Number(meta.total || 0);
    function href(p) {
      var q = new URLSearchParams();
      Object.keys(params).forEach(function (k) {
        if (k === "page") return;
        if (params[k]) q.set(k, params[k]);
      });
      q.set("page", String(p));
      return basePath + "?" + q.toString();
    }
    return (
      '<div class="ccai-pager"><span>Page ' +
      page +
      " of " +
      totalPages +
      " · " +
      total.toLocaleString() +
      " results</span><span>" +
      (page > 1
        ? '<a class="ccai-btn" href="' + esc(href(page - 1)) + '">Previous</a> '
        : "") +
      (page < totalPages
        ? '<a class="ccai-btn" href="' + esc(href(page + 1)) + '">Next</a>'
        : "") +
      "</span></div>"
    );
  }

  async function renderFinding(findingId, corpus) {
    markNav("findings");
    setLoading("Loading finding…");
    try {
      var res = await CcaiApi.finding(findingId, corpus ? { corpus: corpus } : {});
    } catch (err) {
      if (err.code === "AMBIGUOUS_FINDING_ID") {
        var corpora = (err.details && err.details.corpora) || [];
        viewEl.innerHTML =
          pageHead("Ambiguous finding ID", findingId) +
          '<div class="ccai-card"><p>This ID exists in multiple corpora. Choose one:</p><ul class="ccai-list">' +
          corpora
            .map(function (c) {
              return (
                '<li><a href="/ccai/findings/' +
                encodeURIComponent(findingId) +
                "?corpus=" +
                encodeURIComponent(c) +
                '">' +
                esc(CORPUS_LABELS[c] || c) +
                "</a></li>"
              );
            })
            .join("") +
          "</ul></div>";
        return;
      }
      throw err;
    }
    var f = res.data.finding;
    var evidence = res.data.evidence || [];
    var observations = res.data.observations || [];
    viewEl.innerHTML =
      pageHead("Finding detail", f.finding_id) +
      '<div class="ccai-detail-grid">' +
      dl("Company", (f.company_name || "") + " (" + (f.ticker || "") + ")") +
      dl("Year", f.reporting_year) +
      dl("Basis", f.reporting_basis) +
      dl("Type", f.finding_type) +
      dl("Detector", f.detector || f.source_phase) +
      dl("Severity", f.severity) +
      dl("Corpus", CORPUS_LABELS[f.corpus] || f.corpus) +
      dl("Experimental", f.experimental ? "yes" : "no") +
      "</div>" +
      '<section class="ccai-card"><h3>Explanation</h3><div class="ccai-prose">' +
      esc(f.explanation || "No explanation text available.") +
      "</div>" +
      (f.experimental
        ? '<p style="margin-top:10px"><span class="ccai-pill ccai-pill--exp">Experimental finding — not a canonical gate rewrite</span></p>'
        : "") +
      "</section>" +
      '<section class="ccai-card" style="margin-top:14px"><h3>Supporting evidence</h3>' +
      (evidence.length
        ? '<div class="ccai-table-wrap"><table class="ccai-table"><thead><tr><th>Evidence ID</th><th>Metric</th><th>Value</th><th>PDF ref</th><th>Page</th><th>Observation</th></tr></thead><tbody>' +
          evidence
            .map(function (e) {
              return (
                "<tr><td class=\"ccai-mono\"><a href=\"/ccai/evidence/" +
                encodeURIComponent(e.evidence_id) +
                '">' +
                esc(e.evidence_id) +
                "</a></td><td>" +
                fmt(e.metric_name) +
                "</td><td class=\"ccai-mono\">" +
                fmt(e.financial_value) +
                "</td><td class=\"ccai-mono\">" +
                fmt(e.pdf_relative_path || e.source_pdf_reference) +
                "</td><td>" +
                fmt(e.pdf_page) +
                "</td><td class=\"ccai-mono\">" +
                fmt(e.observation_id) +
                "</td></tr>"
              );
            })
            .join("") +
          "</tbody></table></div>"
        : '<div class="ccai-empty">No evidence rows returned for this finding.</div>') +
      "</section>" +
      '<section class="ccai-card" style="margin-top:14px"><h3>Related observations</h3>' +
      observationsBlock(observations) +
      "</section>" +
      '<section class="ccai-card" style="margin-top:14px"><h3>Provenance & limitations</h3>' +
      "<pre class=\"ccai-prose ccai-mono\">" +
      esc(JSON.stringify(f.provenance || {}, null, 2)) +
      "</pre>" +
      "<p>" +
      esc((res.data.disclaimer || "") + " " + ((res.data.research_limitations && res.data.research_limitations.banner) || "")) +
      "</p></section>";
  }

  function observationsBlock(rows) {
    if (!rows.length) return '<div class="ccai-empty">No linked observations.</div>';
    return (
      '<div class="ccai-table-wrap"><table class="ccai-table"><thead><tr>' +
      "<th>Observation ID</th><th>Metric</th><th>Value</th><th>Unit</th><th>Year</th><th>Basis</th>" +
      "</tr></thead><tbody>" +
      rows
        .map(function (o) {
          if (o.unavailable) {
            return (
              '<tr><td class="ccai-mono" colspan="6">' +
              esc(o.observation_id) +
              ' — <span class="ccai-null">unavailable in Stage B store</span></td></tr>'
            );
          }
          return (
            "<tr><td class=\"ccai-mono\">" +
            esc(o.observation_id) +
            "</td><td>" +
            fmt(o.metric_name || o.metric) +
            "</td><td>" +
            fmtObservationValue(o) +
            "</td><td>" +
            fmt(o.unit) +
            "</td><td>" +
            fmt(o.financial_year || o.reporting_year) +
            "</td><td>" +
            fmt(o.reporting_basis) +
            "</td></tr>"
          );
        })
        .join("") +
      "</tbody></table></div>"
    );
  }

  async function renderEvidence(evidenceId) {
    markNav("findings");
    setLoading("Loading evidence…");
    var res = await CcaiApi.evidence(evidenceId);
    var e = res.data;
    viewEl.innerHTML =
      pageHead("Evidence detail", evidenceId) +
      '<div class="ccai-detail-grid">' +
      dl("Finding", e.finding_id) +
      dl("Company", e.company_id) +
      dl("Year", e.reporting_year) +
      dl("Basis", e.reporting_basis) +
      dl("Metric", e.metric_name) +
      dl("Value", e.financial_value) +
      dl("Unit", e.unit) +
      dl("PDF reference", e.source_pdf_reference) +
      dl("Page", e.pdf_page) +
      dl("PDF access", e.pdf_access) +
      dl("Observation", e.observation_id) +
      "</div>" +
      '<section class="ccai-card"><h3>Description</h3><p>' +
      fmt(e.description) +
      "</p><p class=\"ccai-muted\">" +
      esc(e.disclaimer || "Evidence checks are not equivalent to a visual PDF audit.") +
      "</p>" +
      (e.finding_id
        ? '<p><a href="/ccai/findings/' + encodeURIComponent(e.finding_id) + '">Back to finding</a></p>'
        : "") +
      "</section>";
  }

  async function renderObservations() {
    markNav("observations");
    setLoading("Loading observations…");
    var qs = new URLSearchParams(window.location.search);
    var params = {
      ticker: qs.get("ticker") || "",
      metric: qs.get("metric") || "",
      year: qs.get("year") || "",
      basis: qs.get("basis") || "",
      page: qs.get("page") || "1",
      page_size: qs.get("page_size") || "25",
    };
    var res = await CcaiApi.observations({
      ticker: params.ticker || undefined,
      metric: params.metric || undefined,
      year: params.year || undefined,
      basis: params.basis || undefined,
      page: params.page,
      page_size: params.page_size,
    });
    var rows = res.data.observations || [];
    viewEl.innerHTML =
      pageHead(
        "Financial observations",
        "Authoritative Phase 15 Stage B corrected observations. Missing values stay missing — never shown as zero."
      ) +
      '<form class="ccai-filters" id="obs-filter">' +
      filterField("ticker", "Ticker", params.ticker) +
      filterField("metric", "Metric", params.metric) +
      filterField("year", "Year", params.year, "number") +
      filterField("basis", "Basis", params.basis) +
      '<input type="hidden" name="page" value="1">' +
      '<div class="ccai-btn-row"><button class="ccai-btn ccai-btn--primary" type="submit">Apply</button></div></form>' +
      '<div class="ccai-table-wrap"><table class="ccai-table"><thead><tr>' +
      "<th>Observation ID</th><th>Company</th><th>Metric</th><th>Value</th><th>Semantics</th><th>Unit</th><th>Year</th><th>Basis</th><th>Flags</th>" +
      "</tr></thead><tbody>" +
      (rows.length
        ? rows
            .map(function (o) {
              var sem = o.value_semantics || {};
              return (
                "<tr><td class=\"ccai-mono\">" +
                esc(o.observation_id) +
                "</td><td>" +
                esc(o.ticker) +
                "</td><td>" +
                fmt(o.metric) +
                "</td><td>" +
                fmtObservationValue(o) +
                "</td><td><span class=\"ccai-muted\" title=\"" +
                esc(sem.note || "") +
                '">' +
                esc(sem.label || "—") +
                "</span></td><td>" +
                fmt(o.unit) +
                "</td><td>" +
                fmt(o.reporting_year) +
                "</td><td>" +
                fmt(o.reporting_basis) +
                "</td><td>" +
                (o.quarantine_flag && String(o.quarantine_flag).toLowerCase() !== "no"
                  ? '<span class="ccai-pill ccai-pill--warn">quarantine</span>'
                  : "") +
                (o.is_missing ? ' <span class="ccai-pill">missing</span>' : "") +
                "</td></tr>"
              );
            })
            .join("")
        : '<tr><td colspan="9"><div class="ccai-empty">No observations match these filters.</div></td></tr>') +
      "</tbody></table></div>" +
      pager(res.meta || {}, params, "/ccai/observations");
    bindFilterForm("obs-filter", "/ccai/observations");
  }

  function compareCompatibility(details) {
    var industries = details.map(function (d) { return (d.industry || "").toLowerCase(); });
    var peers = details.map(function (d) { return (d.peer_sector || "").toLowerCase(); });
    var industryOk = industries.every(function (i) { return i && i === industries[0]; });
    var peerOk = peers.every(function (p) { return p && p === peers[0]; });
    var yearSets = details.map(function (d) { return new Set(d.available_years || []); });
    var sharedYears = Array.from(yearSets[0] || []).filter(function (y) {
      return yearSets.every(function (s) { return s.has(y); });
    }).sort();
    var basisSets = details.map(function (d) {
      return new Set(d.available_reporting_bases || []);
    });
    var sharedBases = Array.from(basisSets[0] || []).filter(function (b) {
      return basisSets.every(function (s) { return s.has(b); });
    }).sort();
    var blockers = [];
    if (!(industryOk || peerOk)) {
      blockers.push(
        "Industry / peer-sector mismatch — refusing silent cross-industry comparison (" +
          details.map(function (d) { return d.ticker + ":" + (d.industry || "?"); }).join(", ") +
          ")."
      );
    }
    if (details.length < MIN_COMPARE_COMPANIES) {
      blockers.push("Select at least " + MIN_COMPARE_COMPANIES + " companies.");
    }
    if (!sharedYears.length) blockers.push("No overlapping reporting years.");
    if (!sharedBases.length) blockers.push("No overlapping reporting bases.");
    return {
      ok: blockers.length === 0,
      blockers: blockers,
      industryOk: industryOk,
      peerOk: peerOk,
      industry: industries[0] || "",
      peer_sector: peers[0] || "",
      sharedYears: sharedYears,
      sharedBases: sharedBases,
    };
  }

  async function renderCompare() {
    markNav("compare");
    setLoading("Loading comparison workspace…");
    var all = await CcaiApi.companies();
    var companies = all.data.companies || [];
    var qs = new URLSearchParams(window.location.search);
    var selected = new Set(
      (qs.get("tickers") || "")
        .split(",")
        .map(function (s) { return s.trim().toUpperCase(); })
        .filter(Boolean)
    );
    var metric = qs.get("metric") || "revenue";
    if (COMPARE_METRICS.indexOf(metric) < 0) metric = "revenue";

    viewEl.innerHTML =
      pageHead(
        "Company comparison",
        "Peer-compatible research exploration only. Industry/peer-sector, years, and reporting bases must align. No new anomaly scoring."
      ) +
      '<section class="ccai-card"><h3>Select 2–4 peer-compatible companies</h3>' +
      "<p class=\"ccai-muted\">Companies must share the same industry or peer sector. Cross-industry selections are blocked.</p>" +
      '<div class="ccai-compare-pick" id="compare-pick">' +
      companies
        .map(function (c) {
          return (
            '<button type="button" class="ccai-chip' +
            (selected.has(c.ticker) ? " is-on" : "") +
            '" data-ticker="' +
            esc(c.ticker) +
            '" data-industry="' +
            esc(c.industry || "") +
            '" data-peer="' +
            esc(c.peer_sector || "") +
            '" title="' +
            esc((c.industry || "") + " / " + (c.peer_sector || "")) +
            '">' +
            esc(c.ticker) +
            "</button>"
          );
        })
        .join("") +
      "</div>" +
      "<label style=\"display:block;margin:12px 0 8px\">Metric " +
      '<select id="compare-metric">' +
      COMPARE_METRICS.map(function (m) {
        return (
          '<option value="' +
          esc(m) +
          '"' +
          (m === metric ? " selected" : "") +
          ">" +
          esc(m) +
          "</option>"
        );
      }).join("") +
      "</select></label>" +
      '<button class="ccai-btn ccai-btn--primary" id="compare-run" type="button">Compare selected</button>' +
      '<p class="ccai-muted" style="margin-top:8px">Source peer cells are often n=3–4. Treat differences as investigative signals only.</p>' +
      "</section>" +
      '<div id="compare-results"></div>';

    var byTicker = {};
    companies.forEach(function (c) { byTicker[c.ticker] = c; });

    var pick = document.getElementById("compare-pick");
    pick.addEventListener("click", function (ev) {
      var btn = ev.target.closest("[data-ticker]");
      if (!btn) return;
      var t = btn.getAttribute("data-ticker");
      if (selected.has(t)) selected.delete(t);
      else {
        if (selected.size >= 4) {
          setStatus("info", "Select at most 4 companies.");
          return;
        }
        if (selected.size >= 1) {
          var first = byTicker[Array.from(selected)[0]];
          var next = byTicker[t];
          var sameInd =
            first &&
            next &&
            (first.industry || "").toLowerCase() === (next.industry || "").toLowerCase();
          var samePeer =
            first &&
            next &&
            (first.peer_sector || "").toLowerCase() === (next.peer_sector || "").toLowerCase();
          if (!sameInd && !samePeer) {
            setStatus(
              "error",
              "Blocked: " +
                t +
                " is not industry/peer compatible with the current selection."
            );
            return;
          }
        }
        selected.add(t);
      }
      btn.classList.toggle("is-on");
      setStatus(null);
    });

    document.getElementById("compare-run").onclick = async function () {
      var tickers = Array.from(selected);
      var m = document.getElementById("compare-metric").value || "revenue";
      if (tickers.length < MIN_COMPARE_COMPANIES) {
        setStatus("info", "Select at least two peer-compatible companies.");
        return;
      }
      navigate(
        "/ccai/compare?tickers=" +
          encodeURIComponent(tickers.join(",")) +
          "&metric=" +
          encodeURIComponent(m),
        true
      );
      await fillCompareResults(tickers, m, companies);
    };

    if (selected.size >= MIN_COMPARE_COMPANIES) {
      await fillCompareResults(Array.from(selected), metric, companies);
    }
  }

  async function fillCompareResults(tickers, metric, registryCompanies) {
    var host = document.getElementById("compare-results");
    if (!host) return;
    host.innerHTML = '<div class="ccai-loading">Building comparison…</div>';
    metric = metric || "revenue";
    var details = [];
    for (var i = 0; i < tickers.length; i++) {
      details.push((await CcaiApi.company(tickers[i])).data);
    }
    var compat = compareCompatibility(details);
    if (!compat.ok) {
      host.innerHTML =
        '<section class="ccai-card"><h3>Comparison blocked</h3><ul class="ccai-list">' +
        compat.blockers
          .map(function (b) {
            return "<li>" + esc(b) + "</li>";
          })
          .join("") +
        "</ul><p class=\"ccai-muted\">Unrelated companies are not compared silently.</p></section>";
      return;
    }

    var pool =
      (registryCompanies || []).filter(function (c) {
        var ind = (c.industry || "").toLowerCase();
        var peer = (c.peer_sector || "").toLowerCase();
        return (
          (compat.industry && ind === compat.industry) ||
          (compat.peer_sector && peer === compat.peer_sector)
        );
      }).length || tickers.length;

    var year = compat.sharedYears[compat.sharedYears.length - 1];
    var basis = compat.sharedBases[0];
    var obsRows = [];
    var withAnalysis = 0;
    for (var j = 0; j < tickers.length; j++) {
      var obs = await CcaiApi.observations({
        ticker: tickers[j],
        year: year,
        basis: basis,
        metric: metric,
        page_size: 20,
      });
      var rows = obs.data.observations || [];
      var analysisRow = rows.find(function (r) {
        return r.analysis_value_pkr != null && !r.is_missing;
      });
      if (analysisRow) withAnalysis += 1;
      obsRows.push({ ticker: tickers[j], rows: rows, sample: analysisRow || rows[0] || null });
    }

    var coverageOk = withAnalysis >= MIN_COMPARE_COMPANIES;
    var findingBlocks = [];
    for (var k = 0; k < tickers.length; k++) {
      var f = await CcaiApi.findings({
        ticker: tickers[k],
        page_size: 5,
        sort_by: "year",
        sort_order: "desc",
      });
      findingBlocks.push({ ticker: tickers[k], findings: f.data.findings || [] });
    }

    host.innerHTML =
      '<section class="ccai-card"><h3>Alignment (peer-compatible)</h3>' +
      "<p>Industry: <strong>" +
      esc(compat.industry || "—") +
      "</strong> · Peer sector: <strong>" +
      esc(compat.peer_sector || "—") +
      "</strong></p>" +
      "<p>Shared reporting years: <strong>" +
      esc(compat.sharedYears.join(", ")) +
      "</strong></p>" +
      "<p>Shared reporting bases: <strong>" +
      esc(compat.sharedBases.join(", ")) +
      "</strong></p>" +
      "<p>Companies in this comparison: <strong>" +
      tickers.length +
      "</strong> · Registry peer pool size: <strong>" +
      pool +
      "</strong>" +
      (pool < MIN_PEER_POOL_WARN
        ? ' <span class="ccai-pill ccai-pill--warn">small peer pool (n&lt;' +
          MIN_PEER_POOL_WARN +
          ")</span>"
        : "") +
      "</p>" +
      (!coverageOk
        ? '<p class="ccai-pill ccai-pill--warn">Insufficient analysis-value coverage for metric ' +
          esc(metric) +
          " — values below may be missing/comparative.</p>"
        : "") +
      "</section>" +
      '<section class="ccai-card" style="margin-top:14px"><h3>Observation snapshot · ' +
      esc(metric) +
      " · FY" +
      esc(year) +
      " · " +
      esc(basis) +
      "</h3>" +
      '<div class="ccai-table-wrap"><table class="ccai-table"><thead><tr><th>Ticker</th><th>Rows</th><th>Value</th><th>Semantics</th></tr></thead><tbody>' +
      obsRows
        .map(function (block) {
          var sample = block.sample;
          return (
            "<tr><td class=\"ccai-mono\">" +
            esc(block.ticker) +
            "</td><td>" +
            block.rows.length +
            "</td><td>" +
            (sample ? fmtObservationValue(sample) : '<span class="ccai-null">missing</span>') +
            "</td><td>" +
            esc((sample && sample.value_semantics && sample.value_semantics.label) || "—") +
            "</td></tr>"
          );
        })
        .join("") +
      "</tbody></table></div></section>" +
      '<section class="ccai-card" style="margin-top:14px"><h3>Recent findings by company</h3>' +
      findingBlocks
        .map(function (block) {
          return (
            "<h4 style=\"margin:12px 0 6px\">" +
            esc(block.ticker) +
            "</h4>" +
            findingsTable(block.findings)
          );
        })
        .join("") +
      "</section>";
  }

  async function renderCoverage() {
    markNav("coverage");
    setLoading("Loading coverage…");
    var res = await CcaiApi.coverage();
    var d = res.data;
    var counts = d.finding_counts_by_corpus || {};
    viewEl.innerHTML =
      pageHead("Research coverage", "Coverage from Stage B observations and frozen findings, exclusions, and quarantines (read-only research corpus).") +
      '<div class="ccai-kpis">' +
      kpi("Research universe", d.research_universe_count) +
      kpi("CCAI-selectable", d.ccai_selectable_count) +
      kpi("Metadata catalogue", d.metadata_catalogue_count) +
      kpi("Observations", d.observation_count) +
      kpi("Phase 13", counts.phase13_unified) +
      kpi("Phase 14", counts.phase14_peer) +
      kpi("Phase 17 exp.", counts.phase17_experimental) +
      kpi("Quarantines", d.quarantine_count) +
      "</div>" +
      (d.phase14_observation_linkage
        ? '<section class="ccai-card"><h3>Phase 14 observation linkage</h3>' +
          "<p><strong>" +
          esc(d.phase14_observation_linkage.observation_ids_linked) +
          "</strong> of <strong>" +
          esc(d.phase14_observation_linkage.total) +
          "</strong> Phase 14 findings have source observation IDs. " +
          esc(d.phase14_observation_linkage.conclusion || "") +
          "</p><p class=\"ccai-muted\">" +
          esc(d.phase14_observation_linkage.standalone_absent_pattern || "") +
          "</p></section>"
        : "") +
      '<section class="ccai-card" style="margin-top:14px"><h3>Excluded / special-status issuers</h3>' +
      '<div class="ccai-table-wrap"><table class="ccai-table"><thead><tr><th>Decision</th><th>Subject</th><th>Outcome</th><th>Reason</th></tr></thead><tbody>' +
      (d.exclusions || [])
        .map(function (ex) {
          return (
            "<tr><td class=\"ccai-mono\">" +
            esc(ex.decision_id) +
            "</td><td>" +
            esc(ex.subject) +
            "</td><td>" +
            esc(ex.decision) +
            "</td><td>" +
            esc(ex.reason) +
            "</td></tr>"
          );
        })
        .join("") +
      "</tbody></table></div>" +
      '<p class="ccai-muted">Excluded ≠ quarantined ≠ experimental. These statuses are not interchangeable.</p></section>' +
      '<section class="ccai-card" style="margin-top:14px"><h3>Company-level coverage</h3>' +
      '<div class="ccai-table-wrap"><table class="ccai-table"><thead><tr><th>Company</th><th>CCAI</th><th>Shell</th><th>Years</th><th>Bases</th><th>Phase17</th></tr></thead><tbody>' +
      (d.company_coverage || [])
        .map(function (c) {
          return (
            "<tr><td class=\"ccai-mono\">" +
            esc(c.company_id) +
            "</td><td>" +
            (c.ccai_available ? "yes" : "no") +
            "</td><td>" +
            (c.shell_only ? "yes" : "no") +
            "</td><td class=\"ccai-mono\">" +
            esc((c.reporting_periods || []).join(", ")) +
            "</td><td>" +
            esc((c.reporting_bases || []).join(", ")) +
            "</td><td>" +
            (c.phase17_experimental ? "yes" : "no") +
            "</td></tr>"
          );
        })
        .join("") +
      "</tbody></table></div></section>";
  }

  async function renderLimitations() {
    markNav("limitations");
    var coverage = await CcaiApi.coverage();
    var limits = coverage.data.research_limitations || [];
    viewEl.innerHTML =
      pageHead(
        "Research limitations",
        "Disclosures for academic demonstration. CCAI is not a fraud verdict system."
      ) +
      '<section class="ccai-card"><p><strong>Notice:</strong> Financial anomalies are research signals that may require further investigation. They are not proof of fraud or financial misconduct.</p></section>' +
      '<div class="ccai-limitations" style="margin-top:12px">' +
      [
        ["No labelled fraud ground truth", "Precision, recall, and false-positive rates are not reported."],
        ["Small peer groups", "Leave-one-out peer cells may be n=3–4, elevating uncertainty."],
        ["Reporting-basis comparability", "Separate vs unconsolidated harmonization can mix labelling variants."],
        ["R5 CapEx proxy", "Cross-statement R5 is CapEx vs total assets — not a PPE roll-forward."],
        ["Severity ≠ fraud probability", "Heuristic labels are not calibrated risk scores."],
        ["Evidence ≠ visual PDF audit", "Page references come from observation records, not re-OCR."],
        ["Phase 17 is experimental", "Experimental overlays do not rewrite canonical eligibility gates."],
      ]
        .map(function (pair) {
          return (
            '<section class="ccai-card"><h3>' +
            esc(pair[0]) +
            "</h3><p>" +
            esc(pair[1]) +
            "</p></section>"
          );
        })
        .join("") +
      "</div>" +
      (limits.length
        ? '<section class="ccai-card" style="margin-top:12px"><h3>API-provided limitation keys</h3><ul class="ccai-list">' +
          limits
            .map(function (l) {
              return "<li><strong>" + esc(l.id || l) + "</strong> — " + esc(l.message || "") + "</li>";
            })
            .join("") +
          "</ul></section>"
        : "");
  }

  async function render() {
    setStatus(null);
    var route = parseRoute();
    try {
      if (route.name === "dashboard") await renderDashboard();
      else if (route.name === "companies") await renderCompanies();
      else if (route.name === "company") await renderCompany(route.params.ticker, route.params.period);
      else if (route.name === "findings") await renderFindings();
      else if (route.name === "finding") await renderFinding(route.params.findingId, route.params.corpus);
      else if (route.name === "evidence") await renderEvidence(route.params.evidenceId);
      else if (route.name === "observations") await renderObservations();
      else if (route.name === "compare") await renderCompare();
      else if (route.name === "coverage") await renderCoverage();
      else if (route.name === "limitations") await renderLimitations();
      else await renderDashboard();
    } catch (err) {
      var msg = err && err.message ? err.message : "Unexpected CCAI UI error.";
      setStatus("error", msg);
      viewEl.innerHTML =
        '<div class="ccai-empty"><strong>Unable to load this view.</strong><br>' +
        esc(msg) +
        (err && err.code ? " (" + esc(err.code) + ")" : "") +
        "</div>";
    }
  }

  function initChrome() {
    if (roleSelect) {
      roleSelect.value = CcaiApi.getRole();
      roleSelect.addEventListener("change", function () {
        CcaiApi.setRole(roleSelect.value);
        render();
      });
    }
    var ent = document.getElementById("ccai-enterprise-link");
    var origin = (window.__CCAI__ && window.__CCAI__.enterpriseOrigin) || "";
    if (ent && origin) {
      ent.hidden = false;
      ent.classList.remove("hidden");
      ent.href = origin.replace(/\/$/, "") + "/";
    }
    document.querySelectorAll(".ccai-nav").forEach(function (a) {
      a.addEventListener("click", function (ev) {
        // let browser handle modified clicks
        if (ev.metaKey || ev.ctrlKey || ev.shiftKey || ev.altKey) return;
        ev.preventDefault();
        navigate(a.getAttribute("href"));
      });
    });
    viewEl.addEventListener("click", function (ev) {
      var a = ev.target.closest("a[href^='/ccai']");
      if (!a) return;
      if (ev.metaKey || ev.ctrlKey || ev.shiftKey || ev.altKey) return;
      ev.preventDefault();
      navigate(a.getAttribute("href"));
    });
    window.addEventListener("popstate", render);
  }

  initChrome();
  render();
})();
