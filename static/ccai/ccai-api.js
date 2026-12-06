/**
 * Centralized CCAI API client (same-origin Flask /api/ccai).
 * Uses simulated role header — not production authentication.
 */
(function (global) {
  "use strict";

  var ROLE_KEY = "finsight.ccai.role";
  var cfg = global.__CCAI__ || {};
  var apiBase = typeof cfg.apiBase === "string" ? cfg.apiBase.replace(/\/$/, "") : "";

  function getRole() {
    try {
      return localStorage.getItem(ROLE_KEY) || "analyst";
    } catch (e) {
      return "analyst";
    }
  }

  function setRole(role) {
    var allowed = { admin: 1, analyst: 1, auditor: 1 };
    var next = allowed[role] ? role : "analyst";
    try {
      localStorage.setItem(ROLE_KEY, next);
    } catch (e) { /* ignore */ }
    return next;
  }

  function buildQuery(params) {
    var q = new URLSearchParams();
    Object.keys(params || {}).forEach(function (key) {
      var val = params[key];
      if (val === undefined || val === null || val === "") return;
      q.set(key, String(val));
    });
    var s = q.toString();
    return s ? "?" + s : "";
  }

  function CcaiApiError(code, message, status, details) {
    this.name = "CcaiApiError";
    this.code = code || "REQUEST_FAILED";
    this.message = message || "CCAI request failed.";
    this.status = status || 0;
    this.details = details || null;
  }
  CcaiApiError.prototype = Object.create(Error.prototype);

  async function request(path, params) {
    var url = apiBase + path + buildQuery(params);
    var res;
    try {
      res = await fetch(url, {
        method: "GET",
        headers: {
          Accept: "application/json",
          "X-FinSight-Role": getRole(),
        },
        credentials: "same-origin",
      });
    } catch (err) {
      throw new CcaiApiError(
        "NETWORK_ERROR",
        "Unable to reach the CCAI API. Confirm Flask is running.",
        0
      );
    }

    var body = null;
    try {
      body = await res.json();
    } catch (e) {
      throw new CcaiApiError("INVALID_JSON", "CCAI API returned a non-JSON response.", res.status);
    }

    if (!body || body.success !== true) {
      var err = (body && body.error) || {};
      throw new CcaiApiError(
        err.code || "REQUEST_FAILED",
        err.message || "CCAI request failed.",
        res.status,
        err.details || null
      );
    }
    return { data: body.data, meta: body.meta || {}, status: res.status };
  }

  global.CcaiApi = {
    getRole: getRole,
    setRole: setRole,
    health: function () { return request("/api/ccai/health"); },
    coverage: function () { return request("/api/ccai/coverage"); },
    companies: function (params) { return request("/api/ccai/companies", params); },
    company: function (ticker) {
      return request("/api/ccai/companies/" + encodeURIComponent(ticker));
    },
    findings: function (params) { return request("/api/ccai/findings", params); },
    finding: function (findingId, params) {
      return request("/api/ccai/findings/" + encodeURIComponent(findingId), params);
    },
    evidence: function (evidenceId) {
      return request("/api/ccai/evidence/" + encodeURIComponent(evidenceId));
    },
    observations: function (params) { return request("/api/ccai/observations", params); },
    CcaiApiError: CcaiApiError,
  };
})(window);
