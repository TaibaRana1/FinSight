/* Anomaly Cause Analysis: progressive investigation workflow. */
(function () {
  "use strict";

  var viewEl = document.getElementById("causes-view");
  var statusEl = document.getElementById("causes-status");
  var state = {
    companies: [],
    selection: { ticker: "", yearFrom: "", yearTo: "" },
    anomalies: [],
    lastDetail: null,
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
    if (valid === false) return "Not calculated";
    if (v === null || v === undefined || v === "") return "n/a";
    var n = Number(v);
    if (!isFinite(n)) return "n/a";
    return (n >= 0 ? "+" : "") + n.toFixed(2) + "%";
  }

  function pctNote(valid) {
    if (valid === false) {
      return "Percentage change is not calculated when the prior-period value is zero or negative for this metric.";
    }
    return "";
  }

  function fmtMetric(m) {
    return String(m || "")
      .replace(/_/g, " ")
      .replace(/\b\w/g, function (c) {
        return c.toUpperCase();
      });
  }

  var EXPENSE_LIKE = {
    cost_of_sales: true,
    finance_cost: true,
    administrative_expenses: true,
  };

  function isExpenseLike(metric) {
    return !!EXPENSE_LIKE[String(metric || "")];
  }

  function businessDirectionPhrase(metric, prev, curr, direction) {
    var label = fmtMetric(metric);
    var p = Number(prev);
    var c = Number(curr);
    if (isExpenseLike(metric) && isFinite(p) && isFinite(c)) {
      var pMag = Math.abs(p);
      var cMag = Math.abs(c);
      if (cMag > pMag) {
        return label + " rose in absolute terms (higher expense burden)";
      }
      if (cMag < pMag) {
        return label + " fell in absolute terms (lower expense burden)";
      }
      return label + " was unchanged in absolute terms";
    }
    var dir = String(direction || "").toUpperCase();
    if (dir === "INCREASE") return label + " increased";
    if (dir === "DECREASE") return label + " decreased";
    if (dir === "UNCHANGED") return label + " was unchanged";
    return label + " changed";
  }

  function shortDocName(path) {
    if (!path) return "";
    var parts = String(path).replace(/\\/g, "/").split("/");
    return parts[parts.length - 1] || path;
  }

  function cleanExplanationText(text) {
    var t = String(text || "").trim();
    if (!t) return "";
    // Drop repeated section labels the LLM sometimes echoes
    t = t.replace(/\*\*/g, "");
    t = t.replace(/PRIMARY_REASON\s*:?/gi, "");
    t = t.replace(/EXPLANATION\s*:?/gi, "");
    t = t.replace(/EVIDENCE_STATUS\s*:?/gi, "");
    t = t.replace(/CAVEAT\s*:?/gi, "");
    t = t.replace(/Partially Supported|Supported|Unresolved|Possible/gi, function (m, offset) {
      return offset === 0 ? m : "";
    });
    // Keep technical IDs out of the analyst narrative
    t = t.replace(/`[^`]+`/g, "");
    t = t.replace(/\b(?:EXP|AID|CHG|P[0-9]|FCCL|KOHC|KTML|NCL|MLCF|DGKC|SYS|KML)::[A-Za-z0-9:_-]+/g, "");
    t = t.replace(/\b[A-Z]{2,}_FY\d{4}_[A-Za-z0-9_]+/g, "");
    // Collapse duplicate consecutive paragraphs
    var paras = t
      .split(/\n+/)
      .map(function (p) {
        return p.trim();
      })
      .filter(Boolean);
    var unique = [];
    paras.forEach(function (p) {
      if (!unique.length || unique[unique.length - 1].toLowerCase() !== p.toLowerCase()) {
        unique.push(p);
      }
    });
    t = unique.join(" ").replace(/\s+/g, " ").trim();
    if (t.length > 520) {
      var cut = t.slice(0, 520);
      var last = Math.max(cut.lastIndexOf(". "), cut.lastIndexOf("; "));
      t = last > 180 ? cut.slice(0, last + 1) : cut + "…";
    }
    return t;
  }

  function impactFamily(category) {
    var c = String(category || "").toUpperCase();
    if (c.indexOf("PROFIT") >= 0 || c.indexOf("MARGIN") >= 0 || c.indexOf("EARN") >= 0) {
      return "profitability";
    }
    if (c.indexOf("LIQUID") >= 0 || c.indexOf("WORKING") >= 0) return "liquidity";
    if (c.indexOf("CASH") >= 0) return "cash_flow";
    if (
      c.indexOf("DEBT") >= 0 ||
      c.indexOf("SOLVEN") >= 0 ||
      c.indexOf("POSITION") >= 0 ||
      c.indexOf("LEVERAGE") >= 0
    ) {
      return "financial_position";
    }
    if (c.indexOf("INSUFFICIENT") >= 0) return "insufficient";
    return "other";
  }

  function titleCaseAnomaly(a) {
    var metric = fmtMetric(a.metric || a.target_metric);
    var dir = String(a.change_direction || a.direction || "").toLowerCase();
    if (dir.indexOf("decreas") >= 0 || dir.indexOf("declin") >= 0 || dir === "down") {
      return metric + " declined";
    }
    if (dir.indexOf("increas") >= 0 || dir === "up") {
      return metric + " increased";
    }
    return metric + " anomaly";
  }

  function pillClass(kind, value) {
    if (kind === "anomaly") {
      return value === "ANOMALOUS" || String(value).toLowerCase() === "high" || String(value).toLowerCase() === "critical"
        ? "causes-pill--anomalous"
        : "causes-pill--watch";
    }
    if (kind === "source") {
      return value === "temporal" ? "causes-pill--math" : "causes-pill--assoc";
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

  function loading(label) {
    viewEl.innerHTML =
      '<div class="causes-loading" role="status">' + esc(label || "Loading…") + "</div>";
  }

  function companyByTicker(ticker) {
    return state.companies.find(function (c) {
      return c.ticker === ticker;
    });
  }

  function yearsForCompany(ticker) {
    var c = companyByTicker(ticker);
    return (c && c.periods ? c.periods.slice() : []).map(Number).filter(isFinite).sort(function (a, b) {
      return a - b;
    });
  }

  function yearInRange(year, from, to) {
    var y = Number(year);
    if (!isFinite(y)) return false;
    var f = from === "" || from == null ? -Infinity : Number(from);
    var t = to === "" || to == null ? Infinity : Number(to);
    return y >= f && y <= t;
  }

  function route() {
    var path = location.pathname.replace(/\/+$/, "") || "/causes";
    var params = new URLSearchParams(location.search);
    var company = (params.get("company") || params.get("ticker") || "").trim().toUpperCase();
    var yearFrom = (params.get("year_from") || params.get("from") || "").trim();
    var yearTo = (params.get("year_to") || params.get("to") || params.get("year") || "").trim();
    if (path === "/causes/coverage") return { name: "coverage" };
    if (path === "/causes/limitations") return { name: "limitations" };
    var mCcai = path.match(/^\/causes\/peer\/(.+)$/);
    if (mCcai) {
      return {
        name: "peer",
        id: decodeURIComponent(mCcai[1]),
        corpus: params.get("corpus") || "",
        ticker: company,
      };
    }
    var mDetail = path.match(/^\/causes\/anomaly\/(.+)$/);
    if (mDetail) {
      return { name: "detail", id: decodeURIComponent(mDetail[1]), ticker: company };
    }
    if (path === "/causes/anomalies" || (path === "/causes" && params.get("view") === "anomalies")) {
      return { name: "anomalies", ticker: company, yearFrom: yearFrom, yearTo: yearTo };
    }
    return { name: "select", ticker: company, yearFrom: yearFrom, yearTo: yearTo };
  }

  function navigate(href) {
    history.pushState({}, "", href);
    render();
  }

  function selectionQuery(extra) {
    var q = new URLSearchParams();
    if (state.selection.ticker) q.set("company", state.selection.ticker);
    if (state.selection.yearFrom) q.set("year_from", state.selection.yearFrom);
    if (state.selection.yearTo) q.set("year_to", state.selection.yearTo);
    Object.keys(extra || {}).forEach(function (k) {
      if (extra[k] !== undefined && extra[k] !== null && extra[k] !== "") q.set(k, extra[k]);
    });
    var s = q.toString();
    return s ? "?" + s : "";
  }

  async function ensureCompanies() {
    if (state.companies.length) return;
    var data = await CausesApi.companies();
    state.companies = (data.companies || []).slice().sort(function (a, b) {
      return String(a.ticker).localeCompare(String(b.ticker));
    });
  }

  function workflowSteps(active) {
    var steps = [
      { id: "select", label: "1. Select company" },
      { id: "anomalies", label: "2. Detected anomalies" },
      { id: "investigate", label: "3. Investigation" },
    ];
    return (
      '<ol class="causes-steps" aria-label="Investigation workflow">' +
      steps
        .map(function (s) {
          return (
            '<li class="causes-steps__item' +
            (s.id === active ? " is-active" : "") +
            '">' +
            esc(s.label) +
            "</li>"
          );
        })
        .join("") +
      "</ol>"
    );
  }

  function stat(label, value) {
    return (
      '<div class="causes-stat"><span class="causes-stat__label">' +
      esc(label) +
      '</span><span class="causes-stat__value">' +
      value +
      "</span></div>"
    );
  }

  /* ---------------- Selection state ---------------- */

  async function renderSelect(r) {
    setStatus("");
    setActiveNav("workflow");
    await ensureCompanies();
    if (r.ticker) state.selection.ticker = r.ticker;
    if (r.yearFrom) state.selection.yearFrom = r.yearFrom;
    if (r.yearTo) state.selection.yearTo = r.yearTo;

    var ticker = state.selection.ticker;
    var years = yearsForCompany(ticker);
    if (ticker && years.length) {
      if (!state.selection.yearFrom || years.indexOf(Number(state.selection.yearFrom)) < 0) {
        state.selection.yearFrom = String(years[0]);
      }
      if (!state.selection.yearTo || years.indexOf(Number(state.selection.yearTo)) < 0) {
        state.selection.yearTo = String(years[years.length - 1]);
      }
    } else if (!ticker) {
      state.selection.yearFrom = "";
      state.selection.yearTo = "";
    }

    var companyOptions =
      '<option value="">Select a company…</option>' +
      state.companies
        .map(function (c) {
          return (
            '<option value="' +
            esc(c.ticker) +
            '"' +
            (c.ticker === ticker ? " selected" : "") +
            ">" +
            esc(c.ticker) +
            " · " +
            esc(c.company_name) +
            "</option>"
          );
        })
        .join("");

    var yearOpts = function (selected) {
      if (!years.length) return '<option value="">No periods available</option>';
      return years
        .map(function (y) {
          return (
            '<option value="' +
            y +
            '"' +
            (String(selected) === String(y) ? " selected" : "") +
            ">FY" +
            y +
            "</option>"
          );
        })
        .join("");
    };

    var c = companyByTicker(ticker);
    var summary = c
      ? '<p class="causes-muted">' +
        esc(c.company_name) +
        " · reporting basis " +
        esc(c.reporting_basis) +
        " · available periods FY" +
        esc(years.join(", FY")) +
        " · stored anomalies " +
        esc(c.anomaly_count) +
        "</p>"
      : '<p class="causes-muted">Only companies with stored Cause Identification outputs are listed.</p>';

    viewEl.innerHTML =
      workflowSteps("select") +
      '<div class="causes-panel causes-hero-panel">' +
      "<h2>Anomaly Cause Analysis</h2>" +
      "<p>Select a covered company and financial year range, then load anomalies already detected by Temporal Anomaly Intelligence and Cross-Company Intelligence. No manual figures are required.</p>" +
      '<div class="causes-select-grid">' +
      '<label class="causes-field"><span>Company</span><select id="causes-company">' +
      companyOptions +
      "</select></label>" +
      '<label class="causes-field"><span>Period from</span><select id="causes-year-from"' +
      (ticker ? "" : " disabled") +
      ">" +
      yearOpts(state.selection.yearFrom) +
      "</select></label>" +
      '<label class="causes-field"><span>Period to</span><select id="causes-year-to"' +
      (ticker ? "" : " disabled") +
      ">" +
      yearOpts(state.selection.yearTo) +
      "</select></label>" +
      "</div>" +
      summary +
      '<div class="causes-actions">' +
      '<button type="button" class="causes-btn causes-btn--primary" id="causes-load-btn"' +
      (ticker ? "" : " disabled") +
      ">Load Detected Anomalies</button>" +
      "</div></div>";

    document.getElementById("causes-company").addEventListener("change", function (ev) {
      state.selection.ticker = ev.target.value;
      state.selection.yearFrom = "";
      state.selection.yearTo = "";
      state.anomalies = [];
      navigate("/causes" + selectionQuery());
    });
    document.getElementById("causes-year-from").addEventListener("change", function (ev) {
      state.selection.yearFrom = ev.target.value;
      if (Number(state.selection.yearTo) < Number(state.selection.yearFrom)) {
        state.selection.yearTo = state.selection.yearFrom;
      }
    });
    document.getElementById("causes-year-to").addEventListener("change", function (ev) {
      state.selection.yearTo = ev.target.value;
      if (Number(state.selection.yearTo) < Number(state.selection.yearFrom)) {
        state.selection.yearFrom = state.selection.yearTo;
        document.getElementById("causes-year-from").value = state.selection.yearFrom;
      }
    });
    document.getElementById("causes-load-btn").addEventListener("click", function () {
      if (!state.selection.ticker) return;
      navigate("/causes/anomalies" + selectionQuery({ view: "anomalies" }));
    });
  }

  /* ---------------- Load anomalies ---------------- */

  function normalizeTemporal(raw) {
    return {
      source: "temporal",
      source_label: "Temporal Anomaly Intelligence",
      id: raw.explanation_id || raw.anomaly_id,
      explanation_id: raw.explanation_id,
      anomaly_id: raw.anomaly_id,
      ticker: raw.ticker,
      company_name: raw.company_name,
      metric: raw.target_metric,
      financial_year: raw.financial_year,
      previous_financial_year: raw.previous_financial_year,
      previous_value: raw.previous_value,
      current_value: raw.current_value,
      absolute_change: raw.absolute_change,
      percentage_change: raw.percentage_change,
      percentage_change_valid: raw.percentage_change_valid,
      severity: raw.anomaly_classification,
      score: raw.anomaly_score,
      change_direction: raw.change_direction,
      description:
        (raw.phase5_explanation_classification
          ? "Explanation status: " + raw.phase5_explanation_classification + ". "
          : "") +
        "Detected change in " +
        fmtMetric(raw.target_metric) +
        " for FY" +
        raw.financial_year +
        ".",
      investigable: true,
    };
  }

  function normalizeCcai(raw) {
    var year = raw.reporting_year || raw.year || raw.financial_year || raw.period;
    if (typeof year === "string" && year.indexOf("FY") === 0) year = year.slice(2);
    var metric =
      raw.metric_name ||
      raw.metric ||
      raw.metric_id ||
      (raw.provenance && raw.provenance.rule_or_metric_id) ||
      raw.finding_type;
    return {
      source: "ccai",
      source_label: "Cross-Company Intelligence",
      id: raw.finding_id || raw.id,
      finding_id: raw.finding_id || raw.id,
      corpus: raw.corpus || raw.corpus_id || "",
      ticker: raw.ticker || raw.company_id,
      company_name: raw.company_name || raw.issuer_name || "",
      metric: metric,
      financial_year: year,
      previous_value: raw.peer_benchmark != null ? raw.peer_benchmark : raw.peer_median,
      current_value: raw.company_value != null ? raw.company_value : raw.value,
      absolute_change: null,
      percentage_change: null,
      percentage_change_valid: false,
      severity: raw.severity || raw.severity_label || "peer signal",
      score: raw.z_score != null ? raw.z_score : raw.modified_z_score,
      change_direction: raw.direction || raw.anomaly_direction || "",
      description:
        raw.explanation ||
        raw.detection_explanation ||
        raw.summary ||
        "Cross-company finding for " + fmtMetric(metric || "metric") + ".",
      investigable: true,
      peer_only: true,
    };
  }

  async function loadAnomaliesForSelection() {
    var ticker = state.selection.ticker;
    var from = state.selection.yearFrom;
    var to = state.selection.yearTo;
    var temporal = await CausesApi.anomalies({ ticker: ticker });
    var cards = (temporal.anomalies || [])
      .filter(function (a) {
        return yearInRange(a.financial_year, from, to);
      })
      .map(normalizeTemporal);

    var years = yearsForCompany(ticker).filter(function (y) {
      return yearInRange(y, from, to);
    });
    if (!years.length && from) years = [Number(from)];
    var seen = {};
    for (var i = 0; i < years.length; i++) {
      var findings = await CausesApi.ccaiFindings(ticker, years[i]);
      findings.forEach(function (f) {
        var card = normalizeCcai(f);
        if (!yearInRange(card.financial_year, from, to)) return;
        var key = card.source + ":" + card.id;
        if (seen[key]) return;
        seen[key] = true;
        cards.push(card);
      });
    }
    cards.sort(function (a, b) {
      return Number(b.financial_year) - Number(a.financial_year) || String(a.metric).localeCompare(String(b.metric));
    });
    state.anomalies = cards;
    return cards;
  }

  async function renderAnomalies(r) {
    setActiveNav("workflow");
    if (r.ticker) state.selection.ticker = r.ticker;
    if (r.yearFrom) state.selection.yearFrom = r.yearFrom;
    if (r.yearTo) state.selection.yearTo = r.yearTo;
    if (!state.selection.ticker) {
      navigate("/causes");
      return;
    }
    loading("Loading detected anomalies for " + state.selection.ticker + "…");
    setStatus("");
    await ensureCompanies();
    var c = companyByTicker(state.selection.ticker);
    if (!c) {
      viewEl.innerHTML =
        workflowSteps("anomalies") +
        '<div class="causes-panel"><h2>Company not covered</h2>' +
        '<p class="causes-muted">Cause Identification is not integrated for ' +
        esc(state.selection.ticker) +
        ". Unsupported companies are not offered for investigation.</p>" +
        '<a class="causes-btn" href="/causes" id="causes-back-select">Back to selection</a></div>';
      document.getElementById("causes-back-select").addEventListener("click", function (ev) {
        ev.preventDefault();
        navigate("/causes");
      });
      return;
    }
    var cards;
    try {
      cards = await loadAnomaliesForSelection();
    } catch (err) {
      setStatus(err.message || String(err), true);
      viewEl.innerHTML =
        workflowSteps("anomalies") +
        '<div class="causes-panel"><h2>Unable to load anomalies</h2><p class="causes-muted">' +
        esc(err.message || String(err)) +
        '</p><button type="button" class="causes-btn" id="causes-back-select">Back</button></div>';
      document.getElementById("causes-back-select").addEventListener("click", function () {
        navigate("/causes" + selectionQuery());
      });
      return;
    }

    var temporalCount = cards.filter(function (x) {
      return x.source === "temporal";
    }).length;
    var ccaiCount = cards.filter(function (x) {
      return x.source === "ccai";
    }).length;

    var listHtml = cards
      .map(function (a, idx) {
        return (
          '<article class="causes-anomaly-card" data-idx="' +
          idx +
          '">' +
          '<div class="causes-anomaly-card__head">' +
          "<h3>" +
          esc(titleCaseAnomaly(a)) +
          "</h3>" +
          '<span class="causes-pill ' +
          pillClass("source", a.source) +
          '">' +
          esc(a.source_label) +
          "</span>" +
          "</div>" +
          '<dl class="causes-anomaly-card__meta">' +
          "<div><dt>Metric</dt><dd>" +
          esc(fmtMetric(a.metric)) +
          "</dd></div>" +
          "<div><dt>Period</dt><dd>FY" +
          esc(a.financial_year) +
          (a.previous_financial_year ? " vs FY" + esc(a.previous_financial_year) : "") +
          "</dd></div>" +
          "<div><dt>Previous</dt><dd>" +
          (a.source === "ccai" ? esc(a.previous_value != null ? a.previous_value : "peer benchmark n/a") : fmtPkr(a.previous_value)) +
          "</dd></div>" +
          "<div><dt>Current</dt><dd>" +
          (a.source === "ccai" ? esc(a.current_value != null ? a.current_value : "n/a") : fmtPkr(a.current_value)) +
          "</dd></div>" +
          "<div><dt>Change</dt><dd>" +
          esc(fmtPct(a.percentage_change, a.percentage_change_valid)) +
          "</dd></div>" +
          "<div><dt>Severity</dt><dd><span class=\"causes-pill " +
          pillClass("anomaly", a.severity) +
          '">' +
          esc(a.severity) +
          "</span>" +
          (a.score != null && a.score !== "" ? " · score " + esc(a.score) : "") +
          "</dd></div>" +
          "</dl>" +
          '<p class="causes-anomaly-card__desc">' +
          esc(a.description) +
          "</p>" +
          '<div class="causes-anomaly-card__actions">' +
          (a.source === "temporal"
            ? '<button type="button" class="causes-btn causes-btn--primary" data-investigate="' +
              idx +
              '">Investigate Cause</button>'
            : '<button type="button" class="causes-btn causes-btn--primary" data-peer="' +
              idx +
              '">Inspect Peer Finding</button>') +
          "</div></article>"
        );
      })
      .join("");

    viewEl.innerHTML =
      workflowSteps("anomalies") +
      '<div class="causes-panel">' +
      '<div class="causes-panel__head-row">' +
      "<div><h2>Detected anomalies</h2>" +
      '<p class="causes-muted">' +
      esc(c.ticker) +
      " · " +
      esc(c.company_name) +
      " · FY" +
      esc(state.selection.yearFrom) +
      (state.selection.yearTo !== state.selection.yearFrom
        ? "-FY" + esc(state.selection.yearTo)
        : "") +
      " · Temporal " +
      temporalCount +
      " · Cross-Company " +
      ccaiCount +
      "</p></div>" +
      '<button type="button" class="causes-btn" id="causes-back-select">Change selection</button>' +
      "</div>" +
      (cards.length
        ? '<div class="causes-anomaly-grid">' + listHtml + "</div>"
        : '<div class="causes-empty" role="status">No eligible detected anomalies were found for this company and period range. No anomalies were fabricated.</div>') +
      "</div>";

    document.getElementById("causes-back-select").addEventListener("click", function () {
      navigate("/causes" + selectionQuery());
    });
    viewEl.querySelectorAll("[data-investigate]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var item = state.anomalies[Number(btn.getAttribute("data-investigate"))];
        if (!item || !item.explanation_id) return;
        navigate(
          "/causes/anomaly/" +
            encodeURIComponent(item.explanation_id) +
            selectionQuery({ company: item.ticker })
        );
      });
    });
    viewEl.querySelectorAll("[data-peer]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var item = state.anomalies[Number(btn.getAttribute("data-peer"))];
        if (!item || !item.finding_id) return;
        navigate(
          "/causes/peer/" +
            encodeURIComponent(item.finding_id) +
            selectionQuery({ company: item.ticker, corpus: item.corpus || undefined })
        );
      });
    });
  }

  /* ---------------- Investigation (temporal) ---------------- */

  function statusPillClass(status) {
    var s = String(status || "");
    if (s === "Supported") return "causes-pill--relief";
    if (s === "Partially Supported") return "causes-pill--partial";
    if (s === "Possible") return "causes-pill--watch";
    if (s === "Contradicted") return "causes-pill--anomalous";
    if (s === "Cannot Establish" || s === "Unresolved") return "causes-pill--insuff";
    return "causes-pill--assoc";
  }

  function relatedPeerCards(peers, anomalyMetric, limit) {
    return (peers || [])
      .filter(function (p) {
        return p.available && p.metric !== anomalyMetric;
      })
      .slice(0, limit || 8)
      .map(function (p) {
        var why =
          "Observed in the same company, reporting basis, and year as the anomaly. " +
          "Shown as a related financial movement, not as a confirmed cause.";
        return (
          '<article class="causes-factor-card causes-factor-card--fact">' +
          '<div class="causes-factor-card__head">' +
          "<h3>" +
          esc(p.label || fmtMetric(p.metric)) +
          '</h3><span class="causes-pill causes-pill--assoc">Observed fact</span></div>' +
          "<p>" +
          esc(
            businessDirectionPhrase(
              p.metric,
              p.previous_value,
              p.current_value,
              p.change_direction
            )
          ) +
          " (" +
          esc(fmtPct(p.percentage_change, p.percentage_change_valid)) +
          ").</p>" +
          '<dl class="causes-mini-dl">' +
          "<div><dt>Previous</dt><dd>" +
          esc(fmtPkr(p.previous_value)) +
          "</dd></div>" +
          "<div><dt>Current</dt><dd>" +
          esc(fmtPkr(p.current_value)) +
          "</dd></div>" +
          "<div><dt>Why relevant</dt><dd>" +
          esc(why) +
          "</dd></div></dl>" +
          "</article>"
        );
      })
      .join("");
  }

  function factorCompactHtml(factor) {
    var status = factor.status || "Unresolved";
    var title = String(factor.title || "Possible factor").trim();
    var body = cleanExplanationText(factor.explanation || "");
    var figures = (factor.supporting_figures || [])
      .slice(0, 3)
      .map(function (f) {
        return "<li>" + esc(f.display || f.label || f.metric || "") + "</li>";
      })
      .join("");
    return (
      '<article class="causes-factor-card' +
      (factor.contradicts ? " causes-factor-card--contra" : "") +
      '">' +
      '<div class="causes-factor-card__head">' +
      "<h3>" +
      esc(title) +
      '</h3><span class="causes-pill ' +
      statusPillClass(status) +
      '">' +
      esc(status) +
      "</span></div>" +
      (body ? "<p>" + esc(body) + "</p>" : "") +
      (figures ? '<ul class="causes-list">' + figures + "</ul>" : "") +
      '<p class="causes-muted">Hypothesis from retrieved figures — not a confirmed cause.</p>' +
      "</article>"
    );
  }

  function buildImpactGrid(impacts) {
    var buckets = {
      profitability: [],
      liquidity: [],
      cash_flow: [],
      financial_position: [],
    };
    (impacts || []).forEach(function (i) {
      if (i.is_insufficient_evidence) return;
      var fam = impactFamily(i.impact_category);
      if (buckets[fam]) buckets[fam].push(i);
    });
    var labels = {
      profitability: "Profitability",
      liquidity: "Liquidity",
      cash_flow: "Cash flow",
      financial_position: "Financial position",
    };
    return Object.keys(labels)
      .map(function (key) {
        var rows = buckets[key];
        var body;
        if (!rows.length) {
          body =
            '<p class="causes-muted">No evidence-backed interpretation in this dimension for the selected anomaly.</p>';
        } else {
          body = rows
            .map(function (i) {
              return (
                "<div class=\"causes-impact-block\">" +
                '<p class="causes-impact-block__cat">' +
                esc(String(i.impact_category || "").replace(/_/g, " ")) +
                (i.impact_severity ? " · " + esc(i.impact_severity) : "") +
                "</p>" +
                (i.observed_facts
                  ? "<p><span class=\"causes-label-fact\">Observed</span> " +
                    esc(i.observed_facts) +
                    "</p>"
                  : "") +
                (i.explanation
                  ? "<p><span class=\"causes-label-hyp\">Possible implication</span> " +
                    esc(i.explanation) +
                    "</p>"
                  : "") +
                "</div>"
              );
            })
            .join("");
        }
        return (
          '<div class="causes-impact-tile">' +
          "<h3>" +
          esc(labels[key]) +
          "</h3>" +
          body +
          "</div>"
        );
      })
      .join("");
  }

  function primaryReasonHtml(primary, gaps, llmUsed) {
    var status = primary.status || "Unresolved";
    // Always prefer the deterministic investigation title; LLM text is narrative-only.
    var title = String(primary.title || "No reason established").trim();
    var finding = cleanExplanationText(primary.explanation || "");
    var llmFinding = cleanExplanationText(primary.llm_explanation || "");
    if (llmFinding && llmFinding.length < 480 && llmFinding.toLowerCase() !== title.toLowerCase()) {
      finding = llmFinding;
    }
    if (finding.toLowerCase().indexOf(title.toLowerCase()) === 0) {
      finding = finding.slice(title.length).replace(/^[\s.:\-—]+/, "");
    }
    var figures = (primary.supporting_figures || [])
      .map(function (f) {
        return "<li>" + esc(f.display || f.label || "") + "</li>";
      })
      .join("");
    var missing = (gaps || [])
      .slice(0, 5)
      .map(function (g) {
        return "<li>" + esc(g) + "</li>";
      })
      .join("");
    var conclusion;
    if (status === "Unresolved" || status === "Cannot Establish") {
      conclusion =
        "A possible reason has not been established. The missing evidence above prevents a supported conclusion.";
    } else if (status === "Supported") {
      conclusion =
        "The available figures support this explanation as a working hypothesis. It is still not a confirmed root cause.";
    } else if (status === "Partially Supported") {
      conclusion =
        "Some related figures are consistent with this explanation, but the evidence is incomplete. Treat it as a partial hypothesis.";
    } else {
      conclusion =
        "This remains a possible explanation only. Related movements were observed, but causation is not established.";
    }
    return (
      '<section class="causes-panel causes-why-panel">' +
      '<p class="causes-why-kicker">Why might this have happened?</p>' +
      '<div class="causes-factor-card__head" style="margin-bottom:0.75rem">' +
      "<h2>Primary possible reason</h2>" +
      '<span class="causes-pill ' +
      statusPillClass(status) +
      '">' +
      esc(status) +
      "</span></div>" +
      '<p class="causes-section-note">' +
      (llmUsed
        ? "Wording may be AI-assisted from retrieved evidence. "
        : "") +
      "This is a hypothesis, not a confirmed cause.</p>" +
      '<div class="causes-reason-block">' +
      "<h3>Investigation finding</h3>" +
      "<p class=\"causes-reason-title\">" +
      esc(title) +
      "</p>" +
      (finding ? "<p>" + esc(finding) + "</p>" : "") +
      "</div>" +
      '<div class="causes-reason-block">' +
      "<h3>Supporting evidence</h3>" +
      (figures
        ? '<ul class="causes-list">' + figures + "</ul>"
        : '<p class="causes-muted">No supporting figures were linked to a primary reason.</p>') +
      "</div>" +
      '<div class="causes-reason-block causes-reason-block--gap">' +
      "<h3>Evidence not available</h3>" +
      (missing
        ? '<ul class="causes-list">' + missing + "</ul>"
        : '<p class="causes-muted">No critical evidence gaps were flagged for the primary reason.</p>') +
      "</div>" +
      '<div class="causes-reason-block">' +
      "<h3>Conclusion</h3>" +
      "<p>" +
      esc(conclusion) +
      "</p></div></section>"
    );
  }

  async function renderDetail(id, tickerHint) {
    setActiveNav("workflow");
    loading("Investigating cause — retrieving metrics, relationships, and disclosures…");
    setStatus("");
    var d;
    try {
      d = await CausesApi.investigate(
        id,
        tickerHint || state.selection.ticker || undefined,
        true
      );
    } catch (err) {
      setStatus(err.message || String(err), true);
      viewEl.innerHTML =
        workflowSteps("investigate") +
        '<div class="causes-panel"><h2>Investigation unavailable</h2><p class="causes-muted">' +
        esc(err.message || String(err)) +
        '</p><button type="button" class="causes-btn" id="causes-back-anomalies">Back</button></div>';
      document.getElementById("causes-back-anomalies").addEventListener("click", function () {
        navigate("/causes/anomalies" + selectionQuery({ view: "anomalies" }));
      });
      return;
    }
    state.lastDetail = d;
    var a = d.anomaly || {};
    var primary = d.primary_possible_reason || {};
    var inv = d.investigation || {};
    var llm = d.llm_writer || {};
    var gaps = d.evidence_gaps || [];
    var peers = (inv.peer_metric_changes || []).filter(function (p) {
      return p.available;
    });

    var directionLine = businessDirectionPhrase(
      a.target_metric,
      a.previous_value,
      a.current_value,
      a.change_direction
    );
    var pctLabel = fmtPct(a.percentage_change, a.percentage_change_valid);
    var pctHint = pctNote(a.percentage_change_valid);

    var relatedNames = peers
      .filter(function (p) {
        return p.metric !== a.target_metric;
      })
      .slice(0, 4)
      .map(function (p) {
        return p.label || fmtMetric(p.metric);
      });
    var reasonEstablished =
      primary.status &&
      primary.status !== "Unresolved" &&
      primary.status !== "Cannot Establish";

    var summaryHtml =
      '<section class="causes-panel causes-summary-panel">' +
      "<h2>Investigation summary</h2>" +
      '<div class="causes-summary-grid">' +
      '<div><h3>What changed?</h3><p>' +
      esc(directionLine) +
      " in FY" +
      esc(a.financial_year) +
      " (" +
      esc(a.ticker) +
      ").</p></div>" +
      "<div><h3>How significant?</h3><p>" +
      (a.percentage_change_valid === false
        ? esc("Absolute change " + fmtPkr(a.absolute_change) + ". Percentage: Not calculated.")
        : esc(
            "Absolute change " +
              fmtPkr(a.absolute_change) +
              " (" +
              pctLabel +
              "). Detection status: " +
              (a.anomaly_classification || "n/a") +
              "."
          )) +
      "</p></div>" +
      "<div><h3>Related movements</h3><p>" +
      esc(
        relatedNames.length
          ? relatedNames.join(", ") + " also moved in the same reporting period."
          : "No other peer-metric movements were available for this period."
      ) +
      "</p></div>" +
      "<div><h3>Possible reason?</h3><p>" +
      esc(
        reasonEstablished
          ? String(primary.title || "") +
              " (" +
              primary.status +
              "). Hypothesis only — not confirmed."
          : "No evidence-supported reason established yet. See gaps below."
      ) +
      "</p></div></div></section>";

    var contribRows = (d.contributions || [])
      .slice()
      .sort(function (x, y) {
        return (
          Math.abs(Number(y.signed_contribution) || 0) -
          Math.abs(Number(x.signed_contribution) || 0)
        );
      })
      .map(function (c, i) {
        var relevance = c.is_direct_mathematical
          ? "Direct accounting contribution"
          : c.is_partial_mathematical
            ? "Partial accounting bridge"
            : "Related movement (associative)";
        return (
          '<tr class="' +
          (i < 3 ? "is-highlight" : "") +
          '"><td>' +
          esc(fmtMetric(c.component_metric)) +
          "</td><td>" +
          esc(relevance) +
          "</td><td>" +
          esc(c.contribution_direction || "n/a") +
          '</td><td class="causes-mono">' +
          esc(fmtPkr(c.signed_contribution)) +
          "</td><td>" +
          esc(
            c.contribution_percentage != null
              ? Number(c.contribution_percentage).toFixed(1) + "%"
              : "n/a"
          ) +
          "</td></tr>"
        );
      })
      .join("");

    var hypothesisFactors = (d.possible_causes || []).filter(function (f) {
      return !f.contradicts;
    });
    var contradictedFactors = (d.possible_causes || []).filter(function (f) {
      return f.contradicts;
    });
    var factorsHtml = hypothesisFactors.map(factorCompactHtml).join("");
    if (!factorsHtml) {
      factorsHtml =
        relatedPeerCards(peers, a.target_metric, 6) ||
        '<div class="causes-empty">No related financial movements are available for this company and period.</div>';
    } else {
      var peerFacts = relatedPeerCards(peers, a.target_metric, 4);
      if (peerFacts) {
        factorsHtml +=
          '<h3 class="causes-subhead">Related financial movements (facts)</h3>' + peerFacts;
      }
    }
    if (contradictedFactors.length) {
      factorsHtml +=
        '<h3 class="causes-subhead">Patterns checked and not supported</h3>' +
        contradictedFactors.map(factorCompactHtml).join("");
    }

    var supportSourceRows = (d.source_references || [])
      .filter(function (s) {
        return s.source_document || s.source_page != null;
      })
      .map(function (s) {
        return (
          "<tr><td>" +
          esc(fmtMetric(s.metric)) +
          "</td><td>" +
          esc(s.financial_period != null ? "FY" + s.financial_period : s.period_role || "n/a") +
          "</td><td>" +
          esc(shortDocName(s.source_document) || "Unavailable") +
          "</td><td>" +
          esc(s.source_page == null ? "n/a" : s.source_page) +
          "</td></tr>"
        );
      })
      .join("");

    var missingSourceRows = (d.source_references || [])
      .filter(function (s) {
        return !s.source_document || s.source_page == null;
      })
      .map(function (s) {
        return (
          "<tr><td>" +
          esc(fmtMetric(s.metric)) +
          "</td><td>" +
          esc(s.period_role || "n/a") +
          "</td><td>" +
          (!s.source_document ? "Document path missing" : "Page number missing") +
          "</td></tr>"
        );
      })
      .join("");

    var peerTable = peers
      .map(function (p) {
        var src = p.source_reference || {};
        var doc =
          shortDocName(src.current_source_pdf || src.previous_source_pdf) || "—";
        var page =
          src.current_source_page != null
            ? src.current_source_page
            : src.previous_source_page != null
              ? src.previous_source_page
              : "—";
        return (
          "<tr><td>" +
          esc(p.label || fmtMetric(p.metric)) +
          "</td><td>" +
          esc(fmtPkr(p.previous_value)) +
          "</td><td>" +
          esc(fmtPkr(p.current_value)) +
          "</td><td>" +
          esc(fmtPct(p.percentage_change, p.percentage_change_valid)) +
          "</td><td>FY" +
          esc(a.financial_year) +
          "</td><td>" +
          esc(doc) +
          "</td><td>" +
          esc(page) +
          "</td></tr>"
        );
      })
      .join("");

    var ledgerRows = (d.evidence || [])
      .map(function (e) {
        return (
          "<tr><td>" +
          esc(fmtMetric(e.metric)) +
          "</td><td>" +
          esc(e.financial_year != null ? "FY" + e.financial_year : "n/a") +
          "</td><td>" +
          esc(e.evidence_type || e.evidence_source || "") +
          '</td><td class="causes-mono">' +
          esc(e.evidence_id) +
          "</td></tr>"
        );
      })
      .join("");

    var gapList = gaps.length
      ? gaps
          .map(function (g) {
            return "<li>" + esc(g) + "</li>";
          })
          .join("")
      : "<li>No additional gaps were flagged for this investigation.</li>";

    viewEl.innerHTML =
      workflowSteps("investigate") +
      '<div class="causes-panel__head-row" style="margin-bottom:12px">' +
      '<button type="button" class="causes-btn" id="causes-back-anomalies">Back to anomalies</button>' +
      '<button type="button" class="causes-btn causes-btn--primary" id="causes-export-report">Generate investigation report</button>' +
      "</div>" +
      '<section class="causes-panel causes-happened-panel">' +
      '<p class="causes-happened-kicker">What happened?</p>' +
      "<h2>Selected anomaly</h2>" +
      '<p class="causes-happened-lead">' +
      esc(directionLine) +
      ".</p>" +
      '<div class="causes-happened-meta">' +
      '<span class="causes-pill ' +
      pillClass("anomaly", a.anomaly_classification) +
      '">' +
      esc(a.anomaly_classification || "DETECTED") +
      "</span>" +
      '<span class="causes-chip">' +
      esc(a.ticker) +
      " · " +
      esc(a.company_name || "") +
      "</span>" +
      '<span class="causes-chip">FY' +
      esc(a.financial_year) +
      "</span>" +
      '<span class="causes-chip">' +
      esc(String(a.reporting_basis || "").replace(/_/g, " ")) +
      " basis</span>" +
      '<span class="causes-chip">' +
      esc((d.what_happened && d.what_happened.detection_source) || "Temporal Anomaly Intelligence") +
      "</span></div>" +
      '<div class="causes-happened-grid">' +
      "<div><span>Metric</span><strong>" +
      esc(fmtMetric(a.target_metric)) +
      "</strong></div>" +
      "<div><span>Previous</span><strong>" +
      esc(fmtPkr(a.previous_value)) +
      "</strong></div>" +
      "<div><span>Current</span><strong>" +
      esc(fmtPkr(a.current_value)) +
      "</strong></div>" +
      "<div><span>Absolute change</span><strong>" +
      esc(fmtPkr(a.absolute_change)) +
      "</strong></div>" +
      "<div><span>% change</span><strong>" +
      esc(pctLabel) +
      "</strong>" +
      (pctHint ? '<em class="causes-happened-hint">' + esc(pctHint) + "</em>" : "") +
      "</div></div></section>" +
      summaryHtml +
      primaryReasonHtml(primary, gaps, !!llm.used) +
      '<section class="causes-panel">' +
      "<h2>Contributing factors &amp; related movements</h2>" +
      '<p class="causes-section-note">Observed financial facts are labelled separately from possible explanations. No causal relationships are invented.</p>' +
      factorsHtml +
      (contribRows
        ? '<h3 class="causes-subhead">Accounting contribution bridge</h3>' +
          '<div class="causes-table-wrap"><table class="causes-table"><thead><tr>' +
          "<th>Item</th><th>Role</th><th>Direction</th><th>Contribution</th><th>Share</th>" +
          "</tr></thead><tbody>" +
          contribRows +
          "</tbody></table></div>"
        : "") +
      "</section>" +
      '<section class="causes-panel">' +
      "<h2>Financial impact</h2>" +
      '<p class="causes-section-note">Only dimensions with available impact interpretations are populated. Observed changes are separate from possible implications.</p>' +
      '<div class="causes-impact-grid">' +
      buildImpactGrid(d.impacts || []) +
      "</div></section>" +
      '<section class="causes-panel">' +
      "<h2>Evidence</h2>" +
      '<h3 class="causes-subhead">Supporting figures</h3>' +
      '<div class="causes-table-wrap"><table class="causes-table"><thead><tr>' +
      "<th>Metric</th><th>Previous</th><th>Current</th><th>% change</th><th>Period</th><th>Source</th><th>Page</th>" +
      "</tr></thead><tbody>" +
      (peerTable || '<tr><td colspan="7">No peer figures available.</td></tr>') +
      "</tbody></table></div>" +
      '<h3 class="causes-subhead">Source documents</h3>' +
      '<div class="causes-table-wrap"><table class="causes-table"><thead><tr>' +
      "<th>Metric</th><th>Period</th><th>Annual report</th><th>Page</th>" +
      "</tr></thead><tbody>" +
      (supportSourceRows ||
        '<tr><td colspan="4">No source document references with paths/pages.</td></tr>') +
      "</tbody></table></div>" +
      (missingSourceRows
        ? '<h3 class="causes-subhead">Missing evidence</h3>' +
          '<div class="causes-table-wrap"><table class="causes-table"><thead><tr>' +
          "<th>Metric</th><th>Role</th><th>Gap</th></tr></thead><tbody>" +
          missingSourceRows +
          "</tbody></table></div>"
        : "") +
      '<details class="causes-evidence-details"><summary>Technical evidence ledger</summary>' +
      '<div class="causes-table-wrap"><table class="causes-table"><thead><tr>' +
      "<th>Metric</th><th>Period</th><th>Type</th><th>Evidence ID</th>" +
      "</tr></thead><tbody>" +
      (ledgerRows || '<tr><td colspan="4">No ledger rows.</td></tr>') +
      "</tbody></table></div></details></section>" +
      '<section class="causes-panel causes-gaps-panel">' +
      "<h2>Still needs investigation</h2>" +
      '<ul class="causes-list">' +
      gapList +
      "</ul>" +
      '<p class="causes-muted">Methodology notes and coverage limits are on the Coverage and Limitations tabs.</p></section>';

    document.getElementById("causes-back-anomalies").addEventListener("click", function () {
      navigate("/causes/anomalies" + selectionQuery({ view: "anomalies" }));
    });
    document.getElementById("causes-export-report").addEventListener("click", function () {
      exportInvestigationReport(d);
    });
  }

  /* ---------------- Peer finding inspect (CCAI) ---------------- */

  async function renderPeer(id, corpus, tickerHint) {
    setActiveNav("workflow");
    loading("Loading Cross-Company finding…");
    setStatus("");
    var data;
    try {
      data = await CausesApi.ccaiFinding(id, corpus);
    } catch (err) {
      setStatus(err.message || String(err), true);
      viewEl.innerHTML =
        workflowSteps("investigate") +
        '<div class="causes-panel"><h2>Peer finding unavailable</h2><p class="causes-muted">' +
        esc(err.message || String(err)) +
        '</p><button type="button" class="causes-btn" id="causes-back-anomalies">Back</button></div>';
      document.getElementById("causes-back-anomalies").addEventListener("click", function () {
        navigate("/causes/anomalies" + selectionQuery({ view: "anomalies" }));
      });
      return;
    }
    var f = data.finding || data || {};
    viewEl.innerHTML =
      workflowSteps("investigate") +
      '<div class="causes-panel__head-row" style="margin-bottom:12px">' +
      '<button type="button" class="causes-btn" id="causes-back-anomalies">Back to anomalies</button>' +
      '<a class="causes-btn" href="/ccai/findings" target="_blank" rel="noopener noreferrer">Open Cross-Company workspace</a>' +
      "</div>" +
      '<section class="causes-panel"><h2>A. Selected peer finding</h2>' +
      '<div class="causes-grid">' +
      stat("Company", esc(f.ticker || tickerHint || "")) +
      stat("Metric", esc(fmtMetric(f.metric_name || f.metric))) +
      stat("Period", esc(f.year || f.period || "")) +
      stat("Detection source", "Cross-Company Intelligence") +
      stat("Company value", esc(f.company_value != null ? f.company_value : f.value)) +
      stat("Peer benchmark", esc(f.peer_benchmark != null ? f.peer_benchmark : f.peer_median)) +
      stat("Severity", esc(f.severity || "n/a")) +
      "</div>" +
      '<p class="causes-section-note">Peer findings identify unusual values versus peers. They are research signals, not confirmed causes. Full accounting contribution analysis is available when a matching Temporal anomaly exists for the same company and metric.</p>' +
      "<p>" +
      esc(f.explanation || f.detection_explanation || f.summary || "") +
      "</p></section>" +
      '<section class="causes-panel"><h2>B–D. Cause decomposition</h2>' +
      '<div class="causes-empty">Contribution bridges, possible-cause narratives, and financial-health impact interpretations are produced by the Temporal Cause Identification pipeline. Use <strong>Investigate Cause</strong> on a Temporal anomaly card for that analysis. This peer finding is shown for context only.</div></section>' +
      '<section class="causes-panel"><h2>E. Evidence</h2>' +
      '<p class="causes-mono">Finding ID: ' +
      esc(f.finding_id || id) +
      "</p>" +
      (f.evidence_references
        ? "<pre class=\"causes-mono\">" + esc(JSON.stringify(f.evidence_references, null, 2)) + "</pre>"
        : '<p class="causes-muted">No nested evidence block returned for this finding.</p>') +
      "</section>" +
      '<section class="causes-panel"><h2>F. Limitations</h2><ul class="causes-list">' +
      "<li>Cross-Company findings are peer-relative research signals.</li>" +
      "<li>They are not proof of fraud or confirmed causal explanations.</li>" +
      "<li>This Causes workflow does not recompute peer detectors; it only reads stored findings.</li>" +
      "</ul></section>";

    document.getElementById("causes-back-anomalies").addEventListener("click", function () {
      navigate("/causes/anomalies" + selectionQuery({ view: "anomalies" }));
    });
  }

  /* ---------------- Report export ---------------- */

  function exportInvestigationReport(d) {
    var a = d.anomaly || {};
    var ex = d.explanation || {};
    var primary = d.primary_possible_reason || {};
    var lines = [];
    lines.push("FINSIGHT ANOMALY CAUSE INVESTIGATION REPORT");
    lines.push("Generated: " + new Date().toISOString());
    lines.push("");
    lines.push("1. What happened?");
    lines.push((d.what_happened && d.what_happened.summary) || "");
    lines.push("Company: " + (a.ticker || "") + " " + (a.company_name || ""));
    lines.push("Metric: " + (a.target_metric || ""));
    lines.push("Period: FY" + (a.financial_year || ""));
    lines.push(
      "Previous=" +
        a.previous_value +
        "; Current=" +
        a.current_value +
        "; Pct=" +
        a.percentage_change
    );
    lines.push("");
    lines.push("2. Why might it have happened? (Primary possible reason)");
    lines.push(primary.llm_title || primary.title || "Unresolved");
    lines.push("Status: " + (primary.status || "n/a"));
    lines.push(primary.llm_explanation || primary.explanation || "");
    (primary.supporting_figures || []).forEach(function (f) {
      lines.push("  Figure: " + (f.display || f.label || ""));
    });
    lines.push("");
    lines.push("3. Other possible contributing factors");
    (d.possible_causes || []).forEach(function (f) {
      lines.push("- [" + (f.status || "") + "] " + (f.title || "") + " — " + (f.explanation || ""));
    });
    if (!(d.possible_causes || []).length) lines.push("- None");
    lines.push("");
    lines.push("4. Contribution bridge");
    (d.contributions || []).forEach(function (c) {
      lines.push(
        "- " +
          c.component_metric +
          " | " +
          c.contribution_classification +
          " | " +
          c.signed_contribution
      );
    });
    if (!(d.contributions || []).length) lines.push("- None linked");
    lines.push("");
    lines.push("5. Financial health impact");
    (d.impacts || []).forEach(function (i) {
      lines.push(
        "- " +
          i.impact_category +
          " / " +
          i.impact_severity +
          ": " +
          i.explanation +
          (i.is_insufficient_evidence ? " [INSUFFICIENT EVIDENCE]" : "")
      );
    });
    if (!(d.impacts || []).length) lines.push("- None linked");
    lines.push("");
    lines.push("6. Supporting evidence");
    (d.evidence || []).forEach(function (e) {
      lines.push("- " + e.evidence_id + " · " + e.metric + " · " + e.evidence_source);
    });
    (d.source_references || []).forEach(function (s) {
      lines.push(
        "- Source: " +
          (s.metric || "") +
          " · " +
          (s.source_document || "path missing") +
          " · page " +
          (s.source_page == null ? "n/a" : s.source_page)
      );
    });
    lines.push("");
    lines.push("7. Evidence gaps and limitations");
    (d.evidence_gaps || []).forEach(function (g) {
      lines.push("- " + g);
    });
    lines.push(ex.limitations || "");
    lines.push("Associations are not causation. No artificial confidence score is assigned.");
    lines.push("");
    lines.push("8. Investigation conclusion");
    lines.push(
      "Primary reason status: " +
        (primary.status || "Unresolved") +
        ". Treat explanations as hypotheses grounded in retrieved evidence, not confirmed causation."
    );
    if (
      primary.status === "Unresolved" ||
      ex.classification === "UNRESOLVED" ||
      ex.classification === "INSUFFICIENT_EVIDENCE"
    ) {
      lines.push(
        "Available data could not establish a confirmed cause. See evidence gaps above."
      );
    }

    var blob = new Blob([lines.join("\n")], { type: "text/plain;charset=utf-8" });
    var url = URL.createObjectURL(blob);
    var aEl = document.createElement("a");
    aEl.href = url;
    aEl.download =
      "FinSight_Cause_Investigation_" +
      (a.ticker || "CO") +
      "_FY" +
      (a.financial_year || "") +
      "_" +
      (a.target_metric || "metric") +
      ".txt";
    document.body.appendChild(aEl);
    aEl.click();
    aEl.remove();
    URL.revokeObjectURL(url);
    setStatus("Investigation report downloaded.", false);
  }

  /* ---------------- Coverage / limitations ---------------- */

  async function renderCoverage() {
    setActiveNav("coverage");
    setStatus("");
    var cov = await CausesApi.coverage();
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
      "</div>" +
      '<p class="causes-muted">Coverage reflects stored Cause Identification outputs only. Cross-Company findings are loaded separately when available for the selected company.</p></div>';
  }

  function renderLimitations() {
    setActiveNav("limitations");
    setStatus("");
    viewEl.innerHTML =
      '<div class="causes-panel"><h2>Limitations</h2><ul class="causes-list">' +
      "<li>Presentation only: analytical outputs are stored and not recalculated in the UI.</li>" +
      "<li>Temporal investigations reuse the Cause Identification detail payload (contributions, relationships, impacts, evidence).</li>" +
      "<li>Cross-Company cards reuse stored peer findings; they do not invent peer anomalies.</li>" +
      "<li>Associations are not causation. Possible causes are not confirmed facts.</li>" +
      "<li>Missing PDF paths or page numbers are shown as unavailable, never fabricated.</li>" +
      "<li>Only companies returned by the Cause Identification company registry can be investigated here.</li>" +
      "</ul></div>";
  }

  async function render() {
    var r = route();
    try {
      if (r.name === "select") await renderSelect(r);
      else if (r.name === "anomalies") await renderAnomalies(r);
      else if (r.name === "detail") await renderDetail(r.id, r.ticker);
      else if (r.name === "peer") await renderPeer(r.id, r.corpus, r.ticker);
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

  function wireChrome() {
    document.querySelectorAll(".causes-nav").forEach(function (a) {
      a.addEventListener("click", function (ev) {
        ev.preventDefault();
        navigate(a.getAttribute("href"));
      });
    });
    var role = document.getElementById("causes-role-select");
    if (role) role.addEventListener("change", function () {
      render();
    });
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
