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

  /** Product-facing copy for API/nav strings without changing backend payloads. */
  function productizeCopy(text) {
    return String(text == null ? "" : text)
      .replace(/\bMid-2\b/g, "Financial Reports")
      .replace(/\bMid-1\b/g, "Sample Reports")
      .replace(/\beligibility registry\b/gi, "company coverage")
      .replace(/\bStage B\b/g, "corrected")
      .replace(/\bPhase\s*\d+\s*[–-]\s*\d+\b/g, "research")
      .replace(/\bPhase\s*\d+\b/g, "research")
      .replace(/\bfrozen\b/gi, "stored");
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

  function verificationStatusClass(status) {
    var s = String(status || "").toLowerCase();
    if (s === "supported") return "dossier-pill--ok";
    if (s === "contradicted") return "dossier-pill--bad";
    if (s === "inconclusive") return "dossier-pill--warn";
    if (s === "unverifiable" || s === "not_checked" || s === "unavailable") {
      return "dossier-pill--muted";
    }
    return "dossier-pill--muted";
  }

  function verificationStatusPill(finding) {
    var extras = (finding && finding.extras) || {};
    var status = finding && finding.status;
    var label = extras.display_label || status || "—";
    return (
      '<span class="dossier-pill ' +
      verificationStatusClass(status) +
      '" title="' +
      esc(
        "agreement=" +
          (extras.agreement_status || "—") +
          "; pdf=" +
          (extras.pdf_outcome || "not_checked") +
          "; coverage=" +
          (extras.evidence_coverage || "—") +
          "; mode=" +
          (extras.verification_mode || "—")
      ) +
      '">' +
      esc(label) +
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
      "dossier-toc",
      "dossier-executive",
      "dossier-modules",
      "dossier-context",
      "dossier-trust",
      "dossier-verification",
      "dossier-metrics",
      "dossier-interpretation",
      "dossier-temporal-consistency",
      "dossier-temporal-anomalies",
      "dossier-causes",
      "dossier-ccai",
      "dossier-relationships",
      "dossier-compact-signals",
      "dossier-evidence-limitations",
      "dossier-findings-index",
      "dossier-attention",
      "dossier-methodology",
      "dossier-limitations",
    ];
  }

  function roleClass(role) {
    var r = String(role || "").toLowerCase();
    if (r.indexOf("conflict") !== -1) return "dossier-role dossier-role--conflict";
    if (r.indexOf("related") !== -1) return "dossier-role dossier-role--related";
    if (r.indexOf("support") !== -1 || r.indexOf("calculated") !== -1 || r.indexOf("claim") !== -1)
      return "dossier-role dossier-role--support";
    return "dossier-role";
  }

  function assessmentPill(assessment) {
    var a = String(assessment || "insufficient_evidence");
    var cls = "dossier-pill--muted";
    if (a === "strong") cls = "dossier-pill--ok";
    else if (a === "moderate") cls = "dossier-pill--ok";
    else if (a === "mixed") cls = "dossier-pill--warn";
    else if (a === "weak") cls = "dossier-pill--bad";
    return '<span class="dossier-pill ' + cls + '">' + esc(a) + "</span>";
  }

  function compactGroupPeriodMatch(g) {
    if (state.period === "ALL") return true;
    if (periodMatch(g.reporting_period)) return true;
    var involved = g.periods_involved || [];
    for (var i = 0; i < involved.length; i++) {
      if (periodMatch(involved[i])) return true;
    }
    // Keep groups with no period metadata visible under ALL only; when a
    // specific period is selected and neither reporting nor involved matches,
    // hide unless there is no period info at all (legacy).
    if (!g.reporting_period && (!involved || !involved.length)) return true;
    return false;
  }

  function renderCompactLimitationItems(g) {
    var items = g.verification_limitation_items;
    if (!items || !items.length) {
      var plain = g.verification_limitations || [];
      if (!plain.length) return "";
      items = plain.map(function (t) {
        return { text: t, finding_ids: [] };
      });
    }
    return (
      '<div class="dossier-compact-limitations"><p class="dossier-meta"><strong>Verification limitations (' +
      esc(String(items.length)) +
      "):</strong></p><ul>" +
      items
        .map(function (item) {
          var fids = item.finding_ids || [];
          var anchors = fids
            .map(function (fid) {
              return findingAnchor(fid);
            })
            .join(" ");
          return (
            "<li>" +
            esc(item.text || "") +
            (anchors ? " · " + anchors : "") +
            "</li>"
          );
        })
        .join("") +
      "</ul></div>"
    );
  }

  function renderCompactSignals(section) {
    var c = (section && section.content) || {};
    if (!section || section.available === false) {
      return (
        "<h2>Compact Signals</h2>" +
        '<p class="dossier-meta">Signal compaction unavailable.</p>'
      );
    }
    var counts = c.counts || {};
    var originalCount =
      counts.original_finding_count != null
        ? counts.original_finding_count
        : c.original_finding_count;
    var uniqueCount =
      counts.unique_findings_represented != null
        ? counts.unique_findings_represented
        : c.unique_findings_represented != null
          ? c.unique_findings_represented
          : c.findings_represented_in_groups;
    var memberCount =
      counts.group_member_count != null
        ? counts.group_member_count
        : c.group_member_count;
    var overlapCount =
      counts.overlapping_finding_count != null
        ? counts.overlapping_finding_count
        : c.overlapping_finding_count;
    var uncompactedCount =
      counts.uncompacted_finding_count != null
        ? counts.uncompacted_finding_count
        : c.uncompacted_finding_count;
    var groupCount =
      counts.compact_group_count != null
        ? counts.compact_group_count
        : c.compact_group_count;

    var groups = (c.groups || []).filter(compactGroupPeriodMatch);
    function memberList(label, items) {
      items = items || [];
      if (!items.length) return "";
      return (
        "<p><strong>" +
        esc(label) +
        ":</strong></p><ul>" +
        items
          .map(function (m) {
            return (
              "<li>" +
              findingAnchor(m.finding_id) +
              " · " +
              esc(m.evidence_role || m.role || "") +
              " · " +
              esc(m.finding_type || "") +
              " · " +
              esc(m.source_module || "") +
              " · " +
              esc(m.evidence_quality || "") +
              " · period " +
              esc(m.reporting_period || "—") +
              (m.title ? " — " + esc(m.title) : "") +
              "</li>"
            );
          })
          .join("") +
        "</ul>"
      );
    }
    var cards = groups
      .map(function (g, idx) {
        var detailsId = "compact-details-" + idx;
        var involved = g.periods_involved || [];
        var periodLabel =
          "Reporting period: " +
          esc(g.reporting_period || "—") +
          " · Periods involved: " +
          esc(involved.length ? involved.join(", ") : g.reporting_period || "—");
        var notes = g.conflicting_notes || [];
        return (
          '<article class="dossier-card">' +
          "<h3>" +
          esc(g.title || g.group_id) +
          "</h3>" +
          "<p>" +
          '<span class="dossier-pill dossier-pill--muted">' +
          esc(g.compaction_kind || "") +
          "</span> " +
          '<span class="dossier-pill dossier-pill--muted">' +
          esc(g.evidence_quality || "") +
          "</span></p>" +
          "<p>" +
          esc(g.description || "") +
          "</p>" +
          '<p class="dossier-meta">Group members: ' +
          esc(
            g.group_member_count != null
              ? g.group_member_count
              : g.underlying_finding_count != null
                ? g.underlying_finding_count
                : (g.original_finding_ids || []).length
          ) +
          " · Modules: " +
          esc((g.source_modules || []).join(", ") || "—") +
          " · " +
          periodLabel +
          " · Metric: " +
          esc(g.metric_id || "—") +
          "</p>" +
          renderCompactLimitationItems(g) +
          (notes.length
            ? '<div class="dossier-compact-notes"><p class="dossier-meta"><strong>Notes (' +
              esc(String(notes.length)) +
              "):</strong></p><ul>" +
              notes
                .map(function (n) {
                  return "<li>" + esc(n) + "</li>";
                })
                .join("") +
              "</ul></div>"
            : "") +
          "<details id=\"" +
          detailsId +
          "\"><summary>Original findings (" +
          esc(String((g.original_finding_ids || []).length)) +
          ")</summary>" +
          memberList("Supporting", g.supporting_findings) +
          memberList("Conflicting", g.conflicting_findings) +
          memberList("Related (distinct)", g.related_findings) +
          '<p class="dossier-meta">Compaction reason: ' +
          esc(g.compaction_reason || "") +
          "</p>" +
          "</details></article>"
        );
      })
      .join("");
    return (
      "<h2>Compact Signals</h2>" +
      '<p class="dossier-meta">Evidence-preserving compaction. Original findings are never deleted. ' +
      "Group-member slots are not unique findings.</p>" +
      '<ul class="dossier-compact-counts">' +
      "<li>Original findings: " +
      esc(originalCount != null ? originalCount : "—") +
      "</li>" +
      "<li>Unique findings represented: " +
      esc(uniqueCount != null ? uniqueCount : "—") +
      "</li>" +
      "<li>Group-member count: " +
      esc(memberCount != null ? memberCount : "—") +
      "</li>" +
      "<li>Overlapping findings: " +
      esc(overlapCount != null ? overlapCount : "—") +
      "</li>" +
      "<li>Uncompacted findings: " +
      esc(uncompactedCount != null ? uncompactedCount : "—") +
      "</li>" +
      "<li>Compact groups: " +
      esc(groupCount != null ? groupCount : groups.length) +
      "</li>" +
      "</ul>" +
      (cards || "<p>No compact signal groups for this filter.</p>")
    );
  }

  function renderInterpretation(section) {
    var c = (section && section.content) || {};
    if (!section || section.available === false) {
      return (
        "<h2>Financial Interpretation</h2>" +
        '<p class="dossier-meta">Interpretation unavailable for this company.</p>'
      );
    }
    var cats = c.categories || [];
    var companyLevel = c.company_level || {};
    var catRows = cats
      .map(function (cat) {
        return (
          "<tr><td>" +
          esc(cat.title || cat.category_id) +
          "</td><td>" +
          assessmentPill(cat.assessment) +
          '<div class="dossier-meta">' +
          esc(cat.assessment_reason || "") +
          "</div></td><td>" +
          esc((cat.relevant_periods || []).join(", ") || "—") +
          "</td><td>" +
          esc((cat.positive_signals || []).slice(0, 2).join(" · ") || "—") +
          "</td><td>" +
          esc((cat.negative_signals || []).slice(0, 2).join(" · ") || "—") +
          "</td></tr>"
        );
      })
      .join("");
    function listBlock(title, items) {
      items = items || [];
      if (!items.length) return "";
      return (
        "<h3>" +
        esc(title) +
        "</h3><ul>" +
        items
          .slice(0, 8)
          .map(function (x) {
            return "<li>" + esc(x) + "</li>";
          })
          .join("") +
        "</ul>"
      );
    }
    return (
      "<h2>Historical Financial Interpretation</h2>" +
      '<p class="dossier-meta">' +
      esc(companyLevel.disclaimer || "") +
      " · Deterministic engine (no LLM). Uses the audited interpretation module. Signal strength, evidence reliability, and peer position are separate dimensions.</p>" +
      '<table class="dossier-table"><thead><tr><th>Category</th><th>Assessment</th><th>Periods</th><th>Positive signals</th><th>Negative signals</th></tr></thead><tbody>' +
      catRows +
      "</tbody></table>" +
      listBlock("Improving", companyLevel.improving) +
      listBlock("Deteriorating", companyLevel.deteriorating) +
      listBlock("Mixed", companyLevel.mixed) +
      listBlock("Unusual vs history", companyLevel.unusual_vs_history) +
      listBlock("Unusual vs peers", companyLevel.unusual_vs_peers) +
      listBlock("Reliable conclusions", companyLevel.reliable_conclusions) +
      listBlock("Cannot currently conclude", companyLevel.cannot_currently_conclude)
    );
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

  // Canonical HTML id for a finding lives only on Findings Index rows:
  // id="finding-{finding_id}". Detail cards must not emit that id.
  function findingAnchor(fid) {
    return fid ? '<a class="dossier-finding-ref" href="#finding-' + esc(fid) + '">' + esc(fid) + "</a>" : "—";
  }

  function renderModules(moduleExecution, presentation) {
    var cov = ((presentation || {}).content || {}).research_coverage || {};
    var rowsFromPresentation = cov.modules || [];
    var sourceKind = {
      mid2_trust: "Verified financial report (on disk)",
      cause_identification: "Anomaly investigation (precomputed)",
      ccai: "Cross-company intelligence (precomputed)",
      enterprise_fraud: "Transaction risk analysis",
    };
    var rows;
    if (rowsFromPresentation.length) {
      rows = rowsFromPresentation
        .map(function (m) {
          var stateOk = String(m.coverage || "").indexOf("completed") === 0;
          return (
            "<tr><td>" +
            esc(m.label || m.module_id) +
            "</td><td>" +
            pill(m.coverage || m.state || "", stateOk) +
            "</td><td>" +
            esc(sourceKind[m.module_id] || "Integrated analysis") +
            "</td><td>" +
            esc(productizeCopy(m.detail || "")) +
            "</td><td>" +
            (stateOk
              ? esc(m.finding_count != null ? m.finding_count : 0)
              : "Not a zero-finding result: " + esc(m.state || "not_integrated")) +
            "</td></tr>"
          );
        })
        .join("");
    } else {
      rows = Object.keys(moduleExecution || {})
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
            esc(sourceKind[key] || "Integrated analysis") +
            "</td><td>" +
            esc(productizeCopy(m.detail || "")) +
            "</td><td>" +
            findingsDisplay +
            "</td></tr>"
          );
        })
        .join("");
    }
    return (
      "<h2>Research Coverage and Module Status</h2>" +
      '<p class="dossier-meta">' +
      esc(productizeCopy(cov.note || "Unavailable modules are coverage gaps, never labelled as zero findings or financial deterioration.")) +
      (cov.trust_only
        ? " This company currently has Trust-only coverage in the dossier integration."
        : "") +
      "</p>" +
      '<table class="dossier-table"><thead><tr><th>Module</th><th>Coverage</th><th>Data mode</th><th>Detail</th><th>Findings</th></tr></thead><tbody>' +
      rows +
      "</tbody></table>"
    );
  }

  function renderExecutive(section, dossier) {
    var c = (section && section.content) || {};
    var presentation =
      (((dossier || {}).sections || {}).consolidated_presentation || {}).content || {};
    var exec = presentation.executive_intelligence || {};
    var narrative = exec.narrative_bullets || c.narrative_bullets || c.bullets || [];
    var bullets = narrative
      .map(function (b) {
        return "<li>" + esc(b) + "</li>";
      })
      .join("");
    var counts = exec.finding_counts || c.finding_counts || {};
    var scenarioCounts =
      exec.scenario_counts_by_classification || c.scenario_counts_by_classification || {};
    var scenarioRows = Object.keys(scenarioCounts)
      .map(function (k) {
        return (
          "<tr><td>" +
          esc(k) +
          "</td><td>" +
          esc(scenarioCounts[k]) +
          "</td></tr>"
        );
      })
      .join("");
    var lims = exec.important_evidence_limitations || c.important_evidence_limitations || [];
    var limHtml = lims
      .map(function (item) {
        var anchors = (item.finding_ids || [])
          .map(function (fid) {
            return findingAnchor(fid);
          })
          .join(" ");
        return (
          "<li><span class=\"dossier-pill dossier-pill--muted\">" +
          esc(item.kind || "") +
          "</span> " +
          esc(item.text || "") +
          (anchors ? " · " + anchors : "") +
          "</li>"
        );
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
          ' <span class="dossier-meta">(' +
          esc(m.module) +
          ")</span></li>"
        );
      })
      .join("");
    return (
      "<h2>Executive Financial Intelligence Summary</h2>" +
      "<p><strong>" +
      esc(exec.company_name || c.company_name || c.company_id || "") +
      "</strong> · Reporting periods: " +
      esc(
        (exec.reporting_periods || c.reporting_periods_in_scope || []).join(", ") || "—"
      ) +
      "</p>" +
      '<p class="dossier-meta">' +
      esc(exec.disclaimer || c.disclaimer || "") +
      " No overall financial-health score. Generated from structured module outputs (no LLM).</p>" +
      '<div class="dossier-stat-grid">' +
      "<div><span class=\"dossier-stat-label\">Original findings</span><strong>" +
      esc(counts.original_finding_count != null ? counts.original_finding_count : "—") +
      "</strong></div>" +
      "<div><span class=\"dossier-stat-label\">Unique in compact groups</span><strong>" +
      esc(
        counts.unique_findings_represented != null
          ? counts.unique_findings_represented
          : "—"
      ) +
      "</strong></div>" +
      "<div><span class=\"dossier-stat-label\">Uncompacted</span><strong>" +
      esc(
        counts.uncompacted_finding_count != null ? counts.uncompacted_finding_count : "—"
      ) +
      "</strong></div>" +
      "<div><span class=\"dossier-stat-label\">Overlapping memberships</span><strong>" +
      esc(
        counts.overlapping_finding_count != null ? counts.overlapping_finding_count : "—"
      ) +
      "</strong></div>" +
      "</div>" +
      "<h3>Deterministic summary</h3><ul class=\"dossier-narrative\">" +
      bullets +
      "</ul>" +
      (scenarioRows
        ? "<h3>Scenario counts by classification</h3>" +
          '<table class="dossier-table dossier-table--narrow"><thead><tr><th>Classification</th><th>Count</th></tr></thead><tbody>' +
          scenarioRows +
          "</tbody></table>"
        : "") +
      (limHtml
        ? "<h3>Important evidence limitations</h3><ul>" + limHtml + "</ul>"
        : "") +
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
          "Report Trust Intelligence",
          trustState
        );
      }
      return (
        "<h2>Report Trust Intelligence</h2>" +
        '<p class="dossier-meta">' +
        esc((section && section.content && section.content.note) || "Not available for this company.") +
        "</p>"
      );
    }
    var ind = (section.content && section.content.independent) || {};
    var gen = (section.content && section.content.generation) || {};
    var headline = (section.content && section.content.headline_fy2025) || {};
    return (
      "<h2>Report Trust Intelligence</h2>" +
      '<p class="dossier-meta">Calculated financial metrics and extracted annual-report claims are separate evidence identities. See Metrics and Verification sections below.</p>' +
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
      '<p class="dossier-meta">Aggregate supported rate is not the same as PDF-backed verification. ' +
      "See Verification Findings for per-claim PDF outcome vs reference agreement.</p>" +
      "<p><strong>FY2025 headline metrics (from verified report, not recomputed):</strong> " +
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
        var x = f.extras || {};
        return (
          "<tr><td>" +
          findingAnchor(f.finding_id) +
          (x.claim_id ? " · " + esc(x.claim_id) : "") +
          "</td><td>" +
          esc(f.reporting_period || "") +
          "</td><td>" +
          verificationStatusPill(f) +
          "</td><td>" +
          esc(x.pdf_outcome || "not_checked") +
          "</td><td>" +
          esc(x.agreement_status || "—") +
          "</td><td>" +
          esc(f.title) +
          "</td></tr>"
        );
      })
      .join("");
    var honestyNote =
      '<p class="dossier-meta">Status separates PDF verification from reference-store agreement. ' +
      "Green = supported by available PDF evidence. Amber = PDF inconclusive / partial. " +
      "Reference agreement alone is not shown as fully verified.</p>";
    return (
      "<h2>Verification Findings</h2>" +
      honestyNote +
      "<p>Showing " +
      Math.min(25, findings.length) +
      " of " +
      findings.length +
      " claim verification findings.</p>" +
      '<table class="dossier-table"><thead><tr><th>Claim</th><th>Period</th><th>Verification</th><th>PDF outcome</th><th>Agreement</th><th>Title</th></tr></thead><tbody>' +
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
      return "<h2>Available Financial Metrics</h2><p class=\"dossier-meta\">No metric findings for this filter.</p>";
    }
    var body = findings
      .map(function (f) {
        return (
          "<tr><td>" +
          findingAnchor(f.finding_id) +
          "</td><td>" +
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
      '<table class="dossier-table"><thead><tr><th>Finding</th><th>Period</th><th>Metric</th><th>Value</th><th>Unit</th></tr></thead><tbody>' +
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
                "<li><strong>" +
                esc(f.title) +
                "</strong> — " +
                esc(f.description) +
                " · " +
                findingAnchor(f.finding_id) +
                "</li>"
              );
            })
            .join("") +
          "</ul>"
        : "<p>No failed temporal consistency checks for this filter.</p>")
    );
  }

  function renderTemporalAnomalies(section, dossier) {
    var causesState = moduleState(dossier, "cause_identification");
    if (
      causesState.state === "not_integrated" ||
      causesState.state === "integrated_not_run"
    ) {
      return unavailableModuleHtml(
        "Temporal Anomaly Intelligence",
        causesState
      );
    }
    var findings = filterFindings((section && section.content && section.content.findings) || []);
    var cards = findings
      .map(function (f) {
        var x = f.extras || {};
        return (
          '<article class="dossier-finding">' +
          "<h3>" +
          esc(f.title) +
          "</h3>" +
          "<p>" +
          pill(x.anomaly_classification || f.status, x.anomaly_classification === "ANOMALOUS") +
          pill(f.reporting_period || "", false) +
          pill(f.metric_id || "", false) +
          pill(x.change_direction || "", false) +
          "</p>" +
          "<p>" +
          esc(f.description) +
          "</p>" +
          '<p class="dossier-meta">Anomaly metric: ' +
          esc(f.metric_id || "—") +
          " · Fiscal period: " +
          esc(f.reporting_period || "—") +
          " · Direction: " +
          esc(x.change_direction || "—") +
          " · Classification: " +
          esc(x.anomaly_classification || "—") +
          "</p>" +
          '<p class="dossier-meta">Observed: ' +
          esc(f.observed_value) +
          " · Previous: " +
          esc(f.reference_value) +
          " · Change: " +
          esc(x.percentage_change != null ? x.percentage_change + "%" : "—") +
          "</p>" +
          '<p class="dossier-meta">Finding: ' +
          findingAnchor(f.finding_id) +
          " · Module: cause_identification. Anomalies are not proven fraud.</p>" +
          "<p><strong>Evidence</strong></p><ul>" +
          evidenceList(f.evidence_references) +
          "</ul></article>"
        );
      })
      .join("");
    return (
      "<h2>Temporal Anomaly Intelligence</h2>" +
      '<p class="dossier-meta">' +
      esc((section && section.content && section.content.note) || "") +
      " Own-history unusualness only — never described as proven fraud.</p>" +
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
          '<article class="dossier-finding">' +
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
          '<p class="dossier-meta">Possible explanation — not a confirmed cause. Finding: ' +
          findingAnchor(f.finding_id) +
          "</p>" +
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
      return unavailableModuleHtml("Cross-Company Intelligence", ccaiState);
    }
    var findings = filterFindings((section && section.content && section.content.findings) || []);
    var summary = (section && section.content && section.content.summary) || {};
    var cards = findings
      .map(function (f) {
        var x = f.extras || {};
        var attenuated = x.evidence_available === false;
        return (
          '<article class="dossier-finding' +
          (attenuated ? " dossier-finding--attenuated" : "") +
          '">' +
          "<h3>" +
          esc(f.title) +
          "</h3>" +
          "<p>" +
          pill(f.reporting_period || "", false) +
          pill(x.panel_metric || f.metric_id || "", false) +
          pill(
            attenuated ? "attenuated peer evidence" : "evidence available",
            !attenuated
          ) +
          (x.small_peer_group ? pill("small peer group", false) : "") +
          "</p>" +
          "<p>" +
          esc(f.description) +
          "</p>" +
          '<p class="dossier-meta">Company metric: ' +
          esc(f.observed_value) +
          " · Peer metric (median): " +
          esc(f.reference_value) +
          " · Comparison period: " +
          esc(f.reporting_period || "—") +
          " · Peer sample size: " +
          esc(x.peer_group_size != null ? x.peer_group_size : "—") +
          " · Direction: " +
          esc(x.anomaly_direction || "—") +
          "</p>" +
          '<p class="dossier-meta">Finding: ' +
          findingAnchor(f.finding_id) +
          ". Precomputed peer comparison (not live recomputation); not fraud. " +
          (attenuated
            ? "Attenuated evidence is not fully supported and must not be treated as industry-normal confirmation."
            : "") +
          "</p>" +
          "<p><strong>Evidence</strong></p><ul>" +
          evidenceList(f.evidence_references) +
          "</ul></article>"
        );
      })
      .join("");
    return (
      "<h2>Cross-Company Intelligence</h2>" +
      '<p class="dossier-meta">' +
      esc((section && section.content && section.content.note) || "") +
      " Missing peer anomalies are not evidence of normal industry performance.</p>" +
      "<p>" +
      pill("Peer anomalies: " + findings.length, true) +
      pill(
        "Evidence gaps (all periods): " +
          (summary.evidence_unavailable_count != null
            ? summary.evidence_unavailable_count
            : "—"),
        false
      ) +
      "</p>" +
      (findings.length ? cards : "<p>No CCAI peer anomaly findings for this filter.</p>")
    );
  }

  function scenarioClassPill(classification) {
    var a = String(classification || "insufficient_evidence");
    var cls = "dossier-pill--muted";
    if (a === "company_specific_candidate") cls = "dossier-pill--ok";
    else if (a === "contradictory_signals") cls = "dossier-pill--warn";
    else if (a === "peer_aligned_candidate" || a === "industry_wide_candidate")
      cls = "dossier-pill--ok";
    return '<span class="dossier-pill ' + cls + '">' + esc(a) + "</span>";
  }

  function scenarioPeriodsLabel(s) {
    var involved = s.periods_involved || [];
    if (involved.length) return involved.join(", ");
    return s.reporting_period || "—";
  }

  function renderScenarioCards(scenarios) {
    scenarios = (scenarios || []).filter(function (s) {
      if (state.period === "ALL") return true;
      if (periodMatch(s.reporting_period) || !s.reporting_period) return true;
      var involved = s.periods_involved || [];
      for (var i = 0; i < involved.length; i++) {
        if (periodMatch(involved[i])) return true;
      }
      return false;
    });
    if (!scenarios.length) {
      return "<p class=\"dossier-meta\">No scenario cards for this filter.</p>";
    }
    function idList(label, ids, cls) {
      ids = ids || [];
      if (!ids.length) return "";
      return (
        '<p class="dossier-meta"><span class="' +
        roleClass(cls || label) +
        '">' +
        esc(label) +
        "</span>: " +
        ids.map(findingAnchor).join(" · ") +
        "</p>"
      );
    }
    return scenarios
      .map(function (s) {
        var lims = s.verification_limitations || [];
        var cannot = s.cannot_conclude || [];
        var competing = s.competing_explanations || [];
        return (
          '<article class="dossier-card dossier-scenario">' +
          "<h3>" +
          esc(s.title || s.scenario_id) +
          "</h3>" +
          "<p>" +
          scenarioClassPill(s.scenario_classification) +
          " " +
          '<span class="dossier-pill dossier-pill--muted">' +
          esc(s.evidence_quality || "") +
          "</span></p>" +
          '<p class="dossier-meta">Reporting period: ' +
          esc(s.reporting_period || "—") +
          " · Periods involved: " +
          esc(scenarioPeriodsLabel(s)) +
          " · Metrics: " +
          esc((s.metrics_involved || []).join(", ") || "—") +
          "</p>" +
          "<p><strong>Company direction:</strong> " +
          esc(s.company_direction || "unknown") +
          " · <strong>Peer direction:</strong> " +
          esc(s.peer_direction || "no_comparable_evidence") +
          "</p>" +
          "<p>" +
          esc(s.interpretation || "") +
          "</p>" +
          idList("Supporting findings", s.supporting_finding_ids, "supporting") +
          idList("Conflicting findings", s.conflicting_finding_ids, "conflicting") +
          idList("Related findings", s.related_finding_ids, "related") +
          (lims.length
            ? "<div class=\"dossier-compact-limitations\"><p class=\"dossier-meta\"><strong>Evidence-quality qualifications (" +
              esc(String(lims.length)) +
              "):</strong></p><ul>" +
              lims
                .map(function (x) {
                  return "<li>" + esc(x) + "</li>";
                })
                .join("") +
              "</ul></div>"
            : "") +
          (competing.length
            ? "<p class=\"dossier-meta\">Competing explanations: " +
              esc(competing.join(" · ")) +
              "</p>"
            : "") +
          (cannot.length
            ? "<p class=\"dossier-meta\">Cannot conclude: " +
              esc(cannot.join(" · ")) +
              "</p>"
            : "") +
          "</article>"
        );
      })
      .join("");
  }

  function renderRelationships(section) {
    var content = (section && section.content) || {};
    var rels = (content.relationships || []).filter(function (r) {
      return periodMatch(r.reporting_period) || !r.reporting_period || state.period === "ALL";
    });
    var rows = rels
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
          esc((r.limitations || []).join(" · ") || "") +
          "</div></td></tr>"
        );
      })
      .join("");
    var scenarioBlock =
      "<h3>Scenarios</h3>" +
      '<p class="dossier-meta">Existing scenario classifications preserved exactly. Deterministic directional reasoning only — no causation claims. ' +
      "Scenarios: " +
      esc(content.scenario_count != null ? content.scenario_count : (content.scenarios || []).length) +
      ".</p>" +
      renderScenarioCards(content.scenarios || []);
    return (
      "<h2>Scenario-Aware Synthesis</h2>" +
      '<p class="dossier-meta">' +
      esc(content.note || "") +
      " · Relationships: " +
      esc(content.relationship_count != null ? content.relationship_count : rels.length) +
      "</p>" +
      scenarioBlock +
      (rows
        ? '<h3>Relationship records</h3><table class="dossier-table"><thead><tr><th>Type</th><th>Period</th><th>Metrics</th><th>Findings</th><th>Indicates</th></tr></thead><tbody>' +
          rows +
          "</tbody></table>"
        : "<p>No cross-module relationships for this filter.</p>")
    );
  }

  function renderEvidenceLimitations(section) {
    var c = (section && section.content) || {};
    var items = c.items || [];
    if (!items.length) {
      return (
        "<h2>Evidence and Limitations</h2>" +
        '<p class="dossier-meta">No structured evidence limitations catalogued.</p>'
      );
    }
    var rows = items
      .map(function (item) {
        return (
          "<tr><td>" +
          esc(item.kind || "") +
          "</td><td>" +
          esc(item.text || "") +
          "</td><td>" +
          ((item.finding_ids || []).map(findingAnchor).join("<br>") || "—") +
          "</td></tr>"
        );
      })
      .join("");
    return (
      "<h2>Evidence and Limitations</h2>" +
      '<p class="dossier-meta">Inconclusive verification, attenuated peer evidence, incompatible definitions, missing modules, signed-expense caveats, and multi-period comparison limits. Each row links to original findings where available.</p>' +
      '<table class="dossier-table"><thead><tr><th>Kind</th><th>Limitation</th><th>Finding IDs</th></tr></thead><tbody>' +
      rows +
      "</tbody></table>"
    );
  }

  function renderFindingsIndex(section, dossier) {
    var presentation = (section && section.content) || {};
    var rows = presentation.finding_index || [];
    if (!rows.length && dossier && dossier.findings) {
      rows = (dossier.findings || []).map(function (f) {
        return {
          finding_id: f.finding_id,
          finding_type: f.finding_type,
          source_module: f.source_module,
          reporting_period: f.reporting_period,
          metric_id: f.metric_id || ((f.extras || {}).panel_metric),
          status: f.status,
          title: f.title,
        };
      });
    }
    rows = rows.filter(function (r) {
      return periodMatch(r.reporting_period) || !r.reporting_period || state.period === "ALL";
    });
    var html = rows
      .map(function (r) {
        return (
          "<tr id=\"finding-" +
          esc(r.finding_id) +
          "\"><td>" +
          findingAnchor(r.finding_id) +
          "</td><td>" +
          esc(r.source_module || "") +
          "</td><td>" +
          esc(r.finding_type || "") +
          "</td><td>" +
          esc(r.reporting_period || "—") +
          "</td><td>" +
          esc(r.metric_id || "—") +
          "</td><td>" +
          esc(r.status || "—") +
          "</td><td>" +
          esc(r.title || "") +
          "</td></tr>"
        );
      })
      .join("");
    return (
      "<h2>Original Findings Index</h2>" +
      '<p class="dossier-meta">Compact summaries never replace these original FindingEnvelope identities. Click a finding ID from any section to jump here.</p>' +
      '<table class="dossier-table"><thead><tr><th>Finding ID</th><th>Module</th><th>Type</th><th>Period</th><th>Metric</th><th>Status</th><th>Title</th></tr></thead><tbody>' +
      html +
      "</tbody></table>"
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
      '<div class="reporting-notice ' + cls + '" role="alert">' + esc(productizeCopy(message)) + "</div>";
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
            esc(productizeCopy(r.title)) +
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
                ? "Reference Financial Report"
                : "Company Financial Report") +
              "</a>"
          );
        } else if (mod && mod.supported) {
          // Trust (the SYS-only adapter) is unavailable, but Mid-2 covers this company-year.
          linkItems.push(
            '<span class="reporting-pill-link reporting-pill-link--disabled" title="Reference trust view covers SYS only">' +
              "Trust · SYS only</span>"
          );
          linkItems.push(
            '<a class="reporting-pill-link" href="' +
              esc(mod.href || "/mid2?company=" + encodeURIComponent(companyId) + periodSuffix) +
              '">Company Financial Report</a>'
          );
        } else {
          linkItems.push(
            '<span class="reporting-pill-link reporting-pill-link--disabled" title="' +
              esc((mod && mod.message) || "SYS only") +
              '">Financial report · unavailable (' +
              esc((mod && mod.message) || "not in company coverage") +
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
            esc(productizeCopy(r.title)) +
            " → " +
            esc(mod.href) +
            "</a>"
        );
      } else {
        var reason = productizeCopy((mod && mod.message) || "not integrated for " + companyId);
        linkItems.push(
          '<span class="reporting-pill-link reporting-pill-link--disabled" title="' +
            esc(reason) +
            '">' +
            esc(productizeCopy(r.title)) +
            " · unavailable (" +
            esc(reason) +
            ")</span>"
        );
      }
    });

    if (mods.mid1) {
      linkItems.push(
        '<span class="reporting-pill-link reporting-pill-link--disabled" title="' +
          esc(productizeCopy(mods.mid1.notes || "")) +
          '">Sample US reports: AAPL, MSFT, GOOGL only</span>'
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
        "dossier-toc",
        "dossier-modules",
        "dossier-trust",
        "dossier-verification",
        "dossier-metrics",
        "dossier-interpretation",
        "dossier-compact-signals",
        "dossier-temporal-consistency",
        "dossier-evidence-limitations",
        "dossier-findings-index",
        "dossier-methodology",
        "dossier-limitations",
      ],
      temporal: [
        "dossier-toc",
        "dossier-modules",
        "dossier-temporal-anomalies",
        "dossier-causes",
        "dossier-evidence-limitations",
        "dossier-findings-index",
        "dossier-methodology",
        "dossier-limitations",
      ],
      cross_company: [
        "dossier-toc",
        "dossier-modules",
        "dossier-ccai",
        "dossier-evidence-limitations",
        "dossier-findings-index",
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

  function renderToc(presentation) {
    var sections = ((presentation || {}).content || {}).section_index || [];
    if (!sections.length) {
      sections = [
        { id: "executive", title: "Executive Financial Intelligence Summary" },
        { id: "coverage", title: "Research Coverage and Module Status" },
        { id: "trust", title: "Report Trust Intelligence" },
        { id: "interpretation", title: "Historical Financial Interpretation" },
        { id: "temporal", title: "Temporal Anomaly Intelligence" },
        { id: "ccai", title: "Cross-Company Intelligence" },
        { id: "scenarios", title: "Scenario-Aware Synthesis" },
        { id: "compact", title: "Compact Signals" },
        { id: "evidence", title: "Evidence and Limitations" },
        { id: "findings", title: "Original Findings Index" },
      ];
    }
    var map = {
      executive: "dossier-executive",
      coverage: "dossier-modules",
      trust: "dossier-trust",
      interpretation: "dossier-interpretation",
      temporal: "dossier-temporal-anomalies",
      ccai: "dossier-ccai",
      scenarios: "dossier-relationships",
      compact: "dossier-compact-signals",
      evidence: "dossier-evidence-limitations",
      findings: "dossier-findings-index",
    };
    var links = sections
      .map(function (s) {
        var target = map[s.id] || ("dossier-" + s.id);
        return (
          '<a class="dossier-toc__link" href="#' +
          esc(target) +
          '">' +
          esc(s.title) +
          "</a>"
        );
      })
      .join("");
    return "<h2>Contents</h2><nav class=\"dossier-toc__nav\" aria-label=\"Dossier sections\">" + links + "</nav>";
  }

  function renderDossier(d) {
    state.dossier = d;
    var company = d.company || {};
    var presentation = d.sections.consolidated_presentation || { content: {} };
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
        " · Original findings: " +
        esc((d.findings || []).length) +
        "</p>";
    }

    show("dossier-toc", renderToc(presentation));
    show("dossier-executive", renderExecutive(d.sections.executive_summary, d));
    show("dossier-modules", renderModules(d.module_execution, presentation));
    show(
      "dossier-context",
      renderContext(d.sections.company_and_reporting_context || { content: {} })
    );
    show(
      "dossier-trust",
      renderTrust(d.sections.financial_trust_assessment || { available: false, content: {} }, d)
    );
    show(
      "dossier-interpretation",
      renderInterpretation(
        d.sections.financial_interpretation || { available: false, content: {} }
      )
    );
    show(
      "dossier-compact-signals",
      renderCompactSignals(d.sections.compact_signals || { available: false, content: {} })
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
      "dossier-evidence-limitations",
      renderEvidenceLimitations(
        d.sections.evidence_and_limitations || { content: { items: [] } }
      )
    );
    show(
      "dossier-findings-index",
      renderFindingsIndex(presentation, d)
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

  // Lets the Cross-Company investigation workspace (ccai-investigation.js) follow the
  // selected report view and company without coupling the two scripts.
  function notifyView(companyChanged) {
    var select = document.getElementById("dossier-company");
    var detail = {
      view: state.reportView,
      companyId: select ? select.value : null,
      period: state.period,
      companyChanged: !!companyChanged,
    };
    window.__DOSSIER_VIEW__ = detail;
    try {
      document.dispatchEvent(new CustomEvent("dossier:view", { detail: detail }));
    } catch (e) {
      /* very old browsers: the workspace reads window.__DOSSIER_VIEW__ on load */
    }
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
        // Canonical source: body.catalog.companies from /api/dossier/companies.
        // Do not use body.companies (raw registry rows without eligibility flags).
        var catalog = (body.catalog && body.catalog.companies) || [];
        if (!catalog.length) {
          catalog = [{ company_id: "SYS", display_name: "Systems Limited", dossier_supported: true, coverage_class: "trust_only" }];
        }
        var eligible = catalog.filter(function (c) {
          return c.dossier_supported !== false;
        });
        select.innerHTML = eligible
          .map(function (c) {
            var lanes = [];
            if (c.mid2_trust_available || (c.lanes && c.lanes.mid2_trust)) lanes.push("Trust");
            if (c.cause_identification_available || (c.lanes && c.lanes.cause_identification))
              lanes.push("Causes");
            if (c.ccai_available || (c.lanes && c.lanes.ccai)) lanes.push("CCAI");
            var trustOnly =
              c.coverage_class === "trust_only" ||
              (!c.coverage_class &&
                lanes.indexOf("Trust") >= 0 &&
                lanes.indexOf("Causes") < 0 &&
                lanes.indexOf("CCAI") < 0);
            var suffix = trustOnly
              ? " [Trust-only]"
              : lanes.length
                ? " (" + lanes.join(", ") + ")"
                : "";
            return (
              '<option value="' +
              esc(c.company_id) +
              '">' +
              esc(c.company_id) +
              " — " +
              esc(c.display_name || c.company_id) +
              suffix +
              "</option>"
            );
          })
          .join("");
        select.setAttribute("data-catalog-count", String(eligible.length));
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
          notifyView(true);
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
          notifyView(false);
        });
        if (requestedCompany && !hasMatch && initialNav.company && !initialNav.company.ok) {
          document.getElementById("dossier-status").innerHTML =
            '<p class="dossier-error">' + esc(initialNav.company.message) + "</p>";
          return;
        }
        loadCompany(select.value);
        notifyView(false);
      })
      .catch(function () {
        loadCompany("SYS");
        notifyView(false);
      });
  }

  initPicker();
})();
