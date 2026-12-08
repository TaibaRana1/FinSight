/* Cause Identification Phase 7 analyst SPA */
(function () {
  "use strict";

  var viewEl = document.getElementById("causes-view");
  var statusEl = document.getElementById("causes-status");
  var state = {
    companies: [],
    coverage: null,
    filters: {
      ticker: "",
      financial_year: "",
      metric: "",
      classification: "",
      impact_category: "",
    },
  };

  function esc(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function fmtPkr(v) {
    if (v === null || v === undefined || v === "") return "n/a";
    var n = Number(v);
    if (!isFinite(n)) return esc(v);
    var sign = n < 0 ? "-" : "";
    return sign + "PKR " + Math.abs(n).toLocaleString(undefined, { maximumFractionDigits: 0 });
  }

  function fmtPct(v, valid) {
    if (!valid || v === null || v === undefined || v === "") return "withheld";
    var n = Number(v);
    if (!isFinite(n)) return "withheld";
    return (n >= 0 ? "+" : "") + n.toFixed(2) + "%";
  }

  function pillClass(kind, value) {
    if (kind === "anomaly") {
      return value === "ANOMALOUS" ? "causes-pill--anomalous" : "causes-pill--watch";
    }
    if (kind === "contrib") {
      if (value === "DIRECT_MATHEMATICAL") return "causes-pill--math";
      if (value === "PARTIAL_MATHEMATICAL") return "causes-pill--partial";
      return "causes-pill--assoc";
    }
    if (kind === "impact") {
      if (String(value).indexOf("RELIEF") >= 0) return "causes-pill--relief";
      if (value === "INSUFFICIENT_EVIDENCE") return "causes-pill--insuff";
      return "causes-pill--watch";
    }
    return "";
  }

  function setStatus(msg, isError) {
    if (!msg) {
      statusEl.hidden = true;
      statusEl.textContent = "";
      return;
    }
    statusEl.hidden = false;
    statusEl.className =
      "causes-status " + (isError ? "causes-status--error" : "causes-status--ok");
    statusEl.textContent = msg;
  }

  function setActiveNav(name) {
    document.querySelectorAll(".causes-nav").forEach(function (a) {
      a.classList.toggle("is-active", a.getAttribute("data-nav") === name);
    });
  }

  function route() {
    var path = location.pathname.replace(/\/+$/, "") || "/causes";
    var params = new URLSearchParams(location.search);
    var periodParam = (params.get("period") || "").trim().toUpperCase();
    var companyParam = (params.get("company") || params.get("ticker") || "").trim().toUpperCase();
    if (path === "/causes") {
      if (companyParam) {
        return { name: "company", ticker: companyParam, period: periodParam };
      }
      return { name: "overview", period: periodParam };
    }
    if (path === "/causes/explorer") return { name: "explorer" };
    if (path === "/causes/coverage") return { name: "coverage" };
    if (path === "/causes/limitations") return { name: "limitations" };
    var mCompany = path.match(/^\/causes\/company\/([^/]+)$/);
    if (mCompany) {
      return { name: "company", ticker: decodeURIComponent(mCompany[1]).toUpperCase(), period: periodParam };
    }
    var mDetail = path.match(/^\/causes\/anomaly\/(.+)$/);
    if (mDetail) return { name: "detail", id: decodeURIComponent(mDetail[1]) };
    return { name: "overview", period: periodParam };
  }

  function navigate(href) {
    history.pushState({}, "", href);
    render();
  }

  async function render() {
    var r = route();
    setActiveNav(
      r.name === "company" || r.name === "detail" ? (r.name === "detail" ? "explorer" : "overview") : r.name
    );
    try {
      if (r.name === "overview") await renderOverview();
      else if (r.name === "company") await renderCompany(r.ticker, r.period);
      else if (r.name === "explorer") await renderExplorer();
      else if (r.name === "detail") await renderDetail(r.id);
      else if (r.name === "coverage") await renderCoverage();
      else if (r.name === "limitations") renderLimitations();
    } catch (err) {
      viewEl.innerHTML =
        '<div class="causes-panel"><h2>Unable to load</h2><p class="causes-muted">' +
        esc(err.message || String(err)) +
        "</p></div>";
      setStatus(err.message || String(err), true);
    }
  }

  async function ensureCompanies() {
    if (state.companies.length) return;
    var data = await CausesApi.companies();
    state.companies = data.companies || [];
  }

  async function renderOverview() {
    setStatus("");
    await ensureCompanies();
    var cards = state.companies
      .map(function (c) {
        return (
          '<a class="causes-card" href="/causes/company/' +
          encodeURIComponent(c.ticker) +
          '">' +
          "<h3>" +
          esc(c.ticker) +
          "</h3>" +
          "<p>" +
          esc(c.company_name) +
          " · " +
          esc(c.reporting_basis) +
          "</p>" +
          "<p>Periods: " +
          esc((c.periods || []).join(", ")) +
          "</p>" +
          "<p><span class=\"causes-pill causes-pill--anomalous\">ANOMALOUS " +
          esc(c.anomalous_count) +
          '</span> <span class="causes-pill causes-pill--watch">WATCH ' +
          esc(c.watch_count) +
          "</span></p>" +
          "<p>Explanations " +
          esc(c.explanation_count) +
          " · Impacts " +
          esc(c.interpretation_count) +
          " · Evidence rows " +
          esc(c.evidence_row_count) +
          "</p>" +
          "</a>"
        );
      })
      .join("");

    viewEl.innerHTML =
      '<div class="causes-panel">' +
      "<h2>Company overview</h2>" +
      '<p class="causes-muted">Core tracked metrics only. Counts reflect stored analysis outputs.</p>' +
      '<div class="causes-company-cards">' +
      (cards || '<div class="causes-empty">No companies available.</div>') +
      "</div></div>";

    viewEl.querySelectorAll(".causes-card").forEach(function (a) {
      a.addEventListener("click", function (ev) {
        ev.preventDefault();
        navigate(a.getAttribute("href"));
      });
    });
  }

  async function renderCompany(ticker, period) {
    setStatus("");
    var navCtx = (window.__CAUSES__ || {}).navContext;
    var c;
    try {
      c = await CausesApi.company(ticker);
    } catch (err) {
      if (err && err.status === 404) {
        var msg =
          (navCtx && navCtx.modules && navCtx.modules.causes && navCtx.modules.causes.message) ||
          "Cause Identification is not integrated for " + ticker + ". Only Tier A companies are covered.";
        setStatus(msg, true);
        viewEl.innerHTML =
          '<a class="causes-back" href="/causes">← All covered Tier A companies</a>' +
          '<div class="causes-panel"><h2>Company not covered in Anomaly Causes</h2>' +
          '<p class="reporting-notice reporting-notice--warn">' +
          esc(msg) +
          '</p><p><a href="/dossier?company=' +
          encodeURIComponent(ticker) +
          '">Open ' +
          esc(ticker) +
          " in Company Intelligence (/dossier)</a></p></div>";
        bindBack();
        return;
      }
      throw err;
    }

    var periodUpper = (period || "").trim().toUpperCase();
    var periodYear = periodUpper.replace(/^FY/, "");
    var availableLabels = (c.periods || []).map(function (y) { return "FY" + y; });
    var periodSupported = !periodUpper || periodUpper === "ALL" || availableLabels.indexOf(periodUpper) !== -1;
    var contextNotice = "";
    if (periodUpper && periodUpper !== "ALL") {
      if (periodSupported) {
        contextNotice =
          '<div class="reporting-notice reporting-notice--info">Context: <strong>' +
          esc(c.ticker) +
          " · " +
          esc(periodUpper) +
          '</strong> · <a href="/causes/explorer?ticker=' +
          encodeURIComponent(c.ticker) +
          "&year=" +
          encodeURIComponent(periodYear) +
          '">Filter Anomaly Explorer to ' +
          esc(periodUpper) +
          '</a> · <a href="/dossier?company=' +
          encodeURIComponent(c.ticker) +
          "&period=" +
          encodeURIComponent(periodUpper) +
          '">Return to Dossier</a></div>';
      } else {
        contextNotice =
          '<div class="reporting-notice reporting-notice--warn">Period <strong>' +
          esc(periodUpper) +
          "</strong> is not covered in Cause Identification for " +
          esc(c.ticker) +
          ". Available periods: " +
          esc(availableLabels.join(", ") || "none") +
          '. <a href="/dossier?company=' +
          encodeURIComponent(c.ticker) +
          '">Return to Dossier</a></div>';
      }
    } else {
      contextNotice =
        '<div class="reporting-notice reporting-notice--info">Viewing individual Cause Identification browser for <strong>' +
        esc(c.ticker) +
        '</strong> · <a href="/dossier?company=' +
        encodeURIComponent(c.ticker) +
        '">Open consolidated Financial Intelligence Dossier</a></div>';
    }

    var periods = (c.periods_detail || [])
      .map(function (p) {
        var rowLabel = "FY" + p.financial_year;
        var activeStyle = periodSupported && periodUpper === rowLabel ? ' style="background:#eef5f9;font-weight:600;"' : "";
        return (
          "<tr" +
          activeStyle +
          " data-href=\"/causes/explorer?ticker=" +
          encodeURIComponent(c.ticker) +
          "&year=" +
          encodeURIComponent(p.financial_year) +
          '">' +
          "<td class=\"causes-mono\">FY" +
          esc(p.financial_year) +
          "</td>" +
          "<td>" +
          esc(p.anomaly_count) +
          "</td>" +
          "<td><span class=\"causes-pill causes-pill--anomalous\">" +
          esc(p.anomalous_count) +
          "</span></td>" +
          "<td><span class=\"causes-pill causes-pill--watch\">" +
          esc(p.watch_count) +
          "</span></td>" +
          "<td>" +
          esc(p.interpretation_count) +
          "</td>" +
          "<td>" +
          esc((p.impact_categories || []).join(", ")) +
          "</td>" +
          "</tr>"
        );
      })
      .join("");

    viewEl.innerHTML =
      '<a class="causes-back" href="/causes">← All companies</a>' +
      contextNotice +
      '<div class="causes-panel">' +
      "<h2>" +
      esc(c.ticker) +
      " · " +
      esc(c.company_name) +
      "</h2>" +
      '<p class="causes-muted">Reporting basis: ' +
      esc(c.reporting_basis) +
      "</p>" +
      '<div class="causes-grid">' +
      stat("Anomalies", c.anomaly_count) +
      stat("ANOMALOUS", c.anomalous_count) +
      stat("WATCH", c.watch_count) +
      stat("Explanations", c.explanation_count) +
      stat("Impacts", c.interpretation_count) +
      stat("Evidence rows", c.evidence_row_count) +
      "</div></div>" +
      '<div class="causes-panel"><h3>Financial periods</h3>' +
      '<div class="causes-table-wrap"><table class="causes-table"><thead><tr>' +
      "<th>Period</th><th>Anomalies</th><th>ANOMALOUS</th><th>WATCH</th><th>Impacts</th><th>Impact categories</th>" +
      "</tr></thead><tbody>" +
      (periods || '<tr><td colspan="6">No periods</td></tr>') +
      "</tbody></table></div>" +
      '<p class="causes-section-note">Click a period row to open the anomaly explorer with that filter.</p></div>';

    bindBack();
    bindRowNav();
  }

  function stat(label, value) {
    return (
      '<div class="causes-stat"><span class="causes-stat__label">' +
      esc(label) +
      '</span><div class="causes-stat__value">' +
      esc(value) +
      "</div></div>"
    );
  }

  async function renderExplorer() {
    setStatus("");
    await ensureCompanies();
    var params = new URLSearchParams(location.search);
    state.filters.ticker = params.get("ticker") || state.filters.ticker || "";
    state.filters.financial_year = params.get("year") || state.filters.financial_year || "";
    state.filters.metric = params.get("metric") || state.filters.metric || "";
    state.filters.classification =
      params.get("classification") || state.filters.classification || "";
    state.filters.impact_category =
      params.get("impact_category") || state.filters.impact_category || "";

    var cov = state.coverage || (await CausesApi.coverage());
    state.coverage = cov;
    var metrics = cov.metrics || [];
    var impacts = cov.impact_categories || [];
    var years = cov.periods || [];

    var data = await CausesApi.anomalies({
      ticker: state.filters.ticker || undefined,
      financial_year: state.filters.financial_year || undefined,
      metric: state.filters.metric || undefined,
      classification: state.filters.classification || undefined,
      impact_category: state.filters.impact_category || undefined,
    });

    var rows = (data.anomalies || [])
      .map(function (a) {
        return (
          "<tr data-href=\"/causes/anomaly/" +
          encodeURIComponent(a.explanation_id) +
          '">' +
          "<td>" +
          esc(a.ticker) +
          "</td>" +
          "<td class=\"causes-mono\">FY" +
          esc(a.financial_year) +
          "</td>" +
          "<td>" +
          esc(a.target_metric) +
          "</td>" +
          "<td><span class=\"causes-pill " +
          pillClass("anomaly", a.anomaly_classification) +
          '">' +
          esc(a.anomaly_classification) +
          "</span></td>" +
          "<td class=\"causes-mono\">" +
          esc(fmtPkr(a.previous_value)) +
          "</td>" +
          "<td class=\"causes-mono\">" +
          esc(fmtPkr(a.current_value)) +
          "</td>" +
          "<td class=\"causes-mono\">" +
          esc(fmtPkr(a.absolute_change)) +
          "</td>" +
          "<td class=\"causes-mono\">" +
          esc(fmtPct(a.percentage_change, a.percentage_change_valid)) +
          "</td>" +
          "<td>" +
          esc((a.impact_categories || []).join(", ") || "—") +
          "</td>" +
          "</tr>"
        );
      })
      .join("");

    viewEl.innerHTML =
      '<div class="causes-panel"><h2>Anomaly explorer</h2>' +
      '<p class="causes-muted">Classifications come from stored analysis and are not recalculated in the UI.</p>' +
      '<div class="causes-filters" id="causes-filters">' +
      filterSelect("ticker", "Company", [""].concat(state.companies.map(function (c) { return c.ticker; })), state.filters.ticker) +
      filterSelect("financial_year", "Year", [""].concat(years.map(String)), state.filters.financial_year) +
      filterSelect("metric", "Metric", [""].concat(metrics), state.filters.metric) +
      filterSelect("classification", "Class", ["", "ANOMALOUS", "WATCH"], state.filters.classification) +
      filterSelect("impact_category", "Impact", [""].concat(impacts), state.filters.impact_category) +
      "</div>" +
      '<p class="causes-muted">' +
      esc(data.count || 0) +
      " anomalies</p>" +
      '<div class="causes-table-wrap"><table class="causes-table"><thead><tr>' +
      "<th>Company</th><th>Year</th><th>Metric</th><th>Class</th><th>Previous</th><th>Current</th><th>Abs Δ</th><th>%</th><th>Impact</th>" +
      "</tr></thead><tbody>" +
      (rows || '<tr><td colspan="9"><div class="causes-empty">No anomalies match these filters.</div></td></tr>') +
      "</tbody></table></div></div>";

    document.getElementById("causes-filters").addEventListener("change", function (ev) {
      var t = ev.target;
      if (!t.name) return;
      state.filters[t.name] = t.value;
      var q = new URLSearchParams();
      Object.keys(state.filters).forEach(function (k) {
        if (state.filters[k]) {
          var key = k === "financial_year" ? "year" : k;
          q.set(key, state.filters[k]);
        }
      });
      navigate("/causes/explorer" + (q.toString() ? "?" + q.toString() : ""));
    });
    bindRowNav();
  }

  function filterSelect(name, label, options, selected) {
    return (
      "<label>" +
      esc(label) +
      '<select name="' +
      esc(name) +
      '">' +
      options
        .map(function (o) {
          var v = o == null ? "" : String(o);
          return (
            '<option value="' +
            esc(v) +
            '"' +
            (String(selected) === v ? " selected" : "") +
            ">" +
            esc(v || "All") +
            "</option>"
          );
        })
        .join("") +
      "</select></label>"
    );
  }

  async function renderDetail(id) {
    setStatus("");
    var d = await CausesApi.anomalyDetail(id);
    var a = d.anomaly || {};
    var ex = d.explanation || {};
    var contribHtml = (d.contributions || [])
      .map(function (c) {
        var note = "";
        if (c.is_partial_mathematical) {
          note = '<div class="causes-callout--warn causes-callout">Partial bridge — not a complete accounting identity.</div>';
        }
        if (c.is_associative_only) {
          note = '<div class="causes-callout causes-callout--warn">Associative only — not a direct mathematical contribution.</div>';
        }
        return (
          "<tr><td>" +
          esc(c.component_metric) +
          '</td><td><span class="causes-pill ' +
          pillClass("contrib", c.contribution_classification) +
          '">' +
          esc(c.contribution_classification) +
          "</span></td><td>" +
          esc(c.contribution_direction) +
          '</td><td class="causes-mono">' +
          esc(fmtPkr(c.signed_contribution)) +
          "</td><td>" +
          esc(c.reconciliation_status) +
          '</td><td class="causes-mono">' +
          esc(c.contribution_id) +
          "</td></tr>" +
          (note ? '<tr><td colspan="6">' + note + "</td></tr>" : "")
        );
      })
      .join("");

    var relHtml = (d.relationships || [])
      .map(function (r) {
        return (
          "<tr><td>" +
          esc(r.relationship_name || r.relationship_id) +
          "</td><td>" +
          esc(r.target_metric) +
          " ↔ " +
          esc(r.related_metric) +
          '</td><td><span class="causes-pill causes-pill--assoc">' +
          esc(r.classification) +
          "</span></td><td>" +
          esc(r.interpretation) +
          '</td><td class="causes-mono">' +
          esc(r.relationship_result_id) +
          "</td></tr>"
        );
      })
      .join("");

    var phase5Weak =
      ex.classification === "UNRESOLVED" ||
      ex.classification === "INSUFFICIENT_EVIDENCE";
    var impactHtml = (d.impacts || [])
      .map(function (i) {
        var isInsuff = !!i.is_insufficient_evidence;
        var panelNote = phase5Weak
          ? '<p class="causes-section-note"><strong>Not a confirmed cause.</strong> Explanation status is ' +
            esc(ex.classification) +
            ". The panel below is a directional <em>potential financial implication</em> only. It does not identify or prove why the anomaly occurred.</p>"
          : '<p class="causes-section-note">Potential financial implication of the observed movement. Separate from the explanation above. Not proof of causation.</p>';
        var implicationLabel = isInsuff
          ? "Insufficient-evidence outcome"
          : "Potential implication (not a confirmed cause)";
        return (
          '<div class="causes-panel">' +
          "<h3>Potential financial impact</h3>" +
          panelNote +
          '<p><span class="causes-pill ' +
          pillClass("impact", i.impact_category) +
          '">' +
          esc(i.impact_category) +
          "</span> · severity " +
          esc(i.impact_severity) +
          " · evidence " +
          esc(i.evidence_completeness) +
          "</p>" +
          '<div class="causes-callout"><strong>Observed facts</strong><br>' +
          esc(i.observed_facts) +
          "</div>" +
          '<div class="causes-callout"><strong>Historical comparison</strong><br>' +
          esc(i.historical_comparison) +
          "</div>" +
          '<div class="causes-callout causes-callout--warn"><strong>' +
          implicationLabel +
          "</strong><br>" +
          esc(i.explanation) +
          "</div>" +
          '<p class="causes-muted">Limitations: ' +
          esc(i.limitations) +
          "</p>" +
          '<p class="causes-mono">Evidence IDs: ' +
          esc(i.supporting_evidence_ids) +
          "</p></div>"
        );
      })
      .join("");

    if (!impactHtml) {
      impactHtml =
        '<div class="causes-panel"><h3>Potential financial impact</h3><div class="causes-empty">No impact interpretation linked.</div></div>';
    }

    var evidenceHtml = (d.evidence || [])
      .map(function (e) {
        return (
          "<tr><td>" +
          esc(e.evidence_source) +
          "</td><td>" +
          esc(e.evidence_type) +
          '</td><td class="causes-mono">' +
          esc(e.evidence_id) +
          "</td><td>" +
          esc(e.metric) +
          "</td><td>" +
          esc(e.classification) +
          "</td><td>" +
          esc(e.notes) +
          "</td></tr>"
        );
      })
      .join("");

    var srcHtml = (d.source_references || [])
      .map(function (s) {
        return (
          "<tr><td>" +
          esc(s.period_role) +
          '</td><td class="causes-mono">' +
          esc(s.observation_id) +
          "</td><td>" +
          esc(s.source_document || "— (path not present on record)") +
          "</td><td>" +
          esc(s.source_page == null ? "—" : s.source_page) +
          "</td><td>" +
          esc(s.financial_period) +
          "</td><td>" +
          esc(s.metric) +
          "</td></tr>"
        );
      })
      .join("");

    viewEl.innerHTML =
      '<a class="causes-back" href="/causes/explorer">← Anomaly explorer</a>' +
      '<div class="causes-panel">' +
      "<h2>" +
      esc(a.ticker) +
      " · " +
      esc(a.target_metric) +
      " · FY" +
      esc(a.financial_year) +
      "</h2>" +
      '<p><span class="causes-pill ' +
      pillClass("anomaly", a.anomaly_classification) +
      '">' +
      esc(a.anomaly_classification) +
      "</span> · basis " +
      esc(a.reporting_basis) +
      ' · <span class="causes-mono">' +
      esc(a.anomaly_id) +
      "</span></p>" +
      '<div class="causes-grid">' +
      stat("Previous", fmtPkr(a.previous_value)) +
      stat("Current", fmtPkr(a.current_value)) +
      stat("Absolute Δ", fmtPkr(a.absolute_change)) +
      stat("% change", fmtPct(a.percentage_change, a.percentage_change_valid)) +
      "</div></div>" +
      '<div class="causes-panel"><h3>Evidence-grounded explanation</h3>' +
      '<p class="causes-section-note">This is the anomaly-explanation layer. Accounting contributions and cross-statement associations below support or limit this explanation. Potential financial impact is a separate panel and is not itself a cause finding.</p>' +
      '<p class="causes-muted">Classification: ' +
      esc(ex.classification) +
      " · strength " +
      esc(ex.evidence_strength) +
      " · pattern " +
      esc(ex.phase3_classification) +
      "</p>" +
      '<div class="causes-callout">' +
      esc(ex.narrative) +
      "</div>" +
      '<p class="causes-muted">Limitations: ' +
      esc(ex.limitations) +
      "</p>" +
      '<p class="causes-muted">Unresolved: ' +
      esc(ex.unresolved_questions) +
      "</p></div>" +
      '<div class="causes-panel"><h3>Contribution analysis</h3>' +
      '<p class="causes-section-note">Direct / Partial / Associative / Unsupported labels are preserved. Associative is never shown as direct math.</p>' +
      '<div class="causes-table-wrap"><table class="causes-table"><thead><tr>' +
      "<th>Component</th><th>Classification</th><th>Direction</th><th>Signed contribution</th><th>Reconciliation</th><th>Ref</th>" +
      "</tr></thead><tbody>" +
      (contribHtml || '<tr><td colspan="6">No component contributions for this anomaly.</td></tr>') +
      "</tbody></table></div></div>" +
      '<div class="causes-panel"><h3>Cross-statement relationships</h3>' +
      '<p class="causes-section-note">Associations are contextual only, not causation.</p>' +
      '<div class="causes-table-wrap"><table class="causes-table"><thead><tr>' +
      "<th>Relationship</th><th>Metrics</th><th>Class</th><th>Interpretation</th><th>Ref</th>" +
      "</tr></thead><tbody>" +
      (relHtml || '<tr><td colspan="5">No linked cross-statement relationships.</td></tr>') +
      "</tbody></table></div></div>" +
      impactHtml +
      '<div class="causes-panel"><h3>Evidence ledger</h3>' +
      '<div class="causes-table-wrap"><table class="causes-table"><thead><tr>' +
      "<th>Source</th><th>Type</th><th>Evidence ID</th><th>Metric</th><th>Class</th><th>Notes</th>" +
      "</tr></thead><tbody>" +
      (evidenceHtml || '<tr><td colspan="6">No evidence rows.</td></tr>') +
      "</tbody></table></div></div>" +
      '<div class="causes-panel"><h3>Source documents</h3>' +
      '<p class="causes-section-note">Paths and pages appear only when present on stored analysis records. Missing paths are not fabricated.</p>' +
      '<div class="causes-table-wrap"><table class="causes-table"><thead><tr>' +
      "<th>Role</th><th>Observation ID</th><th>Document</th><th>Page</th><th>Period</th><th>Metric</th>" +
      "</tr></thead><tbody>" +
      (srcHtml || '<tr><td colspan="6">No source document references available.</td></tr>') +
      "</tbody></table></div></div>";

    bindBack();
  }

  async function renderCoverage() {
    setStatus("");
    var cov = await CausesApi.coverage();
    state.coverage = cov;
    var p5 = cov.phase5_summary || {};
    var p6 = cov.phase6_summary || {};
    viewEl.innerHTML =
      '<div class="causes-panel"><h2>Coverage</h2>' +
      '<div class="causes-grid">' +
      stat("Companies", (cov.companies || []).length) +
      stat("Periods", (cov.periods || []).join(", ")) +
      stat("Explanations", p5.explanations_assembled) +
      stat("ANOMALOUS", p5.anomalous_considered) +
      stat("WATCH", p5.watch_considered) +
      stat("Impacts", p6.interpretations_generated) +
      stat("Insufficient impact", p6.insufficient_evidence_cases) +
      "</div>" +
      '<h3>Impact categories</h3><pre class="causes-mono">' +
      esc(JSON.stringify(p6.impact_category_counts || {}, null, 2)) +
      "</pre>" +
      '<h3>Explanation classes</h3><pre class="causes-mono">' +
      esc(JSON.stringify(p5.classification_counts || {}, null, 2)) +
      "</pre></div>";
  }

  function renderLimitations() {
    setStatus("");
    viewEl.innerHTML =
      '<div class="causes-panel"><h2>Limitations</h2>' +
      '<ul class="causes-list">' +
      "<li>Presentation only: analytical outputs are stored and not recalculated in the UI.</li>" +
      "<li>Explanations and impact text are not rewritten by generative models.</li>" +
      "<li>Cross-statement associations are not causation.</li>" +
      "<li>Partial mathematical bridges remain explicitly partial.</li>" +
      "<li>Potential financial impact is not a confirmed anomaly cause, especially when explanation status is UNRESOLVED or INSUFFICIENT_EVIDENCE.</li>" +
      "<li>Impact severity follows documented rules; the UI does not invent rankings.</li>" +
      "<li>Source PDF paths appear only when stored on analysis records.</li>" +
      "<li>Access control is simulated for demonstration and is not production authentication.</li>" +
      "<li>Core tracked universe only (8 companies / 15 metrics).</li>" +
      "<li>This view is separate from Cross-Company Intelligence.</li>" +
      "</ul></div>";
  }

  function bindBack() {
    var a = viewEl.querySelector(".causes-back");
    if (!a) return;
    a.addEventListener("click", function (ev) {
      ev.preventDefault();
      navigate(a.getAttribute("href"));
    });
  }

  function bindRowNav() {
    viewEl.querySelectorAll("tr[data-href]").forEach(function (tr) {
      tr.addEventListener("click", function () {
        navigate(tr.getAttribute("data-href"));
      });
    });
  }

  function wireChrome() {
    document.querySelectorAll(".causes-nav").forEach(function (a) {
      a.addEventListener("click", function (ev) {
        ev.preventDefault();
        navigate(a.getAttribute("href"));
      });
    });
    var role = document.getElementById("causes-role-select");
    if (role) role.addEventListener("change", function () { render(); });

    var ent = document.getElementById("causes-enterprise-link");
    var origin = (window.__CAUSES__ || {}).enterpriseOrigin;
    if (ent && origin) {
      ent.hidden = false;
      ent.classList.remove("hidden");
      ent.href = origin;
    }
  }

  window.addEventListener("popstate", render);
  wireChrome();
  CausesApi.health()
    .then(function () {
      setStatus("");
      return render();
    })
    .catch(function (err) {
      setStatus(err.message || String(err), true);
      viewEl.innerHTML =
        '<div class="causes-panel"><h2>API unavailable</h2><p class="causes-muted">' +
        esc(err.message || String(err)) +
        "</p></div>";
    });
})();
