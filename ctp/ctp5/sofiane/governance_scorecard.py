"""CTP 5 - Exercise 4: compute ShopFast's 7 governance KPIs from the weekly snapshots.
Run from the 05_CTP5 folder:  python governance_scorecard.py
Reads governance_metrics_snapshots.csv, writes governance_kpis.csv.
"""
import pandas as pd

FIRST, LAST = "2026-W43", "2026-W48"
AMBER_MARGIN = 10  # points below target (slide: GREEN >= target, AMBER within 10 points, RED below)

# KPI, definition, numerator column, denominator column, target in %, owner who acts when red
KPIS = [
    ("Ownership coverage", "% of models with a named owner",
     "models_with_owner", "models_total", 95, "CDO"),
    ("Documentation coverage", "% of columns that have a description",
     "columns_documented", "columns_total", 90, "Data steward (Karim Benali)"),
    ("PII protection", "% of personal-data columns masked for analysts",
     "pii_columns_masked_for_analysts", "pii_columns_total", 100, "DPO"),
    ("Quality test pass rate", "% of quality tests that pass",
     "quality_tests_passing", "quality_tests_total", 95, "Head of Data"),
    ("Timeliness", "% of gold loads that finished on time",
     "gold_loads_on_time", "gold_loads_total", 95, "Data engineering lead"),
    ("Access review", "% of open access grants reviewed in the last 90 days",
     "access_grants_reviewed_last_90d", "open_access_grants", 100, "Database administrator"),
    ("DSAR on time", "% of personal-data requests closed within 30 days",
     "dsar_closed_within_30d", "dsar_received", 100, "DPO"),
]

# One action (what, who, when) for each KPI that is RED in the last week
ACTIONS = {
    "Timeliness": "Find the cause of the late W48 gold load and add an alert when a load is not finished on time"
                  " - Data engineering lead - by 11 Dec 2026",
    "Access review": "Review the open grants not reviewed in the last 90 days, revoke those nobody justifies,"
                     " and schedule a monthly review - Database administrator - by 9 Dec 2026",
}


def rag(value, target):
    if pd.isna(value):
        return "N/A"
    if value >= target:
        return "GREEN"
    return "AMBER" if value >= target - AMBER_MARGIN else "RED"


def pct(value):
    return "n/a" if pd.isna(value) else f"{value:.1f}%"


snapshots = pd.read_csv("governance_metrics_snapshots.csv").set_index("week")
rows, trend = [], {}
for kpi, definition, num, den, target, owner in KPIS:
    # a week with denominator 0 (no DSAR received) has no value, not 0%
    values = 100 * snapshots[num] / snapshots[den].where(snapshots[den] > 0)
    status = rag(values[LAST], target)
    if status == "RED" and kpi not in ACTIONS:
        raise SystemExit(f"{kpi} is RED but has no action: add one in ACTIONS")
    trend[kpi] = values.map(pct)
    rows.append({
        "kpi": kpi,
        "definition_plain_words": definition,
        "formula_from_snapshots": f"{num} / {den}",
        "target": f"{target}%",
        "owner_who_acts_when_red": owner,
        "value_W43": pct(values[FIRST]),
        "value_W48": pct(values[LAST]),
        "status_RAG": status,
        "action_if_RED": ACTIONS[kpi] if status == "RED" else "",
    })

result = pd.DataFrame(rows)
result.to_csv("governance_kpis.csv", index=False, encoding="utf-8")
print(result[["kpi", "target", "value_W43", "value_W48", "status_RAG"]].to_string(index=False))
print("\n6-week trend")
print(pd.DataFrame(trend).T.to_string())
