# CTP 4 — Privacy, Security & Access Control — Sofiane CHABAB

| Exercise | Files |
|---|---|
| **1A** Classify every personal column | `classification_matrix.csv` (16 columns + quasi-identifier flag) |
| **1B** Find and redact hidden PII with Presidio | `presidio_scan.py`, `support_tickets_redacted.csv`, `precision_note.md` (20 + 20 findings checked) |
| **2** Roles, masking, row-level security (PostgreSQL) | `rbac.sql`, `test_access_output.txt` (**ALL 9 TESTS PASS**), answer to step 5 in `answers_ctp4.md` |
| **3** Pseudonymisation vs anonymisation, k-anonymity | `pseudo_kanon.py`, `pseudo_kanon_output.txt`, the 3 lines in `answers_ctp4.md` |
| **4** Erase customer 10423 with proof + RoPA | `erase_10423.sql`, `erase_10423_output.txt` (log, no personal data), `verify_erasure_10423.py`, `verify_erasure_output.txt` (14/14, VERIFIED), `test_access_output_after_erasure.txt` (9/9 after erasure), `erasure_runbook.md`, `ropa.csv` |
| **5** Retention policy + debrief | `retention_policy.md` |

Key results:
- Presidio precision: DATE_TIME 20 %, PERSON 95 %. After tuning, phone recall is 109/109.
- Access tests: 9/9.
- Re-identification: 604 with a plain SHA-256, 0 with HMAC.
- k ≥ 5 reached after losing 12.1 % of the rows.
- Both accounts of customer 10423 were handled in one transaction, with a log that contains no personal data.

Scripts expect the course layout (`../shopfast-kit/data`, the `shopfast-db` container) and are run with the `shopfast-kit` venv. Raw Presidio findings (`pii_findings*.csv`) are deliberately **not** committed because they contain personal data in clear.
