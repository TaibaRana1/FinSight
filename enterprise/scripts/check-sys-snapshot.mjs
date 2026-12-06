/**
 * Fail if enterprise SYS_DATA_META.independentReferenceGeneratedAt
 * drifts from Mid-2 reference JSON generated_at.
 *
 * Run: npm run test:sys-snapshot
 * Does not rewrite sys.ts — detects stale snapshot claims only.
 */
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "url";

const enterpriseRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const repoRoot = path.resolve(enterpriseRoot, "..");
const referencePath = path.join(
  repoRoot,
  "FinSight Final iteration",
  "data",
  "reference",
  "SYS_independent_reference.json"
);
const sysPath = path.join(enterpriseRoot, "src", "lib", "finsight", "data", "sys.ts");

function assert(cond, msg) {
  if (!cond) throw new Error(`FAIL: ${msg}`);
}

assert(fs.existsSync(referencePath), `missing Mid-2 reference: ${referencePath}`);
assert(fs.existsSync(sysPath), `missing sys.ts: ${sysPath}`);

const reference = JSON.parse(fs.readFileSync(referencePath, "utf8"));
const refGeneratedAt = reference.generated_at;
assert(typeof refGeneratedAt === "string" && refGeneratedAt.length > 0, "reference.generated_at missing");

const sysText = fs.readFileSync(sysPath, "utf8");
const metaMatch = sysText.match(
  /independentReferenceGeneratedAt:\s*"([^"]+)"/
);
assert(metaMatch, "SYS_DATA_META.independentReferenceGeneratedAt not found in sys.ts");
const snapGeneratedAt = metaMatch[1];

assert(
  snapGeneratedAt === refGeneratedAt,
  `Enterprise sys.ts snapshot is stale.\n` +
    `  Mid-2 reference generated_at: ${refGeneratedAt}\n` +
    `  sys.ts independentReferenceGeneratedAt: ${snapGeneratedAt}\n` +
    `  Regenerate/sync sys.ts from FinSight Final iteration/data before claiming live Mid-2 freshness.`
);

const headerMatch = sysText.match(/Static snapshot generated_at[^:]*:\s*([^\n]+)/);
if (headerMatch) {
  const headerStamp = headerMatch[1].trim();
  assert(
    headerStamp.includes(refGeneratedAt) || headerStamp === refGeneratedAt,
    `sys.ts header stamp (${headerStamp}) does not include reference generated_at`
  );
}

console.log(
  JSON.stringify(
    {
      ok: true,
      generated_at: refGeneratedAt,
      sourceTree: "FinSight Final iteration/data",
      note: "Enterprise Claims tab embeds a static Mid-2 snapshot; this check verifies the stamp matches Mid-2 reference JSON.",
    },
    null,
    2
  )
);
console.log("PASS sys snapshot freshness");
