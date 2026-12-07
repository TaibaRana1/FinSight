/* FinSight visual report: turns the verified bundle into a plain-English, visual story. */
(() => {
  const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const f = (n, d = 1) => Number(n).toLocaleString("en-US", { minimumFractionDigits: d, maximumFractionDigits: d });
  const ICON = { Supported: "✔", Contradicted: "✖", Unverifiable: "?" };
  const calm = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  function countUp(el) {
    const end = parseFloat(el.dataset.count), d = +el.dataset.dec || 0;
    if (calm) return;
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
    if (!host || !data.snapshot) return;
    const S = data.snapshot, sum = data.summary || {}, co = data.company || {};
    const cur = (co.currency || "PKR").trim();
    const v = (m, p) => S[m]?.[p]?.v;
    const [P0, P1] = ["FY2024", "FY2025"];

    const chip = (m, p) => {
      const r = S[m]?.[p];
      if (!r) return "";
      const st = r.status || "Unverifiable";
      return `<span class="vr-chip vr-${st.toLowerCase()}" title="${esc(r.id)} · ${esc(r.src)}, page ${esc(r.page)}">${ICON[st] || "?"} ${st === "Supported" ? "Checked" : esc(st)} · p.${esc(r.page)}</span>`;
    };
    const delta = (a, b, upIsGood = true) => {
      const pct = ((b - a) / a) * 100, up = pct >= 0;
      return `<span class="vr-delta ${up === upIsGood ? "vr-delta--good" : "vr-delta--watch"}">${up ? "▲" : "▼"} ${f(Math.abs(pct))}%</span>`;
    };
    const bars = (m, unit) => {
      const a = v(m, P0), b = v(m, P1), mx = Math.max(a, b);
      return [[P0, a], [P1, b]].map(([p, x], i) => `
        <div class="vr-bar"><span class="vr-bar__yr">${p}</span>
          <div class="vr-bar__track"><i class="vr-bar__fill vr-bar__fill--${i}" style="--w:${(x / mx) * 100}%"></i></div>
          <b>${f(x)}${unit}</b></div>`).join("");
    };
    const split = (p) => {
      const g = v("GrossProfitMargin", p), n = v("NetProfitMargin", p);
      return `<div class="vr-split"><span class="vr-split__yr">${p}</span>
        <div class="vr-split__bar">
          <i class="vr-seg vr-seg--cost" style="--w:${100 - g}%"><b>${f(100 - g)}</b></i>
          <i class="vr-seg vr-seg--other" style="--w:${g - n}%"><b>${f(g - n)}</b></i>
          <i class="vr-seg vr-seg--keep" style="--w:${n}%"><b>${f(n)}</b></i>
        </div></div>`;
    };
    const meter = (m, max, zone, good, label, say) => {
      const a = v(m, P0), b = v(m, P1), [z0, z1] = zone;
      return `<article class="vr-card vr-meter">
        <h4>${label} ${good ? `<span class="vr-tag vr-tag--ok">${good}</span>` : ""}</h4>
        <div class="vr-meter__big">${f(b, 2)}<small>x</small> ${chip(m, P1)}</div>
        <div class="vr-meter__track">
          <i class="vr-meter__zone" style="left:${(z0 / max) * 100}%;width:${((z1 - z0) / max) * 100}%"></i>
          <i class="vr-meter__ghost" style="left:${(a / max) * 100}%" title="${P0}: ${f(a, 2)}x"></i>
          <i class="vr-meter__pin" style="left:${(b / max) * 100}%"></i>
        </div>
        <p class="vr-meter__legend"><span class="vr-dot vr-dot--pin"></span>${P1} <span class="vr-dot vr-dot--ghost"></span>${P0} (${f(a, 2)}x) <span class="vr-dot vr-dot--zone"></span>comfort zone</p>
        <p class="vr-say">${say}</p></article>`;
    };

    const rev0 = v("Revenue", P0), rev1 = v("Revenue", P1), ni0 = v("NetIncome", P0), ni1 = v("NetIncome", P1);
    const gm0 = v("GrossProfitMargin", P0), gm1 = v("GrossProfitMargin", P1), nm1 = v("NetProfitMargin", P1);
    const de0 = v("DebtToEquity", P0), de1 = v("DebtToEquity", P1), cr1 = v("CurrentRatio", P1);
    // Revenue growth may live in the metrics snapshot or only in the headline block.
    const revGrowth = v("RevenueGrowth", P1) ?? (data.headline || {}).RevenueGrowth;
    const pct = sum.trust_score ?? 0, bad = sum.contradicted || 0;
    const verdict = bad ? "Some numbers don't match the source" : sum.unverifiable ? "Mostly verified, a few need a look" : "Every number checked out";

    host.innerHTML = `
    <section class="vr-hero ${bad ? "vr-hero--warn" : ""}">
      <div class="vr-ring" style="--p:${pct}"><svg viewBox="0 0 120 120"><circle cx="60" cy="60" r="52" class="vr-ring__bg"/><circle cx="60" cy="60" r="52" class="vr-ring__fg"/></svg><span><b>${pct}</b>%<small>trust</small></span></div>
      <div class="vr-hero__txt">
        <h3>${esc(co.name || "The company")}: ${P1} in one minute</h3>
        <p class="vr-hero__verdict">${verdict}</p>
        <p>${sum.supported || 0} of ${sum.total_claims || 0} figures in this AI-written report were matched to the company's own annual report.</p>
        <div class="vr-pills"><span class="vr-pill vr-pill--ok">✔ ${sum.supported || 0} verified</span><span class="vr-pill ${bad ? "vr-pill--bad" : ""}">✖ ${bad} wrong</span><span class="vr-pill ${sum.unverifiable ? "vr-pill--warn" : ""}">? ${sum.unverifiable || 0} unclear</span></div>
      </div>
    </section>

    <h3 class="vr-h">How much did the company earn?</h3>
    <div class="vr-grid vr-grid--2">
      <article class="vr-card vr-card--sales"><h4>Sales (revenue)</h4>
        <div class="vr-big">${cur} <span data-count="${rev1}" data-dec="1">${f(rev1)}</span><small> billion</small></div>
        ${delta(rev0, rev1)} <span class="vr-sub">more than last year · ${chip("Revenue", P1)}</span>
        <div class="vr-bars">${bars("Revenue", "B")}</div></article>
      <article class="vr-card vr-card--profit"><h4>Profit (what's left at the end)</h4>
        <div class="vr-big">${cur} <span data-count="${ni1}" data-dec="1">${f(ni1)}</span><small> billion</small></div>
        ${delta(ni0, ni1)} <span class="vr-sub">more than last year · ${chip("NetIncome", P1)}</span>
        <div class="vr-bars">${bars("NetIncome", "B")}</div></article>
    </div>

    <h3 class="vr-h">Where does each ${cur} 100 of sales go?</h3>
    <article class="vr-card">
      ${split(P0)}${split(P1)}
      <p class="vr-legend"><span class="vr-dot vr-dot--cost"></span>Cost of doing the work <span class="vr-dot vr-dot--other"></span>Overheads, tax &amp; other <span class="vr-dot vr-dot--keep"></span>Kept as profit</p>
      <p class="vr-say">Out of every ${cur} 100 customers paid, the company now keeps <b>${cur} ${f(nm1, 2)}</b> as profit (up from ${cur} ${f(v("NetProfitMargin", P0), 2)}), and <b>${cur} ${f(gm1, 2)}</b> is left after the direct cost of delivering the work. ${chip("NetProfitMargin", P1)} ${chip("GrossProfitMargin", P1)}</p>
    </article>

    <h3 class="vr-h">Is the company financially safe?</h3>
    <div class="vr-grid vr-grid--2">
      ${meter("DebtToEquity", 2, [0, 1], de1 < 1 ? "Low debt" : "", "Debt vs. owners' money", `For every ${cur} 1 the owners put in, the company owes <b>${cur} ${f(de1, 2)}</b>. Under 1 means it relies more on its own money than on borrowing.`)}
      ${meter("CurrentRatio", 4, [1.5, 4], cr1 >= 1.5 ? "Comfortable" : "", "Cash cushion", `The company holds <b>${cur} ${f(cr1, 2)}</b> of quickly usable assets for every ${cur} 1 of bills due within a year.`)}
    </div>

    <h3 class="vr-h">What to remember</h3>
    <ul class="vr-take">
      <li><span>💰</span>Sales grew <b>${revGrowth == null ? "—" : `${f(revGrowth, 2)}%`}</b> to <b>${cur} ${f(rev1)}B</b>.</li>
      <li><span>📈</span>Profit rose from <b>${cur} ${f(ni0)}B</b> to <b>${cur} ${f(ni1)}B</b>, growing faster than sales.</li>
      <li><span>🧮</span>Gross margin improved by <b>${f(gm1 - gm0, 2)} points</b>, so the company is more efficient.</li>
      <li><span>🛡️</span>Debt is still low at <b>${f(de1, 2)}x</b>${de1 > de0 ? ", though slightly higher than " + f(de0, 2) + "x last year" : ""}.</li>
      <li><span>✅</span>Every figure is tagged with the report page it came from. Hover a green tag to see it.</li>
    </ul>

    <details class="vr-jargon"><summary>Jargon buster: what do these terms mean?</summary>
      <dl><dt>Margin</dt><dd>The share of each PKR of sales that is left after costs. Higher is better.</dd>
      <dt>Debt-to-equity</dt><dd>How much the company owes compared with what its owners have invested.</dd>
      <dt>Current ratio</dt><dd>Whether the company can pay its short-term bills. Above 1.5 is generally comfortable.</dd>
      <dt>Trust score</dt><dd>The percentage of numbers in the AI-written report that matched the official source.</dd></dl>
    </details>
    <p class="vr-foot">Auto-generated test report. Not an official filing and not investment advice. Comfort zones are common rules of thumb.</p>`;

    host.querySelectorAll("[data-count]").forEach(countUp);
  }

  window.renderVisualReport = render;
})();
