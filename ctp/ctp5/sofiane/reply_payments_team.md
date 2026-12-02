**To:** payments team (Paul Girard) · **Cc:** Finance, Sara Martin, Karim Benali · **Date:** 2 Dec 2026 · **Re:** PR `amount` → `amount_cents`

1. **We cannot merge this PR:** `datacontract breaking` returns `ERROR Removed … amount` (exit code 1). It would break `fct_orders`, the Sales dashboard and the Finance report, and it is labelled 1.1.0 although removing a field is a major change (2.0.0).
2. **14 Dec 2026, version 1.1.0 (compatible):** add `amount_cents` as a new *optional* integer, keep `amount` in euros and mark it deprecated in its description. We checked this change: exit code 0.
3. **14 Dec 2026 to 14 Mar 2027, both columns coexist (3 months):** you fill both in every delivery, and we add a contract rule that `amount_cents = ROUND(amount * 100)` on every new row.
4. **By 26 Feb 2027, consumers migrate:** the data team moves `stg_payments` / `fct_orders` to `amount_cents / 100`, then Finance and Sales confirm in writing that their revenue figures are unchanged.
5. **15 Mar 2027, version 2.0.0 (breaking, planned):** `amount` is removed and `amount_cents` becomes required, with its quality rules rewritten in cents (max 200,000, average 5,000 to 50,000). Finance approves the PR; if one consumer is not ready, the date moves, not the rule.
