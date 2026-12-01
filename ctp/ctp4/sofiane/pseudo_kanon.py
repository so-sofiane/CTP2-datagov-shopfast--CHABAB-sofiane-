"""CTP 4 - Exercise 3 (completed): pseudonymisation is not anonymisation.
Part A: an UNSALTED hash of an email can be reversed by anyone who has a list of emails -> use HMAC + secret key.
Part B: k-anonymity of a 'harmless' export (postal code + birth year + tier), then generalise + suppress.
Run:  ..\\shopfast-kit\\.venv\\Scripts\\python.exe pseudo_kanon.py
The HMAC key is read from the env var SHOPFAST_PSEUDO_KEY (kept in a vault / .env outside Git).
"""
import hashlib, hmac, os, re, secrets
from pathlib import Path
import pandas as pd

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "shopfast-kit" / "data"

c = pd.read_csv(DATA / "customers.csv", dtype=str).drop_duplicates()
c["email"] = c["email"].str.strip().str.lower()
c = c[c["email"].notna()].copy()

# ---------- Part A : pseudonymisation ----------
c["email_sha256"] = c["email"].map(lambda e: hashlib.sha256(e.encode()).hexdigest())   # what a junior engineer ships

# TODO A1: HMAC-SHA256 with a SECRET key kept outside Git. Without the key nobody can recompute the hash.
SECRET = os.environ.get("SHOPFAST_PSEUDO_KEY", "").encode()
if not SECRET:
    SECRET = secrets.token_bytes(32)       # demo only: random key for this run (in production: vault / KMS)
    print("(SHOPFAST_PSEUDO_KEY not set: using a random 256-bit key for this run)")
c["email_hmac"] = c["email"].map(lambda e: hmac.new(SECRET, e.encode(), hashlib.sha256).hexdigest())

leaked = pd.read_csv(DATA / "marketing_campaign_export.csv", dtype=str)    # attacker has a list of emails
emails = leaked["email"].dropna().str.strip().str.lower()
lookup = {hashlib.sha256(e.encode()).hexdigest(): e for e in emails}
reid_plain = c["email_sha256"].map(lookup).notna().sum()
print(f"Part A - re-identified with a list of {len(lookup)} emails: plain SHA-256 = {reid_plain} of {len(c)} rows")

# TODO A2: same dictionary attack on email_hmac. The attacker can hash his 600 emails, but SHA-256(email)
# never equals HMAC(key, email); and without the key he cannot compute HMAC(key, email) himself.
reid_hmac = c["email_hmac"].map(lookup).notna().sum()
wrong_key = secrets.token_bytes(32)        # attacker guessing a key: 2^256 possibilities
lookup_guess = {hmac.new(wrong_key, e.encode(), hashlib.sha256).hexdigest(): e for e in emails}
reid_guess = c["email_hmac"].map(lookup_guess).notna().sum()
print(f"Part A - same attack on HMAC = {reid_hmac}; with a guessed key = {reid_guess}")
print("         -> HMAC output depends on a 256-bit secret: the attacker cannot rebuild the dictionary.")
print("         -> Still PSEUDONYMISATION: whoever holds the key (ShopFast) can re-link -> still personal data.\n")

# ---------- Part B : k-anonymity ----------
def year(v):
    m = re.search(r"(\d{4})", str(v))
    return int(m.group(1)) if m else None

COUNTRY = {"FR": "FR", "FRANCE": "FR", "FRA": "FR", "DE": "DE", "GERMANY": "DE", "ALLEMAGNE": "DE", "DEU": "DE",
           "ES": "ES", "SPAIN": "ES", "ESPAGNE": "ES", "BE": "BE", "BELGIUM": "BE", "BELGIQUE": "BE", "BEL": "BE"}
c["birth_year"] = c["birth_date"].map(year)
c["loyalty_tier"] = c["loyalty_tier"].str.strip().str.lower().str.replace("platinium", "platinum")  # same cleaning as analytics
c["country_code"] = c["country"].str.strip().str.upper().map(COUNTRY)
N = len(c)

def report(df, qi, label):
    k = df.groupby(qi, dropna=False)[qi[0]].transform("size")     # k = size of the group each row belongs to
    unique = int((k == 1).sum())
    below5 = int((k < 5).sum())
    print(f"{label:<55} k=1: {unique:>4} ({unique / len(df):5.1%})  k<5: {below5:>4} ({below5 / len(df):5.1%})  "
          f"min k={int(k.min())}  groups={df.groupby(qi, dropna=False).ngroups}")
    return k

qi0 = ["postal_code", "birth_year", "loyalty_tier"]
report(c, qi0, "B0 postal_code + birth_year + tier")

# TODO B1: postal code -> 2-digit department, birth year -> decade
c["department"] = c["postal_code"].str[:2]
c["birth_decade"] = (c["birth_year"] // 10 * 10).astype("Int64")
report(c, ["department", "birth_decade", "loyalty_tier"], "B1 department + decade + tier")

# TODO B2: generalise more: country instead of department
qi2 = ["country_code", "birth_decade", "loyalty_tier"]
k2 = report(c, qi2, "B2 country + decade + tier")

# TODO B3: suppress the remaining rows with k < 5
K = 5
export = c[k2 >= K][qi2]
lost = N - len(export)
report(export, qi2, f"B3 after suppressing groups with k<{K}")
print(f"\nB3 - suppressed {lost} of {N} rows ({lost / N:.1%}); {len(export)} rows kept, "
      f"{export.groupby(qi2).ngroups} groups, every group has >= {K} people.")
export.groupby(qi2).size().rename("n_customers").reset_index().to_csv(HERE / "kanon_export_k5.csv", index=False)
print("Aggregated export (counts per group, no row-level data) -> kanon_export_k5.csv")
