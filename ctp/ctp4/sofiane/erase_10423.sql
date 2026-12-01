-- CTP 4 - Exercise 4: erasure request DSAR-2026-014 (GDPR art. 17) for customer 10423 + every linked account.
-- Run as shopfast_admin (custodian), AFTER rbac.sql (needs governance.pseudo_salt):
--   docker exec -i shopfast-db psql -U shopfast_admin -d shopfast < erase_10423.sql
-- Design rules:
--   * ONE transaction: all or nothing, never a half-erased person. ON_ERROR_STOP aborts on any error.
--   * No personal data in this file (it goes to Git): linked accounts are found from id 10423 at run time.
--   * No personal data in governance.erasure_log: request id, table, action, row count, legal basis only.
--     The link "DSAR-2026-014 -> person" lives only in the DPO's restricted DSAR register.
\set ON_ERROR_STOP on
BEGIN;

CREATE SCHEMA IF NOT EXISTS governance;
REVOKE ALL ON SCHEMA governance FROM PUBLIC;
CREATE TABLE IF NOT EXISTS governance.erasure_log (
    log_id        bigserial PRIMARY KEY,
    request_id    text        NOT NULL,
    logged_at     timestamptz NOT NULL DEFAULT now(),
    executed_by   text        NOT NULL DEFAULT current_user,
    target        text        NOT NULL,          -- schema.table or system
    action        text        NOT NULL CHECK (action IN ('IDENTIFY','DELETE','ANONYMISE','KEEP','SUPPRESS','VERIFY')),
    rows_affected int         NOT NULL,
    legal_basis   text,
    details       text                           -- never personal data
);
-- Suppression list: keyed hash of the email so that a re-import or a new marketing list can be blocked
-- (art. 21 objection) without keeping the email in clear. Pseudonymous, minimal, admin-only.
CREATE TABLE IF NOT EXISTS governance.erasure_suppression (
    subject_hash text PRIMARY KEY,
    request_id   text NOT NULL,
    created_at   timestamptz NOT NULL DEFAULT now()
);

-- 1. IDENTIFY all accounts of the person: same id, same email or same phone as account 10423.
CREATE TEMP TABLE subject_accounts ON COMMIT DROP AS
WITH ref AS (SELECT lower(trim(email)) AS email, right(regexp_replace(phone, '\D', '', 'g'), 9) AS phone9
             FROM raw.customers WHERE customer_id = '10423')
SELECT DISTINCT c.customer_id, lower(trim(c.email)) AS email
FROM raw.customers c, ref
WHERE c.customer_id = '10423'
   OR lower(trim(c.email)) = ref.email
   OR right(regexp_replace(c.phone, '\D', '', 'g'), 9) = ref.phone9;

CREATE TEMP TABLE subject_orders ON COMMIT DROP AS
SELECT order_id FROM raw.orders WHERE customer_id IN (SELECT customer_id FROM subject_accounts);

DO $$ BEGIN
  IF (SELECT count(*) FROM subject_accounts) = 0 THEN
    RAISE EXCEPTION 'DSAR-2026-014: no account found - already erased? Nothing done.';
  END IF;
END $$;

INSERT INTO governance.erasure_log (request_id, target, action, rows_affected, legal_basis, details)
SELECT 'DSAR-2026-014', 'raw.customers', 'IDENTIFY', count(*), 'GDPR art. 17',
       'accounts matched on id, email or phone of the reference account'
FROM subject_accounts;

-- 2. SUPPRESS: remember the keyed hash of the email(s) so the person is never re-imported / re-marketed.
WITH s AS (
  INSERT INTO governance.erasure_suppression (subject_hash, request_id)
  SELECT DISTINCT encode(sha256(convert_to(a.email || ':' || p.salt, 'UTF8')), 'hex'), 'DSAR-2026-014'
  FROM subject_accounts a CROSS JOIN governance.pseudo_salt p
  ON CONFLICT (subject_hash) DO NOTHING
  RETURNING 1)
INSERT INTO governance.erasure_log (request_id, target, action, rows_affected, legal_basis, details)
SELECT 'DSAR-2026-014', 'governance.erasure_suppression', 'SUPPRESS', count(*), 'GDPR art. 21 + 17',
       'keyed hash only, blocks re-import and future campaigns' FROM s;

-- 3. Marketing list: DELETE (consent withdrawn + objection to direct marketing).
WITH d AS (DELETE FROM raw.marketing_campaign_export
           WHERE customer_id IN (SELECT customer_id FROM subject_accounts)
              OR lower(trim(email)) IN (SELECT email FROM subject_accounts)
           RETURNING 1)
INSERT INTO governance.erasure_log (request_id, target, action, rows_affected, legal_basis, details)
SELECT 'DSAR-2026-014', 'raw.marketing_campaign_export', 'DELETE', count(*), 'GDPR art. 17.1.b + 21.3', NULL FROM d;

-- 4. Support tickets: ANONYMISE (free text erased, link to the customer removed, metadata kept for statistics).
WITH u AS (UPDATE raw.support_tickets
           SET customer_id = NULL, message = '[erased - DSAR-2026-014]', agent_notes = NULL
           WHERE customer_id IN (SELECT customer_id FROM subject_accounts)
           RETURNING 1)
INSERT INTO governance.erasure_log (request_id, target, action, rows_affected, legal_basis, details)
SELECT 'DSAR-2026-014', 'raw.support_tickets', 'ANONYMISE', count(*), 'GDPR art. 17.1.a',
       'message + agent_notes erased, customer_id set to NULL; created_at/channel/subject kept' FROM u;

-- 5. Payments: KEEP the accounting record, ANONYMISE the card fragment (not needed for accounting).
WITH u AS (UPDATE raw.payments SET card_last4 = NULL
           WHERE order_id IN (SELECT order_id FROM subject_orders) AND card_last4 IS NOT NULL
           RETURNING 1)
INSERT INTO governance.erasure_log (request_id, target, action, rows_affected, legal_basis, details)
SELECT 'DSAR-2026-014', 'raw.payments', 'ANONYMISE', count(*), 'GDPR art. 5.1.c minimisation',
       'card_last4 set to NULL' FROM u;
INSERT INTO governance.erasure_log (request_id, target, action, rows_affected, legal_basis, details)
SELECT 'DSAR-2026-014', 'raw.payments', 'KEEP', count(*),
       'GDPR art. 17.3.b - legal obligation: accounting records 10 years (Code de commerce L123-22)',
       'amount, date, method, status kept; raw schema admin-only; purge at end of retention'
FROM raw.payments WHERE order_id IN (SELECT order_id FROM subject_orders);

-- 6. Orders and order lines: KEEP (invoices / accounting, 10 years). Access restricted to admin (raw revoked).
INSERT INTO governance.erasure_log (request_id, target, action, rows_affected, legal_basis, details)
SELECT 'DSAR-2026-014', 'raw.orders', 'KEEP', count(*),
       'GDPR art. 17.3.b - legal obligation: accounting records 10 years (Code de commerce L123-22)',
       'legal hold until end of retention; no direct identifier in the table'
FROM subject_orders;
INSERT INTO governance.erasure_log (request_id, target, action, rows_affected, legal_basis, details)
SELECT 'DSAR-2026-014', 'raw.order_items', 'KEEP', count(*),
       'GDPR art. 17.3.b - legal obligation: invoice lines 10 years', NULL
FROM raw.order_items WHERE order_id IN (SELECT order_id FROM subject_orders);

-- 7. Derived layer: the legal obligation covers the accounting copy, NOT the analytics copy (purpose limitation).
WITH u AS (UPDATE analytics.orders SET customer_id = NULL
           WHERE customer_id::text IN (SELECT customer_id FROM subject_accounts)
           RETURNING 1)
INSERT INTO governance.erasure_log (request_id, target, action, rows_affected, legal_basis, details)
SELECT 'DSAR-2026-014', 'analytics.orders', 'ANONYMISE', count(*), 'GDPR art. 17.1.a',
       'customer_id set to NULL: revenue totals stay correct, no link to a person' FROM u;

WITH d AS (DELETE FROM analytics.customers
           WHERE customer_id::text IN (SELECT customer_id FROM subject_accounts) RETURNING 1)
INSERT INTO governance.erasure_log (request_id, target, action, rows_affected, legal_basis, details)
SELECT 'DSAR-2026-014', 'analytics.customers', 'DELETE', count(*), 'GDPR art. 17.1.a',
       'also removes her from v_customers_masked, v_marketing_audience, v_ds_churn_features' FROM d;

-- 8. Source of truth last: customer accounts DELETE.
WITH d AS (DELETE FROM raw.customers
           WHERE customer_id IN (SELECT customer_id FROM subject_accounts) RETURNING 1)
INSERT INTO governance.erasure_log (request_id, target, action, rows_affected, legal_basis, details)
SELECT 'DSAR-2026-014', 'raw.customers', 'DELETE', count(*), 'GDPR art. 17.1.a', 'all linked accounts' FROM d;

COMMIT;

-- Evidence (no personal data)
SELECT request_id, logged_at::timestamp(0), executed_by, target, action, rows_affected, legal_basis
FROM governance.erasure_log WHERE request_id = 'DSAR-2026-014' ORDER BY log_id;
