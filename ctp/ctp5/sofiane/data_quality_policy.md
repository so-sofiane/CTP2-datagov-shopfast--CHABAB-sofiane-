# ShopFast — Data Quality Policy (1 page)

**Version** 0.1 (draft) · **Owner** Head of Data · **Approved by the Data Council on** pending · **Review** every 12 months

## 1. Purpose
In November 2026 the payments team switched amounts from euros to cents: every value looked valid, the batch loaded silently, and revenue would have been 100 times too high. This policy makes sure that data used for decisions has an owner, is tested before use, and never changes meaning without notice.

## 2. Scope
**Year 1:** the gold tables (`fct_orders`, `dim_customers`) and the `payments` feed. **Not covered yet:** other silver and raw tables, and personal spreadsheets.

## 3. Principles
- Every gold table has one named owner and one steward.
- Data is tested before it is used, not after a user complains.
- Producers announce changes; a breaking change needs the consumers' approval.
- Errors are fixed at the source, not hidden in dashboards.
- Quality results are visible to everyone who uses the data.

## 4. Standards
| Dimension | Standard | Threshold |
|---|---|---|
| Completeness | Mandatory fields are filled | ≥ 99% of rows |
| Uniqueness | Primary keys have no duplicates | 100% |
| Validity | Values respect the agreed lists, units and ranges (payments: EUR, 0 to 2,000) | 100% for contract rules |
| Timeliness | Gold tables are loaded on time every day | ≥ 95% of loads |

## 5. Roles (RACI)
| Activity | Owner | Steward | Custodian | Data Council |
|---|---|---|---|---|
| Define quality rules | A | R | C | I |
| Run tests and publish results | I | C | A/R | I |
| Fix an error at the source | A | R | C | I |
| Approve a breaking change | A/R | C | C | I |
| Approve this policy and exceptions | C | C | I | A/R |

## 6. Incident handling
| Severity | Example | Action | Alerted | Fixed within |
|---|---|---|---|---|
| High | Wrong amounts, duplicate keys | Stop the load | Owner + consumers, 1 hour | 1 working day |
| Medium | Missing dates or emails | Load and log | Steward, same day | 5 working days |
| Low | Letter case, formatting | Fix in transformation | Steward, weekly report | Next release |

Severity per rule: `ctp/ctp2/sofiane/quality_scorecard.csv`.

## 7. Procedures (in Git)
Tests: `ctp/ctp2/sofiane/gx_orders.py`, `gx_payments.py` · Contract: `ctp/ctp5/sofiane/payments.yaml` · Impact analysis: `ctp/ctp3/sofiane/impact_payments_cents.md`

## 8. Exceptions and review
The Data Council can grant a written exception for 3 months at most, with an owner and an end date. An expired exception counts as an incident.
