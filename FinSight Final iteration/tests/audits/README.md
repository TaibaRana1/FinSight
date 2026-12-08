# Independent verification audits

Two reproducible audit scripts for the PDF-based claim verification
(`initial_verification/pdf_verify.py`, method `pdf_line_item_v2`). They read the
stored outputs and **write nothing**. They are not part of `tests/run_pytest_style.py`
because they need the PDF archive and take a few minutes.

| Script | What it checks | Independent of the verifier? |
|---|---|---|
| `audit_pdf_reads.py` (audit A) | Re-reads every figure the verifier says it took from a PDF: the quoted line is on the cited page, the quoted figure is in that line, and figure × page unit equals the stored value. Also checks coverage (every company-year and SYS FY2025 has a PDF verification file with the expected method version), provenance (manifest hashes and counts, PDF SHA-256), company isolation, and classification invariants (independent PDF claims use only PDF inputs; mixed-evidence claims are Contradicted, carry a `mixed_value` and never a `pdf_value`; no Supported claim has an input the PDF contradicts). | **Yes.** It does not import the verifier. PDFs come straight from `data.zip` (or disk for the curated SYS PDFs) and text straight from pypdf. |
| `audit_behaviour.py` (audit B) | Trust-score behaviour for fixed claim mixes, including mixed-evidence and input-contradicted claims. Re-runs the verifier for NML, KOHC and SYS FY2025 with no PDFs available and requires that no claim becomes independent. Checks the basis, column year, filing year and sign of every stored PDF read. | No, on purpose. It exercises the application code (`mid2_web._trust`, `pdf_verify`). |

## Requirements

- Python 3.12 with `pypdf` (see `requirements.txt` in this folder's parent project).
- `data.zip` at the repository root (the archive of original annual-report PDFs), or pass
  `--archive`.
- Generated outputs under `data/companies/<TICKER>/<FY>/` and
  `data/verification/SYS_FY2025_*` (run `generate_company_reports.py` and
  `pipeline_mid2.py --skip-pdf-ingest` first).

## Running

From the repository root:

```
python "FinSight Final iteration/tests/audits/audit_pdf_reads.py"
python "FinSight Final iteration/tests/audits/audit_behaviour.py"
```

Options:

- `--root PATH`: repository root (default: worked out from the script's location).
- `--archive PATH` (audit A): PDF archive (default `<root>/data.zip`).
- `--method NAME` (audit A): expected method version (default `pdf_line_item_v2`).
- `--out FILE` (audit A): also write the contradicted and Stage B-only claims as JSON.

Each script prints its findings and ends with `AUDIT A: PASS` / `AUDIT B: PASS`. The exit
code is 0 on pass and 1 on any issue.
