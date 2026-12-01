# CTP 4 — Answers to the open questions

## Ex 2 step 5 — Connected as `ana`: what can an analyst still learn about Camille (10423)?

```
 customer_id | first_initial |  email_masked  | birth_decade | country_code | loyalty_tier
       10423 | C.            | c***@orange.fr |         1990 | FR           | gold
       11233 | C.            | c***@orange.fr |         1990 | FR           | gold
```
- **Linkability:** the two accounts have the same masked profile. Only 2 rows in the whole view match `C. / c***@orange.fr / 1990s / FR / gold`, so an analyst can guess that 10423 and 11233 are the same person.
- **Singling out:** that combination is unique to her (k = 1 at person level). Anyone who knows "Camille, orange.fr, born in the 90s" can pick her out.
- **Behaviour:** `analytics.orders` is fully readable, with 9 orders (7 + 2), dates, amounts, a cancelled €736.10 order and her spending level.
- **Conclusion (Ex 2):** masking reduces exposure but does **not** anonymise. The view is still personal data, and the analyst role remains under GDPR (purpose limitation, logging). Possible improvements: drop `email_masked` from the analyst view (analysts need the domain at most) and expose orders through an aggregated view rather than the raw table.

## Ex 3 — Pseudonymisation vs anonymisation (output: `pseudo_kanon_output.txt`)

| Step | Result |
|---|---|
| A: SHA-256(email), dictionary of 600 leaked emails | **604 / 1185** rows re-identified (duplicate accounts share one email) |
| A2: HMAC-SHA256(secret key, email), same attack | **0**: without the 256-bit key the attacker cannot recompute the hashes |
| B0: postal code + birth year + tier | 1079 rows (91.1 %) unique (k = 1) |
| B1: department + decade + tier | 668 rows (56.4 %) unique, 98 % with k < 5 → not enough |
| B2: country + decade + tier | 20 rows (1.7 %) unique, 143 with k < 5 |
| B3: suppress groups with k < 5 | **143 rows lost (12.1 %)**, 1042 kept, 78 groups, min k = 5 |

**Is a hashed email still personal data?** Yes. A plain hash can be reversed with a list of emails. An HMAC cannot be reversed by outsiders, but ShopFast holds the key, so it is pseudonymisation and the GDPR still applies.

**When is an export anonymous enough to leave ShopFast? (3 lines)**
1. When it has no direct identifier and no pseudonym that can be re-linked (no hash and no customer_id), and the quasi-identifiers are generalised so that every group has k ≥ 5 (ideally 10). Small groups are suppressed, and the loss (here 12 %) is documented.
2. When it is published as aggregates (counts per country × decade × tier) rather than rows, and has been checked against linkage with other data the recipient may hold (for example the marketing export) and against homogeneous groups (k-anonymity does not prevent attribute disclosure, which is what l-diversity addresses).
3. When the test has been re-run on the actual extract before each release and the DPO has signed it off. Otherwise it stays pseudonymised personal data and needs a lawful basis plus a contract with the recipient.
