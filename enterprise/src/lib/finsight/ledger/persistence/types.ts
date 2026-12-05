import type { Transaction } from "../../types";

export type LedgerContentType = "csv" | "xlsx" | "json";

export type LedgerUploadMeta = {
  id: string;
  companyId: string;
  fileName: string;
  contentType: LedgerContentType;
  byteSize: number;
  rowCount: number;
  validCount: number;
  rejectedCount: number;
  createdAt: string;
  deletedAt: string | null;
};

export type LedgerUploadRecord = LedgerUploadMeta & {
  transactions: Transaction[];
};

export type CreateCompanyResult = {
  companyId: string;
  name: string;
  /** Shown once — store securely; server only keeps a hash. */
  apiToken: string;
};

export type PersistUploadInput = {
  companyId: string;
  fileName: string;
  contentType: LedgerContentType;
  byteSize: number;
  transactions: Transaction[];
  rejectedCount?: number;
};
