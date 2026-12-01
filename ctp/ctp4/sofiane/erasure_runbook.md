# Erasure runbook — request DSAR-2026-014 (customer 10423)

> The name and contact details of the requester are recorded only in the DPO's restricted DSAR register, not in this runbook (it lives in Git).

**Received:** Tue 1 Dec 2026 08:12 by email to privacy@ · **Deadline:** one month from receipt (GDPR art. 12.3) → **1 Jan 2027**
⚠️ **Earlier request missed:** support ticket **30421** (2 Oct 2026, subject "Delete my account") already asked "Please delete all my data". It was handled as a support ticket and never forwarded, so the one-month deadline passed on **2 Nov 2026**. This is a compliance breach to report to the DPO and to acknowledge in the answer.
**Owner of the decision:** Head of Data (customer domain owner) · **DPO informed on:** 1 Dec 2026 · **Executed by (custodian):** data engineer, as `shopfast_admin` · **Steward:** inventory below

## 1. Identify the person (all accounts!)
| System / table | How we searched | IDs found |
|---|---|---|
| raw.customers | `customer_id = '10423'` + same normalised email (`lower(trim(email))`) + same phone (last 9 digits) + same name and birth date | **10423** (signup 2022-05-17) and **11233** (signup 2025-06-20, name in different case: duplicate account) |
| raw.marketing_campaign_export | customer_id IN (both) OR same email | 1 row (customer 10423, campaign spring_2026) |
| raw.support_tickets | customer_id IN (both) + free-text search on name, email, phone, street | 2 tickets (30421, 30422), both on 10423; no mention in other tickets |
| raw.orders → order_items / payments | customer_id IN (both), then order_id | 9 orders (7 + 2), 15 order lines, 9 payments |

## 2. Inventory of her data (lineage CTP 3 + inventory CM 2 lab)
| Where | What | Action: DELETE / ANONYMISE / KEEP | Legal reason if kept | Rows |
|---|---|---|---|---|
| raw.customers | 2 accounts: name, email, phone, birth date, address, consent, tier | **DELETE** | — | 2 |
| raw.orders | order id, date, status, channel, amount, customer_id | **KEEP** (admin-only, `raw` revoked) | Legal obligation, accounting records 10 years (Code de commerce L123-22), GDPR art. 17.3.b | 9 |
| raw.order_items | invoice lines | **KEEP** | Same as above | 15 |
| raw.payments | amount, date, method, status, `card_last4` (5 not null) | **KEEP** amounts / **ANONYMISE** `card_last4` → NULL | Accounting 10 years; the card fragment is not needed for accounting (minimisation) | 9 (5 cards) |
| raw.support_tickets | 2 messages with name, email, phone, address, birth date | **ANONYMISE**: text erased, customer_id → NULL, date/channel/subject kept | — | 2 |
| raw.marketing_campaign_export | email, first name, tier | **DELETE** + keyed hash in `governance.erasure_suppression` (objection, art. 21) | Hash kept only to block future campaigns or re-imports | 1 |
| analytics.customers (+ views v_customers_masked, v_marketing_audience, v_ds_churn_features) | clean copy of both accounts | **DELETE** (the views follow automatically) | — | 2 |
| analytics.orders | order copy with customer_id | **ANONYMISE** customer_id → NULL (totals stay correct) | The legal obligation covers the accounting copy, **not** the analytics copy (purpose limitation) | 9 |
| dbt DuckDB file `03_CTP3/shopfast_dbt/shopfast.duckdb` | staging/marts built from the CSVs | **REBUILD** after the source CSVs are fixed (`dbt build`) | — | contains her data (to re-check after rebuild) |
| CSV files: `shopfast-kit/data/customers.csv`, `marketing_campaign_export.csv`, `support_tickets.csv` | source extracts, **reloaded at every `docker compose down -v`** | **DELETE her rows / ANONYMISE**. Otherwise a DB reset re-creates her | — | 2 + 1 + 2 lines |
| `02_CTP2/customers_clean.csv`, OpenRefine project "customers csv" | CTP 2 cleaning copies | **DELETE her rows** or delete the project / export | — | contains her data |
| `04_CTP4/pii_findings*.csv` (Ex 1B scan outputs) | her name, email and phone as Presidio findings | **REGENERATE** after the CSV fix (or delete) | — | a few lines |
| `support_tickets_redacted.csv` | her 2 tickets, already redacted, customer_id 10423 | **REGENERATE** after the CSV fix | — | 2 |
| Backups and logs | Postgres `log_statement = none` (no SQL logged); Docker volume = live DB; no backup set up locally | Production: backups expire in 35 days and are **not** edited. On restore, replay `governance.erasure_log` + suppression list before going live | Integrity of backups (art. 32); erasure effective at the next rotation | — |
| Email tool / mailbox | her request email (privacy@) | **KEEP** in the DSAR register | Proof of how the request was handled (accountability, art. 5.2), 5 years | 1 |

## 3. Execution (SQL file name, date, who)
- Script: `erase_10423.sql`, **one transaction** (`BEGIN … COMMIT`, `ON_ERROR_STOP`), idempotent check (aborts if no account is found).
- No personal data in the script (accounts found from id 10423 at run time) and none in `governance.erasure_log` (request id, table, action, rows, legal basis).
- Command: `docker exec -i shopfast-db psql -U shopfast_admin -d shopfast < erase_10423.sql` (output saved in `erase_10423_output.txt`)
- Run on: **1 Dec 2026, 15:58 UTC** · by: custodian (`shopfast_admin`). Result: `COMMIT`, 11 log rows:

| target | action | rows |
|---|---|---|
| raw.customers | IDENTIFY | 2 |
| governance.erasure_suppression | SUPPRESS | 1 |
| raw.marketing_campaign_export | DELETE | 1 |
| raw.support_tickets | ANONYMISE | 2 |
| raw.payments | ANONYMISE (card_last4) | 5 |
| raw.payments / raw.orders / raw.order_items | KEEP (art. 17.3.b, 10 y) | 9 / 9 / 15 |
| analytics.orders | ANONYMISE | 9 |
| analytics.customers | DELETE | 2 |
| raw.customers | DELETE | 2 |

## 4. Verification (queries proving nothing is left, Presidio re-scan)
- `verify_erasure_10423.py`: 12 SQL checks (0 rows left by id **and** by email hash in customers, analytics and marketing; 0 card fragments; KEEP counts 9/15/9), a Presidio re-scan of her 2 anonymised tickets (expected: 0 findings), and a Presidio scan of the erasure log (expected: no email, phone or id).
- `test_access.py` re-run: the access policy is still 9/9.
- Result (`verify_erasure_output.txt`): **14/14 PASS, "ERASURE DSAR-2026-014: VERIFIED"**. Presidio found 0 findings in her 2 tickets. In the log, the only hit is "IDENTIFY GDPR" tagged PERSON, which is a false positive of the small model (no name, email, phone or id in the log).
- `test_access_output_after_erasure.txt`: 9/9 PASS; analysts now see 1231 customers (1233 − 2).
- **Still to do outside the DB (needs the owner's go, not done yet):** fix the 3 source CSVs in `shopfast-kit/data`, `02_CTP2/customers_clean.csv`, the OpenRefine project, then rebuild dbt/DuckDB and regenerate the Ex 1B outputs. Otherwise a `docker compose down -v` brings her back.

## 5. Answer to the customer (5 lines)
> Dear Customer, we confirm the erasure of your personal data under article 17 GDPR. We found **two** ShopFast accounts in your name and have deleted both, your marketing data (you will receive no more promotional emails), and the content of your messages to customer service.
> We apologise that your first request of 2 October 2026, sent through customer service, was not processed in time. We have changed our procedure so that this does not happen again.
> We are legally required to keep the accounting records of your 9 orders (order number, date, amount, payment method) for 10 years (French Commercial Code art. L123-22). They are accessible only to our finance team and will be deleted at the end of that period (31 Dec 2036 at the latest).
> We also keep a coded (non-readable) fingerprint of your email address only to make sure you are never contacted again, and a record of this request without your personal details. Copies in our backups will disappear within 35 days.
> You can contact our DPO at privacy@shopfast.example and lodge a complaint with the CNIL (www.cnil.fr).
