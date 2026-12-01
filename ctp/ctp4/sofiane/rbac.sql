-- CTP 4 - Exercise 2 (completed): ShopFast access policy = least privilege per JOB.
-- Run as shopfast_admin after 00_setup_analytics.sql:
--   docker exec -i shopfast-db psql -U shopfast_admin -d shopfast < rbac.sql
-- Check with: python test_access.py   (spec = classification_matrix.csv)
-- Idempotent: can be re-run safely.
\set ON_ERROR_STOP on
BEGIN;

-- 1. Group roles = jobs, not people. People (ana, mkt, ds, sup_fr) only get a membership.
DO $$ BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'analyst')      THEN CREATE ROLE analyst NOLOGIN; END IF;
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'marketing')    THEN CREATE ROLE marketing NOLOGIN; END IF;
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'data_science') THEN CREATE ROLE data_science NOLOGIN; END IF;
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'support_fr')   THEN CREATE ROLE support_fr NOLOGIN; END IF;
END $$;
GRANT analyst TO ana; GRANT marketing TO mkt; GRANT data_science TO ds; GRANT support_fr TO sup_fr;

-- 2. Nobody but the admin reads raw (landing zone, uncleaned PII). Explicit even if PG16 already denies it.
REVOKE ALL ON SCHEMA raw FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA raw FROM PUBLIC;
REVOKE ALL ON SCHEMA analytics FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA analytics FROM PUBLIC;
GRANT USAGE ON SCHEMA analytics TO analyst, marketing, data_science, support_fr;

-- Secrets live in an admin-only schema (also used for the erasure log in Ex 4).
CREATE SCHEMA IF NOT EXISTS governance;
REVOKE ALL ON SCHEMA governance FROM PUBLIC;
CREATE TABLE IF NOT EXISTS governance.pseudo_salt (id int PRIMARY KEY DEFAULT 1 CHECK (id = 1), salt text NOT NULL);
INSERT INTO governance.pseudo_salt (salt) VALUES (gen_random_uuid()::text || gen_random_uuid()::text)
ON CONFLICT (id) DO NOTHING;      -- generated once, never in Git, stable so pseudo ids stay joinable

-- 3. Analysts: masked customers (matrix: first initial, c***@domain, birth decade) + orders.
CREATE OR REPLACE VIEW analytics.v_customers_masked AS
SELECT customer_id,
       left(first_name, 1) || '.'                                  AS first_initial,
       regexp_replace(email, '^(.)[^@]*(@.*)$', '\1***\2')         AS email_masked,     -- c***@orange.fr
       (birth_year / 10) * 10                                      AS birth_decade,     -- 1990
       country_code,
       loyalty_tier
FROM analytics.customers;
GRANT SELECT ON analytics.v_customers_masked, analytics.orders TO analyst;

-- 4. Marketing: only customers who consented (art. 6.1.a + art. 21 objection), only what an email campaign needs.
CREATE OR REPLACE VIEW analytics.v_marketing_audience AS
SELECT email, first_name, country_code, loyalty_tier
FROM analytics.customers
WHERE has_marketing_consent IS TRUE;
GRANT SELECT ON analytics.v_marketing_audience TO marketing;

-- 5. Data science: no direct identifier. customer_id -> salted hash (secret salt read by the view owner only).
--    Pseudonymised = still personal data under GDPR (slide 12), but a leak of this view alone exposes no identity.
CREATE OR REPLACE VIEW analytics.v_ds_churn_features AS
SELECT encode(sha256(convert_to(c.customer_id::text || ':' || s.salt, 'UTF8')), 'hex') AS customer_pseudo_id,
       c.country_code,
       c.loyalty_tier,
       (c.birth_year / 10) * 10                                         AS birth_decade,
       c.has_marketing_consent,
       count(o.order_id)                                                AS n_orders,
       count(o.order_id) FILTER (WHERE o.status = 'cancelled')          AS n_cancelled,
       coalesce(sum(o.total_amount_eur) FILTER (WHERE o.status <> 'cancelled'), 0) AS total_spent_eur,
       max(o.order_date)                                                AS last_order_date,
       current_date - max(o.order_date)                                 AS days_since_last_order
FROM analytics.customers c
CROSS JOIN governance.pseudo_salt s
LEFT JOIN analytics.orders o ON o.customer_id = c.customer_id
GROUP BY c.customer_id, s.salt, c.country_code, c.loyalty_tier, c.birth_year, c.has_marketing_consent;
GRANT SELECT ON analytics.v_ds_churn_features TO data_science;

-- 6. Support France: column-level grant (no email, no birth year, no address) + row-level security (FR only).
GRANT SELECT (customer_id, first_name, last_name, phone, country_code) ON analytics.customers TO support_fr;
ALTER TABLE analytics.customers ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS support_fr_only_fr ON analytics.customers;
CREATE POLICY support_fr_only_fr ON analytics.customers
    FOR SELECT TO support_fr
    USING (country_code = 'FR');
-- Note: the views above are owned by shopfast_admin (table owner) so they are not filtered by this policy;
-- any other role reading the table directly gets 0 rows (no policy = deny).

COMMIT;

-- Evidence: who can do what (accountability)
SELECT grantee, table_schema, table_name, string_agg(DISTINCT privilege_type, ',') AS privileges
FROM information_schema.role_table_grants
WHERE grantee IN ('analyst','marketing','data_science','support_fr')
GROUP BY 1,2,3 ORDER BY 1,3;
SELECT grantee, table_name, string_agg(column_name, ', ' ORDER BY column_name) AS columns
FROM information_schema.column_privileges
WHERE grantee = 'support_fr' GROUP BY 1,2;
