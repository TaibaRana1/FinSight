/* FinSight visual report: turns one company-year's verified bundle into a plain-English story.
 *
 * Every number and every direction word ("rose", "fell") comes from the bundle. Nothing is
 * company-specific. A figure that is unavailable is shown as unavailable, never as zero.
 * A single-year report (no comparative period) leaves out the year-over-year comparisons
 * instead of inventing them.
 */
(() => {
  const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const f = (n, d = 1) => Number(n).toLocaleString("en-US", { minimumFractionDigits: d, maximumFractionDigits: d });
  const has = (x) => typeof x === "number" && Number.isFinite(x);
  const ICON = { Supported: "✔", Contradicted: "✖", Unverifiable: "?" };
  const calm = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const NA = `<span class="vr-na">unavailable</span>`;

  function countUp(el) {
    const end = parseFloat(el.dataset.count), d = +el.dataset.dec || 0;
    if (calm || !Number.isFinite(end)) return;
    const t0 = performance.now();
    const tick = (t) => {
      const k = Math.min(1, (t - t0) / 900);
      el.textContent = f(end * (1 - Math.pow(1 - k, 3)), d);
      if (k < 1) requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
  }

  function render(data) {
    const host = document.getElementById("visual-report");
    if (!host) return;
    const F = data.figures || {}, S = data.snapshot || {}, sum = data.summary || {};
    const co = data.company || {}, trust = data.trust || {};
    const cur = (co.currency || "PKR").trim();
    const P1 = co.period, P0 = co.prior_period || null;
    if (!P1 || !F[P1]) {
      host.innerHTML = `<p class="message">No figures available for the visual report.</p>`;
      return;
    }
    const v = (m, p) => (p && F[p] && F[p][m] ? F[p][m].v : null);
    const prov = (m, p) => (p && F[p] && F[p][m] ? F[p][m].provenance : null);

    const chip = (m, p) => {
      const r = S[m]?.[p];
      if (r) {
        const st = r.status || "Unverifiable";
        return `<span class="vr-chip vr-${st.toLowerCase()}" title="${esc(r.id)} · ${esc(r.src)}, page ${esc(r.page)}">${ICON[st] || "?"} ${st === "Supported" ? "Checked" : esc(st)}${r.page ? ` · p.${esc(r.page)}` : ""}</span>`;
      }
      if (prov(m, p) === "derived") return `<span class="vr-chip vr-unverifiable" title="Computed from reported figures">≈ Derived</span>`;
      return "";
    };
    // Change between two figures, with the direction word computed from the data.
    const change = (a, b) => {
      if (!has(a) || !has(b) || a === 0) return null;
      const pct = ((b - a) / Math.abs(a)) * 100;
      return { pct, up: pct > 0, flat: Math.abs(pct) < 0.005 };
    };
    const delta = (a, b, upIsGood = true) => {
      const c = change(a, b);
      if (!c) return "";
      if (c.flat) return `<span class="vr-delta">● unchanged</span>`;
      return `<span class="vr-delta ${c.up === upIsGood ? "vr-delta--good" : "vr-delta--watch"}">${c.up ? "▲" : "▼"} ${f(Math.abs(c.pct))}%</span> <span class="vr-sub">${c.up ? "more" : "less"} than ${esc(P0)}</span>`;
    };
    const bars = (m, unit) => {
      const pts = [[P0, v(m, P0)], [P1, v(m, P1)]].filter(([p, x]) => p && has(x));
      if (!pts.length) return "";
      const mx = Math.max(...pts.map(([, x]) => Math.abs(x))) || 1;
      return pts.map(([p, x], i) => `
        <div class="vr-bar"><span class="vr-bar__yr">${esc(p)}</span>
          <div class="vr-bar__track"><i class="vr-bar__fill vr-bar__fill--${pts.length === 1 ? 1 : i}" style="--w:${(Math.abs(x) / mx) * 100}%"></i></div>
          <b>${f(x)}${unit}</b></div>`).join("");
    };
    const split = (p) => {
      const g = v("GrossProfitMargin", p), n = v("NetProfitMargin", p);
      if (!has(g) || !has(n)) return "";
      if (g < 0 || n < 0 || n > g || g > 100) {
        return `<div class="vr-split"><span class="vr-split__yr">${esc(p)}</span>
          <p class="vr-say">Gross margin ${f(g)}%, net margin ${f(n)}%${n < 0 ? " (a loss)" : ""}. Not shown as a split because the figures do not fit a simple cost / overheads / profit breakdown.</p></div>`;
      }
      return `<div class="vr-split"><span class="vr-split__yr">${esc(p)}</span>
        <div class="vr-split__bar">
          <i class="vr-seg vr-seg--cost" style="--w:${100 - g}%"><b>${f(100 - g)}</b></i>
          <i class="vr-seg vr-seg--other" style="--w:${g - n}%"><b>${f(g - n)}</b></i>
          <i class="vr-seg vr-seg--keep" style="--w:${n}%"><b>${f(n)}</b></i>
        </div></div>`;
    };
    const meter = (m, max, zone, goodLabel, isGood, label, say) => {
      const a = v(m, P0), b = v(m, P1), [z0, z1] = zone;
      if (!has(b)) {
        return `<article class="vr-card vr-meter"><h4>${label}</h4>
          <div class="vr-meter__big">${NA}</div>
          <p class="vr-say">Not computed: an input figure for ${esc(P1)} is missing from the source data.</p></article>`;
      }
      const pos = (x) => Math.max(0, Math.min(100, (x / max) * 100));
      return `<article class="vr-card vr-meter">
        <h4>${label} ${isGood(b) ? `<span class="vr-tag vr-tag--ok">${goodLabel}</span>` : ""}</h4>
        <div class="vr-meter__big">${f(b, 2)}<small>x</small> ${chip(m, P1)}</div>
        <div class="vr-meter__track">
          <i class="vr-meter__zone" style="left:${pos(z0)}%;width:${pos(z1) - pos(z0)}%"></i>
          ${has(a) ? `<i class="vr-meter__ghost" style="left:${pos(a)}%" title="${esc(P0)}: ${f(a, 2)}x"></i>` : ""}
          <i class="vr-meter__pin" style="left:${pos(b)}%"></i>
        </div>
        <p class="vr-meter__legend"><span class="vr-dot vr-dot--pin"></span>${esc(P1)} ${has(a) ? `<span class="vr-dot vr-dot--ghost"></span>${esc(P0)} (${f(a, 2)}x)` : ""} <span class="vr-dot vr-dot--zone"></span>comfort zone</p>
        <p class="vr-say">${say(b)}</p></article>`;
    };
    const money = (m, title) => {
      const a = v(m, P0), b = v(m, P1);
      if (!has(b)) {
        return `<article class="vr-card"><h4>${title}</h4><div class="vr-big">${NA}</div></article>`;
      }
      return `<article class="vr-card ${m === "Revenue" ? "vr-card--sales" : "vr-card--profit"}"><h4>${title}</h4>
        <div class="vr-big">${esc(cur)} <span data-count="${b}" data-dec="1">${f(b)}</span><small> billion</small></div>
        ${delta(a, b)} ${chip(m, P1)}
        <div class="vr-bars">${bars(m, "B")}</div></article>`;
    };

    const rev0 = v("Revenue", P0), rev1 = v("Revenue", P1), ni0 = v("NetIncome", P0), ni1 = v("NetIncome", P1);
    const gm0 = v("GrossProfitMargin", P0), gm1 = v("GrossProfitMargin", P1);
    const nm0 = v("NetProfitMargin", P0), nm1 = v("NetProfitMargin", P1);
    const de0 = v("DebtToEquity", P0), de1 = v("DebtToEquity", P1), cr1 = v("CurrentRatio", P1);
    const growth = v("RevenueGrowth", P1) ?? change(rev0, rev1)?.pct ?? null;

    // Only the report Trust Score is shown here; the claim support rate is a different measure,
    // so it is never used as a fallback. No score is shown as "—", never as 0%.
    const pct = trust.trust_score ?? null, bad = sum.contradicted || 0;
    const skipped = trust.checks_not_performed || [];
    const ind = trust.external_source || {};
    const dims = trust.dimensions?.primary_source || {};
    // The server's headline is built from the verification records; the fallback for older
    // bundles never claims more than the counts show.
    const verdict = trust.headline || (bad
      ? "Some claims are contradicted by the cited evidence"
      : sum.unverifiable ? "Some claims could not be confirmed"
        : (ind.mismatched_unexplained || 0) > 0 ? "Independent sources disagree on some figures"
          : (dims.same_source_only || trust.limited_independence_claims || 0) > 0
            ? "Some claims are supported only by the same extracted data, not the annual-report PDF"
            : skipped.length ? "No claim is contradicted, but some checks could not be run"
              : "No claim is contradicted by the cited evidence");

    // Take-aways: one sentence per fact that is actually available.
    const take = [];
    if (has(rev1)) {
      take.push(has(growth)
        ? `<li><span>💰</span>Sales ${growth >= 0 ? "grew" : "fell"} <b>${f(Math.abs(growth), 2)}%</b> to <b>${esc(cur)} ${f(rev1)}B</b> in ${esc(P1)}.</li>`
        : `<li><span>💰</span>Sales were <b>${esc(cur)} ${f(rev1)}B</b> in ${esc(P1)}${P0 ? "" : " (no comparative year in the source data)"}.</li>`);
    }
    if (has(ni1)) {
      const c = change(ni0, ni1);
      let line = `<li><span>📈</span>${ni1 < 0 ? "Net loss" : "Profit"} was <b>${esc(cur)} ${f(ni1)}B</b>`;
      if (c && !c.flat) {
        line += `, ${c.up ? "up" : "down"} from <b>${esc(cur)} ${f(ni0)}B</b>`;
        const g = change(rev0, rev1);
        if (g) line += c.pct > g.pct ? ", growing faster than sales" : ", growing slower than sales";
      }
      take.push(line + ".</li>");
    }
    if (has(gm1) && has(gm0)) {
      const d = gm1 - gm0;
      take.push(`<li><span>🧮</span>Gross margin ${Math.abs(d) < 0.005 ? "was unchanged" : `${d > 0 ? "improved" : "narrowed"} by <b>${f(Math.abs(d), 2)} points</b>`} (${f(gm0, 2)}% → ${f(gm1, 2)}%).</li>`);
    } else if (has(gm1)) {
      take.push(`<li><span>🧮</span>Gross margin was <b>${f(gm1, 2)}%</b>.</li>`);
    }
    if (has(de1)) {
      const level = de1 < 1 ? "low" : de1 < 2 ? "moderate" : "high";
      let line = `<li><span>🛡️</span>Debt is ${level} at <b>${f(de1, 2)}x</b>`;
      if (has(de0) && Math.abs(de1 - de0) >= 0.005) line += `, ${de1 > de0 ? "higher" : "lower"} than ${f(de0, 2)}x in ${esc(P0)}`;
      take.push(line + ".</li>");
    }
    take.push(`<li><span>✅</span>Each checked figure is tagged with the annual-report page it came from. Hover a tag to see it.</li>`);
    if (skipped.length) {
      take.push(`<li><span>⚠️</span>Not checked: ${skipped.map(esc).join("; ")}.</li>`);
    }

    const derivedNote = (data.header?.derived_fields || []).length
      ? `<p class="vr-say">Derived (not reported) inputs: ${data.header.derived_fields.map(esc).join(", ")}.</p>` : "";

    const kpiCell = (label, val, unit, priorVal, upIsGood = true) => {
      if (!has(val)) return "";
      const d = change(priorVal, val);
      let deltaHtml = "";
      if (d && !d.flat) {
        deltaHtml = `<span class="vr-kpi__delta ${d.up === upIsGood ? "vr-delta--good" : "vr-delta--watch"}">${d.up ? "▲" : "▼"} ${f(Math.abs(d.pct))}%</span>`;
      }
      const prefix = unit === "B" ? `${esc(cur)} ` : "";
      const decimals = unit === "x" ? 2 : 1;
      const suffix = unit === "B" ? "B" : (unit || "");
      return `<div class="vr-kpi"><span class="vr-kpi__label">${label}</span><b class="vr-kpi__val">${prefix}${f(val, decimals)}${suffix}</b>${deltaHtml}</div>`;
    };

    host.innerHTML = `
    <section class="vr-hero ${bad || (ind.mismatched_unexplained || 0) > 0 ? "vr-hero--warn" : ""}">
      <div class="vr-ring" style="--p:${pct ?? 0}"><svg viewBox="0 0 120 120"><circle cx="60" cy="60" r="52" class="vr-ring__bg"/><circle cx="60" cy="60" r="52" class="vr-ring__fg"/></svg><span><b>${pct ?? "—"}</b>${pct == null ? "" : "%"}<small>trust</small></span></div>
      <div class="vr-hero__txt">
        <h3>${esc(co.name || "The company")}: ${esc(P1)} in one minute</h3>
        <p class="vr-hero__verdict">${esc(verdict)}</p>
        <p>${dims.pdf_confirmed ?? trust.pdf_confirmed_claims ?? 0} of ${sum.total_claims || 0} claims in this generated report were confirmed by re-reading the company's own annual-report PDF${(dims.same_source_only ?? trust.limited_independence_claims ?? 0) ? `; ${dims.same_source_only ?? trust.limited_independence_claims} agree only with the same extracted data` : ""}.
          Trust also reflects evidence coverage (${trust.evidence_coverage_pct ?? "—"}% of required figures available), so missing data lowers it.</p>
        ${trust.calculation ? `<p class="vr-say">How the score is computed: ${esc(trust.calculation)}</p>` : ""}
        <p class="vr-say">${esc(trust.independence_label || "")}. Same-source checks confirm consistency with the cited annual report, not that the original figure is correct.</p>
        <p class="vr-say">${esc(data.report?.generation_mode_label || "")}</p>
        <div class="vr-pills"><span class="vr-pill vr-pill--ok">✔ ${sum.supported || 0} supported</span><span class="vr-pill ${bad ? "vr-pill--bad" : ""}">✖ ${bad} wrong</span><span class="vr-pill ${sum.unverifiable ? "vr-pill--warn" : ""}">? ${sum.unverifiable || 0} unclear</span></div>
      </div>
    </section>

    <div class="vr-kpi-strip">
      ${kpiCell("Revenue", rev1, "B", rev0, true)}
      ${kpiCell(has(ni1) && ni1 < 0 ? "Net loss" : "Net income", ni1, "B", ni0, true)}
      ${kpiCell("Gross margin", gm1, "%", gm0, true)}
      ${kpiCell("Net margin", nm1, "%", nm0, true)}
      ${kpiCell("Current ratio", cr1, "x", v("CurrentRatio", P0), true)}
      ${kpiCell("Debt / equity", de1, "x", de0, false)}
    </div>

    <h3 class="vr-h">How much did the company earn?</h3>
    <div class="vr-grid vr-grid--2">
      ${money("Revenue", "Sales (revenue)")}
      ${money("NetIncome", has(ni1) && ni1 < 0 ? "Net loss" : "Profit (what's left at the end)")}
    </div>

    ${has(gm1) && has(nm1) ? `
    <h3 class="vr-h">Where does each ${esc(cur)} 100 of sales go?</h3>
    <article class="vr-card">
      ${split(P0)}${split(P1)}
      <p class="vr-legend"><span class="vr-dot vr-dot--cost"></span>Cost of doing the work <span class="vr-dot vr-dot--other"></span>Overheads, finance, tax &amp; other <span class="vr-dot vr-dot--keep"></span>Kept as profit</p>
      <p class="vr-say">Out of every ${esc(cur)} 100 customers paid, the company ${nm1 >= 0 ? `kept <b>${esc(cur)} ${f(nm1, 2)}</b> as profit` : `lost <b>${esc(cur)} ${f(Math.abs(nm1), 2)}</b>`}${has(nm0) ? ` (${esc(P0)}: ${esc(cur)} ${f(nm0, 2)})` : ""}, and <b>${esc(cur)} ${f(gm1, 2)}</b> was left after the direct cost of sales. ${chip("NetProfitMargin", P1)} ${chip("GrossProfitMargin", P1)}</p>
    </article>` : ""}

    <h3 class="vr-h">Is the company financially safe?</h3>
    <div class="vr-grid vr-grid--2">
      ${meter("DebtToEquity", 3, [0, 1], "Low debt", (x) => x < 1, "Debt vs. owners' money",
        (x) => `For every ${esc(cur)} 1 the owners put in, the company owes <b>${esc(cur)} ${f(x, 2)}</b>. Under 1 means it relies more on its own money than on borrowing.`)}
      ${meter("CurrentRatio", 4, [1.5, 4], "Comfortable", (x) => x >= 1.5, "Cash cushion",
        (x) => `The company holds <b>${esc(cur)} ${f(x, 2)}</b> of quickly usable assets for every ${esc(cur)} 1 of bills due within a year.`)}
    </div>
    ${derivedNote}

    <h3 class="vr-h">Key findings</h3>
    <ul class="vr-take vr-findings">${take.join("")}</ul>

    <details class="vr-jargon"><summary>Jargon buster: what do these terms mean?</summary>
      <dl><dt>Margin</dt><dd>The share of each ${esc(cur)} of sales that is left after costs. Higher is better.</dd>
      <dt>Debt-to-equity</dt><dd>How much the company owes compared with what its owners have invested.</dd>
      <dt>Current ratio</dt><dd>Whether the company can pay its short-term bills. Above 1.5 is generally comfortable.</dd>
      <dt>Trust score</dt><dd>Claim support (share of report figures that matched the source) multiplied by evidence coverage (share of required figures available).</dd>
      <dt>Derived</dt><dd>A figure computed from reported ones (e.g. total liabilities = total assets − equity), labelled as such.</dd></dl>
    </details>
    <p class="vr-foot">Auto-generated report. Not an official filing and not investment advice. Comfort zones are common rules of thumb.</p>`;

    host.querySelectorAll("[data-count]").forEach(countUp);
  }

  window.renderVisualReport = render;
})();
