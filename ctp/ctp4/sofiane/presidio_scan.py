"""CTP 4 - Exercise 1B (completed): find and redact PII hidden in support ticket free text with Presidio.
Run:  ..\\shopfast-kit\\.venv\\Scripts\\python.exe presidio_scan.py
Outputs (next to this script): pii_findings.csv, support_tickets_redacted.csv
"""
from pathlib import Path
import pandas as pd
from presidio_analyzer import AnalyzerEngine, Pattern, PatternRecognizer
from presidio_analyzer.nlp_engine import NlpEngineProvider
from presidio_analyzer.predefined_recognizers import PhoneRecognizer
from presidio_anonymizer import AnonymizerEngine
from presidio_anonymizer.entities import OperatorConfig

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "shopfast-kit" / "data" / "support_tickets.csv"

# 1. Small English model (fits 8 GB laptops). Everything runs locally: no text leaves the laptop.
nlp = NlpEngineProvider(nlp_configuration={"nlp_engine_name": "spacy",
                                           "models": [{"lang_code": "en", "model_name": "en_core_web_sm"}]}).create_engine()
analyzer = AnalyzerEngine(nlp_engine=nlp, supported_languages=["en"])

# TODO 2 - default PhoneRecognizer regions: US, GB, DE, FR, IL, IN, CA, BR.
# ShopFast also sells in Belgium and Spain -> add a recognizer for BE and ES numbers.
# leniency=0 (POSSIBLE instead of VALID): 14 numbers like +32 68 14 47 443 have the right length but an
# unassigned prefix, so phonenumbers calls them "not valid" and the default recognizer drops them.
# For a privacy scan a missed phone (false negative) costs more than a false alarm.
analyzer.registry.add_recognizer(PhoneRecognizer(supported_regions=["BE", "ES"], leniency=0))

# Extra tuning (slide 6 "custom recognizers"): the small spaCy model misses French street addresses
# ("boulevard de Dupont, 13316 Robertnec"). A regex recognizer catches "<n>, rue|avenue|... <name>[, <CP> <city>]".
address = PatternRecognizer(
    supported_entity="STREET_ADDRESS",
    patterns=[Pattern("fr_street",
                      r"(?i)\b(\d{1,4},?\s+)?(rue|avenue|boulevard|bd|chemin|all[ée]e|place|impasse|quai|route)\s+"
                      r"[^,.\n]{2,40}(,\s*\d{5}\s+[^\s,.]+(?:[ -][^\s,.]+)*)?", 0.6)])
analyzer.registry.add_recognizer(address)
# en_core_web_sm does not tag 52 of the 109 signature first names ("Thanks, Victoire") as PERSON
# (10 tagged LOCATION, 42 not detected at all). Signature recognizer -> 0 missed:
signature = PatternRecognizer(supported_entity="PERSON", name="SignatureRecognizer",
                              patterns=[Pattern("signature", r"(?<=Thanks, )[A-ZÀ-Ý][\w'\-]+(?: [A-ZÀ-Ý][\w'\-]+)?", 0.6)])
analyzer.registry.add_recognizer(signature)

# TODO 4 - entities tuned per column (precision check in precision_note.md):
#  * message: DATE_TIME removed -> in messages it only matched order numbers and pieces of phones/IBANs/cards
#             (precision 4/20 overall, 0 real dates in messages). Everything else is real PII typed by customers.
#  * agent_notes: agents only write "Customer born YYYY-MM-DD" (a real birth date = quasi-identifier) and
#             template sentences -> DATE_TIME is the useful entity here; PERSON + EMAIL kept as a safety net.
#             PHONE_NUMBER removed: agents never write phones, and the lenient BE/ES recognizer tagged the
#             birth dates "1991-03-08" as phones too (62 duplicate findings).
ENTITIES_BY_COLUMN = {
    "message": ["PERSON", "EMAIL_ADDRESS", "PHONE_NUMBER", "IBAN_CODE", "CREDIT_CARD", "LOCATION", "STREET_ADDRESS"],
    "agent_notes": ["DATE_TIME", "PERSON", "EMAIL_ADDRESS"],
}
THRESHOLD = 0.4

df = pd.read_csv(DATA, dtype=str, encoding="utf-8").fillna("")
anonymizer = AnonymizerEngine()
operators = {"DEFAULT": OperatorConfig("replace")}          # each finding -> <ENTITY_TYPE>

hits, redacted = [], df.copy()
for i, row in df.iterrows():
    for col, entities in ENTITIES_BY_COLUMN.items():
        text = row[col]
        if not text:
            continue
        results = analyzer.analyze(text=text, language="en", entities=entities, score_threshold=THRESHOLD)
        for r in results:
            hits.append({"ticket_id": row["ticket_id"], "column": col, "entity": r.entity_type,
                         "text": text[r.start:r.end], "score": round(r.score, 2)})
        # TODO 5 - redact with the Anonymizer
        redacted.at[i, col] = anonymizer.anonymize(text=text, analyzer_results=results, operators=operators).text

hits = pd.DataFrame(hits)
hits.to_csv(HERE / "pii_findings.csv", index=False, encoding="utf-8")
redacted.to_csv(HERE / "support_tickets_redacted.csv", index=False, encoding="utf-8")
print(hits.groupby(["column", "entity"]).size().to_string())
print(f"\n{len(hits)} findings in {hits.ticket_id.nunique()} tickets -> support_tickets_redacted.csv ({len(redacted)} rows)")

# Recall check on the phone template: every "call me on <number>" ticket should have a PHONE_NUMBER finding
call = df[df.message.str.contains("call me on", regex=False)]
found = set(hits[(hits.entity == "PHONE_NUMBER")].ticket_id)
missed = call[~call.ticket_id.isin(found)]
print(f"Phone recall: {len(call) - len(missed)}/{len(call)} 'call me on' tickets detected")
if len(missed):
    print(missed.message.str.extract(r"call me on (.*?) any time")[0].head(10).to_string())
