/* Cause Identification Phase 7 API client — independent of CCAI */
(function (global) {
  "use strict";

  function cfg() {
    return global.__CAUSES__ || { apiBase: "", enterpriseOrigin: "" };
  }

  function role() {
    var el = document.getElementById("causes-role-select");
    return (el && el.value) || "analyst";
  }

  function apiUrl(path, query) {
    var base = (cfg().apiBase || "") + "/api/causes" + path;
    var q = Object.assign({}, query || {});
    q.role = role();
    var params = new URLSearchParams();
    Object.keys(q).forEach(function (k) {
      if (q[k] !== undefined && q[k] !== null && q[k] !== "") {
        params.set(k, String(q[k]));
      }
    });
    var qs = params.toString();
    return qs ? base + "?" + qs : base;
  }

  async function getJson(path, query) {
    var res = await fetch(apiUrl(path, query), {
      headers: { Accept: "application/json", "X-FinSight-Role": role() },
    });
    var body = null;
    try {
      body = await res.json();
    } catch (e) {
      body = null;
    }
    if (!res.ok) {
      var err = new Error(
        (body && (body.error_message || body.error_code)) ||
          "Request failed (" + res.status + ")"
      );
      err.status = res.status;
      err.body = body;
      throw err;
    }
    return body;
  }

  global.CausesApi = {
    health: function () {
      return getJson("/health");
    },
    companies: function () {
      return getJson("/companies");
    },
    company: function (ticker) {
      return getJson("/companies/" + encodeURIComponent(ticker));
    },
    anomalies: function (filters) {
      return getJson("/anomalies", filters || {});
    },
    anomalyDetail: function (explanationId, ticker) {
      return getJson("/anomalies/" + encodeURIComponent(explanationId), {
        ticker: ticker || undefined,
      });
    },
    coverage: function () {
      return getJson("/coverage");
    },
  };
})(window);
