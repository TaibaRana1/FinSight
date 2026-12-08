/* FinSight analyst report (Report tab).
 *
 * Renders /api/mid2/report-view: header, KPI cards, executive summary, key-indicator table,
 * performance panels with charts, finding cards, verification, temporal anomalies & causes,
 * limitations and an expandable evidence catalogue. Every number comes from the server view;
 * this file only formats it. Evidence IDs never appear in prose: each reference is a small
 * expandable chip that shows the ID, metric, period, value, source and verification status.
 * If the view cannot be loaded, the previous visual report is rendered instead.
 */
(() => {
  const previous = window.renderVisualReport;
  const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  // Escape first, then turn **x** markers into highlighted numbers.
  const rich = (t) => esc(t).replace(/\*\*(.+?)\*\*/g, (_, x) => {
    const cls = /^\+/.test(x) ? " ar-num--up" : /^-\d/.test(x) ? " ar-num--down" : "";
    return `<strong class="ar-num${cls}">${x}</strong>`;
  });
  const num = (x) => (typeof x === "number" && Number.isFinite(x) ? x : null);
  let seq = 0;

  const STATUS = {
    Supported: ["ok", "✔", "Supported"],
    Verified: ["ok", "✔", "Verified"],
    Contradicted: ["bad", "✖", "Contradicted"],
    Mismatch: ["bad", "✖", "Mismatch"],
    Unverifiable: ["warn", "?", "Unverifiable"],
    Restated: ["info", "↺", "Restated"],
    Derived: ["info", "≈", "Derived"],
  };
  const badge = (s) => {
    if (!s) return "";
    const [cls, icon, label] = STATUS[s] || ["muted", "•", s];
    return `<span class="ar-badge ar-badge--${cls}">${icon} ${esc(label)}</span>`;
  };

  function evidenceChips(ids, catalogue) {
    return (ids || []).map((id) => {
      const e = catalogue[id];
      if (!e) return "";
      const [cls] = STATUS[e.status] || ["muted"];
      const where = [e.source, e.page ? `p.${e.page}` : null].filter(Boolean).join(" ");
      return `<details class="ar-ev ar-ev--${cls}"><summary title="Show evidence">▣ ${esc(where || e.metric || "evidence")}</summary>
        <dl class="ar-ev__card">
          <dt>Evidence ID</dt><dd><code>${esc(e.id)}</code></dd>
          <dt>Metric</dt><dd>${esc(e.metric)}</dd><dt>Period</dt><dd>${esc(e.period)}</dd>
          <dt>Value</dt><dd>${esc(e.value)}</dd>
          <dt>Source</dt><dd>${esc(e.source || "—")}${e.page ? `, page ${esc(e.page)}` : ""}${e.pdf_url ? ` · <a href="${esc(e.pdf_url)}" target="_blank" rel="noopener">open PDF</a>` : ""}</dd>
          ${e.formula ? `<dt>Formula</dt><dd>${esc(e.formula)}</dd>` : ""}
          <dt>Status</dt><dd>${badge(e.status)}</dd>
        </dl></details>`;
    }).join("");
  }

  // ---------------------------------------------------------------- charts (inline SVG)
  function barChart(chart) {
    const series = (chart.series || []).filter((s) => s.points.some((p) => num(p.value) !== null));
    if (!series.length) return "";
    const periods = [...new Set(series.flatMap((s) => s.points.map((p) => p.period)))];
    const vals = series.flatMap((s) => s.points.map((p) => num(p.value)).filter((v) => v !== null));
    const max = Math.max(0, ...vals), min = Math.min(0, ...vals), span = max - min || 1;
    const W = 340, H = 190, top = 22, bottom = 34, plot = H - top - bottom;
    const groupW = (W - 20) / series.length, barW = Math.min(34, (groupW - 24) / periods.length);
    const y = (v) => top + ((max - v) / span) * plot;
    let bars = "";
    series.forEach((s, gi) => {
      const gx = 10 + gi * groupW + (groupW - barW * periods.length - 6 * (periods.length - 1)) / 2;
      periods.forEach((p, pi) => {
        const v = num((s.points.find((q) => q.period === p) || {}).value);
        if (v === null) return;
        const x = gx + pi * (barW + 6), y0 = y(Math.max(0, v)), h = Math.abs(y(v) - y(0));
        const label = chart.unit === "%" ? `${v.toFixed(1)}%` : v.toFixed(1);
        bars += `<rect class="ar-bar ar-bar--${pi === periods.length - 1 ? "cur" : "prior"}" x="${x}" y="${y0}" width="${barW}" height="${Math.max(1, h)}" rx="3"><title>${esc(s.label)} ${esc(p)}: ${esc(label)}</title></rect>
          <text class="ar-bar__val" x="${x + barW / 2}" y="${v >= 0 ? y0 - 5 : y0 + h + 12}" text-anchor="middle">${esc(label)}</text>`;
      });
      bars += `<text class="ar-bar__cat" x="${10 + gi * groupW + groupW / 2}" y="${H - 12}" text-anchor="middle">${esc(s.label)}</text>`;
    });
    const legend = periods.map((p, i) => `<span><i class="ar-dot ar-dot--${i === periods.length - 1 ? "cur" : "prior"}"></i>${esc(p)}</span>`).join("");
    return `<figure class="ar-chart"><svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Bar chart">
      <line class="ar-axis" x1="6" x2="${W - 6}" y1="${y(0)}" y2="${y(0)}"/>${bars}</svg>
      <figcaption class="ar-legend">${legend}<span class="ar-unit">${esc(chart.unit || "")}</span></figcaption></figure>`;
  }

  function gauge(chart) {
    const v = num(chart.value);
    if (v === null) return "";
    const max = chart.max || 100, R = 70, cx = 90, cy = 88;
    const pt = (x) => {
      const a = Math.PI * (1 - Math.min(Math.max(x, 0), max) / max);
      return [cx + R * Math.cos(a), cy - R * Math.sin(a)];
    };
    const arc = (a, b) => {
      const [x1, y1] = pt(a), [x2, y2] = pt(b);
      return `M ${x1} ${y1} A ${R} ${R} 0 0 1 ${x2} ${y2}`;
    };
    const [zx, zy] = chart.zone || [0, 0];
    const [nx, ny] = pt(v);
    const prior = num(chart.prior);
    const good = chart.lower_is_better ? v <= zy : v >= zx;
    const pm = prior !== null ? pt(prior) : null;
    return `<figure class="ar-chart ar-gauge"><svg viewBox="0 0 180 112" role="img" aria-label="${esc(chart.label)} gauge">
      <path class="ar-gauge__track" d="${arc(0, max)}"/>
      <path class="ar-gauge__zone" d="${arc(zx, Math.min(zy, max))}"/>
      <path class="ar-gauge__fill ar-gauge__fill--${good ? "good" : "watch"}" d="${arc(0, v)}"/>
      ${pm ? `<circle class="ar-gauge__prior" cx="${pm[0]}" cy="${pm[1]}" r="4"><title>Prior: ${prior.toFixed(2)}${esc(chart.unit)}</title></circle>` : ""}
      <line class="ar-gauge__needle" x1="${cx}" y1="${cy}" x2="${nx}" y2="${ny}"/><circle cx="${cx}" cy="${cy}" r="4" class="ar-gauge__hub"/>
      <text x="${cx - R}" y="${cy + 16}" class="ar-gauge__tick" text-anchor="middle">0</text>
      <text x="${cx + R}" y="${cy + 16}" class="ar-gauge__tick" text-anchor="middle">${max}${esc(chart.unit)}</text>
      </svg><figcaption><b class="ar-gauge__val ar-gauge__val--${good ? "good" : "watch"}">${v.toFixed(2)}${esc(chart.unit)}</b>
      <span class="ar-legend"><span><i class="ar-dot ar-dot--zone"></i>${chart.lower_is_better ? `below ${zy}${esc(chart.unit)}` : `${zx}${esc(chart.unit)}+`} comfortable</span>${pm ? `<span><i class="ar-dot ar-dot--prior"></i>prior ${prior.toFixed(2)}${esc(chart.unit)}</span>` : ""}</span></figcaption></figure>`;
  }

  function donut(parts) {
    const total = parts.reduce((a, p) => a + (p.value || 0), 0);
    if (!total) return "";
    const C = 2 * Math.PI * 42;
    let off = 0;
    const rings = parts.filter((p) => p.value).map((p) => {
      const len = (p.value / total) * C;
      const s = `<circle class="ar-donut__seg ar-donut__seg--${p.cls}" r="42" cx="60" cy="60" stroke-dasharray="${len} ${C - len}" stroke-dashoffset="${-off}"><title>${esc(p.label)}: ${p.value}</title></circle>`;
      off += len;
      return s;
    }).join("");
    const legend = parts.map((p) => `<li><i class="ar-dot ar-dot--${p.cls}"></i>${esc(p.label)} <b>${p.value || 0}</b></li>`).join("");
    return `<div class="ar-donut"><svg viewBox="0 0 120 120" role="img" aria-label="Claim status breakdown">
      <g transform="rotate(-90 60 60)">${rings}</g><text x="60" y="58" text-anchor="middle" class="ar-donut__n">${total}</text>
      <text x="60" y="74" text-anchor="middle" class="ar-donut__l">claims</text></svg><ul class="ar-donut__legend">${legend}</ul></div>`;
  }

  // ---------------------------------------------------------------- sections
  function render(view, host) {
    const ev = Object.fromEntries((view.evidence || []).map((e) => [e.id, e]));
    const h = view.header || {};
    const when = h.generated_at ? new Date(h.generated_at).toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" }) : "—";
    const dirArrow = (d) => (d === "up" ? "▲" : d === "down" ? "▼" : d === "flat" ? "●" : "");
    const id = `ar${++seq}`;

    const kpis = (view.kpis || []).map((k) => {
      if (k.metric === "TrustScore") {
        const pct = Math.max(0, Math.min(100, Number(k.current)));
        return `<article class="ar-kpi ar-kpi--trust"><span class="ar-kpi__label">Trust Score</span>
          <div class="ar-kpi__ring" style="--p:${pct}"><b>${esc(k.current)}</b></div>
          <span class="ar-kpi__foot">${esc(k.status || "")}</span></article>`;
      }
      return `<article class="ar-kpi ar-kpi--${esc(k.tone)}"><span class="ar-kpi__label">${esc(k.label)}</span>
        <b class="ar-kpi__val">${esc(k.current)}</b>
        ${k.change ? `<span class="ar-kpi__chg ar-kpi__chg--${esc(k.tone)}">${dirArrow(k.direction)} ${esc(k.change)}</span>` : `<span class="ar-kpi__chg">no prior year</span>`}
        <span class="ar-kpi__foot">${k.prior && k.prior !== "—" ? `${esc(h.prior_period)}: <b>${esc(k.prior)}</b>` : "&nbsp;"} ${badge(k.status)}</span></article>`;
    }).join("");

    const table = `<div class="ar-table-wrap"><table class="ar-table">
      <thead><tr><th>Metric</th><th>${esc(h.period)}</th>${h.prior_period ? `<th>${esc(h.prior_period)}</th><th>Change</th>` : ""}<th>Status</th><th>Evidence</th></tr></thead>
      <tbody>${(view.indicators || []).map((r) => `<tr>
        <th scope="row">${esc(r.label)}${r.derived ? ' <span class="ar-tag">derived</span>' : ""}</th>
        <td class="ar-n"><b>${esc(r.current)}</b></td>
        ${h.prior_period ? `<td class="ar-n">${esc(r.prior ?? "—")}</td><td class="ar-n ar-chg ar-chg--${esc(r.tone)}">${r.change ? `${dirArrow(r.direction)} ${esc(r.change)}` : "—"}</td>` : ""}
        <td>${badge(r.status) || '<span class="ar-muted">not a claim</span>'}</td><td class="ar-evcell">${evidenceChips(r.evidence, ev)}</td></tr>`).join("")}
      </tbody></table></div>`;

    const perf = (view.performance || []).map((p) => {
      const chart = p.chart?.type === "gauge" ? gauge(p.chart) : barChart(p.chart || {});
      return `<article class="ar-panel"><h4>${esc(p.title)}</h4>${chart}
        <ul class="ar-points">${p.text.map((t) => `<li>${rich(t)}</li>`).join("")}</ul></article>`;
    }).join("");

    const findings = (view.findings || []).length
      ? (view.findings || []).map((f) => `<article class="ar-finding ar-finding--${esc(f.tone)}">
          <header><h4>${esc(f.title)}</h4>${badge(f.status)}</header>
          <p class="ar-finding__what">${rich(f.what)}</p>
          <div class="ar-finding__nums">${(f.numbers || []).filter((n) => n.value && n.value !== "—").map((n) => `<span><small>${esc(n.label)}</small><b class="${n.tone ? `ar-chg--${esc(n.tone)}` : ""}">${esc(n.value)}</b></span>`).join("")}</div>
          ${f.why ? `<p class="ar-finding__why"><b>Why it matters:</b> ${esc(f.why)}</p>` : ""}
          <div class="ar-finding__ev">${evidenceChips(f.evidence, ev)}</div></article>`).join("")
      : `<p class="ar-muted">No movement crossed the finding thresholds (revenue or profit ±15%, margin ±2 pp, current ratio below 1.0x, leverage at or above 1.0x).</p>`;

    const v = view.verification || {}, c = v.counts || {}, ind = v.independent || {};
    const verification = `<div class="ar-verify">
      <div class="ar-verify__chart">${donut([
        { label: "Confirmed by annual-report PDF", value: c.pdf_confirmed, cls: "ok" },
        { label: "Same extracted data only", value: c.same_source_only, cls: "info" },
        { label: "Contradicted", value: c.contradicted, cls: "bad" },
        { label: "Unverifiable", value: c.unverifiable, cls: "warn" }])}</div>
      <div class="ar-verify__text">
        <p class="ar-verify__label">${badge(c.contradicted ? "Contradicted" : null)} <b>${esc(v.label || "")}</b></p>
        <p>${esc(v.headline || "")}.</p>
        <div class="ar-tiles">
          <span class="ar-tile ar-tile--ok"><b>${ind.verified ?? 0}</b> of ${ind.compared ?? 0} figures agree with independent sources</span>
          <span class="ar-tile ${ind.unexplained ? "ar-tile--bad" : ""}"><b>${ind.unexplained ?? 0}</b> unexplained mismatch(es)</span>
          <span class="ar-tile"><b>${ind.not_comparable ?? 0}</b> not comparable (basis / period / definition)</span>
          <span class="ar-tile"><b>${v.coverage_pct ?? "—"}%</b> evidence coverage</span>
        </div>
        ${v.calculation ? `<p class="ar-muted ar-mono">Trust Score = ${esc(v.calculation)}</p>` : ""}
      </div></div>
      ${(v.independent_mismatches || []).length ? `<h4 class="ar-sub">Differences from independent sources</h4><div class="ar-table-wrap"><table class="ar-table ar-table--compact"><thead><tr><th>Metric</th><th>Year</th><th>FinSight</th><th>Independent</th><th>Difference</th><th>Explanation</th></tr></thead><tbody>
        ${v.independent_mismatches.map((m) => `<tr><th scope="row">${esc(m.metric)}</th><td>${esc(m.period)}</td><td class="ar-n">${esc(m.finsight)}</td><td class="ar-n">${esc(m.independent)}</td><td class="ar-n ar-chg--bad">${esc(m.difference)}</td><td>${esc(m.reason)}</td></tr>`).join("")}</tbody></table></div>` : ""}
      ${(v.cross_source_differences || []).length ? `<h4 class="ar-sub">Cross-source differences (report data vs reference filing)</h4><div class="ar-table-wrap"><table class="ar-table ar-table--compact"><thead><tr><th>Metric</th><th>Year</th><th>Report</th><th>Reference</th><th>Difference</th></tr></thead><tbody>
        ${v.cross_source_differences.map((d) => `<tr><th scope="row">${esc(d.metric)}</th><td>${esc(d.period)}</td><td class="ar-n">${fmtRaw(d.report_value)}</td><td class="ar-n">${fmtRaw(d.reference_value)}</td><td class="ar-n">${fmtRaw(d.difference)}</td></tr>`).join("")}</tbody></table></div><p class="ar-muted">These may reflect restatements in the later filing.</p>` : ""}
      ${(v.restatements || []).length ? `<h4 class="ar-sub">Restatement warnings</h4><ul class="ar-list">${v.restatements.map((r) => `<li>${badge("Restated")} <b>${esc(r.metric)}</b> ${esc(r.period)} — ${esc(r.reason)}</li>`).join("")}</ul>` : ""}
      <details class="ar-more"><summary>All ${(v.claims || []).length} verified claims</summary><div class="ar-table-wrap"><table class="ar-table ar-table--compact"><thead><tr><th>Claim</th><th>Metric</th><th>Period</th><th>Claimed</th><th>Verified</th><th>Status</th><th>Evidence</th></tr></thead><tbody>
        ${(v.claims || []).map((r) => `<tr><td>${esc(r.claim_id)}</td><th scope="row">${esc(r.metric)}</th><td>${esc(r.period)}</td><td class="ar-n">${esc(r.claimed)}</td><td class="ar-n">${esc(r.verified)}</td><td>${badge(r.status)}<br><small class="ar-muted">${esc(r.mode || "")}</small></td><td class="ar-evcell">${evidenceChips(r.evidence, ev)}</td></tr>`).join("")}</tbody></table></div></details>`;

    const t = view.temporal || {};
    const temporal = t.available ? t.items.map((a) => `<article class="ar-cause">
        <header><h4>${esc(cap(a.metric))} <small>${esc(a.anomaly.years)}</small></h4>
          <span class="ar-badge ar-badge--warn">${esc(a.anomaly.classification || "")}</span>
          ${a.basis_differs ? `<span class="ar-badge ar-badge--muted">${esc(a.basis)} basis</span>` : ""}</header>
        <div class="ar-cause__grid">
          <section><h5>Detected anomaly</h5><p>${esc(cap(String(a.anomaly.direction || "").toLowerCase()))}: <b class="ar-num">${esc(a.anomaly.previous)}</b> → <b class="ar-num">${esc(a.anomaly.current)}</b>${a.anomaly.pct ? ` (<b class="ar-num">${esc(a.anomaly.pct)}</b>)` : ""}</p></section>
          <section><h5>Possible explanation</h5><p>${esc(a.explanation.reason || "No explanation recorded.")}</p>${a.explanation.unresolved ? `<p class="ar-muted">Unresolved: ${esc(a.explanation.unresolved)}</p>` : ""}</section>
          <section><h5>Research confidence</h5><p><b>${esc(cap(a.confidence || "not stated"))}</b> evidence · ${esc((a.explanation.classification || "").replace(/_/g, " ").toLowerCase())}</p>${a.impacts.length ? `<p class="ar-muted">${esc(a.impacts.join(", ").replace(/_/g, " ").toLowerCase())}</p>` : ""}</section>
        </div>
        <details class="ar-more"><summary>Supporting evidence and full research note</summary>
          ${a.evidence.length ? `<ul class="ar-list">${a.evidence.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>` : ""}
          <p>${esc(a.explanation.narrative || "")}</p>${a.explanation.limitations ? `<p class="ar-muted">Limitations: ${esc(a.explanation.limitations)}</p>` : ""}</details>
      </article>`).join("") : `<p class="ar-muted">${esc(t.note || "No temporal anomaly research exists for this report.")}</p>`;

    const m = view.methodology || {};
    host.innerHTML = `
    <div class="ar" id="${id}">
      <header class="ar-head">
        <div><h2>${esc(h.company)} <span class="ar-head__ticker">${esc(h.ticker)}</span></h2>
          <p>Financial analysis · ${esc(h.period)}${h.prior_period ? ` vs ${esc(h.prior_period)}` : ""}</p></div>
        <dl class="ar-head__meta"><div><dt>Basis</dt><dd>${esc(cap(h.basis || "—"))}</dd></div><div><dt>Currency</dt><dd>${esc(h.currency)}</dd></div>
          <div><dt>Generated</dt><dd>${esc(when)}</dd></div><div><dt>Writer</dt><dd title="${esc(h.generation_mode_note || "")}">${esc(h.generation_mode_label)}</dd></div></dl>
      </header>
      <section class="ar-kpis" aria-label="Key figures">${kpis}</section>
      <nav class="ar-toc" aria-label="Report sections">${[["sum", "Summary"], ["kfi", "Indicators"], ["perf", "Performance"], ["find", "Findings"], ["ver", "Verification"], ["temp", "Anomalies & causes"], ["lim", "Limitations"], ["evid", "Evidence"]].map(([a, l]) => `<a href="#${id}-${a}">${l}</a>`).join("")}</nav>

      <section class="ar-sec" id="${id}-sum"><h3>Executive summary</h3>
        <ul class="ar-summary">${(view.executive_summary || []).map((s) => `<li>${rich(s)}</li>`).join("")}</ul></section>
      <section class="ar-sec" id="${id}-kfi"><h3>Key financial indicators</h3>${table}
        <p class="ar-muted">Money changes are % of the prior year; margins in percentage points (pp); ratios in x. Green = favourable, red = unfavourable.</p></section>
      <section class="ar-sec" id="${id}-perf"><h3>Financial performance</h3><div class="ar-panels">${perf}</div></section>
      <section class="ar-sec" id="${id}-find"><h3>Important findings</h3><div class="ar-findings">${findings}</div></section>
      <section class="ar-sec" id="${id}-ver"><h3>Verification and trust</h3>${verification}</section>
      <section class="ar-sec" id="${id}-temp"><h3>Temporal anomalies and causes</h3>${temporal}
        ${t.available ? `<p class="ar-muted">From the Cause Identification research artefacts. Explanations are associations recorded by the research, not proven causes.</p>` : ""}</section>
      <section class="ar-sec" id="${id}-lim"><h3>Limitations and methodology</h3>
        <ul class="ar-list">${(view.limitations || []).map((l) => `<li>${esc(l)}</li>`).join("")}</ul>
        <details class="ar-more"><summary>Technical methodology</summary>
          <p>${esc(m.changes || "")}</p>${m.calculation ? `<p class="ar-mono">Trust Score = ${esc(m.calculation)}</p>` : ""}<p>${esc(m.trust || "")}</p>${m.generation ? `<p class="ar-muted">${esc(m.generation)}</p>` : ""}</details></section>
      <section class="ar-sec" id="${id}-evid"><h3>Evidence and references</h3>
        <details class="ar-more"><summary>${(view.evidence || []).length} evidence records (ID, metric, period, value, source, status)</summary>
        <div class="ar-table-wrap"><table class="ar-table ar-table--compact"><thead><tr><th>Evidence ID</th><th>Metric</th><th>Period</th><th>Value</th><th>Source</th><th>Status</th></tr></thead><tbody>
          ${(view.evidence || []).map((e) => `<tr><td><code>${esc(e.id)}</code></td><td>${esc(e.metric)}</td><td>${esc(e.period)}</td><td class="ar-n">${esc(e.value)}</td><td>${esc(e.source || "—")}${e.page ? ` p.${esc(e.page)}` : ""}${e.pdf_url ? ` <a href="${esc(e.pdf_url)}" target="_blank" rel="noopener">PDF</a>` : ""}</td><td>${badge(e.status)}</td></tr>`).join("")}
        </tbody></table></div></details></section>
      <p class="ar-foot">Generated from FinSight's verified evidence. Not an official filing and not investment advice. The original generated text is kept below for audit.</p>
    </div>`;
    // One evidence card open at a time.
    host.querySelectorAll(".ar-ev").forEach((d) => d.addEventListener("toggle", () => {
      if (d.open) host.querySelectorAll(".ar-ev[open]").forEach((o) => { if (o !== d) o.open = false; });
    }));
  }

  function cap(s) { s = String(s ?? ""); return s.charAt(0).toUpperCase() + s.slice(1); }
  function fmtRaw(x) {
    if (typeof x !== "number") return esc(x ?? "—");
    const a = Math.abs(x), s = x < 0 ? "-" : "";
    return a >= 1e9 ? `${s}PKR ${(a / 1e9).toFixed(2)}B` : a >= 1e6 ? `${s}PKR ${(a / 1e6).toFixed(1)}M` : `${s}PKR ${a.toLocaleString()}`;
  }

  let token = 0;
  async function renderAnalyst(data) {
    const host = document.getElementById("visual-report");
    if (!host) return;
    const co = data?.company || {};
    if (!co.ticker || !co.period) { if (previous) previous(data); return; }
    const mine = ++token;
    host.innerHTML = `<p class="message">Building the analyst report…</p>`;
    try {
      const r = await fetch(`/api/mid2/report-view?company=${encodeURIComponent(co.ticker)}&period=${encodeURIComponent(co.period)}`);
      const view = await r.json();
      if (mine !== token) return; // a newer company/period was selected meanwhile
      if (!r.ok || !view.available) throw new Error(view.error || `HTTP ${r.status}`);
      render(view, host);
    } catch (error) {
      if (mine !== token) return;
      console.warn("Analyst report unavailable, showing the visual report:", error);
      if (previous) previous(data);
    }
  }

  window.renderAnalystReport = render;
  window.renderVisualReport = renderAnalyst;
})();
