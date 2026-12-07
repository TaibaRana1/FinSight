"""Demo corpus + reference data for the Fraud Detection module.

Ported verbatim from the Enterprise TypeScript data files (transactions.ts,
docs.ts, graph.ts, benchmarks.ts, sys.ts). Every planted pattern is a scenario
the engines are expected to surface; engines never read `plantedTag`.
"""
from __future__ import annotations

# --------------------------------------------------------------------------
# Regulation reference library (shared by agents / compliance / UI tooltips)
# --------------------------------------------------------------------------

REGULATIONS = {
    "sox302": {
        "code": "SOX §302",
        "body": "Sarbanes-Oxley Act",
        "description": "Officers must personally certify that financial reports do not contain material misstatements.",
    },
    "sox404": {
        "code": "SOX §404(a)-(b)",
        "body": "Sarbanes-Oxley Act",
        "description": "Management and auditors must assess internal controls over financial reporting (ICFR).",
    },
    "sox802": {
        "code": "SOX §802",
        "body": "Sarbanes-Oxley Act",
        "description": "Criminal penalties (up to 20 years) for destroying or altering records to impede an official proceeding.",
    },
    "sox906": {
        "code": "SOX §906",
        "body": "Sarbanes-Oxley Act",
        "description": "Corporate responsibility for reports: knowing false certification — up to $1M fine / 10 years; willful — up to $5M / 20 years.",
    },
    "sec10b5": {
        "code": "SEC Rule 10b-5",
        "body": "Securities and Exchange Commission",
        "description": "Prohibits fraudulent or misleading statements in connection with buying or selling securities.",
    },
    "sab101": {
        "code": "SEC SAB 101/104",
        "body": "Securities and Exchange Commission",
        "description": "Staff Accounting Bulletin revenue-recognition guidance — revenue must be realised or realizable and earned.",
    },
    "regsx": {
        "code": "SEC Reg S-X 17 CFR 210",
        "body": "Securities and Exchange Commission",
        "description": "Form and content of financial statements required in SEC filings.",
    },
    "gaap606": {
        "code": "GAAP ASC 606",
        "body": "FASB Accounting Standards Codification",
        "description": "Revenue from Contracts with Customers — five-step model; control must transfer before recognition.",
    },
    "gaap850": {
        "code": "GAAP ASC 850",
        "body": "FASB Accounting Standards Codification",
        "description": "Related-Party Disclosures — material related-party transactions must be disclosed.",
    },
    "gaap450": {
        "code": "GAAP ASC 450",
        "body": "FASB Accounting Standards Codification",
        "description": "Contingencies — losses that are probable and estimable must be accrued.",
    },
    "fincenSar": {
        "code": "FinCEN 31 CFR 1020.320",
        "body": "Financial Crimes Enforcement Network",
        "description": "Suspicious Activity Reports must be filed for suspected money movement above thresholds.",
    },
    "acfeBilling": {
        "code": "ACFE Fraud Tree — Billing Schemes",
        "body": "Association of Certified Fraud Examiners",
        "description": "Shell-company, invoice-splitting and duplicate-billing patterns used to divert company funds.",
    },
}

REG_DESCRIPTIONS = {
    "SOX §302": "Officers must personally certify that financial reports do not contain material misstatements.",
    "SOX §404(a)-(b)": "Management and external auditors must assess internal controls over financial reporting (ICFR).",
    "SOX §802": "Criminal penalties — up to 20 years — for destroying or altering records to impede an official proceeding.",
    "SOX §906": "Knowing false certification: up to $1M fine / 10 years. Willful: up to $5M / 20 years.",
    "SOX §404 / ASC 850-10": "Internal-controls assessment plus related-party disclosure duties.",
    "SOX §404 / FinCEN 31 CFR 1020.320": "Control failure coupled with suspicious money-movement reporting duties.",
    "SEC Rule 10b-5": "Prohibits fraudulent or misleading statements in connection with buying or selling securities.",
    "SEC SAB 101/104": "SEC staff guidance: revenue must be realised or realizable and EARNED before it is booked.",
    "SEC Reg S-X 17 CFR 210": "Form and content rules for financial statements in SEC filings.",
    "SEC SAB 101 / GAAP ASC 606-10-55": "Revenue can only be booked when control of the goods truly transfers to the customer.",
    "GAAP ASC 606": "Revenue from Contracts with Customers — the five-step model.",
    "GAAP ASC 850": "Related-Party Disclosures — material insider-linked transactions must be disclosed.",
    "GAAP ASC 450": "Losses that are probable and estimable must be accrued.",
    "FinCEN 31 CFR 1020.320": "Suspicious Activity Reports must be filed for suspected money movement.",
    "ACFE Fraud Tree — Billing Schemes": "Taxonomy of billing fraud: shell companies, invoice splitting, duplicate billing.",
    "18 U.S.C. §1519": "Federal obstruction statute criminalising record destruction (amended by SOX §802).",
    "SOX §404": "Management and auditors must assess internal controls over financial reporting (ICFR).",
    "SOX §404 — procurement controls": "An invoice with no purchase-order reference cannot be three-way matched.",
    "SOX §404 / ACFE fraud tree": "Control assessment plus the billing-scheme taxonomy.",
    "GAAP ASC 450 / SOX §404": "Contingencies accrual duty plus internal-controls assessment.",
    "FinCEN 31 CFR 1020.320 / SOX §404": "Suspicious-activity reporting plus internal-controls assessment.",
    "SOX §802 / 18 U.S.C. §1519": "Federal record-destruction penalties (SOX §802).",
    "SEC SAB 101 / GAAP ASC 606-10-55": "Bill-and-hold revenue recognition criteria.",
    "GAAP ASC 850 / SEC Reg S-K Item 404": "Related-party disclosure duties.",
    "ACFE fraud tree — billing schemes": "Shell companies, invoice splitting, duplicate billing.",
    "SOX §404 — vendor concentration monitoring": "Vendor concentration monitoring under ICFR.",
}

# --------------------------------------------------------------------------
# Structured-pipeline demo dataset — FY2025 disbursement ledger (48 records)
# --------------------------------------------------------------------------

def _tx(i, d, vid, vname, amt, cat, dept, appr, hr, wknd, tag=None):
    row = {
        "id": i, "date": d, "vendorId": vid, "vendorName": vname,
        "amount": amt, "category": cat, "department": dept,
        "approver": appr, "hourOfDay": hr, "isWeekend": wknd,
    }
    if tag:
        row["plantedTag"] = tag
    return row

TRANSACTIONS = [
    # baseline: normal operating payments (business hours, weekdays, organic amounts)
    _tx("TX-1001", "2025-01-14", "V-1899", "Cobalt Print Services", 842.50, "Printing", "Marketing", "j.manning", 10, False),
    _tx("TX-1002", "2025-01-21", "V-3045", "Apex Facilities Co.", 3150, "Facilities", "Operations", "l.chen", 11, False),
    _tx("TX-1003", "2025-02-04", "V-2210", "Brightline IT Support", 2275, "IT Services", "IT", "l.chen", 9, False),
    _tx("TX-1004", "2025-02-11", "V-1899", "Cobalt Print Services", 912.75, "Printing", "Marketing", "j.manning", 14, False),
    _tx("TX-1005", "2025-02-18", "V-3045", "Apex Facilities Co.", 3480.40, "Facilities", "Operations", "l.chen", 10, False),
    _tx("TX-1006", "2025-03-03", "V-2210", "Brightline IT Support", 1980, "IT Services", "IT", "r.osei", 15, False),
    _tx("TX-1007", "2025-03-17", "V-3045", "Apex Facilities Co.", 2965.90, "Facilities", "Operations", "l.chen", 13, False),
    _tx("TX-1008", "2025-03-24", "V-1899", "Cobalt Print Services", 1104.20, "Printing", "Marketing", "j.manning", 11, False),
    _tx("TX-1009", "2025-04-07", "V-2210", "Brightline IT Support", 2530, "IT Services", "IT", "l.chen", 10, False),
    _tx("TX-1010", "2025-04-14", "V-3045", "Apex Facilities Co.", 4110.75, "Facilities", "Operations", "l.chen", 9, False),
    _tx("TX-1011", "2025-04-28", "V-1899", "Cobalt Print Services", 745, "Printing", "Marketing", "j.manning", 16, False),
    _tx("TX-1012", "2025-05-05", "V-2210", "Brightline IT Support", 2115.60, "IT Services", "IT", "r.osei", 11, False),
    _tx("TX-1013", "2025-05-19", "V-3045", "Apex Facilities Co.", 3870.25, "Facilities", "Operations", "l.chen", 10, False),
    _tx("TX-1014", "2025-06-02", "V-1899", "Cobalt Print Services", 1290.80, "Printing", "Marketing", "j.manning", 14, False),
    _tx("TX-1015", "2025-06-16", "V-2210", "Brightline IT Support", 2740, "IT Services", "IT", "l.chen", 9, False),
    _tx("TX-1016", "2025-06-23", "V-3045", "Apex Facilities Co.", 3320.50, "Facilities", "Operations", "l.chen", 12, False),
    _tx("TX-1017", "2025-07-07", "V-1899", "Cobalt Print Services", 867.35, "Printing", "Marketing", "j.manning", 10, False),
    _tx("TX-1018", "2025-07-21", "V-2210", "Brightline IT Support", 1995, "IT Services", "IT", "r.osei", 15, False),
    _tx("TX-1019", "2025-08-04", "V-3045", "Apex Facilities Co.", 3605.80, "Facilities", "Operations", "l.chen", 11, False),
    _tx("TX-1020", "2025-08-18", "V-1899", "Cobalt Print Services", 930.60, "Printing", "Marketing", "j.manning", 13, False),
    _tx("TX-1021", "2025-09-01", "V-2210", "Brightline IT Support", 2450.75, "IT Services", "IT", "l.chen", 10, False),
    _tx("TX-1022", "2025-09-15", "V-3045", "Apex Facilities Co.", 3015.45, "Facilities", "Operations", "l.chen", 9, False),
    _tx("TX-1023", "2025-09-29", "V-1899", "Cobalt Print Services", 1012.90, "Printing", "Marketing", "j.manning", 14, False),
    _tx("TX-1024", "2025-10-06", "V-2210", "Brightline IT Support", 2180, "IT Services", "IT", "r.osei", 11, False),
    _tx("TX-1025", "2025-10-20", "V-3045", "Apex Facilities Co.", 3990.20, "Facilities", "Operations", "l.chen", 10, False),
    _tx("TX-1026", "2025-11-03", "V-1899", "Cobalt Print Services", 1145.50, "Printing", "Marketing", "j.manning", 12, False),
    _tx("TX-1027", "2025-11-17", "V-2210", "Brightline IT Support", 2660.35, "IT Services", "IT", "l.chen", 9, False),
    _tx("TX-1028", "2025-12-01", "V-3045", "Apex Facilities Co.", 4233.70, "Facilities", "Operations", "l.chen", 11, False),
    _tx("TX-1029", "2025-12-08", "V-1899", "Cobalt Print Services", 977.20, "Printing", "Marketing", "j.manning", 15, False),
    _tx("TX-1030", "2025-12-15", "V-2210", "Brightline IT Support", 1875.90, "IT Services", "IT", "r.osei", 10, False),
    # planted pattern 1: invoice splitting just under the $10,000 procurement approval limit
    _tx("TX-1031", "2025-09-22", "V-2078", "Meridian Office Supply", 9980, "Office Supplies", "Procurement", "j.manning", 17, False, "threshold_split"),
    _tx("TX-1032", "2025-09-24", "V-2078", "Meridian Office Supply", 9950, "Office Supplies", "Procurement", "j.manning", 17, False, "threshold_split"),
    _tx("TX-1033", "2025-10-01", "V-2078", "Meridian Office Supply", 9995, "Office Supplies", "Procurement", "j.manning", 18, False, "threshold_split"),
    _tx("TX-1034", "2025-10-06", "V-2078", "Meridian Office Supply", 9960, "Office Supplies", "Procurement", "j.manning", 17, False, "threshold_split"),
    _tx("TX-1035", "2025-10-08", "V-2078", "Meridian Office Supply", 9900, "Office Supplies", "Procurement", "j.manning", 16, False, "threshold_split"),
    # planted pattern 2: duplicate payments (same vendor + amount, days apart)
    _tx("TX-1036", "2025-05-12", "V-3112", "Northgate Consulting LLC", 18400, "Consulting", "Finance", "e.klein", 11, False, "duplicate_original"),
    _tx("TX-1037", "2025-05-15", "V-3112", "Northgate Consulting LLC", 18400, "Consulting", "Finance", "e.klein", 15, False, "duplicate_repeat"),
    _tx("TX-1038", "2025-08-11", "V-3045", "Apex Facilities Co.", 2875, "Facilities", "Operations", "j.manning", 10, False, "duplicate_original"),
    _tx("TX-1039", "2025-08-14", "V-3045", "Apex Facilities Co.", 2875, "Facilities", "Operations", "j.manning", 16, False, "duplicate_repeat"),
    # planted pattern 3: weekend / after-hours approvals by one approver
    _tx("TX-1040", "2025-06-07", "V-3112", "Northgate Consulting LLC", 9500, "Consulting", "Finance", "e.klein", 22, True, "offhours_approval"),
    _tx("TX-1041", "2025-06-08", "V-3112", "Northgate Consulting LLC", 12400, "Consulting", "Finance", "e.klein", 23, True, "offhours_approval"),
    _tx("TX-1042", "2025-07-12", "V-3112", "Northgate Consulting LLC", 19800, "Consulting", "Finance", "e.klein", 21, True, "offhours_approval"),
    # planted pattern 4: single large outlier + new-vendor escalation (Northgate ramp)
    _tx("TX-1043", "2025-04-26", "V-3112", "Northgate Consulting LLC", 2480, "Consulting", "Finance", "e.klein", 10, False, "new_vendor_first"),
    _tx("TX-1044", "2025-11-22", "V-3112", "Northgate Consulting LLC", 48750, "Consulting", "Finance", "e.klein", 20, False, "amount_outlier"),
]

# --------------------------------------------------------------------------
# Unstructured-pipeline demo corpus (10 documents)
# --------------------------------------------------------------------------

DOCS = [
    {
        "id": "DOC-001", "kind": "invoice",
        "title": "Invoice INV-4412 — Northgate Consulting LLC",
        "from": "Northgate Consulting LLC (V-3112)",
        "to": "Demo Corp — Accounts Payable",
        "date": "2025-10-02", "amount": 24000,
        "body": "INVOICE INV-4412\nBill To: Demo Corp, 1200 Corporate Ave.\nVendor: Northgate Consulting LLC (new vendor, onboarded Apr 2025)\nServices rendered: Ongoing strategic advisory support as discussed with management (deliverables TBD).\nAmount due: $24,000.00 (flat fee).\nTerms: Net 15. Payment by wire to the account on file (updated last month).\nNote: No purchase order referenced. Pricing to be finalized in a follow-up amendment.",
        "plantedTag": "vague_terms+round_billing+missing_po+bank_redirect",
    },
    {
        "id": "DOC-002", "kind": "invoice",
        "title": "Invoice INV-4417 — Apex Facilities Co. (re-issue)",
        "from": "Apex Facilities Co. (V-3045)",
        "to": "Demo Corp — Accounts Payable",
        "date": "2025-08-13", "amount": 2875,
        "body": "INVOICE INV-4417 (RE-ISSUED)\nOriginal invoice INV-4411 dated 2025-08-11 for $2,875.00.\nReason for re-issue: system error on our side.\nAmount due: $2,875.00\nPlease process both invoices at your earliest convenience — original and re-issue.",
        "plantedTag": "duplicate_billing",
    },
    {
        "id": "DOC-003", "kind": "email",
        "title": "URGENT: Verified bank details change — Northgate",
        "from": "accounts@northgate-consulting-llc.com (lookalike domain)",
        "to": "e.klein@sys-corp.com",
        "date": "2025-11-20", "amount": None,
        "body": "Evelyn,\nURGENT — please process today before 4pm.\nDue to a banking transition our wire instructions have changed. Kindly update the vendor master record and route the November payment to our new account at First Metro Bank, ACC-7781.\nAs discussed on the call, use the standard process. Do not call the old number on file — it is temporarily down for maintenance.\nConfirm receipt of this email today.\n— Accounts Team, Northgate Consulting LLC",
        "plantedTag": "bec_redirect+urgency+verification_bypass",
    },
    {
        "id": "DOC-004", "kind": "email",
        "title": "RE: audit week logistics",
        "from": "e.klein@sys-corp.com",
        "to": "j.manning@sys-corp.com",
        "date": "2025-12-02", "amount": None,
        "body": "Jamie,\nAhead of audit week please tidy up the shared folder. Specifically, delete the earlier email chain about the May Northgate payments — the duplicates were resolved verbally and the trail will only confuse the auditors.\nAlso move the September Meridian requests to your personal archive for now.\nWe want a clean folder for the 10-K binder.\n— Evelyn",
        "plantedTag": "document_purge_request",
    },
    {
        "id": "DOC-005", "kind": "email",
        "title": "FY25 Q4 revenue cut-off — Dec shipment",
        "from": "l.chen@sys-corp.com (Controller)",
        "to": "r.osei@sys-corp.com; j.manning@sys-corp.com",
        "date": "2025-12-29", "amount": None,
        "body": "Team,\nTo lock the Q4 number we booked the December enterprise shipment as December revenue. The hardware is held in our warehouse (bill-and-hold) because the customer dock is being repaired.\nCustomer sign-off on the holding arrangement has not come back yet — approval form to follow in January, but the shipment terms were agreed verbally.\nPlease keep this between the team until the form lands.",
        "plantedTag": "bill_and_hold+revenue_timing",
    },
    {
        "id": "DOC-006", "kind": "contract",
        "title": "Master Services Agreement — §4 Acceptance (excerpt)",
        "from": "Northgate Consulting LLC (V-3112)",
        "to": "Demo Corp — Legal",
        "date": "2025-04-15", "amount": None,
        "body": "4.1 Acceptance. Deliverables shall be deemed accepted upon delivery unless the Customer raises a dispute within 2 business days.\n4.2 Scope. Advisor shall provide ongoing advisory services as reasonably requested by management from time to time.\n4.3 Fees. Monthly flat fees as invoiced; specific pricing to be finalized by the parties.\n4.4 Termination. Not expressly addressed in this agreement.",
        "plantedTag": "vague_acceptance+open_pricing",
    },
    {
        "id": "DOC-007", "kind": "disclosure",
        "title": "FY2025 Notes draft — Related-party note (excerpt)",
        "from": "Financial Reporting — Demo Corp",
        "to": "External auditors (draft)",
        "date": "2025-12-18", "amount": None,
        "body": "Note 11 — Related Party Transactions (DRAFT)\nThe Company performs an annual review of vendor relationships for related-party identification. Management confirms that no directors or officers of the Company hold interests in any supplier of the Company.\nNote: Northgate Consulting LLC was onboarded in April 2025 as a consulting vendor. Management representation was verbal; a completed vendor questionnaire is not on file.",
        "plantedTag": "missing_related_party_evidence",
    },
    {
        "id": "DOC-008", "kind": "memo",
        "title": "Internal memo — procurement routing",
        "from": "e.klein@sys-corp.com",
        "to": "j.manning@sys-corp.com",
        "date": "2025-09-19", "amount": None,
        "body": "Jamie,\nFor the Meridian supply refresh: route it as five separate supply orders, each a bit under the $10,000 mark so they stay below the procurement committee threshold. Paying one consolidated order would trigger committee review and a four-week delay, which we cannot afford before the quarter closes.\nUse the standing office-supplies category. No need for three quotes this time —Meridian will handle the paperwork side.",
        "plantedTag": "threshold_structuring_instructed",
    },
    {
        "id": "DOC-009", "kind": "invoice",
        "title": "Invoice INV-4430 — Brightline IT Support",
        "from": "Brightline IT Support (V-2210)",
        "to": "Demo Corp — Accounts Payable",
        "date": "2025-11-05", "amount": 2660.35,
        "body": "INVOICE INV-4430\nPO reference: PO-2025-1147 (matched 3-way)\nService period: Nov 2025 managed IT support\nAmount due: $2,660.35\nSupporting detail: engineer-days log attached; timesheet totals reconciled to the contract rate card.\nTerms: Net 30.",
        "plantedTag": "clean_control_sample",
    },
    {
        "id": "DOC-010", "kind": "email",
        "title": "Payment confirmation — Brightline",
        "from": "ap@sys-corp.com",
        "to": "Brightline IT Support",
        "date": "2025-11-12", "amount": None,
        "body": "Payment confirmation: Invoice INV-4430 for $2,660.35 settled via ACH on 2025-11-12. Three-way match complete (PO-2025-1147, receiving report RR-8804). No exceptions noted.",
        "plantedTag": "clean_control_sample",
    },
]

# --------------------------------------------------------------------------
# Entity-relationship graph (14 nodes, 17 edges)
# --------------------------------------------------------------------------

GRAPH_NODES = [
    {"id": "SYS", "label": "Demo Corp", "type": "company", "detail": "Customer entity — payer of all disbursements"},
    {"id": "EMP-KLEIN", "label": "E. Klein (AP Director)", "type": "employee", "detail": "Approves Finance payments; sole approver on Northgate"},
    {"id": "EMP-MANNING", "label": "J. Manning (AP Clerk)", "type": "employee", "detail": "Approves Marketing / Procurement payments"},
    {"id": "EMP-OSEI", "label": "R. Osei (Procurement)", "type": "employee", "detail": "Secondary approver, IT category"},
    {"id": "EMP-CHEN", "label": "L. Chen (Controller)", "type": "employee", "detail": "Approves Facilities; owns Q4 revenue cut-off"},
    {"id": "V-2078", "label": "Meridian Office Supply", "type": "vendor", "detail": "Onboarded 2019; 5 threshold-level payments Sep–Oct 2025"},
    {"id": "V-3112", "label": "Northgate Consulting LLC", "type": "vendor", "detail": "Onboarded Apr 2025; consulting; rapid amount escalation"},
    {"id": "V-3045", "label": "Apex Facilities Co.", "type": "vendor", "detail": "Facilities vendor since 2021"},
    {"id": "V-2210", "label": "Brightline IT Support", "type": "vendor", "detail": "IT vendor; clean 3-way match history"},
    {"id": "V-1899", "label": "Cobalt Print Services", "type": "vendor", "detail": "Printing vendor since 2020"},
    {"id": "ACC-7781", "label": "First Metro •••7781", "type": "account", "detail": "Bank account of record for BOTH Meridian and Northgate"},
    {"id": "ACC-5520", "label": "Union Bank •••5520", "type": "account", "detail": "Apex Facilities operating account"},
    {"id": "ACC-9930", "label": "Harbor Bank •••9930", "type": "account", "detail": "Brightline IT operating account"},
    {"id": "ACC-3121", "label": "City Bank •••3121", "type": "account", "detail": "Cobalt Print operating account"},
]

def _e(i, s, t, kind, w=None, detail=""):
    row = {"id": i, "source": s, "target": t, "kind": kind, "detail": detail}
    if w is not None:
        row["weight"] = w
    return row

GRAPH_EDGES = [
    _e("E-P1", "SYS", "V-2078", "payment", 7, "7 payments FY2025 (5 just under $10,000)"),
    _e("E-P2", "SYS", "V-3112", "payment", 8, "8 payments FY2025 incl. $48,750 outlier"),
    _e("E-P3", "SYS", "V-3045", "payment", 12, "12 payments FY2025 incl. 1 duplicate pair"),
    _e("E-P4", "SYS", "V-2210", "payment", 10, "10 payments FY2025, all 3-way matched"),
    _e("E-P5", "SYS", "V-1899", "payment", 11, "11 payments FY2025, routine"),
    _e("E-A1", "V-2078", "ACC-7781", "payment", 1, "Vendor bank account of record"),
    _e("E-A2", "V-3112", "ACC-7781", "payment", 1, "Vendor bank account of record"),
    _e("E-A3", "V-3045", "ACC-5520", "payment", 1, "Vendor bank account of record"),
    _e("E-A4", "V-2210", "ACC-9930", "payment", 1, "Vendor bank account of record"),
    _e("E-A5", "V-1899", "ACC-3121", "payment", 1, "Vendor bank account of record"),
    _e("E-AP1", "EMP-KLEIN", "V-3112", "approval", 8, "Sole approver for every Northgate payment"),
    _e("E-AP2", "EMP-MANNING", "V-2078", "approval", 7, "Sole approver for all five Meridian splits"),
    _e("E-AP3", "EMP-MANNING", "V-1899", "approval", 11, "Routine printing approvals"),
    _e("E-AP4", "EMP-OSEI", "V-2210", "approval", 5, "IT approvals (secondary)"),
    _e("E-AP5", "EMP-CHEN", "V-3045", "approval", 12, "Facilities approvals"),
    _e("E-S1", "V-2078", "V-3112", "shared_account", None, "Both deposit into ACC-7781 — commonly-controlled entity indicator"),
    _e("E-R1", "EMP-KLEIN", "V-3112", "related_party", None, "AP Director's spouse is listed as Northgate's managing member (vendor registry)"),
    _e("E-C1", "V-2078", "V-3045", "payment", 1, "Meridian paid Apex for 'subcontracted fulfillment'"),
    _e("E-C2", "V-3045", "V-3112", "payment", 1, "Apex paid Northgate for 'referral services'"),
    _e("E-C3", "V-3112", "V-2078", "payment", 1, "Northgate paid Meridian for 'supply sourcing'"),
]

SHARED_ACCOUNTS = [{"account": "ACC-7781", "vendors": ["V-2078", "V-3112"]}]

# --------------------------------------------------------------------------
# Industry benchmarks — U.S. IT-services sector (illustrative reference ranges)
# --------------------------------------------------------------------------

BENCHMARKS = [
    {"key": "CurrentRatio", "name": "Current Ratio", "category": "liquidity", "benchmark": 1.8, "lowOk": 1.2, "highOk": 2.8, "unit": "x", "direction": "band",
     "plain": "Short-term bills the company can pay with assets it can convert to cash within a year. Above ~1.0 means bills are covered."},
    {"key": "DebtToEquity", "name": "Debt-to-Equity", "category": "leverage", "benchmark": 0.9, "lowOk": 0.4, "highOk": 1.5, "unit": "x", "direction": "lower_ok",
     "plain": "How much the company owes lenders for every dollar owners have invested. Lower means less pressure from debt repayments."},
    {"key": "GrossProfitMargin", "name": "Gross Margin", "category": "profitability", "benchmark": 30.0, "lowOk": 25.0, "highOk": 38.0, "unit": "%", "direction": "band",
     "plain": "Cents of profit kept from each revenue dollar after paying the direct cost of delivering services."},
    {"key": "NetProfitMargin", "name": "Net Margin", "category": "profitability", "benchmark": 8.0, "lowOk": 5.0, "highOk": 14.0, "unit": "%", "direction": "band",
     "plain": "Final profit per revenue dollar after ALL costs, interest and tax — the clearest single profitability read."},
    {"key": "AssetTurnover", "name": "Asset Turnover", "category": "turnover", "benchmark": 1.1, "lowOk": 0.7, "highOk": 1.5, "unit": "x", "direction": "band",
     "plain": "Revenue generated per dollar of assets. Low values can hint at inflated assets or idle capacity."},
    {"key": "RevenueGrowth", "name": "Revenue Growth", "category": "revenue_quality", "benchmark": 12.0, "lowOk": 5.0, "highOk": 20.0, "unit": "%", "direction": "band",
     "plain": "Year-over-year sales growth. Checked against margin moves to spot revenue pulled forward from future periods."},
    {"key": "RevenueMarginDivergence", "name": "Revenue–Margin Divergence", "category": "revenue_quality", "benchmark": 1.0, "lowOk": -2.0, "highOk": 4.0, "unit": "ratio", "direction": "band",
     "plain": "How much faster revenue grows versus profit. Large divergence is a classic early sign of revenue-recognition games."},
    {"key": "ThresholdShare", "name": "Just-below-Threshold Share", "category": "turnover", "benchmark": 0.005, "lowOk": 0, "highOk": 0.02, "unit": "ratio", "direction": "lower_ok",
     "plain": "Share of payments priced suspiciously just under a $10,000 approval limit — splitting one big buy into small approved ones."},
    {"key": "OffHoursShare", "name": "Off-hours Approval Share", "category": "revenue_quality", "benchmark": 0.01, "lowOk": 0, "highOk": 0.05, "unit": "ratio", "direction": "lower_ok",
     "plain": "Share of payments approved on weekends or late at night, when oversight is thin."},
]

SECTOR_LABEL = "U.S. IT Services (illustrative mid-cap reference)"

CATEGORY_LABELS = {
    "liquidity": "Liquidity — can bills be paid?",
    "leverage": "Leverage — pressure from debt",
    "profitability": "Profitability — what is kept per dollar",
    "revenue_quality": "Revenue quality — is growth real?",
    "turnover": "Turnover & ledger hygiene — efficiency",
}

# --------------------------------------------------------------------------
# Demo company (SYS) financial evidence — synced from verification artifacts
# --------------------------------------------------------------------------

SYS_DATA_META = {
    "sourceTree": "FinSight Final iteration/data",
    "independentReferenceGeneratedAt": "2026-12-05T13:57:51.424899+00:00",
    "generationVerificationFile": "verification/SYS_FY2025_verification.json",
    "independentVerificationFile": "verification/SYS_FY2025_independent_verification.json",
    "note": "Independent verification is the primary honesty regime; generation is closed-loop only.",
}

SYS_ENTITY = {"entity": "SYS", "name": "Demo Corp", "exchange": "PSX", "currency": "PKR", "basis": "consolidated", "periodKind": "annual"}

SYS_FACTS = [
    {"metric": "Revenue", "FY2024": 67473021160.0, "FY2025": 80391884594.0, "unit": "PKR", "evidenceId": "SYS-FY2025-Revenue", "source": "AR2025", "pdfPage": 199, "statement": "Consolidated Statement of Profit or Loss", "fy2024Basis": "restated"},
    {"metric": "CostOfRevenue", "FY2024": 51315319855.0, "FY2025": 57982619705.0, "unit": "PKR", "evidenceId": "SYS-FY2025-CostOfRevenue", "source": "AR2025", "pdfPage": 199, "statement": "Consolidated Statement of Profit or Loss", "fy2024Basis": "restated"},
    {"metric": "GrossProfit", "FY2024": 16157701305.0, "FY2025": 22409264889.0, "unit": "PKR", "evidenceId": "SYS-FY2025-GrossProfit", "source": "AR2025", "pdfPage": 199, "statement": "Consolidated Statement of Profit or Loss", "fy2024Basis": "restated"},
    {"metric": "NetIncome", "FY2024": 7460012773.0, "FY2025": 11040583934.0, "unit": "PKR", "evidenceId": "SYS-FY2025-NetIncome", "source": "AR2025", "pdfPage": 199, "statement": "Consolidated Statement of Profit or Loss", "fy2024Basis": "restated"},
    {"metric": "CurrentAssets", "FY2024": 41456141503.0, "FY2025": 56255252387.0, "unit": "PKR", "evidenceId": "SYS-FY2025-CurrentAssets", "source": "AR2025", "pdfPage": 198, "statement": "Consolidated Statement of Financial Position", "fy2024Basis": "restated"},
    {"metric": "CurrentLiabilities", "FY2024": 16513413806.0, "FY2025": 20992408331.0, "unit": "PKR", "evidenceId": "SYS-FY2025-CurrentLiabilities", "source": "AR2025", "pdfPage": 198, "statement": "Consolidated Statement of Financial Position", "fy2024Basis": "restated"},
    {"metric": "TotalLiabilities", "FY2024": 18816678736.0, "FY2025": 26909749751.0, "unit": "PKR", "evidenceId": "SYS-FY2025-TotalLiabilities", "source": "AR2025", "pdfPage": 198, "statement": "Consolidated Statement of Financial Position", "fy2024Basis": "restated"},
    {"metric": "TotalEquity", "FY2024": 38730665656.0, "FY2025": 48578822517.0, "unit": "PKR", "evidenceId": "SYS-FY2025-TotalEquity", "source": "AR2025", "pdfPage": 198, "statement": "Consolidated Statement of Financial Position", "fy2024Basis": "restated"},
    {"metric": "TotalAssets", "FY2024": 57547344392.0, "FY2025": 75488572268.0, "unit": "PKR", "evidenceId": "SYS-FY2025-TotalAssets", "source": "AR2025", "pdfPage": 198, "statement": "Consolidated Statement of Financial Position (derived)", "fy2024Basis": "restated"},
]

SYS_COMPUTED = {
    "FY2024": {"GrossProfitMargin": 23.95, "NetProfitMargin": 11.06, "DebtToEquity": 0.49, "CurrentRatio": 2.51, "AssetTurnover": 1.17},
    "FY2025": {"GrossProfitMargin": 27.88, "NetProfitMargin": 13.73, "DebtToEquity": 0.55, "CurrentRatio": 2.68, "RevenueGrowth": 19.15, "AssetTurnover": 1.06},
}

SYS_DUAL_BASIS_FY2024 = {
    "original": {"GrossProfitMargin": 23.77, "DebtToEquity": 0.48, "CurrentRatio": 2.52},
    "restated": {"GrossProfitMargin": 23.95, "DebtToEquity": 0.49, "CurrentRatio": 2.51},
}

SYS_FORMULAS = {
    "GrossProfitMargin": "GrossProfit / Revenue × 100",
    "NetProfitMargin": "NetIncome / Revenue × 100",
    "DebtToEquity": "TotalLiabilities / TotalEquity",
    "CurrentRatio": "CurrentAssets / CurrentLiabilities",
    "RevenueGrowth": "(FY2025 Revenue − FY2024 Revenue) / FY2024 Revenue × 100",
    "AssetTurnover": "Revenue / TotalAssets",
}


def _claim(cid, metric, mkey, claimed, verified, unit, period, basis, mode, reason, eid, page):
    return {
        "claimId": cid, "metric": metric, "metricKey": mkey, "claimedValue": claimed,
        "verifiedValue": verified, "unit": unit, "period": period, "valueBasis": basis,
        "status": "Supported", "generationStatus": "Supported", "independentStatus": "Supported",
        "verificationMode": mode, "reason": reason, "evidenceId": eid, "pdfPage": page,
    }


_LI = "NOTE: limited independence — reference evidence is not fully separate from the generation filing family for this claim"

SYS_CLAIMS = [
    _claim("C001", "Revenue", "Revenue", 80.4, 80.391884594, "PKR_billion", "FY2025", None, "limited_independence", "Claimed 80.4 PKR_billion agrees with cleaned Revenue 80.3919 PKR_billion within tolerance 0.05; " + _LI, "SYS-REF-FY2025-Revenue", 199),
    _claim("C002", "Revenue growth", "RevenueGrowth", 19.15, 19.14670962096875, "%", "FY2025", None, "limited_independence", "Claimed 19.15 % agrees with computed RevenueGrowth 19.14670962 (rounded 19.15) within tolerance 0.005; " + _LI, "SYS-FY2025-RevenueGrowth", 199),
    _claim("C003", "Net profit margin", "NetProfitMargin", 13.73, 13.733455795641353, "%", "FY2025", None, "limited_independence", "Claimed 13.73 % agrees with computed NetProfitMargin 13.7334558 (rounded 13.73) within tolerance 0.005; " + _LI, "SYS-FY2025-NetProfitMargin", 199),
    _claim("C004", "Current ratio", "CurrentRatio", 2.68, 2.679790308000369, "x", "FY2025", None, "limited_independence", "Claimed 2.68 x agrees with computed CurrentRatio 2.679790308 (rounded 2.68) within tolerance 0.005; " + _LI, "SYS-FY2025-CurrentRatio", 198),
    _claim("C005", "Revenue", "Revenue", 80.4, 80.391884594, "PKR_billion", "FY2025", None, "limited_independence", "Claimed 80.4 PKR_billion agrees with cleaned Revenue 80.3919 PKR_billion within tolerance 0.05; " + _LI, "SYS-REF-FY2025-Revenue", 199),
    _claim("C006", "Revenue", "Revenue", 67.5, 67.47302116, "PKR_billion", "FY2024", "restated", "independent", "Claim value_basis=restated differs from store primary basis=original; verifying against restated values; Claimed 67.5 PKR_billion agrees with cleaned Revenue [restated] 67.473 PKR_billion within tolerance 0.05", "SYS-REF-FY2024-Revenue", 199),
    _claim("C007", "Net income", "NetIncome", 11.0, 11.040583934, "PKR_billion", "FY2025", None, "limited_independence", "Claimed 11.0 PKR_billion agrees with cleaned NetIncome 11.0406 PKR_billion within tolerance 0.05; " + _LI, "SYS-REF-FY2025-NetIncome", 199),
    _claim("C008", "Net income", "NetIncome", 7.5, 7.460012773, "PKR_billion", "FY2024", "restated", "independent", "Claim value_basis=restated differs from store primary basis=original; verifying against restated values; Claimed 7.5 PKR_billion agrees with cleaned NetIncome [restated] 7.46001 PKR_billion within tolerance 0.05", "SYS-REF-FY2024-NetIncome", 199),
    _claim("C009", "Gross profit margin", "GrossProfitMargin", 27.88, 27.875033658151736, "%", "FY2025", None, "limited_independence", "Claimed 27.88 % agrees with computed GrossProfitMargin 27.87503366 (rounded 27.88) within tolerance 0.005; " + _LI, "SYS-FY2025-GrossProfitMargin", 199),
    _claim("C010", "Debt-to-equity", "DebtToEquity", 0.55, 0.5539399342498065, "x", "FY2025", None, "limited_independence", "Claimed 0.55 x agrees with computed DebtToEquity 0.5539399342 (rounded 0.55) within tolerance 0.005; " + _LI, "SYS-FY2025-DebtToEquity", 198),
    _claim("C011", "Debt-to-equity", "DebtToEquity", 0.49, 0.48583411664356446, "x", "FY2024", "restated", "limited_independence", "Claimed 0.49 x agrees with computed DebtToEquity [restated] 0.4858341166 (rounded 0.49) within tolerance 0.005; " + _LI, "SYS-FY2024-DebtToEquity", 198),
    _claim("C012", "Current ratio", "CurrentRatio", 2.68, 2.679790308000369, "x", "FY2025", None, "limited_independence", "Claimed 2.68 x agrees with computed CurrentRatio 2.679790308 (rounded 2.68) within tolerance 0.005; " + _LI, "SYS-FY2025-CurrentRatio", 198),
    _claim("C013", "Current ratio", "CurrentRatio", 2.51, 2.5104525321067945, "x", "FY2024", "restated", "limited_independence", "Claimed 2.51 x agrees with computed CurrentRatio [restated] 2.510452532 (rounded 2.51) within tolerance 0.005; " + _LI, "SYS-FY2024-CurrentRatio", 198),
    _claim("C014", "Gross profit margin", "GrossProfitMargin", 27.88, 27.875033658151736, "%", "FY2025", None, "limited_independence", "Claimed 27.88 % agrees with computed GrossProfitMargin 27.87503366 (rounded 27.88) within tolerance 0.005; " + _LI, "SYS-FY2025-GrossProfitMargin", 199),
    _claim("C015", "Gross profit margin", "GrossProfitMargin", 23.95, 23.94690652236388, "%", "FY2024", "restated", "limited_independence", "Claimed 23.95 % agrees with computed GrossProfitMargin [restated] 23.94690652 (rounded 23.95) within tolerance 0.005; " + _LI, "SYS-FY2024-GrossProfitMargin", 199),
    _claim("C016", "Net profit margin", "NetProfitMargin", 13.73, 13.733455795641353, "%", "FY2025", None, "limited_independence", "Claimed 13.73 % agrees with computed NetProfitMargin 13.7334558 (rounded 13.73) within tolerance 0.005; " + _LI, "SYS-FY2025-NetProfitMargin", 199),
    _claim("C017", "Net profit margin", "NetProfitMargin", 11.06, 11.056289824802622, "%", "FY2024", "restated", "limited_independence", "Claimed 11.06 % agrees with computed NetProfitMargin [restated] 11.05628982 (rounded 11.06) within tolerance 0.005; " + _LI, "SYS-FY2024-NetProfitMargin", 199),
]

SYS_VERIFICATION_SUMMARIES = {
    "generation": {"total_claims": 17, "supported": 17, "contradicted": 0, "unverifiable": 0, "temporal_flags": 0, "logical_issues": 0},
    "independent": {"total_claims": 17, "supported": 17, "contradicted": 0, "unverifiable": 0, "temporal_flags": 0, "logical_issues": 0},
}

SYS_INTEGRITY = {
    "FY2024": {"grossProfitCheck": True, "balanceSheetCheck": True},
    "FY2025": {"grossProfitCheck": True, "balanceSheetCheck": True},
    "restatement": {
        "fields": [
            {"period": "FY2024", "metric": "CostOfRevenue", "restated": 51315319855.0, "original": 51437339563.0, "delta": 122019708.0},
            {"period": "FY2024", "metric": "GrossProfit", "restated": 16157701305.0, "original": 16035681597.0, "delta": -122019708.0},
            {"period": "FY2024", "metric": "CurrentAssets", "restated": 41456141503.0, "original": 41359569532.0, "delta": -96571971.0},
            {"period": "FY2024", "metric": "CurrentLiabilities", "restated": 16513413806.0, "original": 16416841835.0, "delta": -96571971.0},
            {"period": "FY2024", "metric": "TotalLiabilities", "restated": 18816678736.0, "original": 18720106765.0, "delta": -96571971.0},
        ],
        "decision": "Use AR2025 restated FY2024 figures as the working dataset; keep AR2024 originals for independent dual-basis ratios and the five documented restatement differences.",
    },
}

# --------------------------------------------------------------------------
# RBAC matrix (simulated roles — not authenticated identity)
# --------------------------------------------------------------------------

PERMISSIONS = [
    {"id": "run_analysis", "label": "Run full analysis", "roles": ["admin", "analyst"], "note": "Simulated: auditor claim is rejected by the analyze API (403)."},
    {"id": "view_risk_score", "label": "View overall risk score", "roles": ["admin", "analyst", "auditor"], "note": "Demo UI gate — not an authenticated session claim."},
    {"id": "view_alerts", "label": "View categorized alerts & evidence", "roles": ["admin", "analyst", "auditor"], "note": "Demo UI gate — evidence still comes from the analysis result payload."},
    {"id": "view_penalties", "label": "View regulatory penalty exposure", "roles": ["admin", "auditor"], "note": "UI hides penalty figures for the simulated analyst role."},
    {"id": "view_ledger", "label": "View raw payment ledger", "roles": ["admin", "analyst"], "note": "UI hides raw ledger for the simulated auditor role."},
    {"id": "manage_ledger_uploads", "label": "Persist / delete company ledger uploads", "roles": ["admin", "analyst"], "note": "Upload parsing stays client-side; server analysis is stateless per request."},
    {"id": "view_audit_trail", "label": "View in-memory audit trail", "roles": ["admin", "auditor"], "note": "Simulated: the audit API returns the trail only for admin/auditor claims."},
    {"id": "view_analysis_history", "label": "View Smart Audit analysis history", "roles": ["admin", "analyst", "auditor"], "note": "Simulated: history API checks the claimed role — not authenticated identity."},
    {"id": "manage_roles", "label": "Manage roles & encryption keys", "roles": ["admin"], "note": "Demonstration label only — there is no real key-management console."},
]

ROLES = ("admin", "analyst", "auditor")


def can(role: str, permission_id: str) -> bool:
    for p in PERMISSIONS:
        if p["id"] == permission_id:
            return role in p["roles"]
    return False


# --------------------------------------------------------------------------
# Report-type adaptation (Smart Audit)
# --------------------------------------------------------------------------

REPORT_CONFIG = {
    "10-K": {
        "cadence": "Annual review cycle (deep-scan)",
        "active": ["Full disclosure checks", "Officer certification checks", "Revenue cut-off deep scan", "Vendor network mapping", "ICFR assessment", "Related-party screening"],
        "inactive": ["Quarterly flash-review rules"],
        "nextDays": 30,
        "note": "10-K mode sets the deepest review emphasis (disclosure, certification, cut-off). Detection still runs on available evidence; this list is the review plan for the filing type, not a separate disabled engine.",
        "package": [
            "Risk score + component breakdown (this run)",
            "Cross-agent validated alert register",
            "SOX 302/404/802/906 check evidence bundle",
            "Financial ratio vs benchmark deviation table",
            "Graph anomaly dossier (cycle, shared account, related party)",
            "DBSCAN outlier register (structured pipeline)",
            "Hash-chained audit trail extract",
        ],
    },
    "10-Q": {
        "cadence": "Quarterly flash review",
        "active": ["Revenue cut-off scan", "Vendor network mapping", "Duplicate-payment detection", "Threshold-structuring detection"],
        "inactive": ["Full disclosure checks", "Officer certification deep checks", "Annual ICFR attestation scope"],
        "nextDays": 14,
        "note": "10-Q mode emphasizes period movement and disbursement hygiene in the review package. Filing-level disclosure deep-dives stay lower priority versus the annual cycle.",
        "package": ["Risk score snapshot", "Confirmed alerts summary", "Revenue cut-off evidence", "Ledger hygiene ratios"],
    },
    "INVOICE_BATCH": {
        "cadence": "Real-time / per-batch",
        "active": ["Duplicate-payment detection", "Threshold-structuring detection", "BEC redirection screening", "Vendor dedupe"],
        "inactive": ["Disclosure checks", "Certification checks", "Ratio benchmarking (no statements in batch)"],
        "note": "Invoice-batch mode marks selected filing-level compliance checks not applicable and concentrates the review package on transactional fraud patterns.",
        "package": ["Batch risk score", "Structured-pipeline outliers", "BEC / redirection screening results"],
    },
}

LEDGER_UPLOAD_REQUIRED_MESSAGE = (
    "Please upload a valid ledger CSV file to begin analysis. Required columns: "
    "id, vendorId, amount. Limits: 8 MB / 25,000 rows."
)

LEDGER_CLAIMS_UNAVAILABLE = (
    "Not available — financial statements / report claims were not provided for this "
    "uploaded ledger. Demo claim-register figures are not applied."
)
