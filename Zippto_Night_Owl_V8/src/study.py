import numpy as np, pandas as pd
from scipy import stats
from .diagnostics import forecast, design


def effect(x, y):
    t = stats.ttest_ind(x, y, equal_var=False)
    ci = t.confidence_interval()
    return [
        x.mean(),
        y.mean(),
        x.mean() - y.mean(),
        100 * (x.mean() - y.mean()) / abs(y.mean()) if y.mean() else np.nan,
        ci.low,
        ci.high,
        t.pvalue,
    ]


COLS = ["free", "control", "difference", "lift_pct", "low95", "high95", "p"]


def study(db):
    u = db.table("users").df().set_index("customer_id").sort_index()
    u["converted"] = (u.orders > 0).astype(float)
    u["signup_days"] = (
        pd.Timestamp("2026-09-28") - pd.to_datetime(u.signup_date)
    ).dt.days
    u["capped"] = u.orders.clip(upper=u.orders.quantile(0.99))
    x, y = [u[u.experiment_group == k] for k in ("free_delivery", "control")]
    rng = np.random.default_rng(20260928)
    rows = []
    for m in [
        "orders",
        "converted",
        "margin",
        "variable_cm",
        "capped",
        "pre",
        "signup_days",
        "sales_per_order",
    ]:

        def values(df):
            if m == "sales_per_order":
                ratio = df.sales.sum() / df.orders.sum()
                return (
                    ratio + (df.sales - ratio * df.orders) / df.orders.mean()
                ).to_numpy()
            return df[m].to_numpy(float)

        a, b = values(x), values(y)

        def boot(df, v):
            out = []
            for _ in range(25):
                ix = rng.integers(len(v), size=(40, len(v)))
                if m == "sales_per_order":
                    out.extend(
                        df.sales.to_numpy()[ix].sum(1) / df.orders.to_numpy()[ix].sum(1)
                    )
                else:
                    out.extend(v[ix].mean(1))
            return np.array(out)

        rows.append(
            [
                m,
                len(a),
                len(b),
                *effect(a, b),
                *design(a, b),
                *np.percentile(boot(x, a) - boot(y, b), [2.5, 97.5]),
            ]
        )
    results = pd.DataFrame(
        rows,
        columns=[
            "metric",
            "assigned_free",
            "assigned_control",
            *COLS,
            "standardized_difference",
            "SE",
            "MDE80",
            "scenario_delta",
            "scenario_power",
            "boot_low",
            "boot_high",
        ],
    )
    week = (
        db.sql(
            "select customer_id,wk,count(*) n from post where band='Night' and n=1 group by all"
        )
        .df()
        .pivot(index="customer_id", columns="wk", values="n")
        .reindex(u.index)
        .fillna(0)
    )

    u["multi_week"] = (week.gt(0).sum(axis=1) >= 2).astype(float)
    u["late_active"] = (week.iloc[:, 4:].sum(axis=1) > 0).astype(float)
    from .competition import adjusted

    def test(v):
        return effect(v.loc[x.index], v.loc[y.index])

    weekly = pd.DataFrame(
        [[str(w.date()), *test(week[w])] for w in week], columns=["week", *COLS]
    )
    tests = {
        "SRM_equal_split": stats.chisquare([len(x), len(y)]).pvalue,
        "city_balance": stats.chi2_contingency(pd.crosstab(u.city, u.experiment_group))[
            1
        ],
        "late_minus_early": test(
            week.iloc[:, 4:].mean(axis=1) - week.iloc[:, :4].mean(axis=1)
        )[-1],
    }
    behavior = u.groupby("converted").agg(
        users=("orders", "size"), before=("pre", "mean"), after=("daytime", "mean")
    )
    behavior["change"] = behavior.after - behavior.before
    strata = u.groupby(["pre", "converted"]).daytime.mean().unstack().dropna()
    weights = u.pre.value_counts().loc[strata.index]
    behavior["standardized_after"] = np.average(strata, axis=0, weights=weights)
    return dict(
        adjusted=adjusted(u),
        habit=pd.DataFrame(
            [[k, *test(u[k])] for k in ["multi_week", "late_active", "daytime"]],
            columns=["metric", *COLS],
        ),
        novelty=pd.DataFrame(
            [test(week.iloc[:, 4:].mean(axis=1) - week.iloc[:, :4].mean(axis=1))],
            columns=COLS,
        ).drop(columns="lift_pct"),
        effects=results,
        weekly_effects=weekly,
        checks=pd.DataFrame([tests]),
        behavior=behavior.reset_index(),
    )
