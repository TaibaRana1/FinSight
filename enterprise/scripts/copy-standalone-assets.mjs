/**
 * Cross-platform copy of Next standalone runtime assets.
 * Replaces `cp -r` which is unavailable in Windows cmd.
 */
import fs from "fs";
import path from "path";
import { fileURLToPath } from "url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");

function copyRecursive(src, dest) {
  if (!fs.existsSync(src)) {
    throw new Error(`Missing source: ${src}`);
  }
  fs.mkdirSync(dest, { recursive: true });
  for (const entry of fs.readdirSync(src, { withFileTypes: true })) {
    const from = path.join(src, entry.name);
    const to = path.join(dest, entry.name);
    if (entry.isDirectory()) copyRecursive(from, to);
    else fs.copyFileSync(from, to);
  }
}

const staticSrc = path.join(root, ".next", "static");
const staticDest = path.join(root, ".next", "standalone", ".next", "static");
const publicSrc = path.join(root, "public");
const publicDest = path.join(root, ".next", "standalone", "public");

copyRecursive(staticSrc, staticDest);
if (fs.existsSync(publicSrc)) {
  copyRecursive(publicSrc, publicDest);
}

console.log("Standalone assets copied:", {
  static: staticDest,
  public: fs.existsSync(publicDest) ? publicDest : "(no public/)",
});
