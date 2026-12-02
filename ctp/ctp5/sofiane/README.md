# CTP 5 — Data Contracts, Policies & Metrics — Sofiane CHABAB

| Exercise | Files |
|---|---|
| **1** Write and test the payments contract | `payments.yaml` (lint valid, `history` passes 22/22, `batch_2` fails on the 2 `amount` rules) |
| **2** Block breaking changes | `reply_payments_team.md` (v1.1: exit code 0, proposed v2: exit code 1; migration plan 1.1.0 → 2.0.0) |
| **3** Data quality policy | `data_quality_policy.md` (one page) |
| **4** Governance scorecard | `governance_scorecard.py` → `governance_kpis.csv` (W48: 3 GREEN, 2 AMBER, 2 RED with actions) |
| **5** Maturity assessment | `maturity_assessment.csv` (average 1.7 on 18 Nov → 3.0 on 2 Dec, with evidence) |

Run from the course folder `05_CTP5` with the `shopfast-kit` venv, because the data paths are relative to it:

```
datacontract lint payments.yaml
datacontract test --server history payments.yaml
datacontract test --server batch_2 payments.yaml
python governance_scorecard.py
```
