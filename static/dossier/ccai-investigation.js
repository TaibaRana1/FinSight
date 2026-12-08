/*
 * Cross-Company Intelligence investigation workspace (Dossier → "Cross-Company Analysis Report").
 *
 * Setup: primary company (only companies with frozen peer-relative results are eligible),
 * comparison companies (the pipeline's own peer group, or a manual choice), reporting
 * period, review, Open investigation. The CCAI pipeline is a frozen research batch: opening
 * an investigation loads its precomputed outputs; nothing is re-run.
 * Results: overview, peer-relative anomalies, cross-statement inconsistencies, anomaly
 * investigation, evidence explorer, final report.
 *
 * Data: GET /api/ccai/investigation/catalog, /api/ccai/investigation/peers,
 * /api/ccai/investigation, /api/ccai/source-pdf. Every number shown comes from the frozen
 * CCAI pipeline outputs returned by the API; nothing is scored, ranked or recomputed here.
 */
(function () {
  "use strict";

  var ROOT_ID = "dossier-ccai-workspace";
  var STORE_KEY = "finsight.ccai.investigation.v1";
  var ROLE_KEY = "finsight.ccai.role";
  var MAX_PEERS = 12;
  var AUTO_DEFAULT = 6;

  var S = {
    active: false,
    companies: [],
    byTicker: {},
    loadingCompanies: false,
    companiesError: null,
    setup: {
      primary: null,
      peerMode: "automatic",
      peers: [],
      suggestion: null,
      suggestionError: null,
      suggesting: false,
      periodMode: "all",
      year: null,
      from: null,
      to: null,
    },
    run: { running: false, error: null, controller: null },
    result: null,
    resultKey: null,
    screen: "setup",
    tab: "overview",
    metric: null,
    distYear: null,
    investigate: null,
    evFilter: "",
    dossierCompany: null,
    dossierNotice: null,
    pickNotice: null,
    catalog: null,
  };

  // ------------------------------------------------------------------ utilities
  function esc(v) {
    return String(v == null ? "" : v)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }
  function role() {
    try {
      var r = window.localStorage.getItem(ROLE_KEY);
      return r === "admin" || r === "auditor" || r === "analyst" ? r : "analyst";
    } catch (e) {
      return "analyst";
    }
  }
  function api(path, params, signal) {
    var qs = new URLSearchParams(params || {});
    return fetch(path + (qs.toString() ? "?" + qs.toString() : ""), {
      headers: { Accept: "application/json", "X-FinSight-Role": role() },
      signal: signal,
    }).then(function (r) {
      return r
        .json()
        .catch(function () {
          return { success: false, error: { code: "BAD_RESPONSE", message: "The server returned an unreadable response (" + r.status + ")." } };
        })
        .then(function (body) {
          if (!r.ok || !body.success) {
            var err = new Error((body.error && body.error.message) || "Request failed (" + r.status + ").");
            err.code = body.error && body.error.code;
            err.status = r.status;
            err.details = body.error && body.error.details;
            throw err;
          }
          return body.data;
        });
    });
  }
  function pdfHref(url) {
    if (!url) return null;
    var hash = "";
    var i = url.indexOf("#");
    if (i >= 0) {
      hash = url.slice(i);
      url = url.slice(0, i);
    }
    return url + "&role=" + encodeURIComponent(role()) + hash;
  }
  function fy(y) {
    return y == null ? "—" : "FY" + y;
  }
  function isAmount(v) {
    return v != null && Math.abs(v) >= 1000;
  }
  function fmt(v, unit) {
    if (v == null || isNaN(v)) return "—";
    if (unit === "PKR" || isAmount(v)) {
      return "PKR " + Math.round(v).toLocaleString("en-US");
    }
    var a = Math.abs(v);
    var d = a >= 100 ? 1 : a >= 10 ? 2 : 3;
    return Number(v).toFixed(d);
  }
  function fmtCompact(v) {
    if (v == null || isNaN(v)) return "—";
    var a = Math.abs(v);
    if (a >= 1e9) return (v / 1e9).toFixed(2) + "bn";
    if (a >= 1e6) return (v / 1e6).toFixed(1) + "m";
    if (a >= 1e3) return Math.round(v).toLocaleString("en-US");
    return fmt(v);
  }
  function pct(v) {
    return v == null || isNaN(v) ? "—" : (v * 100).toFixed(1) + "%";
  }
  function pill(text, kind, title) {
    return (
      '<span class="dossier-pill' +
      (kind ? " dossier-pill--" + kind : "") +
      '"' +
      (title ? ' title="' + esc(title) + '"' : "") +
      ">" +
      esc(text) +
      "</span>"
    );
  }
  function severityPill(sev, basis) {
    var s = String(sev || "").toLowerCase();
    var kind = s === "high" ? "bad" : s === "medium" ? "warn" : "muted";
    return pill(s ? "Severity: " + s : "Severity: not recorded", kind, basis);
  }
  function tag(kind) {
    var labels = {
      fact: "Observed fact",
      stat: "Statistical relationship",
      factor: "Possible contributing factor",
      supported: "Evidence-supported interpretation",
      hypothesis: "Unverified hypothesis",
    };
    return '<span class="ccai-tag ccai-tag--' + kind + '">' + esc(labels[kind]) + "</span>";
  }
  var EV_KIND = { available: "ok", partial: "warn", unavailable: "muted", inconclusive: "bad" };
  var EV_TEXT = {
    available: "Evidence available",
    partial: "Partial evidence",
    unavailable: "Evidence unavailable",
    inconclusive: "Verification inconclusive",
  };
  var EV_HELP = {
    available: "Every input the finding needs links to a statement value with report and page.",
    partial: "Some inputs link to statement values; at least one does not.",
    unavailable: "No statement value is linked; no page is shown or inferred.",
    inconclusive: "A linked value failed the pipeline's cross-check; read the page before relying on it.",
  };
  function evStatus(a) {
    return a.evidence_status || (a.evidence_available ? "available" : "unavailable");
  }
  function sector(v) {
    return String(v || "—").replace(/_/g, " ");
  }
  function yearSpan(ys) {
    ys = (ys || []).slice().sort();
    if (!ys.length) return "none";
    var contiguous = ys.every(function (y, i) { return i === 0 || y === ys[i - 1] + 1; });
    return ys.length === 1 ? fy(ys[0]) : contiguous ? fy(ys[0]) + "–" + fy(ys[ys.length - 1]) : ys.map(fy).join(", ");
  }
  function peerModeLabel(mode, edited) {
    return mode === "automatic" ? (edited ? "pipeline peer group, edited" : "pipeline peer group") : "manual";
  }
  function eligible(t) {
    var c = S.byTicker[t];
    return !!(c && c.eligible);
  }
  function companyName(t) {
    var c = S.byTicker[t];
    return c ? c.display_name || t : t;
  }
  // Years with frozen Phase 14 peer-relative results (the unit a precomputed investigation covers).
  function yearsOf(t) {
    var c = S.byTicker[t];
    return ((c && c.available_years) || []).slice().sort();
  }
  // Years present anywhere in the CCAI dataset, including years outside the peer panel.
  function datasetYearsOf(t) {
    var c = S.byTicker[t];
    return ((c && c.dataset_years) || []).slice().sort();
  }
  function selectedYears() {
    var all = yearsOf(S.setup.primary);
    var s = S.setup;
    if (s.periodMode === "single") return s.year ? [s.year] : [];
    if (s.periodMode === "range") {
      if (!s.from || !s.to || s.from > s.to) return [];
      var out = [];
      for (var y = s.from; y <= s.to; y++) out.push(y);
      return out;
    }
    return all;
  }
  function el() {
    return document.getElementById(ROOT_ID);
  }

  // ------------------------------------------------------------------ persistence
  function save() {
    try {
      window.sessionStorage.setItem(
        STORE_KEY,
        JSON.stringify({
          setup: {
            primary: S.setup.primary,
            peerMode: S.setup.peerMode,
            edited: !!S.setup.edited,
            peers: S.setup.peers,
            periodMode: S.setup.periodMode,
            year: S.setup.year,
            from: S.setup.from,
            to: S.setup.to,
          },
          result: S.result,
          resultKey: S.resultKey,
          screen: S.screen,
          tab: S.tab,
          metric: S.metric,
          investigate: S.investigate,
        })
      );
    } catch (e) {
      /* storage full or disabled: results stay in memory only */
    }
  }
  function restore() {
    try {
      var raw = window.sessionStorage.getItem(STORE_KEY);
      if (!raw) return false;
      var d = JSON.parse(raw);
      Object.keys(d.setup || {}).forEach(function (k) {
        S.setup[k] = d.setup[k];
      });
      S.result = d.result || null;
      S.resultKey = d.resultKey || null;
      S.screen = S.result ? d.screen || "results" : "setup";
      S.tab = d.tab || "overview";
      S.metric = d.metric || null;
      S.investigate = d.investigate || null;
      return true;
    } catch (e) {
      return false;
    }
  }
  function configKey() {
    return JSON.stringify([S.setup.primary, S.setup.peers.slice().sort(), selectedYears()]);
  }

  // ------------------------------------------------------------------ data loading
  function loadCompanies() {
    if (S.companies.length || S.loadingCompanies) return Promise.resolve();
    S.loadingCompanies = true;
    render();
    return api("/api/ccai/investigation/catalog")
      .then(function (data) {
        S.catalog = { execution: data.execution, rule: data.eligibility_rule, eligibleCount: data.eligible_count };
        S.companies = (data.companies || []).map(function (c) {
          c.display_name = c.name;
          c.available_reporting_bases = c.reporting_bases;
          return c;
        });
        S.byTicker = {};
        S.companies.forEach(function (c) {
          S.byTicker[c.ticker] = c;
        });
        S.companiesError = null;
        sanitiseSetup();
      })
      .catch(function (err) {
        S.companiesError = err.message;
      })
      .then(function () {
        S.loadingCompanies = false;
      });
  }

  // A setup restored from an earlier session may name companies that are not eligible.
  function sanitiseSetup() {
    var dropped = [];
    if (S.setup.primary && !eligible(S.setup.primary)) {
      dropped.push(S.setup.primary + " (primary)");
      S.setup.primary = null;
      S.setup.peers = [];
    }
    S.setup.peers = S.setup.peers.filter(function (t) {
      if (eligible(t)) return true;
      dropped.push(t);
      return false;
    });
    if (dropped.length) {
      S.pickNotice = "Removed from the setup because the frozen CCAI outputs have no peer-relative results for them: " + dropped.join(", ") + ".";
      save();
    }
  }

  function setPrimary(ticker, opts) {
    opts = opts || {};
    if (!ticker || !S.byTicker[ticker]) return;
    if (!eligible(ticker)) {
      S.pickNotice = ticker + " cannot be investigated: " + S.byTicker[ticker].ineligible_reason;
      render();
      return;
    }
    S.pickNotice = null;
    if (S.setup.primary === ticker && !opts.force) return;
    S.setup.primary = ticker;
    S.setup.peers = S.setup.peers.filter(function (p) {
      return p !== ticker;
    });
    var years = yearsOf(ticker);
    S.setup.year = years[years.length - 1] || null;
    S.setup.from = years[0] || null;
    S.setup.to = years[years.length - 1] || null;
    if (S.setup.periodMode !== "all" && !years.length) S.setup.periodMode = "all";
    S.setup.suggestion = null;
    if (S.setup.peerMode === "automatic") {
      S.setup.peers = [];
      suggestPeers(true);
    }
    if (opts.syncDossier) syncDossierCompany(ticker);
    save();
    render();
  }

  // applyDefaults: replace the selected peers with the automatic pick. Only when the
  // primary or the peer mode changes; never when merely reloading the suggestion list
  // for a restored setup, or the user's own edits would be lost.
  function suggestPeers(applyDefaults) {
    var primary = S.setup.primary;
    if (!primary) return;
    S.setup.suggesting = true;
    S.setup.suggestionError = null;
    render();
    api("/api/ccai/investigation/peers", { primary: primary })
      .then(function (data) {
        if (S.setup.primary !== primary) return;
        S.setup.suggestion = data;
        if (applyDefaults && S.setup.peerMode === "automatic") {
          S.setup.edited = false;
          var used = data.suggested_peers.filter(function (c) {
            return c.pipeline_peer_group_appearances > 0;
          });
          // Automatic = the pipeline's own peer group for this company (every company it used).
          var pick = used.length ? used.slice(0, MAX_PEERS) : data.suggested_peers.slice(0, AUTO_DEFAULT);
          S.setup.peers = pick.map(function (c) {
            return c.ticker;
          });
        }
      })
      .catch(function (err) {
        S.setup.suggestionError = err.message;
      })
      .then(function () {
        S.setup.suggesting = false;
        save();
        render();
      });
  }

  function syncDossierCompany(ticker) {
    var select = document.getElementById("dossier-company");
    if (!select || select.value === ticker) return;
    var has = [].some.call(select.options, function (o) {
      return o.value === ticker;
    });
    if (!has) return;
    select.value = ticker;
    select.dispatchEvent(new Event("change"));
  }

  function runAnalysis() {
    if (S.run.running) return; // duplicate submission guard
    var problems = validate();
    if (problems.length) {
      S.run.error = problems.join(" ");
      render();
      return;
    }
    S.dossierNotice = null;
    var years = selectedYears();
    S.run.running = true;
    S.run.error = null;
    S.run.controller = window.AbortController ? new AbortController() : null;
    render();
    var key = configKey();
    api(
      "/api/ccai/investigation",
      {
        primary: S.setup.primary,
        peers: S.setup.peers.join(","),
        years: years.join(","),
        peer_mode: S.setup.peerMode,
      },
      S.run.controller && S.run.controller.signal
    )
      .then(function (data) {
        S.result = data;
        S.result.peersEdited = !!S.setup.edited;
        S.resultKey = key;
        S.screen = "results";
        S.tab = "overview";
        S.investigate = null;
        S.metric = data.peer_relative.metrics.length ? data.peer_relative.metrics[0].metric + "|" + data.peer_relative.metrics[0].basis : null;
        S.distYear = null;
        flash("Opened the precomputed investigation for " + data.config.primary.ticker + " (" + data.config.period_label + "): " + data.counts.total_findings + " finding(s).", "ok");
      })
      .catch(function (err) {
        if (err.name === "AbortError") {
          S.run.error = "Cancelled. Nothing was opened.";
        } else {
          S.run.error =
            (err.code
              ? err.message + " (" + err.code + ")"
              : "The investigation could not be opened: " + (err.message || "the server did not respond") + ". Check that FinSight is running, then try again.") +
            (S.result ? " Your previous results are unchanged." : "");
        }
      })
      .then(function () {
        S.run.running = false;
        S.run.controller = null;
        save();
        render();
        var root = el();
        if (root && S.screen === "results") root.scrollIntoView({ block: "start" });
      });
  }

  function validate() {
    var out = [];
    if (!S.setup.primary) out.push("Select a primary company.");
    else if (!eligible(S.setup.primary)) out.push(S.setup.primary + " has no precomputed investigation.");
    if (!S.setup.peers.length) out.push("Select at least one comparison company.");
    if (S.setup.peers.indexOf(S.setup.primary) >= 0) out.push("The primary company cannot be its own peer.");
    if (S.setup.peers.length > MAX_PEERS) out.push("Select at most " + MAX_PEERS + " comparison companies.");
    if (S.setup.periodMode === "range" && S.setup.from && S.setup.to && S.setup.from > S.setup.to)
      out.push("The period range starts after it ends.");
    if (!selectedYears().length) out.push("Select a reporting period.");
    return out;
  }

  var flashTimer = null;
  function flash(msg, kind) {
    S.flash = { msg: msg, kind: kind };
    if (flashTimer) clearTimeout(flashTimer);
    flashTimer = setTimeout(function () {
      S.flash = null;
      var f = document.getElementById("ccai-flash");
      if (f) f.remove();
    }, 6000);
  }

  // ------------------------------------------------------------------ setup screen
  function companyOption(c) {
    var off = !c.eligible;
    return (
      '<button type="button" class="ccai-option' + (off ? " ccai-option--off" : "") + '" role="option" data-ticker="' +
      esc(c.ticker) +
      '"' +
      (off ? ' aria-disabled="true" title="' + esc(c.ineligible_reason) + '"' : "") +
      '><span class="ccai-option__main"><strong>' +
      esc(c.ticker) +
      "</strong> " +
      esc(c.display_name || "") +
      "</span>" +
      '<span class="ccai-option__meta">' +
      esc(sector(c.industry)) +
      " · " +
      (off
        ? '<span class="ccai-avail ccai-avail--no">No precomputed investigation</span>'
        : '<span class="ccai-avail ccai-avail--yes">CCAI investigation available</span> · ' + esc(yearSpan(c.available_years))) +
      "</span></button>"
    );
  }

  function searchBox(id, placeholder, filterFn, excluded) {
    return (
      '<div class="ccai-search" data-search="' +
      esc(id) +
      '"><input type="search" class="ccai-search__input" id="' +
      esc(id) +
      '" placeholder="' +
      esc(placeholder) +
      '" autocomplete="off" aria-autocomplete="list" aria-controls="' +
      esc(id) +
      '-list"><div class="ccai-search__list" id="' +
      esc(id) +
      '-list" role="listbox" hidden></div></div>'
    );
  }

  function renderSetup() {
    var s = S.setup;
    var prim = s.primary ? S.byTicker[s.primary] : null;
    var html = "";
    html +=
      '<div class="ccai-ws__head"><div><p class="dossier-eyebrow">Cross-Company Intelligence</p>' +
      "<h2>Open a cross-company investigation</h2>" +
      '<p class="dossier-meta">Choose a company, its comparison companies and a reporting period, then open the investigation. ' +
      "Results are precomputed by the CCAI research pipeline and loaded as recorded; nothing is recomputed.</p></div>" +
      (S.result
        ? '<button type="button" class="ccai-btn ccai-btn--ghost" data-action="to-results">Back to results (' +
          esc(S.result.config.primary.ticker) +
          ")</button>"
        : "") +
      "</div>";

    if (S.companiesError) {
      return html + '<p class="dossier-error">Could not load CCAI companies: ' + esc(S.companiesError) + '</p><button type="button" class="ccai-btn" data-action="retry-companies">Retry</button>';
    }
    if (!S.companies.length) {
      return html + '<p class="dossier-meta" role="status"><span class="ccai-spinner"></span> Loading companies with CCAI data…</p>';
    }

    if (S.dossierNotice) html += dossierNoticeHtml();

    // A. primary
    var nEligible = S.companies.filter(function (c) { return c.eligible; }).length;
    html += '<section class="ccai-step"><h3><span class="ccai-step__n">1</span> Primary company</h3>';
    html += '<p class="dossier-meta">' + esc(nEligible + " of " + S.companies.length) + " CCAI companies have a precomputed investigation (frozen peer-relative results). The others are listed with the reason they cannot be opened.</p>";
    html += searchBox("ccai-primary-search", "Search by ticker, name or industry…");
    if (S.pickNotice) html += '<div class="reporting-notice reporting-notice--warn" role="alert">' + esc(S.pickNotice) + "</div>";
    if (prim) {
      html +=
        '<div class="ccai-selected" aria-live="polite"><div class="ccai-selected__title"><strong>' +
        esc(prim.ticker) +
        "</strong> — " +
        esc(prim.display_name) +
        ' <span class="ccai-avail ccai-avail--yes">CCAI investigation available</span></div>' +
        '<dl class="ccai-facts"><dt>Industry</dt><dd>' + esc(sector(prim.industry)) +
        "</dd><dt>Peer-relative results</dt><dd>" + esc(yearSpan(prim.available_years)) +
        "</dd><dt>Cross-statement checks</dt><dd>" + esc(yearSpan(prim.cross_statement_years)) +
        "</dd><dt>Reporting bases</dt><dd>" + esc((prim.available_reporting_bases || []).join(", ") || "—") +
        "</dd></dl>" + dossierRelationNote(prim.ticker) + "</div>";
    } else {
      html += '<p class="ccai-empty">No primary company selected yet.</p>';
    }
    html += "</section>";

    // B. comparison companies
    html += '<section class="ccai-step"' + (prim ? "" : ' aria-disabled="true"') + '><h3><span class="ccai-step__n">2</span> Comparison companies</h3>';
    if (!prim) {
      html += '<p class="ccai-empty">Select a primary company first.</p></section>';
    } else {
      html +=
        '<div class="ccai-seg" role="radiogroup" aria-label="Peer selection mode">' +
        '<button type="button" role="radio" aria-checked="' +
        (s.peerMode === "automatic") +
        '" data-action="peer-mode" data-mode="automatic">Pipeline peer group <em>automatic</em></button>' +
        '<button type="button" role="radio" aria-checked="' +
        (s.peerMode === "manual") +
        '" data-action="peer-mode" data-mode="manual">Manual selection</button></div>';
      if (s.peerMode === "automatic") {
        html += '<p class="dossier-meta">The companies the CCAI pipeline itself compared ' + esc(prim.ticker) + " with (" + esc(sector(prim.peer_sector)) + " peer group, leave-one-out). You can still remove or add companies; detection always used the pipeline's group.</p>";
        if (s.suggesting) html += '<p class="dossier-meta" role="status"><span class="ccai-spinner"></span> Identifying peers…</p>';
        if (s.suggestionError) html += '<p class="dossier-error">' + esc(s.suggestionError) + "</p>";
      } else {
        html += '<p class="dossier-meta">Choose companies to show alongside ' + esc(prim.ticker) + ". Only companies with frozen peer-relative results can be compared. They add context; they do not change what the pipeline detected.</p>";
      }
      var scope = selectedYears();
      html += '<ul class="ccai-peer-cards" aria-label="Selected comparison companies">';
      if (!s.peers.length && !s.suggesting) html += '<li class="ccai-empty">No comparison companies selected.</li>';
      s.peers.forEach(function (t) {
        var sug = s.suggestion && s.suggestion.suggested_peers.filter(function (c) { return c.ticker === t; })[0];
        var c = S.byTicker[t] || {};
        var sameIndustry = c.peer_sector && c.peer_sector === prim.peer_sector;
        var have = yearsOf(t);
        var missing = scope.filter(function (y) { return have.indexOf(y) < 0; });
        var why = sug ? sug.reason : sameIndustry ? "Same industry; added manually" : "Different industry (" + sector(c.industry) + "); added manually, context only";
        var data = !scope.length ? "" : missing.length === scope.length
          ? '<span class="ccai-avail ccai-avail--no">No results in ' + esc(yearSpan(scope)) + " — excluded</span>"
          : missing.length
            ? '<span class="ccai-avail ccai-avail--part">' + (missing.length * 2 > scope.length
                ? "Results only for " + esc(yearSpan(scope.filter(function (y) { return have.indexOf(y) >= 0; })))
                : "No results for " + esc(missing.map(fy).join(", "))) + "</span>"
            : '<span class="ccai-avail ccai-avail--yes">Results for every selected year</span>';
        html +=
          '<li class="ccai-peer-card' + (sameIndustry ? "" : " ccai-peer-card--other") + '"><div><strong>' + esc(t) + "</strong> " + esc(c.display_name || "") +
          '<div class="dossier-meta">' + esc(why) + "</div><div>" + data + "</div></div>" +
          '<button type="button" class="ccai-peer-card__x" aria-label="Remove ' + esc(t) + '" data-action="remove-peer" data-ticker="' + esc(t) + '">×</button></li>';
      });
      html += "</ul>";
      if (s.peers.length < MAX_PEERS) {
        html += searchBox("ccai-peer-search", s.peerMode === "automatic" ? "Add another company…" : "Search companies to compare…");
      } else {
        html += '<p class="dossier-meta">Maximum of ' + MAX_PEERS + " comparison companies reached.</p>";
      }
      if (s.peerMode === "automatic" && s.suggestion) {
        var unused = s.suggestion.suggested_peers.filter(function (c) {
          return s.peers.indexOf(c.ticker) < 0;
        });
        if (unused.length) {
          html += '<p class="dossier-meta">Other suggested peers: ' + unused.map(function (c) {
            return '<button type="button" class="ccai-link" data-action="add-peer" data-ticker="' + esc(c.ticker) + '" aria-label="Add ' + esc(c.ticker) + ' as comparison company" title="' + esc(c.reason) + '">+ ' + esc(c.ticker) + "</button>";
          }).join(" ") + "</p>";
        }
        if (s.suggestion.excluded_peers.length) {
          html += '<p class="dossier-meta">Not suggested (no frozen peer-relative year in common): ' + s.suggestion.excluded_peers.map(function (c) {
            return '<span title="' + esc(c.reason) + '">' + esc(c.ticker) + "</span>";
          }).join(", ") + ".</p>";
        }
      }
      html += "</section>";
    }

    // C. period
    html += '<section class="ccai-step"><h3><span class="ccai-step__n">3</span> Reporting period</h3>';
    if (!prim) {
      html += '<p class="ccai-empty">Select a primary company first.</p></section>';
    } else {
      var years = yearsOf(prim.ticker);
      html += '<p class="dossier-meta">Only years with frozen peer-relative results for ' + esc(prim.ticker) + " are offered.</p>";
      var opt = function (sel) {
        return years.map(function (y) {
          return '<option value="' + y + '"' + (sel === y ? " selected" : "") + ">" + fy(y) + "</option>";
        }).join("");
      };
      html +=
        '<div class="ccai-period"><label><input type="radio" name="ccai-period" value="all" aria-label="All available years"' + (s.periodMode === "all" ? " checked" : "") + "> All available years (" + esc(years.length ? fy(years[0]) + "–" + fy(years[years.length - 1]) : "none") + ")</label>" +
        '<label><input type="radio" name="ccai-period" value="single" aria-label="Single year"' + (s.periodMode === "single" ? " checked" : "") + '> Single year <select id="ccai-year" aria-label="Year"' + (s.periodMode === "single" ? "" : " disabled") + ">" + opt(s.year) + "</select></label>" +
        '<label><input type="radio" name="ccai-period" value="range" aria-label="Custom range"' + (s.periodMode === "range" ? " checked" : "") + '> Custom range <select id="ccai-from" aria-label="From"' + (s.periodMode === "range" ? "" : " disabled") + ">" + opt(s.from) + '</select> to <select id="ccai-to" aria-label="To"' + (s.periodMode === "range" ? "" : " disabled") + ">" + opt(s.to) + "</select></label></div>";
      html += availabilityMatrix(prim.ticker, s.peers, selectedYears());
      html += "</section>";
    }

    // D. review + open
    if (prim) html += runSummary(prim);
    return html;
  }

  function availabilityMatrix(primary, peers, scope) {
    var years = {};
    [primary].concat(peers).forEach(function (t) {
      yearsOf(t).concat(datasetYearsOf(t)).forEach(function (y) { years[y] = true; });
    });
    var cols = Object.keys(years).map(Number).sort();
    if (!cols.length) return "";
    var inScope = {};
    scope.forEach(function (y) { inScope[y] = true; });
    var warn = [];
    var rows = [primary].concat(peers).map(function (t, i) {
      var have = {};
      var inData = {};
      yearsOf(t).forEach(function (y) { have[y] = true; });
      datasetYearsOf(t).forEach(function (y) { inData[y] = true; });
      scope.forEach(function (y) {
        if (have[y]) return;
        warn.push(t + " " + fy(y) + ": " + (inData[y] ? "in the CCAI dataset but outside the frozen peer panel, so no peer-relative result" : "no CCAI data for the year"));
      });
      return (
        "<tr><th scope=\"row\">" + esc(t) + (i === 0 ? ' <span class="dossier-meta">(primary)</span>' : "") + "</th>" +
        cols.map(function (y) {
          var state = have[y] ? "yes" : inData[y] ? "part" : "no";
          var label = have[y] ? "peer-relative results" : inData[y] ? "in dataset, outside the peer panel" : "no data";
          return '<td class="ccai-av--' + state + (inScope[y] ? " ccai-av--scope" : "") + '" title="' + esc(t + " " + fy(y) + ": " + label) + '">' + (have[y] ? "●" : inData[y] ? "○" : "–") + "</td>";
        }).join("") + "</tr>"
      );
    });
    return (
      '<div class="ccai-matrix-wrap"><table class="dossier-table ccai-matrix" aria-label="Data availability by company and year"><thead><tr><th>Company</th>' +
      cols.map(function (y) { return '<th class="' + (inScope[y] ? "ccai-av--scope" : "") + '">' + fy(y) + "</th>"; }).join("") +
      "</tr></thead><tbody>" + rows.join("") + "</tbody></table>" +
      '<p class="dossier-meta">● frozen peer-relative results · ○ in the CCAI dataset but outside the peer panel · – no data · highlighted columns are in the selected period.</p>' +
      (warn.length
        ? '<div class="reporting-notice reporting-notice--warn" role="note"><strong>Excluded company-years (' + warn.length + ")</strong><ul>" +
          warn.map(function (w) { return "<li>" + esc(w) + "</li>"; }).join("") +
          "</ul>Excluded company-years are left out of comparisons, never treated as zero or normal.</div>"
        : "") +
      "</div>"
    );
  }

  function runSummary(prim) {
    var years = selectedYears();
    var problems = validate();
    var peers = S.setup.peers;
    var covered = peers.filter(function (t) {
      var have = yearsOf(t);
      return years.some(function (y) { return have.indexOf(y) >= 0; });
    });
    var stale = S.result && S.resultKey !== configKey();
    var exec = (S.catalog && S.catalog.execution) || {};
    return (
      '<section class="ccai-step ccai-summary" aria-label="Review before opening"><h3><span class="ccai-step__n">4</span> Review and open</h3>' +
      '<dl class="ccai-dl"><dt>Primary company</dt><dd>' + esc(prim.ticker + " — " + prim.display_name) + "</dd>" +
      "<dt>Industry</dt><dd>" + esc(sector(prim.industry)) + "</dd>" +
      "<dt>Comparison companies</dt><dd>" + (peers.length ? esc(peers.join(", ")) + " (" + esc(peerModeLabel(S.setup.peerMode, S.setup.edited)) + ")" : "<em>none selected</em>") + "</dd>" +
      "<dt>Reporting period</dt><dd>" + (years.length ? esc(yearSpan(years)) : "<em>not selected</em>") + "</dd>" +
      "<dt>Available data</dt><dd>" + esc(prim.ticker + ": " + yearSpan(years.filter(function (y) { return yearsOf(prim.ticker).indexOf(y) >= 0; })) + " · " + covered.length + " of " + peers.length + " comparison companies have results in the period") + "</dd>" +
      "<dt>Execution mode</dt><dd>" + pill("Precomputed", "muted") + " loaded from the frozen CCAI pipeline outputs; nothing is recomputed</dd></dl>" +
      '<details class="ccai-details"><summary>How these results were produced</summary><p class="dossier-meta">' + esc(exec.note || "") +
      " Detection settings are fixed: leave-one-out industry peer groups on the same reporting basis; z-score, modified z-score and IQR methods; five cross-statement rules (R1–R5); historical year-on-year change pools.</p></details>" +
      (S.run.error ? '<p class="dossier-error" role="alert">' + esc(S.run.error) + "</p>" : "") +
      '<div class="ccai-run">' +
      '<button type="button" class="ccai-btn ccai-btn--primary" data-action="run"' + (S.run.running || problems.length ? " disabled" : "") + ' aria-busy="' + S.run.running + '">' +
      (S.run.running ? '<span class="ccai-spinner"></span> Opening investigation…' : "Open investigation") + "</button>" +
      (S.run.running ? '<button type="button" class="ccai-btn ccai-btn--ghost" data-action="cancel">Cancel</button>' : "") +
      (problems.length && !S.run.running ? '<span class="dossier-meta">' + esc(problems.join(" ")) + "</span>" : "") +
      (stale && !S.run.running ? '<span class="dossier-meta">The setup differs from the investigation currently open; open it again to update the results.</span>' : "") +
      "</div>" +
      (S.run.running ? '<p class="dossier-meta" role="status">Loading the precomputed peer-relative anomalies, cross-statement checks, historical changes and statement evidence…</p>' : "") +
      "</section>"
    );
  }

  // How the dossier page below relates to the open investigation. Coverage declarations are
  // read from the dossier's own company list, never changed here.
  function dossierRelationNote(ticker) {
    var dc = S.dossierCompany;
    if (!dc || !ticker) return "";
    var opt = document.querySelector('#dossier-company option[value="' + ticker + '"]');
    if (dc !== ticker) {
      return '<p class="dossier-meta ccai-relation">The dossier sections below describe ' + esc(dc) + ", not " + esc(ticker) + "." +
        (opt ? "" : " " + esc(ticker) + " is not in the dossier's company list, so it has no consolidated dossier.") + "</p>";
    }
    if (opt && !/CCAI/.test(opt.textContent)) {
      return '<p class="dossier-meta ccai-relation">The consolidated dossier lists ' + esc(ticker) + " as " + esc(opt.textContent.replace(/^[^(\[]*/, "").trim()) +
        ", without Cross-Company Intelligence: its dossier section integrates a narrower peer lane. This workspace reads stored peer-relative results directly, which do include " + esc(ticker) + ".</p>";
    }
    return "";
  }

  function dossierNoticeHtml() {
    var n = S.dossierNotice;
    var eligibleList = S.companies.filter(function (c) { return c.eligible; });
    var bySector = {};
    eligibleList.forEach(function (c) { (bySector[c.industry] = bySector[c.industry] || []).push(c.ticker); });
    return (
      '<div class="reporting-notice reporting-notice--warn ccai-coverage-notice" role="note"><strong>' + esc(n.label) + " is outside the CCAI investigation coverage.</strong> " +
      "<p>" + esc(n.reason) + "</p>" +
      '<p class="dossier-meta">Being in the FinSight company list does not make a company eligible: an investigation needs frozen CCAI peer-relative results. ' +
      "The dossier sections below still show what other modules cover for " + esc(n.ticker) + ". Choose a supported company to open an investigation:</p>" +
      Object.keys(bySector).sort().map(function (k) {
        return '<p class="ccai-quickpick"><span class="dossier-meta">' + esc(sector(k)) + ":</span> " + bySector[k].map(function (t) {
          return '<button type="button" class="ccai-link" data-action="pick-primary" data-ticker="' + esc(t) + '">' + esc(t) + "</button>";
        }).join(" ") + "</p>";
      }).join("") +
      "</div>"
    );
  }

  // ------------------------------------------------------------------ charts (SVG)
  function scale(d0, d1, r0, r1) {
    var span = d1 - d0 || 1;
    return function (v) {
      return r0 + ((v - d0) / span) * (r1 - r0);
    };
  }
  function niceRange(vals) {
    vals = vals.filter(function (v) { return v != null && !isNaN(v); });
    if (!vals.length) return null;
    var lo = Math.min.apply(null, vals);
    var hi = Math.max.apply(null, vals);
    var pad = (hi - lo) * 0.1 || Math.abs(hi) * 0.1 || 1;
    // Ratios that are never negative should not get a negative axis.
    var bottom = lo >= 0 ? Math.max(0, lo - pad) : lo - pad;
    return [bottom, hi + pad];
  }

  function lineChart(metric, ticker) {
    var pts = metric.series.filter(function (p) { return p.company_value != null || p.peer_median != null; });
    if (pts.length < 1) return '<p class="ccai-empty">No frozen values to chart for this metric.</p>';
    var W = 720, H = 260, L = 56, R = 16, T = 16, B = 34;
    var vals = [];
    pts.forEach(function (p) {
      vals.push(p.company_value, p.peer_median, p.peer_q1, p.peer_q3);
      (p.selected_peer_values || []).forEach(function (s) { vals.push(s.value); });
    });
    var yr = niceRange(vals);
    if (!yr) return '<p class="ccai-empty">No frozen values to chart for this metric.</p>';
    var x = scale(0, Math.max(pts.length - 1, 1), L + 20, W - R - 20);
    var y = scale(yr[0], yr[1], H - B, T);
    var svg = '<svg class="ccai-chart" viewBox="0 0 ' + W + " " + H + '" role="img" aria-label="' + esc(metric.label + ": " + ticker + " versus peer median by year") + '">';
    for (var i = 0; i <= 4; i++) {
      var v = yr[0] + ((yr[1] - yr[0]) * i) / 4;
      svg += '<line x1="' + L + '" x2="' + (W - R) + '" y1="' + y(v) + '" y2="' + y(v) + '" class="ccai-grid"/>';
      svg += '<text x="' + (L - 6) + '" y="' + (y(v) + 4) + '" class="ccai-axis" text-anchor="end">' + esc(fmt(v)) + "</text>";
    }
    pts.forEach(function (p, i) {
      if (!p.in_scope) svg += '<rect x="' + (x(i) - 22) + '" y="' + T + '" width="44" height="' + (H - B - T) + '" class="ccai-outscope"><title>' + esc(p.period + " is outside the selected period") + "</title></rect>";
      svg += '<text x="' + x(i) + '" y="' + (H - 12) + '" class="ccai-axis" text-anchor="middle">' + esc(p.period) + "</text>";
    });
    var band = pts.filter(function (p) { return p.peer_q1 != null && p.peer_q3 != null; });
    if (band.length > 1) {
      var top = band.map(function (p) { return x(pts.indexOf(p)) + "," + y(p.peer_q3); });
      var bot = band.slice().reverse().map(function (p) { return x(pts.indexOf(p)) + "," + y(p.peer_q1); });
      svg += '<polygon points="' + top.concat(bot).join(" ") + '" class="ccai-band"><title>Peer interquartile range (Q1–Q3), frozen</title></polygon>';
    }
    function path(key) {
      var seg = [];
      pts.forEach(function (p, i) {
        if (p[key] != null) seg.push((seg.length ? "L" : "M") + x(i) + "," + y(p[key]));
      });
      return seg.join(" ");
    }
    svg += '<path d="' + path("peer_median") + '" class="ccai-line ccai-line--median"/>';
    pts.forEach(function (p, i) {
      (p.selected_peer_values || []).forEach(function (s) {
        if (s.value == null) return;
        svg += '<circle cx="' + (x(i) + 7) + '" cy="' + y(s.value) + '" r="3" class="ccai-dot ccai-dot--peer"><title>' + esc(s.ticker + " " + p.period + ": " + fmt(s.value) + (s.in_pipeline_peer_group ? " (in pipeline peer group)" : " (not in pipeline peer group)")) + "</title></circle>";
      });
    });
    svg += '<path d="' + path("company_value") + '" class="ccai-line ccai-line--company"/>';
    pts.forEach(function (p, i) {
      if (p.company_value == null) return;
      svg += '<circle cx="' + x(i) + '" cy="' + y(p.company_value) + '" r="' + (p.is_anomaly ? 6 : 4) + '" class="ccai-dot ' + (p.is_anomaly ? "ccai-dot--anomaly" : "ccai-dot--company") + '" data-action="dist-year" data-year="' + p.year + '" tabindex="0"><title>' + esc(ticker + " " + p.period + ": " + fmt(p.company_value) + " · peer median " + fmt(p.peer_median) + (p.is_anomaly ? " · flagged anomaly" : "")) + "</title></circle>";
    });
    svg += "</svg>";
    return (
      svg +
      '<p class="ccai-legend"><span class="ccai-key ccai-key--company"></span>' + esc(ticker) +
      ' <span class="ccai-key ccai-key--median"></span>Peer median (pipeline peer group) <span class="ccai-key ccai-key--band"></span>Peer Q1–Q3 ' +
      '<span class="ccai-key ccai-key--peer"></span>Your comparison companies <span class="ccai-key ccai-key--anomaly"></span>Flagged anomaly · Click a point for the year\'s distribution.</p>'
    );
  }

  function stripPlot(point, ticker) {
    if (!point) return "";
    var peers = (point.selected_peer_values || []).filter(function (s) { return s.value != null; });
    var vals = [point.company_value, point.peer_median, point.peer_q1, point.peer_q3].concat(peers.map(function (s) { return s.value; }));
    var r = niceRange(vals);
    if (!r) return "";
    var W = 720, H = 120, L = 20, R = 20;
    var x = scale(r[0], r[1], L, W - R);
    var mid = 58;
    var svg = '<svg class="ccai-chart" viewBox="0 0 ' + W + " " + H + '" role="img" aria-label="' + esc("Distribution for " + point.period) + '">';
    svg += '<line x1="' + L + '" x2="' + (W - R) + '" y1="' + mid + '" y2="' + mid + '" class="ccai-grid"/>';
    if (point.peer_q1 != null && point.peer_q3 != null) {
      svg += '<rect x="' + x(point.peer_q1) + '" y="' + (mid - 14) + '" width="' + Math.max(2, x(point.peer_q3) - x(point.peer_q1)) + '" height="28" class="ccai-band"><title>Peer Q1–Q3: ' + esc(fmt(point.peer_q1) + " – " + fmt(point.peer_q3)) + "</title></rect>";
    }
    ["iqr_lower_fence", "iqr_upper_fence"].forEach(function (k) {
      if (point[k] != null && point[k] >= r[0] && point[k] <= r[1]) svg += '<line x1="' + x(point[k]) + '" x2="' + x(point[k]) + '" y1="' + (mid - 24) + '" y2="' + (mid + 24) + '" class="ccai-fence"><title>IQR fence ' + esc(fmt(point[k])) + "</title></line>";
    });
    if (point.peer_median != null) svg += '<line x1="' + x(point.peer_median) + '" x2="' + x(point.peer_median) + '" y1="' + (mid - 16) + '" y2="' + (mid + 16) + '" class="ccai-line--median ccai-median-tick"><title>Peer median ' + esc(fmt(point.peer_median)) + "</title></line>";
    peers.forEach(function (s, i) {
      var yy = mid + (i % 2 ? 26 : -26);
      svg += '<circle cx="' + x(s.value) + '" cy="' + mid + '" r="4" class="ccai-dot ccai-dot--peer"/><text x="' + x(s.value) + '" y="' + yy + '" class="ccai-axis" text-anchor="middle">' + esc(s.ticker) + "</text>";
    });
    if (point.company_value != null) {
      svg += '<circle cx="' + x(point.company_value) + '" cy="' + mid + '" r="7" class="ccai-dot ' + (point.is_anomaly ? "ccai-dot--anomaly" : "ccai-dot--company") + '"/><text x="' + x(point.company_value) + '" y="' + (mid - 40 < 10 ? 12 : mid - 40) + '" class="ccai-axis ccai-axis--strong" text-anchor="middle">' + esc(ticker) + "</text>";
    }
    svg += '<text x="' + L + '" y="' + (H - 4) + '" class="ccai-axis">' + esc(fmt(r[0])) + '</text><text x="' + (W - R) + '" y="' + (H - 4) + '" class="ccai-axis" text-anchor="end">' + esc(fmt(r[1])) + "</text></svg>";
    var missing = (point.selected_peer_values || []).filter(function (s) { return s.value == null; });
    return (
      "<h4>Distribution in " + esc(point.period) + "</h4>" + svg +
      '<p class="dossier-meta">Pipeline peer group (n=' + esc(point.peer_group_size) + "): " + esc((point.pipeline_peers || []).join(", ") || "—") +
      " · median " + esc(fmt(point.peer_median)) + " · Q1–Q3 " + esc(fmt(point.peer_q1)) + "–" + esc(fmt(point.peer_q3)) +
      (missing.length ? " · No comparable value: " + esc(missing.map(function (s) { return s.ticker; }).join(", ")) : "") + "</p>"
    );
  }

  // ------------------------------------------------------------------ results
  function allFindings() {
    var r = S.result;
    return r.peer_relative.anomalies.concat(r.cross_statement.findings, r.historical.anomalies);
  }
  function findByKey(key) {
    return allFindings().filter(function (a) { return a.key === key; })[0] || null;
  }
  function evidenceFor(a) {
    var ids = {};
    (a.evidence_ids || []).forEach(function (i) { ids[i] = true; });
    return S.result.evidence.filter(function (e) { return ids[e.evidence_id]; });
  }
  function investigateBtn(a) {
    return '<button type="button" class="ccai-btn ccai-btn--small" data-action="investigate" data-key="' + esc(a.key) + '">Investigate</button>';
  }
  function evidenceBadge(a) {
    var st = evStatus(a);
    var n = (a.evidence_ids || []).length;
    return pill(EV_TEXT[st] + (n ? " (" + n + ")" : ""), EV_KIND[st], a.evidence_status_reason || EV_HELP[st]);
  }

  function renderResults() {
    var r = S.result;
    var c = r.config;
    var tabs = [
      ["overview", "Overview"],
      ["peer", "Peer-relative (" + r.counts.peer_relative_anomalies + ")"],
      ["cross", "Cross-statement (" + r.counts.cross_statement_inconsistencies + ")"],
      ["investigate", "Investigation"],
      ["evidence", "Evidence (" + r.counts.evidence_items + ")"],
      ["report", "Final report"],
    ];
    var stale = S.resultKey !== configKey();
    var html =
      '<div class="ccai-ws__head"><div><p class="dossier-eyebrow">Cross-Company Intelligence · investigation workspace</p><h2>' +
      esc(c.primary.ticker + " — " + c.primary.name) + "</h2>" +
      '<p class="dossier-meta">' + pill("Precomputed", "muted", (r.execution && r.execution.note) || "") + " " + esc(sector(c.industry)) + " · " + esc(c.period_label) + " · compared with " + esc(c.peers.map(function (p) { return p.ticker; }).join(", ")) +
      " (" + esc(peerModeLabel(c.peer_mode, S.result && S.result.peersEdited)) + ") · loaded from frozen CCAI pipeline outputs, not recomputed</p></div>" +
      '<button type="button" class="ccai-btn ccai-btn--ghost" data-action="to-setup">Edit investigation setup</button></div>';
    html += dossierRelationNote(c.primary.ticker);
    if (stale) {
      var next = S.setup.primary && S.setup.primary !== c.primary.ticker ? S.setup.primary : null;
      html += '<div class="reporting-notice reporting-notice--warn" role="note">' +
        (next
          ? "The setup now points to " + esc(next) + ". These results still describe " + esc(c.primary.ticker) + ". "
          : "The setup has changed since this investigation was opened. These results still describe the configuration shown above. ") +
        '<span class="ccai-run">' +
        (next && !validate().length ? '<button type="button" class="ccai-btn ccai-btn--small" data-action="run">Open the investigation for ' + esc(next) + "</button>" : "") +
        '<button type="button" class="ccai-btn ccai-btn--small ccai-btn--ghost" data-action="to-setup">Review setup</button></span></div>';
    }
    html += '<div class="ccai-tabs" role="tablist">' + tabs.map(function (t) {
      return '<button type="button" role="tab" aria-selected="' + (S.tab === t[0]) + '" data-action="tab" data-tab="' + t[0] + '">' + esc(t[1]) + "</button>";
    }).join("") + "</div>";
    html += '<div class="ccai-tabpanel" role="tabpanel">';
    html += ({ overview: tabOverview, peer: tabPeer, cross: tabCross, investigate: tabInvestigate, evidence: tabEvidence, report: tabReport }[S.tab] || tabOverview)();
    html += "</div>";
    return html;
  }

  function crossCountLine(n) {
    var parts = [n.cross_statement_detected + " detected", n.cross_statement_potential + " potential"];
    if (n.cross_statement_checks == null) return parts.join(" · ");
    parts.push(n.cross_statement_not_flagged + " evaluated, not flagged");
    if (n.cross_statement_not_evaluable) parts.push(n.cross_statement_not_evaluable + " could not be evaluated (data unavailable)");
    return parts.join(" · ");
  }

  function crossEmptyText(n, ticker, period) {
    if (n.cross_statement_checks == null) return "No cross-statement inconsistencies were recorded for " + ticker + " in " + period + ".";
    if (!n.cross_statement_checks) return "No cross-statement rule checks exist for " + ticker + " in " + period + ": the analysis could not be performed. This is not a clean result.";
    var evaluated = n.cross_statement_checks - n.cross_statement_not_evaluable;
    if (!evaluated) {
      return "0 detected, but none of the " + n.cross_statement_checks + " rule checks could be evaluated because the required financial data was unavailable. The cross-statement analysis could not be performed for this scope; that is not evidence of a normal relationship.";
    }
    return "0 detected. " + evaluated + " rule check(s) were evaluated and not flagged." +
      (n.cross_statement_not_evaluable ? " " + n.cross_statement_not_evaluable + " additional rule check(s) could not be evaluated because the required financial data was unavailable; that is not evidence of a normal relationship." : "");
  }

  var MODULE_STATE = {
    findings: ["Findings recorded", "warn"],
    no_findings: ["Evaluated, nothing detected", "ok"],
    not_evaluable: ["Could not be evaluated", "muted"],
    not_integrated: ["Not integrated", "muted"],
  };

  function tabOverview() {
    var r = S.result;
    var n = r.counts;
    var c = r.config;
    var included = r.coverage.companies.filter(function (x) { return x.role === "comparison" && x.included; }).length;
    var es = n.evidence_status || {};
    var tiles = [
      ["Companies analysed", n.companies_analyzed, c.primary.ticker + " + " + included + " comparison compan" + (included === 1 ? "y" : "ies") + (r.coverage.excluded.length ? " (" + r.coverage.excluded.length + " excluded)" : "")],
      ["Peer-relative anomalies", n.peer_relative_anomalies, n.peer_relative_anomalies ? r.peer_relative.anomalies.filter(function (a) { return (a.method_agreement_count || 0) >= 2; }).length + " flagged by 2+ methods" : r.peer_relative.metrics.length ? "0 detected; the peer comparison was evaluated" : "Could not be evaluated: no peer ratios"],
      ["Cross-statement inconsistencies", n.cross_statement_inconsistencies, crossCountLine(n)],
      ["Evidence-backed findings", n.evidence_backed_findings + " of " + n.total_findings, ["available", "partial", "inconclusive", "unavailable"].filter(function (k) { return es[k]; }).map(function (k) { return es[k] + " " + EV_TEXT[k].toLowerCase(); }).join(" · ") || "No findings"],
    ];
    var html = '<dl class="ccai-dl ccai-dl--inline"><dt>Primary company</dt><dd>' + esc(c.primary.ticker + " — " + c.primary.name) + "</dd><dt>Comparison companies</dt><dd>" + esc(c.peers.map(function (p) { return p.ticker; }).join(", ")) + "</dd><dt>Period</dt><dd>" + esc(c.period_label) + "</dd></dl>";
    html += '<div class="dossier-stat-grid">' + tiles.map(function (t) {
      return '<div><span class="dossier-stat-label">' + esc(t[0]) + '</span><strong class="ccai-stat">' + esc(t[1]) + '</strong><span class="ccai-stat-sub">' + esc(t[2]) + "</span></div>";
    }).join("") + "</div>";
    html += "<h3>Executive summary</h3><div class=\"ccai-prose\">" + r.executive_summary.map(function (l) { return "<p>" + esc(l) + "</p>"; }).join("") + "</div>";
    html += '<p class="dossier-meta">Also recorded: ' + esc(n.historical_anomalies) + " historical year-on-year anomal" + (n.historical_anomalies === 1 ? "y" : "ies") + " (company's own history).</p>";
    var top = allFindings().slice().sort(function (a, b) {
      var rank = { high: 0, medium: 1, low: 2 };
      return (rank[a.severity] == null ? 3 : rank[a.severity]) - (rank[b.severity] == null ? 3 : rank[b.severity]) || (b.evidence_available ? 1 : 0) - (a.evidence_available ? 1 : 0);
    }).slice(0, 6);
    if (top.length) {
      html += "<h3>Findings to review first</h3><p class=\"dossier-meta\">Ordered by the pipeline's recorded severity, then evidence availability.</p><ul class=\"ccai-list\">" + top.map(function (a) {
        return "<li><div><strong>" + esc(a.title) + "</strong> " + severityPill(a.severity, a.severity_basis) + evidenceBadge(a) + "</div>" + investigateBtn(a) + "</li>";
      }).join("") + "</ul>";
    } else {
      html += '<p class="ccai-empty">The pipeline recorded no anomalies or inconsistencies for this scope. That does not show the company is normal: see the coverage below.</p>';
    }
    html += "<h3>Analysis modules</h3>" + modulesTable();
    html += "<h3>Data coverage</h3>" + coverageTable();
    return html;
  }

  function modulesTable() {
    var mods = S.result.modules || [];
    if (!mods.length) return "";
    return '<table class="dossier-table dossier-table--narrow"><thead><tr><th>Module</th><th>Source</th><th>Status for this investigation</th></tr></thead><tbody>' +
      mods.map(function (m) {
        var st = MODULE_STATE[m.state] || [m.state, "muted"];
        return "<tr><td>" + esc(m.module) + "</td><td>" + esc(m.source) + "</td><td>" + pill(st[0], st[1]) + "</td></tr>";
      }).join("") + "</tbody></table>" +
      '<p class="dossier-meta">"Could not be evaluated" and "Not integrated" are not clean results; they mean there is nothing to report either way.</p>';
  }

  function coverageTable() {
    var r = S.result;
    return (
      '<table class="dossier-table"><thead><tr><th>Company</th><th>Role</th><th>Industry</th><th>Years in scope</th><th>Missing</th><th>Note</th></tr></thead><tbody>' +
      r.coverage.companies.map(function (c) {
        return "<tr><td><strong>" + esc(c.ticker) + "</strong> " + esc(c.name || "") + "</td><td>" + esc(c.role) + "</td><td>" + esc(c.industry || "—") + "</td><td>" + esc(c.years_in_scope.map(fy).join(", ") || "—") + "</td><td>" + esc(c.missing_years.map(fy).join(", ") || "—") + "</td><td>" + esc(c.note || (c.included ? "Included" : "")) + "</td></tr>";
      }).join("") + "</tbody></table>" +
      ((r.coverage.exclusions || []).length
        ? '<p class="dossier-meta"><strong>Excluded company-years:</strong> ' + esc(r.coverage.exclusions.map(function (x) { return x.ticker + " " + x.period + " (" + x.reason + ")"; }).join("; ")) + "</p>"
        : "") +
      (r.coverage.companies.some(function (c) { return (c.quarantined_values || []).length; })
        ? '<p class="dossier-meta"><strong>Quarantined source values:</strong> ' + esc(r.coverage.companies.filter(function (c) { return (c.quarantined_values || []).length; }).map(function (c) { return c.ticker + " — " + c.quarantined_values.join("; "); }).join(" | ")) + "</p>"
        : "") +
      '<p class="dossier-meta">' + esc(r.coverage.note) + "</p>"
    );
  }

  function tabPeer() {
    var r = S.result;
    var pr = r.peer_relative;
    var ticker = r.config.primary.ticker;
    var html = '<p class="dossier-meta">' + esc(pr.note) + "</p>";
    if (!pr.metrics.length) {
      html += '<p class="ccai-empty">The CCAI peer panel has no ratios for ' + esc(ticker) + ". Peer-relative analysis is not available for this company.</p>";
    } else {
      var current = pr.metrics.filter(function (m) { return m.metric + "|" + m.basis === S.metric; })[0] || pr.metrics[0];
      html += '<div class="ccai-metric-chips" role="tablist" aria-label="Financial metric">' + pr.metrics.map(function (m) {
        var k = m.metric + "|" + m.basis;
        return '<button type="button" role="tab" aria-selected="' + (m === current) + '" data-action="metric" data-metric="' + esc(k) + '">' + esc(m.label) + (pr.metrics.some(function (o) { return o.metric === m.metric && o !== m; }) ? " (" + esc(m.basis) + ")" : "") + (m.anomaly_years.length ? ' <span class="ccai-count">' + m.anomaly_years.length + "</span>" : "") + "</button>";
      }).join("") + "</div>";
      html += '<div class="ccai-chart-card"><h3>' + esc(current.label) + ": " + esc(ticker) + " vs peers</h3>" + (current.definition ? '<p class="dossier-meta">Definition: ' + esc(current.definition) + " · Basis: " + esc(current.basis) + "</p>" : "") + lineChart(current, ticker);
      var point = current.series.filter(function (p) { return p.year === S.distYear; })[0] ||
        current.series.filter(function (p) { return p.is_anomaly && p.in_scope; }).slice(-1)[0] ||
        current.series.filter(function (p) { return p.in_scope; }).slice(-1)[0];
      html += stripPlot(point, ticker) + "</div>";
    }
    html += "<h3>Detected peer-relative anomalies</h3>";
    if (!pr.anomalies.length) {
      html += '<p class="ccai-empty">No peer-relative anomalies were recorded for ' + esc(ticker) + " in " + esc(r.config.period_label) + ". This is not evidence of normal performance.</p>";
    } else {
      html += '<table class="dossier-table ccai-findings-table"><thead><tr><th>Metric</th><th>Period</th><th>' + esc(ticker) + "</th><th>Peer benchmark (median)</th><th>Why it was flagged</th><th>Severity</th><th>Evidence</th><th></th></tr></thead><tbody>" +
        pr.anomalies.map(function (a) {
          return "<tr><td>" + esc(a.metric_label) + '<div class="dossier-meta">' + esc(a.basis) + (a.corpus === "phase13_unified" ? " · Multi-detector only" : "") + "</div></td><td>" + esc(a.period) + "</td><td>" + esc(fmt(a.company_value)) + "</td><td>" + esc(fmt(a.peer_benchmark)) +
            '<div class="dossier-meta">Q1–Q3 ' + esc(fmt(a.peer_q1)) + "–" + esc(fmt(a.peer_q3)) + " · n=" + esc(a.peer_group_size) + (a.small_peer_group ? " · small group" : "") + "</div>" +
            "</td><td>" + esc((a.direction || "unusual") + " than the peer median; flagged by " + (a.methods_flagged.length || 0) + " of 3 methods (" + (a.methods_flagged.join(", ") || "—") + ")") +
            '<div class="dossier-meta">z ' + esc(fmt(a.z_score)) + " · modified z " + esc(fmt(a.modified_z_score)) + "</div>" +
            (a.detection_explanation ? '<details class="ccai-details"><summary>Detection explanation</summary><p>' + esc(a.detection_explanation) + "</p></details>" : "") +
            "</td><td>" + severityPill(a.severity, a.severity_basis) + "</td><td>" + evidenceBadge(a) + "</td><td>" + investigateBtn(a) + "</td></tr>";
        }).join("") + "</tbody></table>" +
        '<p class="dossier-meta">Severity = how many of the three statistical methods flagged the value (3 high, 2 medium, 1 low). It is not a risk score.</p>';
    }
    var hist = r.historical.anomalies;
    html += "<h3>Historical year-on-year anomalies</h3><p class=\"dossier-meta\">" + esc(r.historical.note) + "</p>";
    if (!hist.length) {
      html += '<p class="ccai-empty">None recorded for this period.</p>';
    } else {
      html += '<table class="dossier-table"><thead><tr><th>Item</th><th>Period</th><th>Prior</th><th>Current</th><th>Change</th><th>Pool median change</th><th>Severity</th><th>Evidence</th><th></th></tr></thead><tbody>' +
        hist.map(function (a) {
          return "<tr><td>" + esc(a.metric_label) + "</td><td>" + esc(a.prior_period + " → " + a.period) + "</td><td>" + esc(fmtCompact(a.prior_value)) + "</td><td>" + esc(fmtCompact(a.current_value)) + "</td><td>" + esc(pct(a.percent_change)) + "</td><td>" + esc(pct(a.change_pool_median)) + "</td><td>" + severityPill(a.severity) + "</td><td>" + evidenceBadge(a) + "</td><td>" + investigateBtn(a) + "</td></tr>";
        }).join("") + "</tbody></table>";
    }
    return html;
  }

  function tabCross() {
    var r = S.result;
    var cs = r.cross_statement;
    var html = '<div class="reporting-notice reporting-notice--warn" role="note">' + esc(cs.note) + "</div>";
    html += '<p class="dossier-meta"><strong>Rule checks for this period:</strong> ' + esc(crossCountLine(r.counts)) + ".</p>";
    if (!cs.findings.length) {
      html += '<p class="ccai-empty">' + esc(crossEmptyText(r.counts, r.config.primary.ticker, r.config.period_label)) + "</p>";
    }
    cs.findings.forEach(function (f) {
      html += '<article class="dossier-card ccai-finding"><div class="ccai-finding__head"><h3>' + esc(f.title) + "</h3>" + investigateBtn(f) + "</div><p>" +
        pill(f.status_label, f.status === "detected_inconsistency" ? "bad" : "warn") + severityPill(f.severity) + evidenceBadge(f) + pill(f.reporting_basis || f.basis, "muted") + "</p>" +
        '<p class="dossier-meta">Statements involved: ' + esc(f.statements.join(" + ") || "—") + " · Evidence: " + esc(f.evidence_status_reason || EV_HELP[evStatus(f)]) + "</p>" +
        '<table class="dossier-table dossier-table--narrow ccai-indicators"><thead><tr><th>Indicator</th><th>' + esc((f.indicators[0] && f.indicators[0].prior_period) || "Prior") + "</th><th>" + esc(f.period) + "</th><th>PDF page</th></tr></thead><tbody>" +
        f.indicators.map(function (i) {
          return "<tr><td>" + esc(i.label) + "</td><td>" + esc(fmtCompact(i.prior_value)) + "</td><td>" + esc(fmtCompact(i.current_value)) + "</td><td>" + esc(i.pdf_page != null ? "p. " + i.pdf_page : "not recorded") + "</td></tr>";
        }).join("") + "</tbody></table>" +
        (f.calculated.length ? '<p class="dossier-meta">Pipeline calculations: ' + esc(f.calculated.map(function (x) { return x.name + " = " + fmt(x.value); }).join(" · ")) + "</p>" : "") +
        "<p><strong>Why it was flagged:</strong> condition <code>" + esc(f.detection_condition || "—") + "</code>; direction " + esc((f.direction || "—").replace(/_/g, " ")) + ".</p>" +
        "<details><summary>Detection explanation</summary><p>" + esc(f.detection_explanation || "") + "</p></details>" +
        (f.peer_context.length ? '<p class="dossier-meta">Same rule for comparison companies in ' + esc(f.period) + ": " + f.peer_context.map(function (p) { return esc(p.ticker) + " " + esc(p.status.replace(/_/g, " ")); }).join(" · ") + "</p>" : "") +
        "</article>";
    });
    html += "<h3>Rule coverage</h3><p class=\"dossier-meta\">Which rules were evaluated for " + esc(r.config.primary.ticker) + " in each year. 'Insufficient evidence' means the rule could not be evaluated.</p>";
    if (!cs.rules.length) {
      html += '<p class="ccai-empty">No cross-statement checks exist for this company and period.</p>';
    } else {
      var years = {};
      cs.rules.forEach(function (rule) { rule.by_year.forEach(function (y) { years[y.year] = true; }); });
      var cols = Object.keys(years).map(Number).sort();
      html += '<table class="dossier-table"><thead><tr><th>Rule</th>' + cols.map(function (y) { return "<th>" + fy(y) + "</th>"; }).join("") + "</tr></thead><tbody>" +
        cs.rules.map(function (rule) {
          return "<tr><td>" + esc(rule.rule_id + " · " + rule.label) + "</td>" + cols.map(function (y) {
            var hit = rule.by_year.filter(function (b) { return b.year === y; });
            if (!hit.length) return '<td class="dossier-meta">—</td>';
            return "<td>" + hit.map(function (h) {
              var kind = h.status === "detected_inconsistency" ? "bad" : h.status === "potential_inconsistency" ? "warn" : h.status === "not_flagged" ? "ok" : "muted";
              return pill(h.status.replace(/_/g, " "), kind, h.basis);
            }).join("") + "</td>";
          }).join("") + "</tr>";
        }).join("") + "</tbody></table>";
    }
    return html;
  }

  function block(n, title, kinds, body) {
    return '<section class="ccai-inv-block"><h4><span class="ccai-step__n">' + n + "</span> " + esc(title) + " " + kinds.map(tag).join(" ") + "</h4>" + body + "</section>";
  }

  function tabInvestigate() {
    var r = S.result;
    var a = S.investigate ? findByKey(S.investigate) : null;
    var picker = '<label class="ccai-inline">Finding <select id="ccai-inv-select"><option value="">Select a finding to investigate…</option>' +
      allFindings().map(function (f) {
        return '<option value="' + esc(f.key) + '"' + (a && a.key === f.key ? " selected" : "") + ">" + esc(f.title) + "</option>";
      }).join("") + "</select></label>";
    if (!a) {
      var list = allFindings();
      return picker + legend() + (list.length
        ? '<p class="dossier-meta">Choose a finding to investigate.</p><ul class="ccai-list ccai-list--findings">' + list.map(function (f) {
            return '<li><button type="button" class="ccai-finding-link" data-action="investigate" data-key="' + esc(f.key) + '"><strong>' + esc(f.title) + "</strong></button><span>" + pill(f.kind.replace("_", "-"), "muted") + severityPill(f.severity, f.severity_basis) + evidenceBadge(f) + "</span></li>";
          }).join("") + "</ul>"
        : '<p class="ccai-empty">This investigation has no findings to open. That is not evidence of normal performance: see the Overview for what could not be evaluated.</p>');
    }
    var ev = evidenceFor(a);
    var ticker = r.config.primary.ticker;
    var html = picker + '<div class="ccai-inv-head"><h3>' + esc(a.title) + "</h3><p>" + severityPill(a.severity, a.severity_basis) + evidenceBadge(a) + pill(a.kind.replace("_", "-"), "muted") + pill(a.period, "muted") + "</p></div>" + legend();

    // 1 detected
    html += block(1, "What was detected?", ["stat"], "<p>" + esc(a.detection_explanation || "—") + "</p>");

    // 2 metrics
    var metricsBody;
    if (a.kind === "cross_statement") {
      metricsBody = "<ul>" + a.indicators.map(function (i) { return "<li>" + esc(i.label) + "</li>"; }).join("") + "</ul>" +
        (a.calculated.length ? '<p class="dossier-meta">Pipeline calculations: ' + esc(a.calculated.map(function (x) { return x.name + " = " + fmt(x.value); }).join(" · ")) + "</p>" : "");
    } else {
      metricsBody = "<p>" + esc(a.metric_label) + (a.metric_definition ? " — " + esc(a.metric_definition) : "") + "</p>" +
        (a.contributing_items ? '<p class="dossier-meta">Inputs recorded by the pipeline: ' + esc(a.contributing_items.join(", ")) + "</p>" : "");
    }
    html += block(2, "Which financial metrics contributed?", ["fact"], metricsBody);

    // 3 statement items
    var stmts = {};
    ev.forEach(function (e) { if (e.statement) stmts[e.statement] = true; });
    (a.statements || []).forEach(function (s) { stmts[s] = true; });
    var items = ev.length
      ? '<table class="dossier-table"><thead><tr><th>Statement</th><th>Line item (as printed)</th><th>Value</th><th>Period</th></tr></thead><tbody>' +
        ev.map(function (e) { return "<tr><td>" + esc(e.statement || "—") + "</td><td>" + esc(e.statement_label || e.metric_label) + "</td><td>" + esc(fmt(e.financial_value, e.currency)) + "</td><td>" + esc(e.period) + "</td></tr>"; }).join("") + "</tbody></table>"
      : '<p class="ccai-empty">No statement line items are linked to this finding.' + (Object.keys(stmts).length ? " Statements named by the pipeline: " + esc(Object.keys(stmts).join(", ")) + "." : "") + "</p>";
    html += block(3, "Which statement items are relevant?", ["fact"], items);

    // 4 historical change
    var hist;
    if (a.kind === "peer_relative") {
      var m = r.peer_relative.metrics.filter(function (x) { return x.metric === a.metric && x.basis === a.basis; })[0];
      hist = m ? '<table class="dossier-table dossier-table--narrow"><thead><tr><th>Period</th><th>' + esc(ticker) + "</th><th>Peer median</th><th>Flagged</th></tr></thead><tbody>" +
        m.series.map(function (p) { return "<tr" + (p.year === a.year ? ' class="ccai-row-hl"' : "") + "><td>" + esc(p.period) + "</td><td>" + esc(fmt(p.company_value)) + "</td><td>" + esc(fmt(p.peer_median)) + "</td><td>" + (p.is_anomaly ? "yes" : "no") + "</td></tr>"; }).join("") + "</tbody></table>" : "";
      if (a.historical_context) hist += '<p class="dossier-meta">' + esc(a.historical_context) + "</p>";
      if (!hist) hist = '<p class="ccai-empty">No history recorded for this metric.</p>';
    } else if (a.kind === "cross_statement") {
      hist = '<table class="dossier-table dossier-table--narrow"><thead><tr><th>Indicator</th><th>' + esc((a.indicators[0] && a.indicators[0].prior_period) || "Prior") + "</th><th>" + esc(a.period) + "</th></tr></thead><tbody>" +
        a.indicators.map(function (i) { return "<tr><td>" + esc(i.label) + "</td><td>" + esc(fmt(i.prior_value, "PKR")) + "</td><td>" + esc(fmt(i.current_value, "PKR")) + "</td></tr>"; }).join("") + "</tbody></table>";
    } else {
      hist = "<p>" + esc(a.metric_label) + ": " + esc(fmt(a.prior_value, "PKR")) + " (" + esc(a.prior_period) + ") → " + esc(fmt(a.current_value, "PKR")) + " (" + esc(a.period) + "), change " + esc(pct(a.percent_change)) + "; median change in the comparison pool " + esc(pct(a.change_pool_median)) + " (n=" + esc(a.change_pool_size) + ").</p>";
    }
    html += block(4, "What changed historically?", ["fact"], hist);

    // 5 peers
    var peerBody;
    if (a.kind === "peer_relative") {
      peerBody = "<p>" + esc(ticker) + " " + esc(fmt(a.company_value)) + " against a peer median of " + esc(fmt(a.peer_benchmark)) + " (Q1–Q3 " + esc(fmt(a.peer_q1)) + "–" + esc(fmt(a.peer_q3)) + ", n=" + esc(a.peer_group_size) + "); flagged by " + esc(a.methods_flagged.join(", ") || "—") + ".</p>" +
        '<p class="dossier-meta">Pipeline peer group: ' + esc(a.pipeline_peers.join(", ") || "—") + "</p>" +
        (a.selected_peer_values.length ? '<p class="dossier-meta">Your comparison companies: ' + esc(a.selected_peer_values.map(function (s) { return s.ticker + " " + (s.value == null ? "no value" : fmt(s.value)) + (s.in_pipeline_peer_group ? "" : "*"); }).join(" · ")) + " (* not in the pipeline's peer group)</p>" : "") +
        (a.small_peer_group ? '<p class="dossier-meta">Small peer group: higher risk of a false positive.</p>' : "");
    } else if (a.kind === "cross_statement") {
      peerBody = a.peer_context.length ? "<p>Same rule, same year: " + a.peer_context.map(function (p) { return esc(p.ticker) + " — " + esc(p.status.replace(/_/g, " ")); }).join("; ") + ".</p>" : '<p class="ccai-empty">No comparison companies selected.</p>';
    } else {
      peerBody = '<p class="ccai-empty">Historical anomalies compare the company with its own history and a pool of changes, not with named peers.</p>';
    }
    html += block(5, "How does this compare with industry peers?", ["stat"], peerBody);

    // 6 evidence-supported explanations
    var supported = (a.related || []).filter(function (x) { return x.independent_confirmation || x.shared_concept; });
    html += block(6, "What possible explanations are supported by available evidence?", ["supported"],
      supported.length
        ? "<ul>" + supported.map(function (x) {
            return "<li>" + esc(x.title) + ": linked by the pipeline (" + esc((x.relationship_type || "").replace(/_/g, " ")) + (x.shared_concept ? ", shared concept " + esc(x.shared_concept) : "") + (x.independent_confirmation ? ", independently confirmed" : "") + '). <button type="button" class="ccai-link" data-action="investigate" data-key="' + esc(x.key) + '">Open</button></li>';
          }).join("") + "</ul><p class=\"dossier-meta\">A corroborating signal shows two detectors agree; it does not establish a cause.</p>"
        : '<p class="ccai-empty">No explanation for this finding is supported by evidence in the pipeline outputs. The items below are unverified.</p>');

    // 7 uncertain
    var unc = [];
    var rec = (a.explanation && a.explanation.investigation_recommendation) || a.investigation_recommendation;
    if (rec) unc.push("<li>" + tag("factor") + " " + esc(rec) + "</li>");
    if (a.explanation && a.explanation.limitations) unc.push("<li>" + tag("hypothesis") + " " + esc(a.explanation.limitations) + "</li>");
    if (evStatus(a) !== "available") unc.push("<li>" + tag("hypothesis") + " " + esc(EV_TEXT[evStatus(a)] + ": " + (a.evidence_status_reason || EV_HELP[evStatus(a)])) + "</li>");
    if (a.small_peer_group) unc.push("<li>" + tag("hypothesis") + " The peer group is small; the deviation may not be meaningful.</li>");
    unc.push("<li>" + tag("hypothesis") + " Whether the pattern reflects business conditions, accounting choices or errors is not established by the pipeline.</li>");
    html += block(7, "Limitations and uncertainty: which explanations remain unverified?", ["factor", "hypothesis"], "<ul>" + unc.join("") + "</ul>");

    // 8 evidence
    html += block(8, "What original financial statement evidence supports the findings?", ["fact"],
      "<p>" + evidenceBadge(a) + ' <span class="dossier-meta">' + esc(a.evidence_status_reason || EV_HELP[evStatus(a)]) + "</span></p>" +
      (ev.length ? evidenceTable(ev, false) : '<p class="ccai-empty">No source evidence is recorded for this finding. FinSight does not infer pages or documents.</p>'));
    if (a.dossier_finding_id) {
      html += '<p class="dossier-meta">Also in the Financial Intelligence Dossier as <a href="#finding-' + esc(a.dossier_finding_id) + '">' + esc(a.dossier_finding_id) + "</a>.</p>";
    }
    return html;
  }

  function legend() {
    return '<p class="ccai-legend-tags">' + ["fact", "stat", "factor", "supported", "hypothesis"].map(tag).join(" ") + "</p>";
  }

  function evidenceTable(rows, withFindings) {
    return (
      '<table class="dossier-table ccai-evidence"><thead><tr><th>Company</th><th>Item</th><th>Value</th><th>Period</th><th>Annual report</th><th>Page</th><th>Verification</th>' + (withFindings ? "<th>Findings</th>" : "") + "<th>Source</th></tr></thead><tbody>" +
      rows.map(function (e) {
        var source = e.pdf_url
          ? '<a class="ccai-btn ccai-btn--small" href="' + esc(pdfHref(e.pdf_url)) + '" target="_blank" rel="noopener">View source</a>'
          : '<span class="dossier-meta" title="' + esc(e.pdf_allowlisted ? "The PDF is cited but not present on this machine (data/raw or data.zip)." : "The PDF is not on the CCAI allowlist.") + '">' + esc(e.pdf_allowlisted ? "PDF not available on this machine" : "PDF not cited") + "</span>";
        return "<tr><td>" + esc(e.company || "—") + "</td><td>" + esc(e.statement_label || e.metric_label) + '<div class="dossier-meta">' + esc((e.statement || "") + (e.extraction_status ? " · " + e.extraction_status : "")) + "</div></td><td>" + esc(fmt(e.financial_value, e.currency)) + "</td><td>" + esc(e.period) + " " + esc(e.reporting_basis || "") +
          "</td><td>" + esc(e.report_name || "not recorded") + '<div class="dossier-meta">' + esc(e.pdf_path || "") + "</div></td><td>" + esc(e.pdf_page != null ? e.pdf_page : "not recorded") + "</td>" +
          "<td>" + pill(e.validation_label || "Validation not recorded", e.validation_status === "passed_crosscheck" ? "ok" : e.validation_status === "failed_crosscheck" ? "bad" : "muted") + "</td>" +
          (withFindings ? "<td>" + e.finding_keys.map(function (k) { var f = findByKey(k); return f ? '<button type="button" class="ccai-link" data-action="investigate" data-key="' + esc(k) + '">' + esc(f.title) + "</button>" : ""; }).join("<br>") + "</td>" : "") +
          "<td>" + source + "</td></tr>";
      }).join("") + "</tbody></table>"
    );
  }

  function tabEvidence() {
    var r = S.result;
    var q = S.evFilter.toLowerCase();
    var rows = r.evidence.filter(function (e) {
      if (!q) return true;
      return [e.company, e.metric_label, e.statement_label, e.period, e.report_name, e.statement].join(" ").toLowerCase().indexOf(q) >= 0;
    });
    var available = r.evidence.filter(function (e) { return e.pdf_url; }).length;
    var es = r.counts.evidence_status || {};
    var html = '<div class="ccai-ev-summary" aria-label="Evidence status of findings">' + ["available", "partial", "inconclusive", "unavailable"].map(function (k) {
      return '<div class="ccai-ev-summary__item"><span class="dossier-pill dossier-pill--' + EV_KIND[k] + '">' + esc(EV_TEXT[k]) + '</span><strong>' + esc(es[k] || 0) + '</strong><span class="dossier-meta">' + esc(EV_HELP[k]) + "</span></div>";
    }).join("") + "</div>";
    html += '<p class="dossier-meta">Statement values behind the findings, with the annual report and page recorded by the CCAI evidence lineage. ' +
      esc(available + " of " + r.evidence.length) + " source PDFs can be opened on this machine.</p>";
    if (r.evidence.length && !available) {
      html += '<div class="reporting-notice reporting-notice--warn" role="note">The annual-report PDFs are not present on this machine (no data/raw folder or data.zip), so pages cannot be opened here. Report names and page numbers are still listed.</div>';
    }
    html += '<label class="ccai-inline">Filter <input type="search" id="ccai-ev-filter" value="' + esc(S.evFilter) + '" placeholder="Company, item, period, report…"></label>';
    html += rows.length ? evidenceTable(rows, true) : '<p class="ccai-empty">' + (r.evidence.length ? "No evidence matches the filter." : "No statement evidence is linked to the findings in this investigation.") + "</p>";
    var gaps = allFindings().filter(function (a) { return evStatus(a) !== "available"; });
    if (gaps.length) {
      html += "<h3>Findings with incomplete evidence (" + gaps.length + ")</h3><p class=\"dossier-meta\">No page reference is shown or inferred where the lineage has none.</p><ul class=\"ccai-list\">" +
        gaps.map(function (a) { return "<li><div><strong>" + esc(a.title) + "</strong> " + evidenceBadge(a) + '<div class="dossier-meta">' + esc(a.evidence_status_reason || EV_HELP[evStatus(a)]) + "</div></div>" + investigateBtn(a) + "</li>"; }).join("") + "</ul>";
    }
    return html;
  }

  function tabReport() {
    var r = S.result;
    var c = r.config;
    var html = '<div class="ccai-report-actions"><button type="button" class="ccai-btn ccai-btn--primary" data-action="print">Print / Save as PDF</button>' +
      '<button type="button" class="ccai-btn ccai-btn--ghost" data-action="download">Download data (JSON)</button>' +
      '<a class="ccai-btn ccai-btn--ghost" href="#dossier-ccai">Dossier: Cross-Company section</a>' +
      '<a class="ccai-btn ccai-btn--ghost" href="' + esc(r.dossier.consolidated_href) + '">Consolidated dossier</a></div>';
    html += '<article class="ccai-report" id="ccai-report">';
    html += "<header><p class=\"dossier-eyebrow\">FinSight · Cross-Company Investigation Report</p><h2>" + esc(c.primary.ticker + " — " + c.primary.name) + "</h2><p class=\"dossier-meta\">Generated " + esc(new Date().toISOString().slice(0, 10)) + " from the frozen CCAI pipeline outputs.</p></header>";
    html += "<h3>1. Investigation configuration</h3><dl class=\"ccai-dl\"><dt>Primary company</dt><dd>" + esc(c.primary.ticker + " — " + c.primary.name) + "</dd><dt>Industry</dt><dd>" + esc(sector(c.industry)) + "</dd><dt>Comparison companies</dt><dd>" + esc(c.peers.map(function (p) { return p.ticker; }).join(", ")) + " (" + esc(peerModeLabel(c.peer_mode, S.result && S.result.peersEdited)) + ")</dd><dt>Reporting period</dt><dd>" + esc(c.period_label) + "</dd><dt>Execution mode</dt><dd>" + esc((r.execution && r.execution.label) || "Precomputed") + "</dd></dl>" +
      "<h3>Analysis modules</h3>" + modulesTable();
    html += "<h3>2. Executive summary</h3>" + r.executive_summary.map(function (l) { return "<p>" + esc(l) + "</p>"; }).join("");
    html += "<h3>3. Peer-relative findings</h3>" + (r.peer_relative.anomalies.length
      ? '<table class="dossier-table"><thead><tr><th>Metric</th><th>Period</th><th>Company</th><th>Peer median</th><th>Methods</th><th>Severity</th><th>Evidence</th></tr></thead><tbody>' + r.peer_relative.anomalies.map(function (a) { return "<tr><td>" + esc(a.metric_label) + "</td><td>" + esc(a.period) + "</td><td>" + esc(fmt(a.company_value)) + "</td><td>" + esc(fmt(a.peer_benchmark)) + "</td><td>" + esc(a.methods_flagged.join(", ")) + "</td><td>" + esc(a.severity) + "</td><td>" + esc(EV_TEXT[evStatus(a)]) + "</td></tr>"; }).join("") + "</tbody></table>"
      : "<p>None recorded.</p>");
    html += "<h3>4. Cross-statement inconsistencies</h3>" + (r.cross_statement.findings.length
      ? "<ul>" + r.cross_statement.findings.map(function (f) { return "<li><strong>" + esc(f.title) + "</strong> — " + esc(f.status_label) + ", severity " + esc(f.severity || "not recorded") + ". Condition " + esc(f.detection_condition) + ". " + esc(f.indicators.map(function (i) { return i.label + " " + fmtCompact(i.prior_value) + " → " + fmtCompact(i.current_value); }).join("; ")) + ".</li>"; }).join("") + "</ul><p class=\"dossier-meta\">" + esc(r.cross_statement.note) + "</p>"
      : "<p>" + esc(crossEmptyText(r.counts, c.primary.ticker, c.period_label)) + "</p>");
    if (r.cross_statement.findings.length) html += "<p class=\"dossier-meta\">Rule checks: " + esc(crossCountLine(r.counts)) + ".</p>";
    var hist = r.historical.anomalies;
    html += "<h3>5. Historical year-on-year anomalies</h3>" + (hist.length ? "<ul>" + hist.map(function (a) { return "<li>" + esc(a.title) + ": " + esc(pct(a.percent_change)) + " change (pool median " + esc(pct(a.change_pool_median)) + ").</li>"; }).join("") + "</ul>" : "<p>None recorded.</p>");
    html += "<h3>6. Individual anomaly investigations and possible explanations</h3>";
    allFindings().forEach(function (a) {
      var rec = (a.explanation && a.explanation.investigation_recommendation) || a.investigation_recommendation;
      var supported = (a.related || []).filter(function (x) { return x.independent_confirmation || x.shared_concept; });
      html += '<section class="ccai-report-item"><h4>' + esc(a.title) + "</h4><p><em>Detected:</em> " + esc(a.detection_explanation || "—") + "</p>" +
        "<p><em>Evidence-supported interpretation:</em> " + (supported.length ? esc(supported.map(function (x) { return "corroborated by " + x.title; }).join("; ")) : "none recorded") + ".</p>" +
        "<p><em>Unverified investigation area:</em> " + esc(rec || "none recorded") + "</p>" +
        "<p><em>Evidence:</em> " + esc(EV_TEXT[evStatus(a)] + " — " + (a.evidence_status_reason || EV_HELP[evStatus(a)])) + "</p></section>";
    });
    html += "<h3>7. Supporting evidence and PDF references</h3>" + (r.evidence.length
      ? '<table class="dossier-table"><thead><tr><th>Company</th><th>Item</th><th>Value</th><th>Period</th><th>Report</th><th>Page</th></tr></thead><tbody>' + r.evidence.map(function (e) { return "<tr><td>" + esc(e.company) + "</td><td>" + esc(e.statement_label || e.metric_label) + "</td><td>" + esc(fmt(e.financial_value, e.currency)) + "</td><td>" + esc(e.period) + "</td><td>" + esc(e.pdf_path || e.report_name || "not recorded") + "</td><td>" + esc(e.pdf_page != null ? e.pdf_page : "not recorded") + "</td></tr>"; }).join("") + "</tbody></table>"
      : "<p>No statement evidence linked.</p>");
    html += "<h3>8. Methodology</h3>" + r.methodology.map(function (m) { return "<p><strong>" + esc(m.title) + ".</strong> " + esc(m.text) + "</p>"; }).join("");
    html += "<h3>9. Data coverage</h3>" + coverageTable();
    html += "<h3>10. Limitations</h3><ul>" + r.limitations.map(function (l) { return "<li>" + esc(l) + "</li>"; }).join("") + "</ul>";
    html += '<p class="dossier-meta">Sources: ' + esc(r.source.files.join(", ")) + ". Precomputed: loaded from the frozen outputs; live re-computation is not integrated.</p></article>";
    return html;
  }

  // ------------------------------------------------------------------ render + events
  function render() {
    var root = el();
    if (!root) return;
    if (!S.active) {
      root.hidden = true;
      return;
    }
    root.hidden = false;
    var focusId = document.activeElement && document.activeElement.id;
    var focusVal = focusId && document.activeElement.value;
    var html = S.screen === "results" && S.result ? renderResults() : renderSetup();
    if (S.flash) html = '<div id="ccai-flash" class="reporting-notice reporting-notice--' + (S.flash.kind === "ok" ? "ok" : "warn") + '" role="status">' + esc(S.flash.msg) + "</div>" + html;
    root.innerHTML = html;
    if (focusId) {
      var f = document.getElementById(focusId);
      if (f) {
        f.focus();
        if (focusVal != null && "value" in f && f.type === "search") {
          f.value = focusVal;
          updateSearch(f);
        }
      }
    }
  }

  function candidates(box) {
    var mode = box.getAttribute("data-search");
    var input = box.querySelector("input");
    var q = (input.value || "").trim().toLowerCase();
    var list = S.companies.filter(function (c) {
      if (mode === "ccai-peer-search" && (!c.eligible || c.ticker === S.setup.primary || S.setup.peers.indexOf(c.ticker) >= 0)) return false;
      if (!q) return true;
      return [c.ticker, c.display_name, c.industry, sector(c.industry)].join(" ").toLowerCase().indexOf(q) >= 0;
    });
    var ps = S.setup.primary && (S.byTicker[S.setup.primary] || {}).peer_sector;
    list.sort(function (a, b) {
      return (b.eligible - a.eligible) || (ps ? (b.peer_sector === ps) - (a.peer_sector === ps) : 0) || a.ticker.localeCompare(b.ticker);
    });
    return list.slice(0, 40);
  }

  function updateSearch(input) {
    var box = input.closest(".ccai-search");
    if (!box) return;
    var list = box.querySelector(".ccai-search__list");
    var items = candidates(box);
    list.innerHTML = items.length
      ? items.map(function (c) { return companyOption(c); }).join("")
      : '<p class="ccai-empty">' + (box.getAttribute("data-search") === "ccai-peer-search" ? "No matching company with frozen peer-relative results." : "No matching CCAI company.") + "</p>";
    list.hidden = false;
  }

  function pick(mode, ticker) {
    var input = document.getElementById(mode);
    if (input) {
      input.value = "";
      input.blur();
    }
    if (mode === "ccai-primary-search") {
      setPrimary(ticker, { syncDossier: true });
    } else if (mode === "ccai-peer-search") {
      addPeer(ticker);
    }
  }

  function addPeer(t) {
    if (t && !eligible(t)) return;
    if (!t || t === S.setup.primary || S.setup.peers.indexOf(t) >= 0 || S.setup.peers.length >= MAX_PEERS) return;
    S.setup.peers.push(t);
    S.setup.edited = true;
    save();
    render();
  }

  function onClick(ev) {
    var t = ev.target.closest("[data-action], .ccai-option");
    if (!t || !el().contains(t)) {
      return;
    }
    if (t.classList.contains("ccai-option")) {
      var box = t.closest(".ccai-search");
      pick(box.getAttribute("data-search"), t.getAttribute("data-ticker"));
      return;
    }
    var a = t.getAttribute("data-action");
    if (a === "pick-primary") {
      setPrimary(t.getAttribute("data-ticker"), { syncDossier: true });
      return;
    }
    if (a === "peer-mode") {
      var mode = t.getAttribute("data-mode");
      if (S.setup.peerMode !== mode) {
        S.setup.peerMode = mode;
        if (mode === "automatic") {
          S.setup.peers = [];
          suggestPeers(true);
        }
      }
    } else if (a === "remove-peer") {
      var tk = t.getAttribute("data-ticker");
      S.setup.peers = S.setup.peers.filter(function (p) { return p !== tk; });
      S.setup.edited = true;
    } else if (a === "add-peer") {
      addPeer(t.getAttribute("data-ticker"));
      return;
    } else if (a === "run") {
      runAnalysis();
      return;
    } else if (a === "cancel") {
      if (S.run.controller) S.run.controller.abort();
      return;
    } else if (a === "retry-companies") {
      S.companiesError = null;
      loadCompanies().then(render);
      return;
    } else if (a === "to-results") {
      S.screen = "results";
    } else if (a === "to-setup") {
      S.screen = "setup";
    } else if (a === "tab") {
      S.tab = t.getAttribute("data-tab");
    } else if (a === "metric") {
      S.metric = t.getAttribute("data-metric");
      S.distYear = null;
    } else if (a === "dist-year") {
      S.distYear = Number(t.getAttribute("data-year"));
    } else if (a === "investigate") {
      S.investigate = t.getAttribute("data-key");
      S.screen = "results";
      S.tab = "investigate";
      save();
      render();
      el().scrollIntoView({ block: "start" });
      return;
    } else if (a === "print") {
      document.body.classList.add("ccai-printing");
      window.print();
      setTimeout(function () { document.body.classList.remove("ccai-printing"); }, 500);
      return;
    } else if (a === "download") {
      var blob = new Blob([JSON.stringify(S.result, null, 2)], { type: "application/json" });
      var url = URL.createObjectURL(blob);
      var link = document.createElement("a");
      link.href = url;
      link.download = "finsight-ccai-investigation-" + S.result.config.primary.ticker + "-" + S.result.config.period_label.replace(/[^A-Za-z0-9]+/g, "-") + ".json";
      document.body.appendChild(link);
      link.click();
      link.remove();
      setTimeout(function () { URL.revokeObjectURL(url); }, 1000);
      return;
    } else {
      return;
    }
    save();
    render();
  }

  function onInput(ev) {
    var t = ev.target;
    if (!el().contains(t)) return;
    if (t.classList.contains("ccai-search__input")) {
      updateSearch(t);
    } else if (t.id === "ccai-ev-filter") {
      S.evFilter = t.value;
      render();
    }
  }

  function onChange(ev) {
    var t = ev.target;
    if (!el().contains(t)) return;
    if (t.name === "ccai-period") {
      S.setup.periodMode = t.value;
    } else if (t.id === "ccai-year") {
      S.setup.year = Number(t.value);
    } else if (t.id === "ccai-from") {
      S.setup.from = Number(t.value);
    } else if (t.id === "ccai-to") {
      S.setup.to = Number(t.value);
    } else if (t.id === "ccai-inv-select") {
      S.investigate = t.value || null;
    } else {
      return;
    }
    save();
    render();
  }

  function onFocusIn(ev) {
    if (ev.target.classList && ev.target.classList.contains("ccai-search__input")) updateSearch(ev.target);
  }

  function onKey(ev) {
    var t = ev.target;
    if (!el() || !el().contains(t)) return;
    if (t.classList.contains("ccai-search__input")) {
      var box = t.closest(".ccai-search");
      var opts = box.querySelectorAll(".ccai-option");
      if (ev.key === "Enter" && opts.length) {
        ev.preventDefault();
        var first = [].filter.call(opts, function (o) { return o.getAttribute("aria-disabled") !== "true"; })[0] || opts[0];
        pick(box.getAttribute("data-search"), first.getAttribute("data-ticker"));
      } else if (ev.key === "ArrowDown" && opts.length) {
        ev.preventDefault();
        opts[0].focus();
      } else if (ev.key === "Escape") {
        box.querySelector(".ccai-search__list").hidden = true;
      }
    } else if (t.classList.contains("ccai-option")) {
      if (ev.key === "ArrowDown" && t.nextElementSibling) { ev.preventDefault(); t.nextElementSibling.focus(); }
      if (ev.key === "ArrowUp") { ev.preventDefault(); (t.previousElementSibling || t.closest(".ccai-search").querySelector("input")).focus(); }
    } else if (t.getAttribute("data-action") === "dist-year" && (ev.key === "Enter" || ev.key === " ")) {
      ev.preventDefault();
      S.distYear = Number(t.getAttribute("data-year"));
      render();
    }
  }

  document.addEventListener("click", function (ev) {
    var root = el();
    if (!root) return;
    if (!ev.target.closest(".ccai-search")) {
      root.querySelectorAll(".ccai-search__list").forEach(function (l) { l.hidden = true; });
    }
    if (root.contains(ev.target)) onClick(ev);
  });

  // ------------------------------------------------------------------ dossier integration
  function activate(detail) {
    S.active = detail.view === "cross_company";
    S.dossierCompany = detail.companyId || null;
    if (!S.active) {
      render();
      return;
    }
    loadCompanies().then(function () {
      var dc = S.dossierCompany;
      var dossierTicker = dc && eligible(dc) ? dc : null;
      // The dossier's company list is wider than CCAI's: say so instead of opening an empty
      // or broken investigation, and never switch to another company silently.
      if (dc && !dossierTicker && (detail.companyChanged || !S.setup.primary || S.setup.primary !== dc)) {
        var opt = document.querySelector('#dossier-company option[value="' + dc + '"]');
        S.dossierNotice = {
          ticker: dc,
          label: (opt && opt.textContent.trim()) || dc,
          reason: S.byTicker[dc]
            ? S.byTicker[dc].ineligible_reason
            : "It is not in the CCAI research universe, so the frozen CCAI outputs hold no investigation for it.",
        };
        if (S.screen === "results" && detail.companyChanged) S.screen = "setup";
      } else if (dossierTicker) {
        S.dossierNotice = null;
      }
      if (dossierTicker && (!S.setup.primary || (dossierTicker !== S.setup.primary && detail.companyChanged))) {
        setPrimary(dossierTicker, { force: true });
      } else if (S.setup.peerMode === "automatic" && !S.setup.suggestion && !S.setup.suggesting) {
        suggestPeers(S.setup.peers.length === 0);
      }
      render();
    });
    render();
  }

  function init() {
    var root = el();
    if (!root) return;
    restore();
    root.addEventListener("input", onInput);
    root.addEventListener("change", onChange);
    root.addEventListener("focusin", onFocusIn);
    root.addEventListener("keydown", onKey);
    document.addEventListener("dossier:view", function (ev) { activate(ev.detail || {}); });
    if (window.__DOSSIER_VIEW__) activate(window.__DOSSIER_VIEW__);
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
