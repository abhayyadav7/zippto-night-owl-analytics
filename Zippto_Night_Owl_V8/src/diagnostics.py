"""Competition extensions. No customer-level exports."""

import numpy as np
import pandas as pd
from scipy.stats import norm


def holm(p):
    p = np.asarray(p, float)
    ix = p.argsort()
    out = np.empty_like(p)
    out[ix] = np.minimum(1, np.maximum.accumulate(p[ix] * np.arange(len(p), 0, -1)))
    return out


def design(a, b):
    se = np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b))
    pooled = np.sqrt(
        ((len(a) - 1) * a.var(ddof=1) + (len(b) - 1) * b.var(ddof=1))
        / (len(a) + len(b) - 2)
    )
    # Marginal, two-sided 5% test. Scenario delta is 10% of the absolute control mean.
    z = norm.ppf(0.975)
    delta = 0.1 * abs(b.mean())
    return [
        (a.mean() - b.mean()) / pooled,
        se,
        (z + norm.ppf(0.8)) * se,
        delta,
        norm.sf(z - delta / se) + norm.cdf(-z - delta / se),
    ]


def extensions(db, f):
    hourly = db.sql("""select city,store_id,hr,band,sum(n) orders,sum(gmv) gross,
       sum(revenue) revenue,sum(rider) rider,sum(packaging) packaging,sum(fixed) fixed,
       sum(cm) cm,sum(cm)/nullif(sum(n),0) unit_cm
       from post group by all order by 1,2,3""").df()
    assert np.isclose(hourly.cm.sum(), f["band"].cm.sum())
    check = db.sql(
        """select count(*) from
    (select store_id,dt,sum(fixed) fixed from post where band='Night' group by all) p
    full join calendar c using(store_id,dt) where abs(p.fixed-c.fixed)>.001 or p.fixed is null or c.fixed is null"""
    ).fetchone()[0]
    assert check == 0
    rows = []
    for field in ["store_id", "city", "network"]:
        q = field if field != "network" else "'All'"
        a = db.sql(
            f"""select {q} as area, count(distinct (store_id,dt)) nights,sum(n) orders,
         sum(cm+fixed) var_cm,sum(fixed) fixed,sum(rider) rider from post where band='Night' group by all"""
        ).df()
        for r in a.itertuples():
            for change in [-0.1, 0, 0.1]:
                unit = (r.var_cm - change * r.rider) / r.orders
                threshold = r.fixed / r.nights / unit if unit > 0 else np.inf
                rows.append(
                    [
                        field,
                        r.area,
                        change,
                        r.nights,
                        r.orders / r.nights,
                        unit,
                        threshold,
                        np.floor(threshold) + 1,
                        r.var_cm - change * r.rider - r.fixed,
                    ]
                )
    thresholds = pd.DataFrame(
        rows,
        columns=[
            "level",
            "area",
            "rider_change",
            "store_nights",
            "actual_per_night",
            "variable_per_order",
            "break_even",
            "minimum_profitable",
            "period_cm",
        ],
    )
    retention = db.sql(
        """with active as (select distinct customer_id,wk from post where band='Night' and n=1),
    origin as (select customer_id,min(wk) cohort from active group by 1),
    counts as (select cohort,count(*) buyers from origin group by 1),
    grid as (select cohort,buyers,wk from counts cross join (select distinct wk from post) where wk>=cohort)
    select g.cohort,g.wk,date_diff('week',g.cohort,g.wk) week_offset,g.buyers,count(a.customer_id) active,
    100.*count(a.customer_id)/g.buyers retained_pct from grid g join origin o on o.cohort=g.cohort
    left join active a on a.customer_id=o.customer_id and g.wk=a.wk group by g.cohort,g.wk,g.buyers order by 1,2"""
    ).df()
    f["weekly_effects"]["p_holm"] = holm(f["weekly_effects"].p)
    f["habit"]["p_holm"] = holm(f["habit"].p)
    names = ["orders", "converted", "sales_per_order", "margin", "variable_cm"]
    eff = f["effects"]
    for family in [names, ["pre", "signup_days"]]:
        mask = eff.metric.isin(family)
        eff.loc[mask, "p_holm"] = holm(eff.loc[mask, "p"])
    f["adjusted"]["p_holm"] = holm(f["adjusted"].p)
    return dict(
        store_hour=hourly,
        break_even=thresholds.sort_values(["level", "area", "rider_change"]),
        cohorts=retention,
    )


MODELS = [
    "Seasonal naive",
    "Expanding weekday mean",
    "3-week moving average",
    "Exponential smoothing",
    "Weekday trend regression",
]


def predict(train, horizon):
    """Rows are weeks and columns are weekdays. Only past rows are passed."""
    n = len(train)
    smooth = train[0].copy()
    for row in train[1:]:
        smooth = 0.4 * row + 0.6 * smooth
    t = np.arange(n) - (n - 1) / 2
    slope = t @ train.mean(axis=1) / (t @ t)
    trend = train.mean(axis=0) + slope * (t[-1] + horizon)
    return np.maximum(
        0,
        np.stack(
            [train[-1], train.mean(axis=0), train[-3:].mean(axis=0), smooth, trend]
        ),
    )


def rolling(a):
    errors = []
    targets = []
    covered = []
    history = []
    for t in range(3, len(a)):
        for j in range(t, min(t + 4, len(a))):
            err = predict(a[:t], j - t + 1) - a[j]
            errors.append(err)
            targets.append(a[j])
            if j == t:
                if len(history) >= 2:
                    radius = np.quantile(history, 0.9, axis=0)
                    covered.append(np.abs(err.sum(axis=1)) <= radius)
                history.append(np.abs(err.sum(axis=1)))
    return np.array(errors), np.array(targets), np.array(covered)


def forecast(db):
    days = (
        db.sql("select city,dt,sum(n) n from post where band='Night' group by all")
        .df()
        .pivot(index="dt", columns="city", values="n")
        .sort_index()
        .fillna(0)
    )
    assert days.index.as_unit("ns").equals(pd.date_range("2026-09-28", periods=56))
    scores = []
    pred = []
    for city in days:
        a = days[city].values.reshape(-1, 7)
        errors, truth, covered = rolling(a)
        mae = np.abs(errors).mean((0, 2))
        k = mae.argmin()
        for i, name in enumerate(MODELS):
            err = errors[:, i]
            scores.append(
                [
                    city,
                    name,
                    mae[i],
                    np.sqrt((err**2).mean()),
                    100 * np.abs(err).sum() / truth.sum(),
                    len(truth),
                    len(covered),
                    100 * covered[:, i].mean(),
                    i == k,
                ]
            )
        radius = np.quantile(abs(errors[:, k].sum(1)), 0.9)
        for h in range(1, 5):
            point = predict(a, h)[k].sum()
            pred.append(
                [
                    city,
                    days.index.max() + pd.Timedelta(days=1 + (h - 1) * 7),
                    MODELS[k],
                    point,
                    max(0, point - radius),
                    point + radius,
                ]
            )
    return dict(
        forecast=pd.DataFrame(
            pred, columns=["city", "week", "model", "orders", "lower", "upper"]
        ),
        backtest=pd.DataFrame(
            scores,
            columns=[
                "city",
                "model",
                "daily_MAE",
                "daily_RMSE",
                "WAPE_pct",
                "fold_targets",
                "coverage_trials",
                "one_week_coverage_pct",
                "selected",
            ],
        ),
    )
