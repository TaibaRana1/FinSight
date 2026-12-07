/* FinSight Fraud Detection — API client (same-origin /api/fraud). */
(function () {
  "use strict";

  const FraudApi = (window.FraudApi = window.FraudApi || {});

  async function request(url, options) {
    const res = await fetch(url, options);
    let json = null;
    try {
      json = await res.json();
    } catch (e) {
      json = {};
    }
    if (!res.ok) {
      const err = new Error(json.error || json.message || "Request failed (" + res.status + ")");
      err.status = res.status;
      err.payload = json;
      throw err;
    }
    return json;
  }

  FraudApi.analyze = function (payload) {
    return request("/api/fraud/analyze", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
  };

  FraudApi.scanDocs = function (payload) {
    return request("/api/fraud/scan-docs", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
  };

  FraudApi.auditSnapshot = function (role) {
    return request("/api/fraud/audit?role=" + encodeURIComponent(role), { method: "GET" });
  };

  FraudApi.recordAuditEvent = function (payload) {
    return request("/api/fraud/audit", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
  };

  FraudApi.history = function (role, graphSource) {
    const q = "role=" + encodeURIComponent(role);
    return request("/api/fraud/history?" + q + (graphSource ? "&graphSource=" + graphSource : ""), { method: "GET" });
  };
})();
