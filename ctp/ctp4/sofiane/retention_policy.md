# ShopFast — Data Retention Policy (draft)

**Version:** 0.1 · **Owner:** Head of Data (data owner of the customer domain) · **Approved by DPO on:** pending · **Review:** every 12 months, and after any new processing (RoPA change)

## 1. Purpose and scope
GDPR art. 5.1.e ("storage limitation") says personal data must not be kept longer than its purpose requires. This policy sets, for each data category, **how long** we keep it, **from which event** the period starts, **why**, and **what happens at the end**. Keeping data "just in case" is not allowed, because every extra year adds risk in a breach and adds work for every access or erasure request.

Scope: PostgreSQL `shopfast` (schemas `raw`, `analytics`, `governance`), the dbt / DuckDB analytics file, CSV exports and OpenRefine projects, the emailing tool, logs and backups. Laptops and personal copies are covered as well: no production extract may stay on a laptop for more than 30 days.

## 2. Retention schedule
| Data category | Example tables | Retention period | Starts from | Legal or business reason | Action at the end (delete / anonymise / archive) |
|---|---|---|---|---|---|
| Customer account | raw.customers, analytics.customers | 3 years | Last activity (last order, login or contact) | Contract (art. 6.1.b) while the customer is active; CNIL guidance for commercial prospecting: 3 years after the last contact | **Delete** the account. Orders stay under their own rule. The keyed email hash goes to the suppression list if the customer objected |
| Orders & invoices | raw.orders, raw.order_items, raw.payments | 10 years | End of the financial year of the order | Legal obligation (art. 6.1.c): accounting documents, Code de commerce L123-22. Card fragment (`card_last4`) only 13 months (chargeback window, PCI-DSS minimisation) | **Archive** with access restricted to finance during the period, then **delete**. `card_last4` set to NULL after 13 months |
| Support tickets | raw.support_tickets | 3 years | Ticket closed | Contract and evidence in case of a customer dispute (consumer limitation period: 2 years, plus margin) | **Anonymise**: free text redacted with Presidio, `customer_id` set to NULL, metadata (date, channel, subject) kept for statistics |
| Marketing lists | raw.marketing_campaign_export, emailing tool | Until consent is withdrawn, at most 3 years after the last contact. Each campaign export: 6 months | Opt-in / last contact; export date | Consent (art. 6.1.a). The suppression list (keyed hash) is kept as long as needed to honour the objection (art. 21) | **Delete** the export and contacts. Unsubscribed customers are kept as a keyed hash in `governance.erasure_suppression` only |
| Analytics aggregates | marts, kanon_export_k5.csv | No limit if anonymous (k ≥ 5, no identifier). Pseudonymised features (v_ds_churn_features): 2 years | Build date | Anonymous data is outside the GDPR (recital 26). Pseudonymised data is still personal data | Anonymous aggregates: **keep**. Pseudonymised marts: **rebuild without erased customers / delete** after 2 years |
| Logs & backups | Postgres logs, access logs, DB backups, governance.erasure_log | Technical logs 12 months; backups 35 days (rolling); erasure log 10 years | Log write / backup date / request closure | Security (art. 32) and accountability (art. 5.2). Erasure log = proof of compliance, contains no personal data | Logs and backups **deleted** by rotation. On a restore, replay `erasure_log` + suppression list before going live. Erasure log **archived** |

## 3. Legal hold
A legal hold **suspends** a scheduled deletion when the data is needed for a dispute, an audit or tax inspection, or a request from police or a court.
- **Who can set or lift it:** only the **DPO**, together with the Legal team. A data engineer cannot do it alone.
- **How it is recorded:** one row in `governance.legal_hold` (hold_id, scope = table + filter or request id, reason category, requested_by, approved_by DPO, start date, review date ≤ 6 months, end date). It contains **no personal data**, only references to case numbers.
- **Effect:** the purge job reads `governance.legal_hold` and skips the rows in scope. Every skipped batch is logged ("skipped: hold H-…"). Data under hold stays accessible only to Legal and the DPO.
- **End:** when the hold is lifted, the normal rule applies at the next purge run. A hold without a review date is treated as expired.

## 4. Roles (RACI)
| Activity | Data Owner (Head of Data) | DPO | Data Custodian (data engineer) | Data Steward | Legal |
|---|---|---|---|---|---|
| Define retention periods | **A** | C | C | R (proposes per category, from the inventory) | C |
| Approve the policy | I | **A/R** | I | I | C |
| Run the purge job (monthly) | I | I | **R** | I | — |
| Check the purge (evidence, sample tests) | I | **A** | C | **R** | — |
| Set / lift a legal hold | I | **A/R** | I (applies it in the job) | I | **R** |

R = Responsible, A = Accountable, C = Consulted, I = Informed.

## 5. Evidence
- `governance.purge_log` (same design as `governance.erasure_log`): run id, date, table, rule, rows deleted or anonymised, rows skipped because of a hold. No personal data.
- `governance.erasure_log` for individual requests (DSAR), for example DSAR-2026-014.
- After each purge: verification queries (no row older than the rule outside a hold) and a Presidio re-scan of the anonymised free text. Results go into the monthly report signed by the Steward.
- Purge scripts are versioned in Git, and the policy and the RoPA are reviewed every 12 months.

## 6. Debrief
- **Which control would have stopped DATA-482?** *(Assumption: DATA-482 is the CM 2 case "Marketing wants a CSV of all customers with name, email, phone, birth date and total spent". To check against the course.)* The main control is the **marketing role + `v_marketing_audience` view**. Marketing cannot `SELECT` the customers table: it only gets consented customers (art. 6.1.a / 21) and 4 columns (email, first name, country, tier), with no phone, birth date or spend (minimisation). `test_access.py` proves it in CI. The classification matrix is the specification: birth date, phone and spend are not marketing columns. The retention rule (exports deleted after 6 months) and the suppression list cover the copy once it has left the database.
- **One thing ShopFast must do this week:** process the erasure requests that are already overdue. Ticket 30421 (2 Oct 2026) was an erasure request from Camille and was ignored: the one-month deadline passed on 2 Nov 2026. Set up a DSAR register so that any request reaching support is forwarded to the DPO the same day.
