/**
 * API mode validation — invalid graphSource must be rejected (no silent Demo).
 * Run: npx tsx scripts/test-api-mode-validation.mjs
 */
import path from "path";
import { fileURLToPath } from "url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
process.chdir(root);

function assert(cond, msg) {
  if (!cond) throw new Error(`FAIL: ${msg}`);
}

const { POST: analyzePost } = await import("../src/app/api/analyze/route.ts");
const { POST: llmPost } = await import("../src/app/api/llm-context/route.ts");
const { GET: historyGet } = await import("../src/app/api/analysis-history/route.ts");

async function jsonReq(url, body) {
  return new Request(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

/* analyze — invalid graphSource → 400 */
{
  const res = await analyzePost(
    /** @type {any} */ (
      await (async () => {
        const { NextRequest } = await import("next/server");
        return new NextRequest("http://localhost/api/analyze", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ reportType: "10-K", role: "admin", graphSource: "DEMO" }),
        });
      })()
    )
  );
  assert(res.status === 400, `analyze invalid mode status ${res.status}`);
  const body = await res.json();
  assert(body.ok === false && /graphSource/i.test(body.error || ""), "analyze error mentions graphSource");
}

/* llm-context — invalid graphSource → 400 */
{
  const { NextRequest } = await import("next/server");
  const res = await llmPost(
    new NextRequest("http://localhost/api/llm-context", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ graphSource: "systems-limited" }),
    })
  );
  assert(res.status === 400, `llm invalid mode status ${res.status}`);
}

/* analysis-history — missing / invalid mode → 400 */
{
  const { NextRequest } = await import("next/server");
  const missing = await historyGet(
    new NextRequest("http://localhost/api/analysis-history?role=admin")
  );
  assert(missing.status === 400, "history missing graphSource");

  const bad = await historyGet(
    new NextRequest("http://localhost/api/analysis-history?role=admin&graphSource=DEMO")
  );
  assert(bad.status === 400, "history invalid graphSource");
}

console.log("OK test-api-mode-validation");
