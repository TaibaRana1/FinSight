/**
 * Structured-pipeline demo dataset — FY2025 disbursement ledger for the fraud-detection demo.
 * 48 records; every "plantedTag" marks a pattern the engines are expected to surface.
 * The engines NEVER read plantedTag — it exists only so the UI can narrate the demo.
 */

import type { Transaction } from "../types";

export const TRANSACTIONS: Transaction[] = [
  // ---- baseline: normal operating payments (business hours, weekdays, organic amounts) ----
  { id: "TX-1001", date: "2025-01-14", vendorId: "V-1899", vendorName: "Cobalt Print Services", amount: 842.5, category: "Printing", department: "Marketing", approver: "j.manning", hourOfDay: 10, isWeekend: false },
  { id: "TX-1002", date: "2025-01-21", vendorId: "V-3045", vendorName: "Apex Facilities Co.", amount: 3150, category: "Facilities", department: "Operations", approver: "l.chen", hourOfDay: 11, isWeekend: false },
  { id: "TX-1003", date: "2025-02-04", vendorId: "V-2210", vendorName: "Brightline IT Support", amount: 2275, category: "IT Services", department: "IT", approver: "l.chen", hourOfDay: 9, isWeekend: false },
  { id: "TX-1004", date: "2025-02-11", vendorId: "V-1899", vendorName: "Cobalt Print Services", amount: 912.75, category: "Printing", department: "Marketing", approver: "j.manning", hourOfDay: 14, isWeekend: false },
  { id: "TX-1005", date: "2025-02-18", vendorId: "V-3045", vendorName: "Apex Facilities Co.", amount: 3480.4, category: "Facilities", department: "Operations", approver: "l.chen", hourOfDay: 10, isWeekend: false },
  { id: "TX-1006", date: "2025-03-03", vendorId: "V-2210", vendorName: "Brightline IT Support", amount: 1980, category: "IT Services", department: "IT", approver: "r.osei", hourOfDay: 15, isWeekend: false },
  { id: "TX-1007", date: "2025-03-17", vendorId: "V-3045", vendorName: "Apex Facilities Co.", amount: 2965.9, category: "Facilities", department: "Operations", approver: "l.chen", hourOfDay: 13, isWeekend: false },
  { id: "TX-1008", date: "2025-03-24", vendorId: "V-1899", vendorName: "Cobalt Print Services", amount: 1104.2, category: "Printing", department: "Marketing", approver: "j.manning", hourOfDay: 11, isWeekend: false },
  { id: "TX-1009", date: "2025-04-07", vendorId: "V-2210", vendorName: "Brightline IT Support", amount: 2530, category: "IT Services", department: "IT", approver: "l.chen", hourOfDay: 10, isWeekend: false },
  { id: "TX-1010", date: "2025-04-14", vendorId: "V-3045", vendorName: "Apex Facilities Co.", amount: 4110.75, category: "Facilities", department: "Operations", approver: "l.chen", hourOfDay: 9, isWeekend: false },
  { id: "TX-1011", date: "2025-04-28", vendorId: "V-1899", vendorName: "Cobalt Print Services", amount: 745, category: "Printing", department: "Marketing", approver: "j.manning", hourOfDay: 16, isWeekend: false },
  { id: "TX-1012", date: "2025-05-05", vendorId: "V-2210", vendorName: "Brightline IT Support", amount: 2115.6, category: "IT Services", department: "IT", approver: "r.osei", hourOfDay: 11, isWeekend: false },
  { id: "TX-1013", date: "2025-05-19", vendorId: "V-3045", vendorName: "Apex Facilities Co.", amount: 3870.25, category: "Facilities", department: "Operations", approver: "l.chen", hourOfDay: 10, isWeekend: false },
  { id: "TX-1014", date: "2025-06-02", vendorId: "V-1899", vendorName: "Cobalt Print Services", amount: 1290.8, category: "Printing", department: "Marketing", approver: "j.manning", hourOfDay: 14, isWeekend: false },
  { id: "TX-1015", date: "2025-06-16", vendorId: "V-2210", vendorName: "Brightline IT Support", amount: 2740, category: "IT Services", department: "IT", approver: "l.chen", hourOfDay: 9, isWeekend: false },
  { id: "TX-1016", date: "2025-06-23", vendorId: "V-3045", vendorName: "Apex Facilities Co.", amount: 3320.5, category: "Facilities", department: "Operations", approver: "l.chen", hourOfDay: 12, isWeekend: false },
  { id: "TX-1017", date: "2025-07-07", vendorId: "V-1899", vendorName: "Cobalt Print Services", amount: 867.35, category: "Printing", department: "Marketing", approver: "j.manning", hourOfDay: 10, isWeekend: false },
  { id: "TX-1018", date: "2025-07-21", vendorId: "V-2210", vendorName: "Brightline IT Support", amount: 1995, category: "IT Services", department: "IT", approver: "r.osei", hourOfDay: 15, isWeekend: false },
  { id: "TX-1019", date: "2025-08-04", vendorId: "V-3045", vendorName: "Apex Facilities Co.", amount: 3605.8, category: "Facilities", department: "Operations", approver: "l.chen", hourOfDay: 11, isWeekend: false },
  { id: "TX-1020", date: "2025-08-18", vendorId: "V-1899", vendorName: "Cobalt Print Services", amount: 930.6, category: "Printing", department: "Marketing", approver: "j.manning", hourOfDay: 13, isWeekend: false },
  { id: "TX-1021", date: "2025-09-01", vendorId: "V-2210", vendorName: "Brightline IT Support", amount: 2450.75, category: "IT Services", department: "IT", approver: "l.chen", hourOfDay: 10, isWeekend: false },
  { id: "TX-1022", date: "2025-09-15", vendorId: "V-3045", vendorName: "Apex Facilities Co.", amount: 3015.45, category: "Facilities", department: "Operations", approver: "l.chen", hourOfDay: 9, isWeekend: false },
  { id: "TX-1023", date: "2025-09-29", vendorId: "V-1899", vendorName: "Cobalt Print Services", amount: 1012.9, category: "Printing", department: "Marketing", approver: "j.manning", hourOfDay: 14, isWeekend: false },
  { id: "TX-1024", date: "2025-10-06", vendorId: "V-2210", vendorName: "Brightline IT Support", amount: 2180, category: "IT Services", department: "IT", approver: "r.osei", hourOfDay: 11, isWeekend: false },
  { id: "TX-1025", date: "2025-10-20", vendorId: "V-3045", vendorName: "Apex Facilities Co.", amount: 3990.2, category: "Facilities", department: "Operations", approver: "l.chen", hourOfDay: 10, isWeekend: false },
  { id: "TX-1026", date: "2025-11-03", vendorId: "V-1899", vendorName: "Cobalt Print Services", amount: 1145.5, category: "Printing", department: "Marketing", approver: "j.manning", hourOfDay: 12, isWeekend: false },
  { id: "TX-1027", date: "2025-11-17", vendorId: "V-2210", vendorName: "Brightline IT Support", amount: 2660.35, category: "IT Services", department: "IT", approver: "l.chen", hourOfDay: 9, isWeekend: false },
  { id: "TX-1028", date: "2025-12-01", vendorId: "V-3045", vendorName: "Apex Facilities Co.", amount: 4233.7, category: "Facilities", department: "Operations", approver: "l.chen", hourOfDay: 11, isWeekend: false },
  { id: "TX-1029", date: "2025-12-08", vendorId: "V-1899", vendorName: "Cobalt Print Services", amount: 977.2, category: "Printing", department: "Marketing", approver: "j.manning", hourOfDay: 15, isWeekend: false },
  { id: "TX-1030", date: "2025-12-15", vendorId: "V-2210", vendorName: "Brightline IT Support", amount: 1875.9, category: "IT Services", department: "IT", approver: "r.osei", hourOfDay: 10, isWeekend: false },

  // ---- planted pattern 1: invoice splitting just under the $10,000 procurement approval limit ----
  { id: "TX-1031", date: "2025-09-22", vendorId: "V-2078", vendorName: "Meridian Office Supply", amount: 9980, category: "Office Supplies", department: "Procurement", approver: "j.manning", hourOfDay: 17, isWeekend: false, plantedTag: "threshold_split" },
  { id: "TX-1032", date: "2025-09-24", vendorId: "V-2078", vendorName: "Meridian Office Supply", amount: 9950, category: "Office Supplies", department: "Procurement", approver: "j.manning", hourOfDay: 17, isWeekend: false, plantedTag: "threshold_split" },
  { id: "TX-1033", date: "2025-10-01", vendorId: "V-2078", vendorName: "Meridian Office Supply", amount: 9995, category: "Office Supplies", department: "Procurement", approver: "j.manning", hourOfDay: 18, isWeekend: false, plantedTag: "threshold_split" },
  { id: "TX-1034", date: "2025-10-06", vendorId: "V-2078", vendorName: "Meridian Office Supply", amount: 9960, category: "Office Supplies", department: "Procurement", approver: "j.manning", hourOfDay: 17, isWeekend: false, plantedTag: "threshold_split" },
  { id: "TX-1035", date: "2025-10-08", vendorId: "V-2078", vendorName: "Meridian Office Supply", amount: 9900, category: "Office Supplies", department: "Procurement", approver: "j.manning", hourOfDay: 16, isWeekend: false, plantedTag: "threshold_split" },

  // ---- planted pattern 2: duplicate payments (same vendor + amount, days apart) ----
  { id: "TX-1036", date: "2025-05-12", vendorId: "V-3112", vendorName: "Northgate Consulting LLC", amount: 18400, category: "Consulting", department: "Finance", approver: "e.klein", hourOfDay: 11, isWeekend: false, plantedTag: "duplicate_original" },
  { id: "TX-1037", date: "2025-05-15", vendorId: "V-3112", vendorName: "Northgate Consulting LLC", amount: 18400, category: "Consulting", department: "Finance", approver: "e.klein", hourOfDay: 15, isWeekend: false, plantedTag: "duplicate_repeat" },
  { id: "TX-1038", date: "2025-08-11", vendorId: "V-3045", vendorName: "Apex Facilities Co.", amount: 2875, category: "Facilities", department: "Operations", approver: "j.manning", hourOfDay: 10, isWeekend: false, plantedTag: "duplicate_original" },
  { id: "TX-1039", date: "2025-08-14", vendorId: "V-3045", vendorName: "Apex Facilities Co.", amount: 2875, category: "Facilities", department: "Operations", approver: "j.manning", hourOfDay: 16, isWeekend: false, plantedTag: "duplicate_repeat" },

  // ---- planted pattern 3: weekend / after-hours approvals by one approver ----
  { id: "TX-1040", date: "2025-06-07", vendorId: "V-3112", vendorName: "Northgate Consulting LLC", amount: 9500, category: "Consulting", department: "Finance", approver: "e.klein", hourOfDay: 22, isWeekend: true, plantedTag: "offhours_approval" },
  { id: "TX-1041", date: "2025-06-08", vendorId: "V-3112", vendorName: "Northgate Consulting LLC", amount: 12400, category: "Consulting", department: "Finance", approver: "e.klein", hourOfDay: 23, isWeekend: true, plantedTag: "offhours_approval" },
  { id: "TX-1042", date: "2025-07-12", vendorId: "V-3112", vendorName: "Northgate Consulting LLC", amount: 19800, category: "Consulting", department: "Finance", approver: "e.klein", hourOfDay: 21, isWeekend: true, plantedTag: "offhours_approval" },

  // ---- planted pattern 4: single large outlier + new-vendor escalation (Northgate ramp) ----
  { id: "TX-1043", date: "2025-04-26", vendorId: "V-3112", vendorName: "Northgate Consulting LLC", amount: 2480, category: "Consulting", department: "Finance", approver: "e.klein", hourOfDay: 10, isWeekend: false, plantedTag: "new_vendor_first" },
  { id: "TX-1044", date: "2025-11-22", vendorId: "V-3112", vendorName: "Northgate Consulting LLC", amount: 48750, category: "Consulting", department: "Finance", approver: "e.klein", hourOfDay: 20, isWeekend: false, plantedTag: "amount_outlier" },
];
