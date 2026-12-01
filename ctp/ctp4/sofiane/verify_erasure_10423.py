"""CTP 4 - Exercise 4 step 5: PROVE the erasure of DSAR-2026-014 (read-only checks).
Run:  ..\\shopfast-kit\\.venv\\Scripts\\python.exe verify_erasure_10423.py
No personal data in this file: the person is found through account ids and the keyed-hash suppression list.
"""
import os
import psycopg2
from presidio_analyzer import AnalyzerEngine
from presidio_analyzer.nlp_engine import NlpEngineProvider

IDS = ("10423", "11233")          # accounts found by the IDENTIFY step (see runbook section 1)
con = psycopg2.connect(host="localhost", port=int(os.environ.get("SHOPFAST_PG_PORT", "5432")),
                       dbname="shopfast", user="shopfast_admin", password="shopfast_admin")
cur = con.cursor()

def one(sql, params=None):
    cur.execute(sql, params)
    return cur.fetchone()[0]

HASH = "encode(sha256(convert_to(lower(trim(email)) || ':' || (SELECT salt FROM governance.pseudo_salt), 'UTF8')), 'hex')"
CHECKS = [  # (description, sql, expected)
    ("raw.customers: no account left (by id)", "select count(*) from raw.customers where customer_id in %s", 0),
    ("raw.customers: no account left (by email hash, catches other ids)",
     f"select count(*) from raw.customers where {HASH} in (select subject_hash from governance.erasure_suppression where request_id='DSAR-2026-014')", 0),
    ("analytics.customers: deleted", "select count(*) from analytics.customers where customer_id::text in %s", 0),
    ("analytics.orders: no link to her ids", "select count(*) from analytics.orders where customer_id::text in %s", 0),
    ("marketing export: deleted (by id)", "select count(*) from raw.marketing_campaign_export where customer_id in %s", 0),
    ("marketing export: deleted (by email hash)",
     f"select count(*) from raw.marketing_campaign_export where {HASH} in (select subject_hash from governance.erasure_suppression)", 0),
    ("support tickets: none linked to her ids", "select count(*) from raw.support_tickets where customer_id in %s", 0),
    ("payments: no card fragment left on her orders",
     "select count(*) from raw.payments where card_last4 is not null and order_id in (select order_id from raw.orders where customer_id in %s)", 0),
    ("KEEP raw.orders (legal 10 y)", "select count(*) from raw.orders where customer_id in %s", 9),
    ("KEEP raw.order_items (legal 10 y)",
     "select count(*) from raw.order_items where order_id in (select order_id from raw.orders where customer_id in %s)", 15),
    ("KEEP raw.payments (legal 10 y)",
     "select count(*) from raw.payments where order_id in (select order_id from raw.orders where customer_id in %s)", 9),
    ("suppression list has 1 entry for the request",
     "select count(*) from governance.erasure_suppression where request_id='DSAR-2026-014'", 1),
]
ok_all = True
for desc, sql, expected in CHECKS:
    got = one(sql, (IDS,) if "%s" in sql else None)
    ok = got == expected
    ok_all &= ok
    print(f"{'PASS' if ok else 'FAIL'}  {desc:<68} got={got} expected={expected}")

# Presidio re-scan of her former tickets + of the erasure log (the log must hold no personal data)
nlp = NlpEngineProvider(nlp_configuration={"nlp_engine_name": "spacy",
                                           "models": [{"lang_code": "en", "model_name": "en_core_web_sm"}]}).create_engine()
analyzer = AnalyzerEngine(nlp_engine=nlp, supported_languages=["en"])
PII = ["PERSON", "EMAIL_ADDRESS", "PHONE_NUMBER", "IBAN_CODE", "CREDIT_CARD", "LOCATION"]

cur.execute("select ticket_id, coalesce(message,'') || ' ' || coalesce(agent_notes,'') from raw.support_tickets "
            "where message = '[erased - DSAR-2026-014]'")
tickets = cur.fetchall()
t_hits = [(t, r.entity_type) for t, txt in tickets for r in analyzer.analyze(text=txt, language="en", entities=PII)]
ok = len(tickets) == 2 and not t_hits
ok_all &= ok
print(f"{'PASS' if ok else 'FAIL'}  {'Presidio re-scan of her 2 anonymised tickets':<68} tickets={len(tickets)} findings={t_hits}")

cur.execute("select concat_ws(' ', target, action, legal_basis, details) from governance.erasure_log where request_id='DSAR-2026-014'")
logs = [r[0] for r in cur.fetchall()]
l_hits = [(txt[r.start:r.end], r.entity_type) for txt in logs
          for r in analyzer.analyze(text=txt, language="en", entities=["EMAIL_ADDRESS", "PHONE_NUMBER", "PERSON"])]
ids_in_log = [x for x in logs if any(i in x for i in IDS)]
ok = not ids_in_log and not [h for h in l_hits if h[1] != "PERSON"]
ok_all &= ok
print(f"{'PASS' if ok else 'FAIL'}  {'erasure_log holds no email/phone/customer id':<68} rows={len(logs)} presidio={l_hits}")
con.close()
print("\nERASURE DSAR-2026-014:", "VERIFIED" if ok_all else "NOT VERIFIED")
