"""Pure V4 decision and metric functions."""

import numpy as np
import pandas as pd
import sqlglot
from sqlglot import exp
from scipy.optimize import milp, Bounds, LinearConstraint
from .core import require

RULES = {
    "Delivered activity": "Only approved delivered rows. scope applies sidebar filters to clean.",
    "Night": "00:00 inclusive to 04:00 exclusive IST. Launch begins 2026-09-28 00:00 IST.",
    "Revenue": "Analyst-defined signed revenue from approved facts. Distinct from net GMV.",
    "Net GMV": "Optional approved facts.net_gmv per order, summed once. Analyst must document refund treatment.",
    "Contribution": "Revenue less rider, packaging and full calendar fixed expenses, including idle nights.",
    "Refund incidence": "Nonzero signed mapped refund total per delivered order, exploratory only.",
    "Exposure": "All unique assignments, including users with no observed orders.",
    "UTC indicator": "Raw timestamps with Z, +0000 or +00:00. Offset-free timestamps have no explicit zone.",
}


def utc_mask(s):
    return (
        s.astype("string")
        .str.strip()
        .str.contains(r"(?:Z|\+00:?00)$", case=False, na=False)
    )


def sources(sql):
    tree = sqlglot.parse_one(sql, read="duckdb")
    return sorted(
        {t.name.lower() for t in tree.find_all(exp.Table)}
        - {t.alias.lower() for t in tree.find_all(exp.CTE)}
    )


def guard(question, sql, raw, orders, result):
    refs = set(sources(sql))
    require(len(result) > 0, "Empty result")
    require(
        np.isfinite(result.select_dtypes("number").to_numpy(dtype=float)).all(),
        "Check undefined values",
    )
    if question == 10:
        require(
            "audit" in refs or orders in refs,
            "Reference recorded removals or the original source.",
        )
    elif question == 11:
        require(orders in refs, "Use the original raw order table for UTC detection.")
    elif question:
        require(
            bool(refs & {"scope", "clean", "ledger", "facts"}),
            "Use approved delivered data or its derived facts.",
        )
        if question == 12:
            require(
                "assigned" in refs,
                "Use approved assignment records, including zero-order users.",
            )
        if question in [6, 7]:
            require(
                "ledger" in refs or "schedule" in refs,
                "Include approved calendar expenses.",
            )
        if question == 1:
            require(len(result) == 1, "Return one overall total.")
        if question in [4, 5, 6, 9]:
            require(
                len(result) >= 2 or result.select_dtypes("number").shape[1] >= 2,
                "Return both comparison periods.",
            )
    return refs


def geo(d, ledger=None):
    x = d.assign(night=d.period.eq("Night").astype(int))
    agg = {"orders": ("oid", "size"), "night": ("night", "sum")}
    if "refund_total" in x:
        x["refunded"] = x.refund_total.ne(0)
        agg["refund_share"] = ("refunded", "mean")
    for c in ["on_time", "net_gmv", "rider", "revenue", "minutes"]:
        if c in x:
            agg[c] = (c, "mean" if c in ["minutes", "on_time"] else "sum")
    out = x.groupby("city").agg(**agg)
    repeat = x.groupby(["city", "uid"]).size().gt(1).groupby(level=0).mean()
    out["repeat_share"] = repeat
    if ledger is not None:
        active = (
            x.assign(date=x.ist.dt.normalize())
            .groupby(["city", "date", "period", "store"])
            .size()
            .rename("active")
        )
        periods = ledger.join(active, on=["city", "date", "period", "store"])
        costs = periods.groupby("city")[["fixed", "margin", "packaging"]].sum()
        costs["utilization"] = periods.active.notna().groupby(periods.city).mean()
        out = out.join(costs, how="outer")
        for k in ["orders", "night", "revenue", "rider", "net_gmv"]:
            if k in out:
                out[k] = out[k].fillna(0)
    return out.reset_index()


def simulate(s, spread, refund, seed, draws=5000):
    rng = np.random.default_rng(seed)
    names = ["volume", "rider", "refund", "gross", "fee", "fixed"]
    values = [s.volume, s.rider, refund, s.gross, s.fee, s.fixed]
    x = pd.DataFrame(
        {
            k: rng.uniform(
                max(0, v - spread[k]),
                min(100 if k in ("refund", "gross") else np.inf, v + spread[k]),
                draws,
            )
            for k, v in zip(names, values)
        }
    )
    x.volume = x.volume.round()
    x["profit"] = (
        x.volume
        * (
            s.basket * (x.gross - s.discount - x.refund) / 100
            + x.fee
            - x.rider
            - s.packaging
        )
        - x.fixed * s.stores * s.nights
    )
    return x


def optimize(s, capacity, productivity, riders, budget, minimum, fees):
    require(
        capacity > 0 and productivity > 0 and s.stores > 0, "Check capacity and stores"
    )
    rows = []
    for fee in fees:
        unit = s.basket * (s.gross - s.discount) / 100 + fee - s.rider - s.packaging
        # fulfilled orders, active stores, riders on each night
        A = [
            [1, -capacity * s.nights, 0],
            [1, 0, -productivity * s.nights],
            [
                s.rider + s.packaging + s.basket * s.discount / 100,
                s.fixed * s.nights,
                0,
            ],
        ]
        r = milp(
            [-unit, s.fixed * s.nights, 0],
            integrality=[1] * 3,
            bounds=Bounds([minimum, 0, 0], [s.volume, s.stores, riders]),
            constraints=LinearConstraint(A, -np.inf, [0, 0, budget]),
        )
        if r.success:
            n, b, _ = np.rint(r.x).astype(int)
            rows.append(
                dict(
                    fee=fee,
                    served=n,
                    stores=b,
                    riders=int(np.ceil(n / (productivity * s.nights))),
                    margin=-r.fun,
                    impact=-r.fun - s.compute()["margin"],
                )
            )
    return pd.DataFrame(rows)


def split_time(d, t):
    times = pd.to_datetime(d[t], utc=True, errors="raise")
    require(times.notna().all(), "Missing event times")
    groups = np.sort(times.unique())
    require(len(groups) >= 10, "At least ten distinct times required")
    return times < groups[int(0.8 * len(groups))]
