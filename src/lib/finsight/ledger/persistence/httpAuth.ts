import type { NextRequest } from "next/server";
import { authenticateCompany } from "./store";

/** Extract company API token from Authorization: Bearer or X-Company-Token. */
export function extractCompanyToken(req: NextRequest): string | null {
  const header = req.headers.get("x-company-token");
  if (header?.trim()) return header.trim();
  const auth = req.headers.get("authorization");
  if (auth?.toLowerCase().startsWith("bearer ")) {
    return auth.slice(7).trim();
  }
  return null;
}

export async function requireCompany(req: NextRequest) {
  return authenticateCompany(extractCompanyToken(req));
}
