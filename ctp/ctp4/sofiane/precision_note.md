# Ex 1B — Precision note (20 + 20 findings checked)

1. **DATE_TIME: precision 4/20 = 20 %.** Only the 4 birth dates in `agent_notes` ("Customer born 1991-03-08") are real PII. The other 16 are order numbers (700043…) and pieces of phones, IBANs or cards. In `message` the untuned scan raised 539 DATE_TIME hits and none of them was a real date.
2. **PERSON: precision 19/20 = 95 %.** 19 are real first or full names. 1 is a city ("Robertnec", from an address), which is still PII, just with the wrong label. The small model also failed to tag 52 of the 109 signature first names ("Thanks, Victoire") as PERSON: 10 were tagged LOCATION and 42 were not detected at all. We added a signature recognizer, so 0 are missed now and PERSON goes from 136 to 188 findings.
3. **Tuning:** DATE_TIME only in `agent_notes`, PHONE_NUMBER only in `message`, a BE/ES phone recognizer in POSSIBLE mode (phone recall 95 → 109/109), and a French street-address regex. Result: 578 useful findings instead of 1 011 noisy ones, and `message` and `agent_notes` are reclassified **restricted**.

| Scan | Findings | DATE_TIME (message) | Phones found |
|---|---|---|---|
| Starter (untuned) | 1 011 | 539 (all false) | 104 |
| Tuned (`presidio_scan.py`) | 578 | 0 | 118 (109/109 "call me" tickets) |

Known limits: 14 LOCATION hits are actually first names (wrong label, but they are still redacted). Detection uses an English model on mostly English text, so a French message would need `fr_core_news_sm`.
