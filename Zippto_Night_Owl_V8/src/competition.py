"""Public, post-launch aggregates and user-level robustness checks."""

from itertools import product
import re
import duckdb
import pandas as pd
import numpy as np
from scipy.stats import norm
from .v5 import ROOT

DIMS = ["city", "band", "wk", "experiment_group"]


def cube(db):
    # Recount distinct and repeat buyers separately at each grain.
    chunks = []
    for bits in product([0, 1], repeat=4):
        fields = ", ".join(
            (f"cast({k} as varchar)" if flag else "'All'") + f" as {k}"
            for k, flag in zip(DIMS, bits)
        )
        chunks.append(db.sql(f"""
          with per_buyer as (
          select {fields}, customer_id,sum(n) n,sum(gmv) gross,sum(net_gmv) net,
          sum(cm) cm,sum(timely) timely,sum(refund) refunds
          from post group by all)
          select city,band,wk,experiment_group,sum(n) orders,sum(gross) gross,
          sum(net) net,sum(gross)/sum(n) aov,sum(cm) cm,sum(cm)/sum(n) unit_cm,
          count(customer_id) buyers,100*countif(n>=2)/count(customer_id) repeat_pct,
          100*sum(timely)/sum(n) on_time_pct,100*sum(refunds)/sum(gross) refund_pct
          from per_buyer group by all order by 1,2,3,4""").df())
    return pd.concat(chunks, ignore_index=True)


def adjusted(u):
    # Heteroskedasticity-robust HC3 errors, one row per randomized customer.
    base = pd.get_dummies(
        u[["pre", "signup_days", "city"]], drop_first=True, dtype=float
    )
    z = (base - base.mean()) / base.std()
    arm = u.experiment_group.eq("free_delivery").astype(float)
    X = np.column_stack([np.ones(len(u)), arm, z])
    bread = np.linalg.inv(X.T @ X)
    leverage = np.sum((X @ bread) * X, axis=1)
    rows = []
    for k in [
        "orders",
        "converted",
        "variable_cm",
        "margin",
        "daytime",
        "multi_week",
        "late_active",
    ]:
        y = u[k].to_numpy(float)
        beta = bread @ X.T @ y
        noise = (y - X @ beta) / (1 - leverage)
        se = np.linalg.norm(noise * (X @ bread[:, 1]))
        rows.append(
            [
                k,
                beta[1],
                se,
                beta[1] - 1.96 * se,
                beta[1] + 1.96 * se,
                2 * norm.sf(abs(beta[1] / se)),
            ]
        )
    return pd.DataFrame(
        rows,
        columns=["metric", "adjusted_difference", "HC3_SE", "low95", "high95", "p"],
    )


def lookup(prompt):
    """Compile a single supported question into a parameterized aggregate SELECT."""
    s = prompt.lower()
    if re.search(
        r"[;\d]|--|\b(select|insert|delete|drop|attach|copy|update|union|from|forecast|tomorrow|future|predict|yesterday|last week)\b",
        s,
    ):
        return
    if ("control" in s and "free delivery" in s) or ("by city" in s and "weekly" in s):
        return
    group = (
        "city"
        if re.search(r"by city|cities|each city", s)
        else "wk" if re.search(r"weekly|by week|each week", s) else None
    )
    cities = [
        c for c in ["Bengaluru", "Gurugram", "Hyderabad", "Mumbai"] if c.lower() in s
    ]
    if len(cities) > 1 or (cities and group == "city"):
        return
    if not group and not cities and not ("control" in s or "free delivery" in s):
        return
    if "day" in s and "night" in s:
        return
    terms = {
        "unit_cm": "margin|profit",
        "repeat_pct": "repeat",
        "on_time_pct": "on.time",
        "refund_pct": "refund",
        "aov": "aov|average order",
        "net": "net gmv",
        "gross": "gross gmv",
        "orders": "how many orders|order count|volume|number of orders|^orders |^night orders |^day orders ",
    }
    fields = [k for k, p in terms.items() if re.search(p, s)]
    if len(fields) != 1:
        return
    values = dict(
        city=cities[0] if cities else "All",
        band="Night" if "night" in s else "Day" if "day" in s else "All",
        wk="All",
        experiment_group=(
            "control"
            if "control" in s
            else "free_delivery" if "free delivery" in s else "All"
        ),
    )
    cond = []
    args = []
    for k, v in values.items():
        if k == group:
            cond.append(k + " <> 'All'")
        else:
            cond.append(k + " = ?")
            args.append(v)
    query = (
        "SELECT city, band, wk, experiment_group, "
        + fields[0]
        + " FROM summary WHERE "
        + " AND ".join(cond)
        + " ORDER BY 1,3"
    )
    with duckdb.connect(config={"enable_external_access": False}) as db:
        db.register("summary", pd.read_csv(ROOT / "outputs/summary.csv"))
        result = db.execute(query, args).df()
    return result, query, args


def offline(st):
    data = pd.read_csv(ROOT / "outputs/summary.csv")
    st.info(
        "Verified aggregate mode · 28 Sep to 22 Nov 2026. Store, date and hourly detail require the original ZIP."
    )
    selected = {
        k: st.sidebar.selectbox(label, ["All"] + sorted(set(data[k]) - {"All"}))
        for k, label in zip(DIMS, ["City", "Hour band", "Week", "Experiment group"])
    }

    def pick(by=None):
        mask = np.ones(len(data), bool)
        for k, v in selected.items():
            mask &= data[k] != "All" if k == by else data[k] == v
        return data[mask]

    row = pick()
    if row.empty:
        st.info("No matching deliveries.")
        return
    with st.container(key="kpis"):
        for i, k in enumerate(
            [
                "orders",
                "gross",
                "net",
                "aov",
                "unit_cm",
                "repeat_pct",
                "on_time_pct",
                "refund_pct",
                "cm",
            ]
        ):
            if i % 3 == 0:
                cols = st.columns(3)
            cols[i % 3].metric(
                [
                    "Orders",
                    "GMV · ₹",
                    "Net GMV · ₹",
                    "AOV · ₹",
                    "CM / order · ₹",
                    "Repeat %",
                    "On time %",
                    "Refund %",
                    "Total CM · ₹",
                ][i],
                f"{row.iloc[0][k]:,.2f}",
                border=False,
            )
    from .experience import pulse

    details = data
    for k, v in selected.items():
        details = details[
            (
                (details[k] != "All")
                if v == "All" and k != "experiment_group"
                else (details[k] == v)
            )
        ]
    pulse(details.rename(columns={"orders": "n"}))
    options = [k for k, v in selected.items() if v == "All"]
    detail = row
    if options:
        by = st.selectbox("Drill down", options)
        detail = pick(by)
        st.bar_chart(detail, x=by, y="unit_cm")
    st.dataframe(detail, hide_index=True)
    st.download_button(
        "Download selection", detail.to_csv(index=False), "selection.csv"
    )
