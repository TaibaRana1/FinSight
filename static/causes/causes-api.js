/* Anomaly Causes API client: Temporal Cause Identification + optional CCAI findings. */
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

  async function getCcaiJson(path, query) {
    var params = new URLSearchParams();
    Object.keys(query || {}).forEach(function (k) {
      if (query[k] !== undefined && query[k] !== null && query[k] !== "") {
        params.set(k, String(query[k]));
      }
    });
    var qs = params.toString();
    var url = "/api/ccai" + path + (qs ? "?" + qs : "");
    var res = await fetch(url, {
      headers: { Accept: "application/json", "X-FinSight-Role": role() },
    });
    var body = null;
    try {
      body = await res.json();
    } catch (e) {
      body = null;
    }
    if (!res.ok || !body || body.success !== true) {
      var detail = (body && body.error) || {};
      var err = new Error(detail.message || "Cross-Company request failed (" + res.status + ")");
      err.status = res.status;
      err.body = body;
      throw err;
    }
    return { data: body.data, meta: body.meta || {} };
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
    investigate: function (explanationId, ticker, useLlm) {
      return getJson("/investigate/" + encodeURIComponent(explanationId), {
        ticker: ticker || undefined,
        use_llm: useLlm === false ? "0" : "1",
      });
    },
    coverage: function () {
      return getJson("/coverage");
    },
    /** Best-effort CCAI findings for a company/year. Returns [] if CCAI is unavailable. */
    ccaiFindings: async function (ticker, year) {
      try {
        var res = await getCcaiJson("/findings", {
          ticker: ticker,
          year: year,
          page_size: 50,
          page: 1,
        });
        return (res.data && res.data.findings) || [];
      } catch (e) {
        return [];
      }
    },
    ccaiFinding: async function (findingId, corpus) {
      var res = await getCcaiJson("/findings/" + encodeURIComponent(findingId), {
        corpus: corpus || undefined,
      });
      return res.data;
    },
  };
})(window);
