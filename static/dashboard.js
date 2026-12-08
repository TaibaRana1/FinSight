/* Dashboard overview metrics from existing APIs only (no invented totals). */
(function () {
  function setText(id, value) {
    var el = document.getElementById(id);
    if (el) el.textContent = value;
  }

  function failMetrics(message) {
    setText("dash-metric-companies", "-");
    setText("dash-metric-years", "-");
    setText("dash-metric-dossier", "-");
    setText("dash-metric-companies-hint", message || "Could not load live counts");
    setText("dash-metric-dossier-hint", "Open the dossier workspace for company coverage");
  }

  Promise.all([
    fetch("/api/companies/eligible").then(function (r) { return r.ok ? r.json() : Promise.reject(r); }),
    fetch("/api/dossier/companies").then(function (r) { return r.ok ? r.json() : Promise.reject(r); }),
  ])
    .then(function (pair) {
      var eligible = pair[0] || {};
      var dossier = pair[1] || {};
      var companies = eligible.companies || [];
      var yearSlots = 0;
      companies.forEach(function (c) {
        var years = c.years || [];
        yearSlots += years.length;
      });
      var dossierCompanies = dossier.companies || dossier.items || [];
      if (!Array.isArray(dossierCompanies) && dossier.count != null) {
        setText("dash-metric-dossier", String(dossier.count));
      } else {
        setText("dash-metric-dossier", String(dossierCompanies.length));
      }
      setText("dash-metric-companies", String(companies.length || eligible.count || 0));
      setText("dash-metric-years", String(yearSlots || eligible.company_years || 0));
      setText("dash-metric-companies-hint", "Live coverage from platform data");
      setText("dash-metric-dossier-hint", "Live dossier catalog");
    })
    .catch(function () {
      failMetrics("Live counts unavailable right now");
    });
})();
