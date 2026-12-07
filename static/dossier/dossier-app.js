(function () {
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

  function renderModules(moduleExecution) {
    var rows = Object.keys(moduleExecution || {})
      .map(function (key) {
        var m = moduleExecution[key] || {};
        return (
          "<tr><td>" +
          esc(m.label || key) +
          "</td><td>" +
          esc(m.state) +
          "</td><td>" +
          esc(m.detail || "") +
          "</td><td>" +
          esc(m.finding_count != null ? m.finding_count : "—") +
          "</td></tr>"
        );
      })
      .join("");
    return (
      "<h2>Module execution status</h2>" +
      '<p class="dossier-meta">not_integrated means no fabricated findings were added.</p>' +
      '<table class="dossier-table"><thead><tr><th>Module</th><th>State</th><th>Detail</th><th>Findings</th></tr></thead><tbody>' +
      rows +
      "</tbody></table>"
    );
  }

  function renderTrust(section, dossier) {
    var ind = (section.content && section.content.independent) || {};
    var gen = (section.content && section.content.generation) || {};
    var headline = (section.content && section.content.headline_fy2025) || {};
    return (
      "<h2>Financial Trust Assessment (Mid-2 SYS)</h2>" +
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
      "</p>"
    );
  }

  function renderVerification(section) {
    var findings = (section.content && section.content.findings) || [];
    var body = findings
      .slice(0, 25)
      .map(function (f) {
        return (
          "<tr><td>" +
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

  function renderMetrics(section) {
    var findings = (section.content && section.content.findings) || [];
    var body = findings
      .map(function (f) {
        return (
          "<tr><td>" +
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

  function renderLimitations(dossier) {
    var items = (dossier.limitations || [])
      .map(function (x) {
        return "<li>" + esc(x) + "</li>";
      })
      .join("");
    return "<h2>Limitations</h2><ul>" + items + "</ul>";
  }

  function show(id, html) {
    var el = document.getElementById(id);
    el.hidden = false;
    el.innerHTML = html;
  }

  fetch("/api/dossier/SYS")
    .then(function (r) {
      return r.json().then(function (body) {
        return { ok: r.ok, status: r.status, body: body };
      });
    })
    .then(function (res) {
      var statusEl = document.getElementById("dossier-status");
      if (!res.ok || !res.body.ok) {
        statusEl.innerHTML =
          '<p class="dossier-error">Failed to load dossier (' +
          esc(res.status) +
          "): " +
          esc((res.body && (res.body.message || res.body.error)) || "unknown error") +
          "</p>";
        return;
      }
      var d = res.body.dossier;
      var company = d.company || {};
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
        "</p>";
      show("dossier-modules", renderModules(d.module_execution));
      show(
        "dossier-trust",
        renderTrust(d.sections.financial_trust_assessment || { content: {} }, d)
      );
      show(
        "dossier-verification",
        renderVerification(d.sections.verification_findings || { content: { findings: [] } })
      );
      show(
        "dossier-metrics",
        renderMetrics(d.sections.available_financial_metrics || { content: { findings: [] } })
      );
      show("dossier-limitations", renderLimitations(d));
    })
    .catch(function (err) {
      document.getElementById("dossier-status").innerHTML =
        '<p class="dossier-error">Request failed: ' + esc(err && err.message) + "</p>";
    });
})();
