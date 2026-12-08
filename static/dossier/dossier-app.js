(function () {
  var state = {
    dossier: null,
    reports: [],
    navigation: window.__DOSSIER_NAV__ || null,
    period: "ALL",
    reportView: "consolidated",
    navWarning: null,
  };

  function esc(value) {
    return String(value == null ? "" : value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function pill(text, ok) {
    return (
      '<span class="dossier-pill ' +
      (ok ? "dossier-pill--ok" : "dossier-pill--muted") +
      '">' +
      esc(text) +
      "</span>"
    );
  }

  function show(id, html) {
    var el = document.getElementById(id);
    if (!el) return;
    el.hidden = false;
    el.innerHTML = html;
  }

  function hide(id) {
    var el = document.getElementById(id);
    if (!el) return;
    el.hidden = true;
    el.innerHTML = "";
  }

  function panelIds() {
    return [
      "dossier-executive",
      "dossier-modules",
      "dossier-context",
      "dossier-trust",
      "dossier-verification",
      "dossier-metrics",
      "dossier-temporal-consistency",
      "dossier-temporal-anomalies",
      "dossier-causes",
      "dossier-ccai",
      "dossier-relationships",
      "dossier-attention",
      "dossier-methodology",
      "dossier-limitations",
    ];
  }

  function periodMatch(period) {
    if (state.period === "ALL") return true;
    return String(period || "").toUpperCase() === state.period;
  }

  function filterFindings(findings) {
    return (findings || []).filter(function (f) {
      return periodMatch(f.reporting_period);
    });
  }

  function evidenceList(refs) {
    return (refs || [])
      .slice(0, 8)
      .map(function (r) {
        return (
          "<li id=\"ev-" +
          esc(r.evidence_id) +
          "\">" +
          esc(r.evidence_id) +
          (r.kind ? " (" + esc(r.kind) + ")" : "") +
          (r.source ? " · " + esc(r.source) : "") +
          (r.pdf_page != null ? " · p." + esc(r.pdf_page) : "") +
          "</li>"
        );
      })
      .join("");
  }

  function findingAnchor(fid) {
    return fid ? '<a class="dossier-finding-ref" href="#finding-' + esc(fid) + '">' + esc(fid) + "</a>" : "—";
  }

  function renderModules(moduleExecution) {
    var sourceKind = {
      mid2_trust: "On-disk Mid-2 gold (adapted)",
      cause_identification: "Frozen Phases 1–6 (precomputed)",
      ccai: "Frozen Phase 14 (precomputed)",
      enterprise_fraud: "Independent Enterprise app",
    };
    var rows = Object.keys(moduleExecution || {})
      .map(function (key) {
        var m = moduleExecution[key] || {};
        var stateOk =
          m.state === "completed_with_findings" || m.state === "completed_no_findings";
        var findingsDisplay = stateOk
          ? esc(m.finding_count != null ? m.finding_count : 0)
          : "Unavailable (" + esc(m.state || "not_integrated") + ")";
        return (
          "<tr><td>" +
          esc(m.label || key) +
          "</td><td>" +
          pill(m.state || "", stateOk) +
          "</td><td>" +
          esc(sourceKind[key] || "Kernel adapter") +
          "</td><td>" +
          esc(m.detail || "") +
          "</td><td>" +
          findingsDisplay +
          "</td></tr>"
        );
      })
      .join("");
    return (
      "<h2>Module execution &amp; source freshness</h2>" +
      '<p class="dossier-meta">Unavailable modules (not_integrated / integrated_not_run) are never labelled as zero findings.</p>' +
      '<table class="dossier-table"><thead><tr><th>Module</th><th>State</th><th>Data mode</th><th>Detail</th><th>Findings</th></tr></thead><tbody>' +
      rows +
      "</tbody></table>"
    );
  }

  function renderExecutive(section) {
    var c = (section && section.content) || {};
    var bullets = (c.bullets || [])
      .map(function (b) {
        return "<li>" + esc(b) + "</li>";
      })
      .join("");
    var matters = (c.key_matters_requiring_further_review || [])
      .slice(0, 8)
      .map(function (m) {
        return (
          "<li>" +
          findingAnchor(m.finding_id) +
          " — " +
          esc(m.reason) +
          " <span class=\"dossier-meta\">(" +
          esc(m.module) +
          ")</span></li>"
        );
      })
      .join("");
    return (
      "<h2>Executive Summary</h2>" +
      "<p><strong>" +
      esc(c.company_name || c.company_id || "") +
      "</strong> · Periods in scope: " +
      esc((c.reporting_periods_in_scope || []).join(", ") || "—") +
      "</p>" +
      '<p class="dossier-meta">' +
      esc(c.disclaimer || "") +
      " · Generated from structured module outputs (no LLM invention).</p>" +
      "<ul>" +
      bullets +
      "</ul>" +
      (matters
        ? "<h3>Key matters requiring further review</h3><ul>" + matters + "</ul>"
        : "")
    );
  }

  function renderContext(section) {
    var c = (section && section.content) || {};
    var company = c.company || {};
    var modes = c.analysis_mode || {};
    var periods = (c.reporting_periods || []).map(function (p) { return p.label || p.period_id; });
    var coveragePeriods =
      (state.navigation &&
        state.navigation.modules &&
        state.navigation.modules.dossier &&
        state.navigation.modules.dossier.supported_periods) ||
      periods;
    return (
      "<h2>Company and Reporting Context</h2>" +
      "<p><strong>" +
      esc(company.display_name || company.company_id) +
      "</strong> (" +
      esc(company.ticker || "") +
      ") · <span class=\"reporting-badge reporting-badge--primary\">Financial Intelligence Dossier</span></p>" +
      '<p class="dossier-meta">Currency: ' +
      esc(c.currency || "") +
      " · Basis: " +
      esc(c.basis || "") +
      " · Covered periods: " +
      esc((coveragePeriods || []).join(", ") || "—") +
      " · Contributing modules: " +
      esc((c.modules_contributing || []).join(", ") || "none") +
      "</p>" +
      '<p class="dossier-meta">Analysis mode — Trust: ' +
      esc(modes.trust || "n/a") +
      " · Causes: " +
      esc(modes.causes || "n/a") +
      " · CCAI: " +
      esc(modes.ccai || "n/a") +
      "</p>"
    );
  }

  function moduleState(dossier, moduleId) {
    return ((dossier && dossier.module_execution) || {})[moduleId] || {};
  }

  function unavailableModuleHtml(title, stateBlock, emptyZeroFindingMsg) {
    var state = stateBlock.state || "not_integrated";
    if (state === "not_integrated" || state === "integrated_not_run") {
      return (
        "<h2>" +
        esc(title) +
        "</h2>" +
        "<p>" +
        pill(state, false) +
        "</p>" +
        '<p class="dossier-meta">' +
        esc(stateBlock.detail || "This analysis is not available for the selected company.") +
        " This is not a successful analysis with zero findings.</p>"
      );
    }
    return (
      "<h2>" +
      esc(title) +
      "</h2>" +
      '<p class="dossier-meta">' +
      esc(emptyZeroFindingMsg || "No findings for this filter.") +
      "</p>"
    );
  }

  function renderTrust(section, dossier) {
    var trustState = moduleState(dossier, "mid2_trust");
    if (
      !section ||
      !section.available ||
      trustState.state === "not_integrated" ||
      trustState.state === "integrated_not_run"
    ) {
      if (trustState.state === "not_integrated" || trustState.state === "integrated_not_run") {
        return unavailableModuleHtml(
          "Financial Data Reliability (Report Trust)",
          trustState
        );
      }
      return (
        "<h2>Financial Data Reliability</h2>" +
        '<p class="dossier-meta">' +
        esc((section && section.content && section.content.note) || "Not available for this company.") +
        "</p>"
      );
    }
    var ind = (section.content && section.content.independent) || {};
    var gen = (section.content && section.content.generation) || {};
    var headline = (section.content && section.content.headline_fy2025) || {};
    return (
      "<h2>Financial Data Reliability (Report Trust)</h2>" +
      "<p>" +
      pill(
        "Independent claim support: " +
          (ind.claim_support_rate != null ? ind.claim_support_rate + "%" : "—"),
        true
      ) +
      pill(
        "Generation closed-loop: " +
          (gen.claim_support_rate != null ? gen.claim_support_rate + "%" : "—"),
        false
      ) +
      "</p>" +
      '<p class="dossier-meta">' +
      esc(section.content && section.content.note) +
      "</p>" +
      "<p><strong>FY2025 headline metrics (from Mid-2, not recomputed):</strong> " +
      esc(JSON.stringify(headline)) +
      "</p>" +
      '<p class="dossier-meta">Dossier ID: ' +
      esc(dossier.dossier_id) +
      " · Generated: " +
      esc(dossier.generated_at) +
      " · Schema: " +
      esc(dossier.schema_version) +
      "</p>"
    );
  }

  function renderVerification(section, dossier) {
    var trustState = moduleState(dossier, "mid2_trust");
    if (
      trustState.state === "not_integrated" ||
      trustState.state === "integrated_not_run"
    ) {
      return unavailableModuleHtml("Verification Findings", trustState);
    }
    var findings = filterFindings((section && section.content && section.content.findings) || []);
    if (!findings.length) {
      return "<h2>Verification Findings</h2><p class=\"dossier-meta\">No Trust verification findings for this filter.</p>";
    }
    var body = findings
      .slice(0, 25)
      .map(function (f) {
        return (
          "<tr id=\"finding-" +
          esc(f.finding_id) +
          "\"><td>" +
          esc(f.extras && f.extras.claim_id ? f.extras.claim_id : f.finding_id) +
          "</td><td>" +
          esc(f.reporting_period || "") +
          "</td><td>" +
          esc(f.status) +
          "</td><td>" +
          esc(f.title) +
          "</td></tr>"
        );
      })
      .join("");
    return (
      "<h2>Verification Findings</h2>" +
      "<p>Showing " +
      Math.min(25, findings.length) +
      " of " +
      findings.length +
      " claim verification findings.</p>" +
      '<table class="dossier-table"><thead><tr><th>Claim</th><th>Period</th><th>Status</th><th>Title</th></tr></thead><tbody>' +
      body +
      "</tbody></table>"
    );
  }

  function renderMetrics(section, dossier) {
    var trustState = moduleState(dossier, "mid2_trust");
    if (
      trustState.state === "not_integrated" ||
      trustState.state === "integrated_not_run"
    ) {
      return unavailableModuleHtml("Available Financial Metrics", trustState);
    }
    var findings = filterFindings((section && section.content && section.content.findings) || []);
    if (!findings.length) {
      return "<h2>Available Financial Metrics</h2><p class=\"dossier-meta\">No Mid-2 metric findings for this filter.</p>";
    }
    var body = findings
      .map(function (f) {
        return (
          "<tr id=\"finding-" +
          esc(f.finding_id) +
          "\"><td>" +
          esc(f.reporting_period || "") +
          "</td><td>" +
          esc((f.extras && f.extras.mid2_metric_key) || f.metric_id || "") +
          "</td><td>" +
          esc(f.observed_value) +
          "</td><td>" +
          esc(f.unit || "") +
          "</td></tr>"
        );
      })
      .join("");
    return (
      "<h2>Available Financial Metrics</h2>" +
      '<p class="dossier-meta">' +
      esc(section.content && section.content.note) +
      "</p>" +
      '<table class="dossier-table"><thead><tr><th>Period</th><th>Metric</th><th>Value</th><th>Unit</th></tr></thead><tbody>' +
      body +
      "</tbody></table>"
    );
  }

  function renderTemporalConsistency(section, dossier) {
    var trustState = moduleState(dossier, "mid2_trust");
    if (
      trustState.state === "not_integrated" ||
      trustState.state === "integrated_not_run"
    ) {
      return unavailableModuleHtml(
        "Temporal Consistency (Trust claim checks)",
        trustState
      );
    }
    var findings = filterFindings((section && section.content && section.content.findings) || []);
    return (
      "<h2>Temporal Consistency (Trust claim checks)</h2>" +
      '<p class="dossier-meta">' +
      esc((section && section.content && section.content.note) || "") +
      " Distinct from Causes own-history temporal anomalies.</p>" +
      (findings.length
        ? "<ul>" +
          findings
            .map(function (f) {
              return (
                "<li id=\"finding-" +
                esc(f.finding_id) +
                "\"><strong>" +
                esc(f.title) +
                "</strong> — " +
                esc(f.description) +
                "</li>"
              );
            })
            .join("") +
          "</ul>"
        : "<p>No failed Mid-2 temporal consistency checks for this filter.</p>")
    );
  }

  function renderTemporalAnomalies(section, dossier) {
    var causesState = moduleState(dossier, "cause_identification");
    if (
      causesState.state === "not_integrated" ||
      causesState.state === "integrated_not_run"
    ) {
      return unavailableModuleHtml(
        "Financial Performance and Historical Behaviour",
        causesState
      );
    }
    var findings = filterFindings((section && section.content && section.content.findings) || []);
    var cards = findings
      .map(function (f) {
        var x = f.extras || {};
        return (
          '<article class="dossier-finding" id="finding-' +
          esc(f.finding_id) +
          '">' +
          "<h3>" +
          esc(f.title) +
          "</h3>" +
          "<p>" +
          pill(x.anomaly_classification || f.status, x.anomaly_classification === "ANOMALOUS") +
          pill(f.reporting_period || "", false) +
          pill(f.metric_id || "", false) +
          "</p>" +
          "<p>" +
          esc(f.description) +
          "</p>" +
          '<p class="dossier-meta">Observed: ' +
          esc(f.observed_value) +
          " · Previous: " +
          esc(f.reference_value) +
          " · Change: " +
          esc(x.percentage_change != null ? x.percentage_change + "%" : "—") +
          "</p>" +
          '<p class="dossier-meta">Methodology: ' +
          esc(f.methodology || "") +
          "</p>" +
          "<p><strong>Evidence</strong></p><ul>" +
          evidenceList(f.evidence_references) +
          "</ul></article>"
        );
      })
      .join("");
    return (
      "<h2>Financial Performance and Historical Behaviour</h2>" +
      '<p class="dossier-meta">' +
      esc((section && section.content && section.content.note) || "") +
      "</p>" +
      (findings.length ? cards : "<p>No temporal anomaly findings for this filter.</p>")
    );
  }

  function renderCauses(section, dossier) {
    var causesState = moduleState(dossier, "cause_identification");
    if (
      causesState.state === "not_integrated" ||
      causesState.state === "integrated_not_run"
    ) {
      return unavailableModuleHtml(
        "Suggested Explanations (Cause Identification)",
        causesState
      );
    }
    var findings = filterFindings((section && section.content && section.content.findings) || []);
    var cards = findings
      .map(function (f) {
        var x = f.extras || {};
        var factors = x.possible_contributing_factors || [];
        return (
          '<article class="dossier-finding" id="finding-' +
          esc(f.finding_id) +
          '">' +
          "<h3>" +
          esc(f.title) +
          "</h3>" +
          "<p>" +
          pill(x.phase5_classification || "suggested", false) +
          pill(f.reporting_period || "", false) +
          pill(f.metric_id || "", false) +
          "</p>" +
          "<p>" +
          esc(x.narrative || f.description) +
          "</p>" +
          '<p class="dossier-meta">Possible explanation — not a confirmed cause.</p>' +
          "<p><strong>Possible contributing factors</strong></p><ul>" +
          (factors.length
            ? factors
                .slice(0, 6)
                .map(function (c) {
                  return "<li>" + esc(c.component_metric) + " — " + esc(c.contribution_classification) + "</li>";
                })
                .join("")
            : "<li>None listed.</li>") +
          "</ul></article>"
        );
      })
      .join("");
    return (
      "<h2>Suggested Explanations (Cause Identification)</h2>" +
      '<p class="dossier-meta">' +
      esc((section && section.content && section.content.note) || "") +
      "</p>" +
      (findings.length ? cards : "<p>No cause-identification findings for this filter.</p>")
    );
  }

  function renderCcai(section, dossier) {
    var ccaiState = moduleState(dossier, "ccai");
    if (ccaiState.state === "not_integrated" || ccaiState.state === "integrated_not_run") {
      return unavailableModuleHtml("Cross-Company Benchmarking", ccaiState);
    }
    var findings = filterFindings((section && section.content && section.content.findings) || []);
    var summary = (section && section.content && section.content.summary) || {};
    var cards = findings
      .map(function (f) {
        var x = f.extras || {};
        return (
          '<article class="dossier-finding" id="finding-' +
          esc(f.finding_id) +
          '">' +
          "<h3>" +
          esc(f.title) +
          "</h3>" +
          "<p>" +
          pill(f.reporting_period || "", false) +
          pill(x.panel_metric || f.metric_id || "", false) +
          pill(x.evidence_available ? "evidence available" : "evidence unavailable", !!x.evidence_available) +
          (x.small_peer_group ? pill("small peer group", false) : "") +
          "</p>" +
          "<p>" +
          esc(f.description) +
          "</p>" +
          '<p class="dossier-meta">Observed: ' +
          esc(f.observed_value) +
          " · Peer median: " +
          esc(f.reference_value) +
          " · Peers (n=" +
          esc(x.peer_group_size) +
          ")</p>" +
          '<p class="dossier-meta">Precomputed frozen Phase 14 — not live recomputation; not fraud.</p>' +
          "<p><strong>Evidence</strong></p><ul>" +
          evidenceList(f.evidence_references) +
          "</ul></article>"
        );
      })
      .join("");
    return (
      "<h2>Cross-Company Benchmarking</h2>" +
      '<p class="dossier-meta">' +
      esc((section && section.content && section.content.note) || "") +
      "</p>" +
      "<p>" +
      pill("Peer anomalies: " + findings.length, true) +
      pill("Evidence gaps (all periods): " + (summary.evidence_unavailable_count != null ? summary.evidence_unavailable_count : "—"), false) +
      "</p>" +
      (findings.length ? cards : "<p>No CCAI peer anomaly findings for this filter.</p>")
    );
  }

  function renderRelationships(section) {
    var content = (section && section.content) || {};
    var rels = (content.relationships || []).filter(function (r) {
      return periodMatch(r.reporting_period) || !r.reporting_period || state.period === "ALL";
    });
    // Always keep incompatible / evidence types when ALL
    var rows = rels
      .slice(0, 40)
      .map(function (r) {
        return (
          "<tr><td>" +
          esc(r.relationship_type) +
          "</td><td>" +
          esc(r.reporting_period || "—") +
          "</td><td>" +
          esc((r.metrics || []).join(", ")) +
          "</td><td>" +
          (r.finding_ids || [])
            .map(findingAnchor)
            .join("<br>") +
          "</td><td>" +
          esc(r.indicates || "") +
          '<div class="dossier-meta">' +
          esc(((r.limitations || [])[0]) || "") +
          "</div></td></tr>"
        );
      })
      .join("");
    return (
      "<h2>Combined Findings and Relationships</h2>" +
      '<p class="dossier-meta">' +
      esc(content.note || "") +
      " · Relationships: " +
      esc(content.relationship_count != null ? content.relationship_count : rels.length) +
      "</p>" +
      (rows
        ? '<table class="dossier-table"><thead><tr><th>Type</th><th>Period</th><th>Metrics</th><th>Findings</th><th>Indicates</th></tr></thead><tbody>' +
          rows +
          "</tbody></table>"
        : "<p>No cross-module relationships for this filter.</p>")
    );
  }

  function renderAttention(section) {
    var items = ((section && section.content && section.content.items) || []).filter(function (it) {
      return periodMatch(it.reporting_period);
    });
    if (!items.length) {
      return (
        "<h2>Key Findings Requiring Attention</h2>" +
        '<p class="dossier-meta">No attention items for this filter. No unified risk score is computed.</p>'
      );
    }
    var rows = items
      .map(function (it) {
        return (
          "<tr><td>" +
          esc(it.priority_band) +
          "</td><td>" +
          findingAnchor(it.finding_id) +
          "</td><td>" +
          esc(it.finding_type) +
          "</td><td>" +
          esc(it.reporting_period || "") +
          "</td><td>" +
          esc(it.reason) +
          "</td></tr>"
        );
      })
      .join("");
    return (
      "<h2>Key Findings Requiring Attention</h2>" +
      '<p class="dossier-meta">' +
      esc((section.content && section.content.ranking_method) || "") +
      "</p>" +
      '<table class="dossier-table"><thead><tr><th>Band</th><th>Finding</th><th>Type</th><th>Period</th><th>Why included</th></tr></thead><tbody>' +
      rows +
      "</tbody></table>"
    );
  }

  function renderMethodology(section, dossier) {
    var c = (section && section.content) || {};
    var evidence = (c.evidence_index || []).slice(0, 30);
    return (
      "<h2>Evidence and Methodology</h2>" +
      '<p class="dossier-meta">Precomputed modules: ' +
      esc((c.precomputed_modules || []).join(", ") || "none") +
      " · Runtime-adapted: " +
      esc((c.runtime_adapted_modules || []).join(", ") || "none") +
      " · LLM used: " +
      esc(c.llm_used === true ? "yes" : "no") +
      " · Synthesis: " +
      esc(c.synthesis_engine || "") +
      "</p>" +
      "<p><strong>Evidence index (sample)</strong></p><ul>" +
      evidenceList(evidence) +
      "</ul>" +
      (c.report_excerpt
        ? '<p class="dossier-meta">Report excerpt present (' +
          esc(String(c.report_excerpt).length) +
          " chars).</p>"
        : "") +
      '<p class="dossier-meta">Analysis run: ' +
      esc(dossier.analysis_run_id || "—") +
      "</p>"
    );
  }

  function renderLimitations(dossier) {
    var items = (dossier.limitations || [])
      .map(function (x) {
        return "<li>" + esc(x) + "</li>";
      })
      .join("");
    return "<h2>Limitations and Disclaimer</h2><ul>" + items + "</ul>";
  }

  function renderNavNotice(message, kind) {
    var el = document.getElementById("dossier-nav-notice");
    if (!el) return;
    if (!message) {
      el.hidden = true;
      el.innerHTML = "";
      return;
    }
    var cls = kind === "error" ? "reporting-notice--error" : "reporting-notice--warn";
    el.hidden = false;
    el.innerHTML =
      '<div class="reporting-notice ' + cls + '" role="alert">' + esc(message) + "</div>";
  }

  function renderReportLinks(reports, nav) {
    var el = document.getElementById("dossier-report-links");
    if (!el) return;
    var mods = (nav && nav.modules) || {};
    var companyId = (state.dossier && state.dossier.company && state.dossier.company.company_id) || "SYS";
    var periodSuffix = state.period && state.period !== "ALL" ? "&period=" + encodeURIComponent(state.period) : "";

    var linkItems = [];
    (reports || []).forEach(function (r) {
      var modKey =
        r.report_id === "trust"
          ? "mid2"
          : r.report_id === "temporal"
          ? "causes"
          : r.report_id === "cross_company"
          ? "ccai"
          : r.report_id === "consolidated"
          ? "dossier"
          : null;
      var mod = modKey ? mods[modKey] : null;
      if (r.report_id === "fraud") {
        linkItems.push(
          '<span class="reporting-pill-link reporting-pill-link--disabled" title="Separate Enterprise lane">' +
            esc(r.title) +
            " · separate Enterprise lane</span>"
        );
        return;
      }
      if (r.report_id === "consolidated") {
        var dossierHref =
          (mod && mod.href) ||
          "/dossier?company=" + encodeURIComponent(companyId) + periodSuffix;
        linkItems.push(
          '<a class="reporting-pill-link" href="' +
            esc(dossierHref) +
            '"><strong>Primary Dossier</strong> (' +
            esc(companyId) +
            (state.period !== "ALL" ? " · " + esc(state.period) : "") +
            ")</a>"
        );
        return;
      }
      var isSupported = mod ? !!mod.supported && !!r.available : !!r.available;
      if (r.report_id === "trust") {
        if (r.available && (!mod || mod.supported)) {
          var trustViewHref =
            "/dossier?company=" + encodeURIComponent(companyId) + periodSuffix + "&report=trust";
          var mid2Href = (mod && mod.href) || "/mid2?company=" + encodeURIComponent(companyId) + periodSuffix;
          linkItems.push(
            '<a class="reporting-pill-link" href="' +
              esc(trustViewHref) +
              '">Trust Report (individual view)</a>'
          );
          linkItems.push(
            '<a class="reporting-pill-link" href="' +
              esc(mid2Href) +
              '">' +
              (companyId === "SYS"
                ? "Mid-2 Reference Report (pre-generated on disk)"
                : "Mid-2 Company Report") +
              "</a>"
          );
        } else if (mod && mod.supported) {
          // Trust (the SYS-only adapter) is unavailable, but Mid-2 covers this company-year.
          linkItems.push(
            '<span class="reporting-pill-link reporting-pill-link--disabled" title="Trust adapter covers SYS only">' +
              "Trust · SYS only</span>"
          );
          linkItems.push(
            '<a class="reporting-pill-link" href="' +
              esc(mod.href || "/mid2?company=" + encodeURIComponent(companyId) + periodSuffix) +
              '">Mid-2 Company Report</a>'
          );
        } else {
          linkItems.push(
            '<span class="reporting-pill-link reporting-pill-link--disabled" title="' +
              esc((mod && mod.message) || "SYS only") +
              '">Trust / Mid-2 Reference · unavailable (' +
              esc((mod && mod.message) || "not in the Mid-2 eligibility registry") +
              ")</span>"
          );
        }
        return;
      }
      if (isSupported && mod && mod.href) {
        linkItems.push(
          '<a class="reporting-pill-link" href="' +
            esc(mod.href) +
            '">' +
            esc(r.title) +
            " → " +
            esc(mod.href) +
            "</a>"
        );
      } else {
        var reason = (mod && mod.message) || "not integrated for " + companyId;
        linkItems.push(
          '<span class="reporting-pill-link reporting-pill-link--disabled" title="' +
            esc(reason) +
            '">' +
            esc(r.title) +
            " · unavailable (" +
            esc(reason) +
            ")</span>"
        );
      }
    });

    if (mods.mid1) {
      linkItems.push(
        '<span class="reporting-pill-link reporting-pill-link--disabled" title="' +
          esc(mods.mid1.notes || "") +
          '">Mid-1 Experimental: AAPL, MSFT, GOOGL only (separate US sample dataset)</span>'
      );
    }

    el.innerHTML = linkItems.join(" ");
  }

  function populatePeriods(dossier, supportedPeriods) {
    var select = document.getElementById("dossier-period");
    var periods = {};
    (supportedPeriods || []).forEach(function (p) {
      if (p) periods[String(p).toUpperCase()] = true;
    });
    (dossier.findings || []).forEach(function (f) {
      if (f.reporting_period) periods[String(f.reporting_period).toUpperCase()] = true;
    });
    var keys = Object.keys(periods).sort();
    var current = state.period;
    select.innerHTML =
      '<option value="ALL">All periods in dossier</option>' +
      keys
        .map(function (p) {
          return '<option value="' + esc(p) + '">' + esc(p) + "</option>";
        })
        .join("");
    if (current && (current === "ALL" || periods[current])) {
      select.value = current;
    } else {
      state.period = "ALL";
      select.value = "ALL";
    }
  }

  function applyViewVisibility() {
    var view = state.reportView;
    var map = {
      consolidated: panelIds(),
      trust: [
        "dossier-modules",
        "dossier-trust",
        "dossier-verification",
        "dossier-metrics",
        "dossier-temporal-consistency",
        "dossier-methodology",
        "dossier-limitations",
      ],
      temporal: [
        "dossier-modules",
        "dossier-temporal-anomalies",
        "dossier-causes",
        "dossier-methodology",
        "dossier-limitations",
      ],
      cross_company: [
        "dossier-modules",
        "dossier-ccai",
        "dossier-methodology",
        "dossier-limitations",
      ],
      fraud: ["dossier-modules", "dossier-limitations"],
    };
    var keep = map[view] || map.consolidated;
    panelIds().forEach(function (id) {
      var el = document.getElementById(id);
      if (!el) return;
      if (keep.indexOf(id) === -1) {
        el.hidden = true;
      }
    });
    if (view === "fraud") {
      show(
        "dossier-status",
        "<h2>Fraud Investigation Report</h2><p class=\"dossier-meta\">Enterprise Fraud remains a separate module and is not integrated into this financial-statement dossier. Open Enterprise for transaction investigation.</p>"
      );
    }
  }

  function renderDossier(d) {
    state.dossier = d;
    var company = d.company || {};
    if (state.reportView !== "fraud") {
      var statusEl = document.getElementById("dossier-status");
      statusEl.innerHTML =
        "<h2>Company Overview</h2>" +
        "<p><strong>" +
        esc(company.display_name || company.company_id) +
        "</strong> (" +
        esc(company.ticker || "") +
        ")</p>" +
        '<p class="dossier-meta">Currency: ' +
        esc(company.default_currency || "") +
        " · Basis: " +
        esc(company.default_basis || "") +
        " · Schema: " +
        esc(d.schema_version) +
        " · View: " +
        esc(state.reportView) +
        " · Period filter: " +
        esc(state.period) +
        "</p>";
    }

    show("dossier-executive", renderExecutive(d.sections.executive_summary));
    show("dossier-modules", renderModules(d.module_execution));
    show(
      "dossier-context",
      renderContext(d.sections.company_and_reporting_context || { content: {} })
    );
    show(
      "dossier-trust",
      renderTrust(d.sections.financial_trust_assessment || { available: false, content: {} }, d)
    );
    show(
      "dossier-verification",
      renderVerification(
        d.sections.verification_findings || { content: { findings: [] } },
        d
      )
    );
    show(
      "dossier-metrics",
      renderMetrics(
        d.sections.available_financial_metrics || { content: { findings: [] } },
        d
      )
    );
    show(
      "dossier-temporal-consistency",
      renderTemporalConsistency(d.sections.temporal_consistency || { content: {} }, d)
    );
    show(
      "dossier-temporal-anomalies",
      renderTemporalAnomalies(d.sections.temporal_anomaly_findings || { content: {} }, d)
    );
    show(
      "dossier-causes",
      renderCauses(d.sections.cause_identification_findings || { content: {} }, d)
    );
    show(
      "dossier-ccai",
      renderCcai(d.sections.cross_company_findings || { content: {} }, d)
    );
    show(
      "dossier-relationships",
      renderRelationships(d.sections.combined_findings_and_relationships || { content: {} })
    );
    show(
      "dossier-attention",
      renderAttention(d.sections.key_findings_requiring_attention || { content: { items: [] } })
    );
    show(
      "dossier-methodology",
      renderMethodology(d.sections.methodology_and_evidence || { content: {} }, d)
    );
    show("dossier-limitations", renderLimitations(d));
    applyViewVisibility();
  }

  function refreshNavigationContext(companyId, period) {
    var qs = new URLSearchParams();
    if (companyId) qs.set("company", companyId);
    if (period && period !== "ALL") qs.set("period", period);
    fetch("/api/navigation/context?" + qs.toString())
      .then(function (r) {
        return r.json();
      })
      .then(function (ctx) {
        if (ctx && ctx.ok) {
          state.navigation = ctx;
          renderReportLinks(state.reports, ctx);
        }
      })
      .catch(function () {});
  }

  function loadCompany(companyId) {
    var statusEl = document.getElementById("dossier-status");
    statusEl.innerHTML = "<p>Loading " + esc(companyId) + " dossier…</p>";
    panelIds().forEach(hide);

    var reqPeriod = state.period && state.period !== "ALL" ? state.period : "";
    var url = "/api/dossier/" + encodeURIComponent(companyId) + (reqPeriod ? "?period=" + encodeURIComponent(reqPeriod) : "");

    fetch(url)
      .then(function (r) {
        return r.json().then(function (body) {
          return { ok: r.ok, status: r.status, body: body };
        });
      })
      .then(function (res) {
        if (res.status === 422 && res.body && res.body.error === "unsupported_period") {
          renderNavNotice(res.body.message, "warn");
          state.period = "ALL";
          return fetch("/api/dossier/" + encodeURIComponent(companyId)).then(function (r2) {
            return r2.json().then(function (b2) {
              return { ok: r2.ok, status: r2.status, body: b2, keepNotice: true };
            });
          });
        }
        return res;
      })
      .then(function (res) {
        if (!res.ok || !res.body.ok) {
          renderNavNotice(
            (res.body && (res.body.message || res.body.error)) || "Failed to load dossier",
            "error"
          );
          statusEl.innerHTML =
            '<p class="dossier-error">Failed to load dossier (' +
            esc(res.status) +
            "): " +
            esc((res.body && (res.body.message || res.body.error)) || "unknown error") +
            "</p>";
          return;
        }
        if (!res.keepNotice && !state.navWarning) {
          renderNavNotice(null);
        }
        state.navWarning = null;
        state.reports = res.body.reports || [];
        state.navigation = res.body.navigation || state.navigation;
        populatePeriods(res.body.dossier, res.body.supported_periods);
        renderReportLinks(state.reports, state.navigation);
        renderDossier(res.body.dossier);
      })
      .catch(function (err) {
        statusEl.innerHTML =
          '<p class="dossier-error">Request failed: ' + esc(err && err.message) + "</p>";
      });
  }

  function initPicker() {
    var select = document.getElementById("dossier-company");
    var periodSelect = document.getElementById("dossier-period");
    var reportSelect = document.getElementById("dossier-report");
    var params = new URLSearchParams(window.location.search);
    state.period = (params.get("period") || "ALL").toUpperCase();
    state.reportView = (params.get("report") || "consolidated").toLowerCase();
    if (reportSelect) reportSelect.value = state.reportView;

    var initialNav = window.__DOSSIER_NAV__ || {};
    var requestedCompany = (params.get("company") || "").trim().toUpperCase();
    if (requestedCompany && initialNav.company && initialNav.company.supplied && !initialNav.company.ok) {
      state.navWarning = initialNav.company.message;
      renderNavNotice(initialNav.company.message, "error");
    }

    fetch("/api/dossier/companies")
      .then(function (r) {
        return r.json();
      })
      .then(function (body) {
        var catalog = (body.catalog && body.catalog.companies) || [];
        if (!catalog.length) {
          catalog = [{ company_id: "SYS", display_name: "Systems Limited", dossier_supported: true }];
        }
        select.innerHTML = catalog
          .filter(function (c) {
            return c.dossier_supported !== false;
          })
          .map(function (c) {
            var lanes = [];
            if (c.mid2_trust_available || (c.lanes && c.lanes.mid2_trust)) lanes.push("Trust");
            if (c.cause_identification_available || (c.lanes && c.lanes.cause_identification))
              lanes.push("Causes");
            if (c.ccai_available || (c.lanes && c.lanes.ccai)) lanes.push("CCAI");
            return (
              '<option value="' +
              esc(c.company_id) +
              '">' +
              esc(c.company_id) +
              " — " +
              esc(c.display_name || c.company_id) +
              (lanes.length ? " (" + lanes.join(", ") + ")" : "") +
              "</option>"
            );
          })
          .join("");
        var initial = (params.get("company") || "SYS").toUpperCase();
        var hasMatch = [].some.call(select.options, function (o) { return o.value === initial; });
        if (hasMatch) {
          select.value = initial;
        }
        select.addEventListener("change", function () {
          var id = select.value;
          state.navWarning = null;
          renderNavNotice(null);
          var url = new URL(window.location.href);
          url.searchParams.set("company", id);
          window.history.replaceState({}, "", url);
          loadCompany(id);
        });
        periodSelect.addEventListener("change", function () {
          state.period = periodSelect.value;
          state.navWarning = null;
          renderNavNotice(null);
          var url = new URL(window.location.href);
          url.searchParams.set("period", state.period);
          window.history.replaceState({}, "", url);
          if (state.dossier) {
            renderDossier(state.dossier);
            refreshNavigationContext(select.value, state.period);
          }
        });
        reportSelect.addEventListener("change", function () {
          state.reportView = reportSelect.value;
          var url = new URL(window.location.href);
          url.searchParams.set("report", state.reportView);
          window.history.replaceState({}, "", url);
          if (state.dossier) renderDossier(state.dossier);
        });
        if (requestedCompany && !hasMatch && initialNav.company && !initialNav.company.ok) {
          document.getElementById("dossier-status").innerHTML =
            '<p class="dossier-error">' + esc(initialNav.company.message) + "</p>";
          return;
        }
        loadCompany(select.value);
      })
      .catch(function () {
        loadCompany("SYS");
      });
  }

  initPicker();
})();
