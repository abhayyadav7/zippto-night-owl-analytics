import io, json, sqlite3, time, os, html
from datetime import datetime, timezone
import numpy as np
import pandas as pd
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go
from .core import require, run, clean, validate, pack
from .analysis import Scenario, forecast, models, detect, trial

S = st.session_state


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def initialize(filename):
    S.events = sqlite3.connect(":memory:", check_same_thread=False)
    S.events.execute("create table events(utc,stage,details,rows,seconds)")
    S.loaded = now()
    S.source = filename
    for k in [
        "scenarios",
        "views",
        "charts",
        "decisions",
        "review",
        "checks",
        "attempts",
        "thresholds",
        "snapshots",
    ]:
        S[k] = {}
    S.chat = []
    S.exports = []
    S.revision = 0
    for key in [
        "approved_recipe",
        "excluded",
        "recipe",
        "quality",
        "prior",
        "experiment_summary",
        "forecast_summary",
        "delivery",
        "sla",
        "failed",
        "quality_score",
    ]:
        S.pop(key, None)
    log("Source", filename + " • SHA256 " + S.digest)


def log(stage, details="", rows=None, seconds=None):
    if "events" in S:
        S.events.execute(
            "insert into events values(?,?,?,?,?)",
            (now(), stage, str(details), rows, seconds),
        )


def events():
    return pd.read_sql("select * from events order by rowid desc", S.events)


def frame(k):
    return pd.read_parquet(io.BytesIO(S.tables[k]))


def plot(fig, key=None):
    fig.update_layout(
        height=370,
        margin=dict(l=12, r=12, b=24, t=52),
        colorway=["#07988c", "#7563cc", "#ed9940"],
    )
    st.plotly_chart(
        fig,
        width="stretch",
        key=key,
        config={"displaylogo": False, "toImageButtonOptions": {"scale": 2}},
    )


def orders():
    d = frame("scope")
    if "facts" in S.tables:
        facts = frame("facts")
        f = facts[
            ["oid", "store", "revenue", "rider", "packaging"]
            + (["net_gmv"] if "net_gmv" in facts else [])
        ]
        d = d.drop(
            columns=["store", "revenue", "rider", "packaging", "net_gmv"],
            errors="ignore",
        ).merge(f, on="oid", validate="1:1")
        for k in ["revenue", "rider", "packaging"]:
            d[k] = pd.to_numeric(d[k])
    return d


def needs(key):
    if key not in S.tables:
        st.info(
            {
                "facts": "Approve cost inputs in Profitability first.",
                "assigned": "Approve assignments first.",
            }.get(key, "Approve a cleaning run to continue.")
        )
        st.stop()


def scope_status():
    st.caption(
        "Loaded "
        + S.loaded
        + " • "
        + S.source
        + " • "
        + S.digest[:10]
        + " / revision "
        + str(S.revision)
    )
    if st.button("Refresh current scope"):
        S.pop("last", None)
        st.rerun()
    if "scope" not in S.tables:
        return
    d = orders()
    if d.empty:
        st.info("No matching orders")
        return
    st.subheader("Delivered activity")
    end = pd.Timestamp(S.range_end)
    s = d.ist.dt.normalize()
    current = d[s > end - np.timedelta64(7, "D")]
    prev = d[(s <= end - np.timedelta64(7, "D")) & (s > end - np.timedelta64(14, "D"))]
    for c, (label, fn) in zip(
        st.columns(3),
        [
            ("Orders", len),
            ("Customers", lambda a: a.uid.nunique()),
            ("Night orders", lambda a: a.period.eq("Night").sum()),
        ],
    ):
        a, b = fn(current), fn(prev)
        c.metric(
            label,
            f"{a:,}",
            (
                f"{100*(a/b-1):+.1f}% WoW"
                if b and (end - pd.Timestamp(S.range_start)).days >= 13
                else None
            ),
            border=True,
        )
    st.caption(
        "Last seven calendar days of scope versus preceding seven. Partial data may affect comparisons."
    )
    by = d.groupby("city").size().reset_index(name="orders")
    event = st.plotly_chart(
        px.bar(by, x="city", y="orders", title="Select a city to inspect its calendar"),
        on_select="rerun",
        key="drill",
    )
    if event.selection.points:
        d = d[d.city == event.selection.points[0]["x"]]
    t = d.ist.dt
    a, b = st.columns(2)
    with a:
        plot(
            px.imshow(
                pd.crosstab(t.day_name(), t.hour),
                aspect="auto",
                title="Orders by weekday and IST hour",
                color_continuous_scale="Teal",
            )
        )
    with b:
        plot(
            px.imshow(
                pd.crosstab(t.strftime("%Y-%m"), t.day),
                aspect="auto",
                title="Orders by calendar day",
                color_continuous_scale="Teal",
            )
        )
    if "ledger" in S.tables and not S.arm_filter:
        l = calendar()
        if event.selection.points:
            l = l[l.city == event.selection.points[0]["x"]]
        r = l[["revenue", "rider", "packaging", "fixed"]].sum()
        plot(
            go.Figure(
                go.Waterfall(
                    x=[*r.index, "margin"],
                    measure=["relative"] * 4 + ["total"],
                    y=[r.revenue, -r.rider, -r.packaging, -r.fixed, 0],
                )
            ).update_layout(title="Contribution bridge")
        )
        plot(
            px.line(
                l.groupby("date", as_index=False).margin.sum(),
                x="date",
                y="margin",
                title="Daily contribution",
            )
        )


def calendar():
    d = frame("ledger")
    mask = d.date.dt.date.between(S.range_start, S.range_end)
    if S.city_filter:
        mask &= d.city.isin(S.city_filter)
    if S.period_filter:
        mask &= d.period.isin(S.period_filter)
    return d[mask]


def scenario(break_even=False):
    st.warning(
        "Hypothetical model • no demand response is inferred. Enter a common currency for all inputs."
    )
    st.caption(
        "Revenue = basket × gross margin share + delivery fee. Variable expense = rider + packaging + basket discount. Fixed expense = cost per store-night × stores × nights, including idle nights. Profit here is contribution before other overhead."
    )
    level = st.radio("Planning unit", ["City", "Single store"], horizontal=True)
    name = st.text_input("Scenario name")
    defaults = {}
    existing = None
    if "ledger" in S.tables and not S.arm_filter:
        l = calendar().query("period=='Night'")
        col = "city" if level == "City" else "store"
        selected = st.selectbox(
            "Inspect historical night coverage", l[col].unique(), index=None
        )
        if selected is not None:
            v = l[l[col] == selected]
            st.write(
                {
                    "Store-nights": len(v),
                    "Fixed expense": v.fixed.sum(),
                    "Contribution": v.margin.sum(),
                }
            )
            if st.checkbox("Use exact historical fixed expense, including idle nights"):
                existing = v
            st.caption(
                "Enter the full store-night count as stores × nights. For irregular schedules use average fixed cost and a single equivalent duration."
            )
    labels = [
        "Basket value",
        "Delivery fee",
        "Rider per order",
        "Packaging per order",
        "Fixed per night per store",
        "Discount %",
        "Gross margin %",
        "Total orders",
        "Active stores",
        "Nights",
    ]
    cols = st.columns(3)
    for i, (k, label) in enumerate(zip(Scenario.model_fields, labels)):
        if existing is not None and k in ["fixed", "stores", "nights"]:
            defaults[k] = {
                "fixed": float(existing.fixed.mean()),
                "stores": 1,
                "nights": len(existing),
            }[k]
            continue
        defaults[k] = (
            1
            if k == "stores" and level == "Single store"
            else cols[i % 3].number_input(
                label,
                min_value=1 if i > 7 else 0 if i == 7 else 0.0,
                max_value=100.0 if i in (5, 6) else None,
            )
        )
    sim = Scenario(**defaults)
    out = sim.compute()
    if break_even:
        for col, k in zip(
            st.columns(3), ["break_even_orders", "required_revenue", "minimum_fee"]
        ):
            col.metric(
                k.replace("_", " ").title(), "—" if out[k] is None else f"{out[k]:,.2f}"
            )
        upper = max(1, defaults["volume"], out["break_even_orders"] or 0)
        n = np.linspace(0, upper * 1.25, 60)
        plot(
            px.line(
                pd.DataFrame(
                    {
                        "orders": n,
                        "Contribution": n * out["unit_contribution"]
                        - out["fixed_cost"],
                        "Zero": 0,
                    }
                ),
                x="orders",
                y=["Contribution", "Zero"],
                title="Break-even by planned order volume",
            )
        )
        if existing is not None:
            st.caption(
                "Equivalent planning basis uses one unit per historical store-night at its mean fixed cost."
            )
    if out["unit_contribution"] <= 0:
        st.warning(
            "No positive-volume profit is possible under these assumptions. A blank break-even means fixed costs cannot be recovered."
        )
    if st.button(
        "Save scenario", disabled=not name or name in ["Current inputs", "None"]
    ):
        S.scenarios[name] = dict(**defaults, **out)
        log("Scenario", name)
    compare = pd.DataFrame({**S.scenarios, "Current inputs": {**defaults, **out}}).T
    st.dataframe(compare.T)
    if S.scenarios:
        base = st.selectbox("Hypothetical baseline", list(S.scenarios))
        st.dataframe(
            compare[["revenue", "margin"]].subtract(
                compare.loc[base, ["revenue", "margin"]]
            )
        )
    plot(
        px.bar(
            compare,
            y=["revenue", "margin", "fixed_cost", "variable_cost"],
            barmode="group",
            title="Scenario comparison",
        )
    )
    sensitivity = pd.DataFrame(
        [
            dict(
                cost=k,
                change=int(round((v - 1) * 100)),
                margin=sim.model_copy(update={k: defaults[k] * v}).compute()["margin"],
            )
            for k in ["rider", "fixed", "packaging"]
            for v in np.linspace(0.5, 1.5, 21)
        ]
    )
    plot(
        px.line(
            sensitivity,
            x="change",
            y="margin",
            color="cost",
            title="Cost sensitivity • percentage change",
        )
    )


def decision():
    st.caption(
        "Compare each plan with an approved snapshot or an explicitly hypothetical scenario."
    )
    for action in [
        "Continue night delivery",
        "Reduce operating hours",
        "Modify delivery fees",
        "Optimize store availability",
        "Reduce operating costs",
        "Run additional experiments",
    ]:
        with st.expander(action):
            old = S.decisions.get(action, {})
            options = ["None"] + list(S.scenarios)
            chosen = st.selectbox(
                "Scenario",
                options,
                index=options.index(old.get("scenario", "None")),
                key="plan" + action,
            )
            if chosen in S.scenarios:
                st.write(S.scenarios[chosen])
            evidence = st.text_area(
                "Evidence, assumptions and recommendation",
                old.get("memo", ""),
                key="memo" + action,
            )
            S.decisions[action] = dict(scenario=chosen, memo=evidence)
    st.dataframe(pd.DataFrame(S.decisions).T)
    for k, v in S.cards.items():
        st.write(k, v[2], v[3], v[4])


def intelligence():
    d = orders().sort_values("ist")
    if d.empty:
        return
    cutoff = st.slider("Inactivity threshold in days", 1, 180, 30)
    v = d.groupby("uid").agg(
        last=("ist", "max"),
        frequency=("oid", "size"),
        first_period=("period", "first"),
        last_period=("period", "last"),
    )
    v["recency"] = (pd.Timestamp(S.range_end) - v["last"].dt.normalize()).dt.days
    v["segment"] = np.select(
        [v.recency >= cutoff, v.frequency > 1],
        ["Inactive", "Active repeat"],
        "Active single",
    )
    st.caption(
        "Inactivity is a churn proxy at the selected end date. Migration compares first and last observed order. Frequency counts orders in scope."
    )
    if "facts" in S.tables:
        v["monetary"] = d.groupby("uid").revenue.sum()
        months = st.slider("Projection months", 1, 24, 6)
        v["projected_value"] = (
            v.monetary * 30 * months / ((S.range_end - S.range_start).days + 1)
        )
        st.caption(
            "Revenue run-rate proxy for lifetime value assumes unchanged monthly spend and no churn, discounting or acquisition costs."
        )
    else:
        st.info("Approve revenue facts for monetary and projected value measures.")
    st.dataframe(
        v.groupby("segment")
        .mean(numeric_only=True)
        .join(v.segment.value_counts().rename("customers"))
    )
    plot(
        px.imshow(
            pd.crosstab(v.first_period, v.last_period),
            text_auto=True,
            title="Customer migration",
        )
    )
    plot(
        px.imshow(
            pd.crosstab(
                d.ist.dt.day_name(), d.ist.dt.hour, values=d.uid, aggfunc="nunique"
            ),
            aspect="auto",
            title="Distinct active customers",
        )
    )


def advanced_ab(d, a, free, control):
    st.subheader("Assignment diagnostics")
    ratio = st.slider("Planned free-delivery share", 0.01, 0.99, 0.50)
    mde = st.number_input(
        "Minimum detectable orders per user", min_value=0.001, value=0.1, format="%.3f"
    )
    n = d[d.period == "Night"].copy()
    from .enterprise import exposure

    exposure(a, n, free, control)
    z = a.assign(counts=a.uid.map(n.uid.value_counts()).fillna(0))
    st.caption(
        "All assigned users retained. SRM uses the planned split. 1,000 within-arm bootstrap draws give a 95% difference interval. Normal approximation uses pooled variance, two-sided 5% alpha and 80% target power."
    )
    if z.arm.value_counts().min() >= 2:
        stats = trial(*(z[z.arm == g].counts for g in [free, control]), ratio, mde)
        st.write(stats)
        if stats["SRM p"] < 0.05:
            st.warning(
                "Possible sample ratio mismatch. Investigate before interpreting effects."
            )
        if min(z.arm.value_counts()) < 10:
            st.warning("Small groups make inference unstable.")
    st.caption(
        "Exploratory order-city and week breakdowns use the full assignment denominator. They do not estimate effects among city residents."
    )
    for k in ["city", "week"]:
        n["week"] = n.ist.dt.to_period("W").dt.start_time
        t = (
            n.merge(a[["uid", "arm"]], on="uid")
            .groupby([k, "arm"])
            .size()
            .unstack(fill_value=0)
            .reindex(columns=[free, control], fill_value=0)
            .div(a.arm.value_counts(), axis=1)
        )
        if not t.empty:
            plot(
                px.bar(t, barmode="group", title="Night orders per assignment by " + k)
            )


def lab():
    st.warning(
        "Exploratory estimates only. Sixteen weeks cannot establish long-term seasonality. Verify complete coverage before modeling. Missing bins within observed dates count as zero."
    )
    d = orders()
    city = st.selectbox("City within scope", d.city.unique(), index=None)
    if city is not None:
        d = d[d.city == city]
    target = st.selectbox(
        "Target",
        [
            "Daily orders",
            "Hourly orders",
            "Hourly riders",
            "Revenue",
            "Refund risk",
            "Repeat purchase",
        ],
    )
    if d.empty:
        return
    if target == "Revenue":
        needs("facts")
    if target == "Refund risk" and "refund_total" not in d:
        st.info("Map eligible refund events first.")
        return
    if target in ["Repeat purchase", "Refund risk"]:
        from sklearn.ensemble import RandomForestClassifier
        from sklearn.metrics import brier_score_loss, roc_auc_score

        st.caption(
            "Predict a repeat within seven days from the first observed order, or a nonzero eventual refund. Only city, hour and weekday at purchase enter the model. Confirm mature outcomes. Repeat training excludes the seven-day boundary before holdout."
        )
        d = d.sort_values("ist").copy()
        gap = pd.Timedelta(days=7)
        if target == "Refund risk":
            gap = pd.Timedelta(
                days=st.number_input(
                    "Verified refund observation window in days", 1, 365, 30
                )
            )
            d = d[d.ist <= d.ist.max() - gap].copy()
        if target == "Repeat purchase":
            d["target"] = d.groupby("uid").ist.shift(-1).sub(d.ist).le(gap)
            d = d.drop_duplicates("uid").loc[lambda x: x.ist <= d.ist.max() - gap]
        else:
            d["target"] = d.refund_total.ne(0)
        if not st.checkbox("I verified outcome maturity and exposure windows"):
            return
        split = d.ist.quantile(0.8)
        train = d[d.ist < split - gap]
        test = d[d.ist >= split]
        require(
            train.target.nunique() == 2 and len(test) > 1,
            "Need both training classes and a later test period",
        )

        def features(x):
            return pd.get_dummies(
                pd.DataFrame(
                    dict(city=x.city, hour=x.ist.dt.hour, weekday=x.ist.dt.weekday)
                ),
                columns=["city"],
            )

        if st.button("Fit risk model"):
            x = features(train)
            model = RandomForestClassifier(
                n_estimators=50, min_samples_leaf=10, max_depth=8, random_state=42
            ).fit(x, train.target)
            prob = model.predict_proba(
                features(test).reindex(columns=x.columns, fill_value=0)
            )[:, 1]
            st.write(
                {
                    "Brier loss": brier_score_loss(test.target, prob),
                    "AUC": (
                        roc_auc_score(test.target, prob)
                        if test.target.nunique() > 1
                        else None
                    ),
                }
            )
            plot(
                px.bar(
                    test.assign(predicted=prob)
                    .groupby("city")[["target", "predicted"]]
                    .mean(),
                    barmode="group",
                    title="Observed and predicted rates",
                )
            )
            st.dataframe(pd.Series(model.feature_importances_, index=x.columns))
        return
    hourly = target.startswith("Hourly")
    scale = (
        st.number_input("Orders per rider-hour", min_value=0.1, value=1.0)
        if target == "Hourly riders"
        else 1
    )
    g = d.set_index("ist").resample("h" if hourly else "D")
    series = g.revenue.sum() if target == "Revenue" else g.size() / scale
    selected = st.multiselect("Compare models", models, default=models[:1])
    horizon = st.slider("Future periods", 1, 48, 7)
    st.caption(
        "First 80% trains the model, last 20% tests it. Only calendar and trend features or historical series are used. Future refit uses all observations. Bands use the 90th percentile absolute holdout error and have no guaranteed coverage. Rider units are workload equivalents."
    )
    if st.button("Train and compare") and selected:
        bar = st.progress(0)
        scores = {}
        for i, name in enumerate(selected):
            try:
                df, scores[name], imp = forecast(series, name, horizon, hourly)
                plot(px.line(df, title=name))
                if imp:
                    st.write("Holdout model coefficients or tree importance", imp)
                st.download_button(
                    "Forecast CSV • " + name, df.to_csv(), "forecast.csv"
                )
            except ValueError as e:
                st.warning(str(e))
            bar.progress((i + 1) / len(selected))
        st.dataframe(pd.DataFrame(scores).T)
        S.forecast_summary = str((target, city, S.context, scores))
        log("Forecast", S.forecast_summary)


def rider():
    d = orders()
    st.caption(
        "Select an existing duration field in minutes. On-time uses the analyst-entered inclusive SLA."
    )
    col = st.selectbox("Duration column", d.columns, index=None)
    if col:
        sla = st.number_input("SLA minutes", min_value=0.1, value=30.0)
        m = pd.to_numeric(d[col], errors="coerce")
        require(m.ge(0).all() and m.notna().all(), "Review missing or negative minutes")
        S.delivery = col
        S.sla = sla
        t = (
            d.assign(minutes=m, on_time=m <= sla)
            .groupby("city")
            .agg(
                mean_minutes=("minutes", "mean"),
                on_time_share=("on_time", "mean"),
                orders=("oid", "size"),
            )
        )
        t["orders_per_delivery_hour"] = 60 / t.mean_minutes.replace(0, np.nan)
        st.dataframe(t)
        st.caption("Throughput uses summed delivery time and excludes idle time.")
    plot(px.histogram(x=d.ist.dt.hour, nbins=24, title="Hourly demand"))
    if "facts" in S.tables:
        plot(px.histogram(d, x="rider", title="Rider expense per order"))


def store():
    needs("facts")
    if S.arm_filter:
        st.info("Clear arm filters to include full fixed costs.")
        return
    d = orders()
    l = calendar()
    d["date"] = d.ist.dt.normalize()
    l = l.merge(
        d.groupby(["store", "date", "period"]).size().reset_index(name="orders"),
        how="left",
        on=["store", "date", "period"],
    ).fillna({"orders": 0})
    l["active"] = l.orders > 0
    st.caption("Utilization is the share of scheduled periods with at least one order.")
    st.dataframe(
        l.groupby("store").agg(
            orders=("orders", "sum"),
            fixed=("fixed", "sum"),
            utilization=("active", "mean"),
            margin=("margin", "sum"),
        )
    )
    plot(
        px.bar(
            l[l.period == "Night"].groupby("store").margin.sum(),
            title="Night contribution",
        )
    )
    plot(
        px.line(
            l.groupby(["date", "store"], as_index=False).orders.sum(),
            x="date",
            y="orders",
            color="store",
            title="Store trends",
        )
    )


def series_data():
    d = orders()
    d["day"] = d.ist.dt.normalize()
    d["missing"] = d.isna().sum(axis=1)
    g = d.groupby("day")
    idx = pd.date_range(S.range_start, S.range_end)
    x = pd.DataFrame(
        {
            "Orders": g.size().reindex(idx, fill_value=0),
            "Missing cells": g.missing.sum(),
        }
    )
    if "refund_total" in d:
        x["Refund %"] = d.refund_total.ne(0).groupby(d.day).mean() * 100
    if "facts" in S.tables:
        x["Rider cost"] = g.rider.mean()
        x["Revenue"] = g.revenue.sum()
        if not S.arm_filter:
            l = (
                calendar()
                .groupby("date")[["margin", "fixed", "rider", "packaging"]]
                .sum()
            )
            x["Contribution"] = l.margin
            x["Operating cost"] = l[["fixed", "rider", "packaging"]].sum(axis=1)
    if S.get("delivery") in d:
        m = pd.to_numeric(d[S.delivery], errors="coerce")
        x["Minutes"] = m.groupby(d.day).mean()
        x["On-time %"] = m.le(S.sla).where(m.notna()).groupby(d.day).mean() * 100
    return x


def anomalies():
    x = series_data()
    st.caption(
        "Observed daily values only. Configure duration in Rider Intelligence, refund events in Cleaning and costs in Profitability. Missing cells count all scoped order fields. No records are deleted."
    )
    col = st.selectbox("Signal", x.columns)
    method = st.selectbox("Method", ["Z-score", "IQR", "Rolling", "Isolation Forest"])
    k = st.number_input(
        "Contamination %" if method == "Isolation Forest" else "Spread multiplier",
        0.1,
        49.0,
        2.0,
    )
    window = st.slider("Prior days with observations", 2, 30, 7)
    st.caption(
        "Flag outside mean ± k standard deviations, quartiles ± k IQR, or prior rolling mean ± k standard deviations. Isolation Forest flags negative decision scores."
    )
    if x[col].count() < 3:
        st.info("Need at least three observations.")
        return
    t = detect(x[col], method, k, window)
    fig = px.line(t, y=[c for c in t if c not in ["flag", "score"]])
    flagged = t[t.flag]
    fig.add_scatter(x=flagged.index, y=flagged.value, mode="markers", name="Review")
    plot(fig)
    st.dataframe(flagged)
    review = st.text_area("Analyst review")
    if st.button("Record review"):
        log(
            "Anomaly review",
            (S.context, col, method, k, window, flagged.index.tolist(), review),
        )


def alerts():
    st.caption(
        "Evaluated on demand against the latest scoped day. Configure SLA, refund and cost inputs to unlock additional signals."
    )
    if "scope" not in S.tables:
        st.info("Approve cleaning to enable daily rules.")
        return
    x = series_data()
    col = st.selectbox("Signal", list(x.columns) + ["Quality score"])
    op = st.radio(
        "Trigger",
        ["Below", "Above", "Daily drop greater than", "Daily rise greater than"],
    )
    cutoff = st.number_input("Threshold in signal units", value=0.0)
    if st.button("Save alert"):
        S.thresholds[col] = (op, cutoff)
    st.write(S.thresholds)
    if st.button("Clear rules"):
        S.thresholds = {}
        st.rerun()
    evaluate(x)


def evaluate(x=None):
    if not S.thresholds or "scope" not in S.tables:
        return
    if x is None:
        x = series_data()
    for col, (op, k) in S.thresholds.items():
        v = (
            pd.Series([S.get("quality_score", np.nan)])
            if col == "Quality score"
            else x.get(col, pd.Series(dtype=float))
        )
        if op.startswith("Daily"):
            v = v.diff() * (1 if "rise" in op else -1)
        if v.empty or pd.isna(v.iloc[-1]):
            st.caption(col + " • unavailable")
            continue
        n = v.iloc[-1]
        if n < k if op == "Below" else n > k:
            from .enterprise import flag

            flag(col, f"{n:.2f} {op} {k}", S.get("severity", "Warning"))
            st.warning(f"{col} • {n:.2f} • {op} {k}")


def quality():
    import polars as pl

    k = st.selectbox("Source", list(S.raw))
    d = frame(k)
    if d.empty:
        return
    cols = list(d)
    nulls = pl.from_pandas(d).null_count().to_pandas().T
    nulls.columns = ["missing"]
    nulls["type"] = d.dtypes.astype(str)
    nulls["distinct"] = d.nunique()
    st.dataframe(nulls)
    plot(
        px.imshow(
            d.head(200).isna().astype(int).T,
            aspect="auto",
            title="Missing cells • first 200 records",
        )
    )
    expected = st.text_input("Required columns, comma separated")
    missing = set(filter(None, map(str.strip, expected.split(",")))) - set(cols)
    if missing:
        st.warning("Absent fields • " + str(missing))
    uid = st.selectbox("Uniqueness key", cols, index=None)
    stamp = st.selectbox("ISO timestamp", cols, index=None)
    domain = st.selectbox("Field with allowed values", cols, index=None)
    values = (
        st.multiselect("Allowed values", d[domain].dropna().unique()) if domain else []
    )
    fk = st.selectbox("Foreign key", cols, index=None)
    checks = {
        "Completeness": d.notna().mean(axis=1),
        "Uniqueness": ~d.duplicated(subset=uid),
        "Consistency": ~d.astype("string")
        .apply(lambda s: s.str.strip().ne(s).fillna(False))
        .any(axis=1),
    }
    if expected:
        checks["Schema"] = pd.Series(not missing, index=d.index)
    if stamp:
        checks["Timestamp"] = pd.to_datetime(
            d[stamp], format="ISO8601", utc=True, errors="coerce"
        ).notna()
    if domain and values:
        checks["Validity"] = d[domain].isin(values)
    if fk:
        other = st.selectbox("Reference", list(S.raw))
        ref = frame(other)
        key = st.selectbox("Parent key", ref.columns)
        checks["Integrity"] = d[fk].notna() & d[fk].isin(ref[key].dropna())
    st.caption(
        "Weighted mean of pass percentages. Completeness uses populated cells, uniqueness counts first occurrences, consistency checks surrounding whitespace. Unconfigured tests are excluded."
    )
    results = pd.DataFrame(checks).astype(float)
    weights = pd.Series({c: st.slider(c + " weight", 0, 10, 1) for c in checks})
    require(weights.sum() > 0, "Choose at least one positive weight")
    report = pd.DataFrame({"pass %": results.mean() * 100, "weight": weights})
    score = np.average(report["pass %"], weights=weights)
    st.metric("Quality score", f"{score:.1f} / 100")
    st.dataframe(report)
    st.dataframe(d[results.min(axis=1) < 1].head(200))
    with st.expander("Duplicate candidates"):
        st.dataframe(d[d.duplicated(subset=uid, keep=False)].head(200))
    st.download_button("Quality CSV", report.to_csv(), "quality.csv")
    if st.button("Record quality review"):
        S.quality_table = k
        S.quality_score = score
        if score < S.gate:
            from .enterprise import flag

            flag("Quality gate", str(score))
        S.quality = (
            str(
                (
                    k,
                    expected,
                    uid,
                    stamp,
                    domain,
                    values,
                    fk,
                    (other, key) if fk else None,
                    score,
                )
            )
            + "\n"
            + report.to_string()
        )
        log("Validation", S.quality, len(d))


def pipeline():
    import pyarrow.parquet as pq

    st.caption(
        "Raw → Validation → Cleaning → Transformation → DuckDB → Analytics → Dashboard → Report"
    )
    hist = events()
    stages = [
        "Source",
        "Validation",
        "Cleaning",
        "Transformation",
        "DuckDB",
        "Analytics",
        "Dashboard",
        "Report",
    ]
    for col, stage in zip(st.columns(4) + st.columns(4), stages):
        part = hist[hist.stage == stage]
        col.metric(stage, "Recorded" if len(part) else "Pending", border=True)
    st.caption(
        "Stages show recorded events across this session. Configure rules and approve changes in Data Cleaning. SQL and reports always require manual review."
    )
    counts = {
        k: pq.ParquetFile(io.BytesIO(v)).metadata.num_rows for k, v in S.tables.items()
    }
    st.dataframe(pd.Series(counts, name="Rows"))
    st.dataframe(hist)
    if "excluded" in S:
        st.download_button(
            "Excluded source record numbers",
            S.excluded.to_csv(index=False),
            "excluded.csv",
        )
    st.download_button("Audit CSV", hist.to_csv(index=False), "lineage.csv")
    if "recipe" in S:
        st.download_button(
            "Export cleaning recipe",
            json.dumps({"digest": S.digest, "config": S.recipe}),
            "recipe.json",
        )
    uploaded = st.file_uploader("Replay earlier recipe", type="json")
    recipe = S.get("recipe")
    if uploaded:
        doc = json.loads(uploaded.getvalue())
        require(doc["digest"] == S.digest, "Checksum mismatch")
        recipe = doc["config"]
    if recipe and st.button("Retry cleaning and stage for review"):
        start = time.perf_counter()
        k, m, rules, ref, rm = json.loads(recipe)
        r = (
            frame(ref)[list(rm.values())].rename(columns={v: k for k, v in rm.items()})
            if ref
            else None
        )
        d, a = clean(frame(k), m, rules, r)
        validate(d)
        S.replayed = (recipe, d, a)
        log("Validation", recipe, len(d), time.perf_counter() - start)
    if "replayed" in S:
        recipe, d, a = S.replayed
        st.code(recipe)
        st.dataframe(a)
        st.dataframe(d.head())
        if st.button("Approve replay and reset downstream analysis"):
            approve(recipe, d, a)
            S.pop("replayed")
            st.rerun()


def approve(recipe, d, a):
    from .enterprise import invalidate

    start = time.perf_counter()
    k = json.loads(recipe)[0]
    require(
        not S.gate
        or (S.get("quality_table") == k and S.get("quality_score", 0) >= S.gate),
        "Record a passing quality review for the source table.",
    )
    invalidate()
    S.presets = {}
    S.proofs = []
    removed = frame(k).index.difference(d.index)
    S.excluded = pd.DataFrame({"source_record_1_based": removed + 1})
    S.tables = {**S.raw, "clean": pack(d), "audit": pack(a)}
    S.approved_recipe = recipe
    S.recipe = recipe
    S.revision += 1
    for key in [
        "basis",
        "last",
        "preview",
        "result",
        "prior",
        "forecast_summary",
        "experiment_summary",
        "delivery",
        "sla",
    ]:
        S.pop(key, None)
    for key in ["assigned", "facts", "schedule"]:
        S.saved.pop(key, None)
    for key in ["answers", "cards", "attempts", "snapshots"]:
        S[key] = {}
    S.exports = []
    S.log.append(recipe + "\n" + a.to_string(index=False))
    log("Cleaning", S.log[-1], len(d))
    log(
        "Transformation",
        "IST, launch, period and configured mappings • revision " + str(S.revision),
        len(d),
        time.perf_counter() - start,
    )


def execute(sql, tables, plan=False):
    start = time.perf_counter()
    try:
        d = run(sql, tables, plan=plan)
        log("DuckDB", S.context + "\n" + sql, len(d), time.perf_counter() - start)
        return d
    except Exception as e:
        log("Error", type(e).__name__, seconds=time.perf_counter() - start)
        raise


def figure(cfg):
    table, x, y, agg, group, field, values, kind = cfg
    d = frame(table)
    if field and values:
        d = d[d[field].isin(values)]
    axes = [x] + ([group] if group else [])
    require(
        y not in axes and len(set(axes)) == len(axes), "Choose distinct axes and group"
    )
    if agg == "count":
        d = d.groupby(axes, dropna=False).size().reset_index(name=y)
    else:
        d = d.copy()
        d[y] = pd.to_numeric(d[y], errors="raise")
        if agg != "raw":
            d = d.groupby(axes, as_index=False, dropna=False)[y].agg(agg)
    require(0 < len(d) <= 15000, "Filter or aggregate to 1–15,000 rows")
    if kind == "Heatmap":
        require(group and agg != "raw", "Select a group and aggregation")
        return px.imshow(d.pivot(index=group, columns=x, values=y), aspect="auto")
    if kind == "Waterfall":
        return go.Figure(go.Waterfall(x=d[x], y=d[y]))
    if kind == "Treemap":
        return px.treemap(d, path=axes, values=y)
    if kind == "Pie":
        return px.pie(d, names=x, values=y, color=group)
    if kind == "Histogram":
        return px.histogram(d, x=y, color=group)
    return getattr(px, kind.lower())(d, x=x, y=y, color=group)


def builder():
    import pyarrow.parquet as pq

    table = st.selectbox("Dataset", list(S.tables))
    fields = pq.read_schema(io.BytesIO(S.tables[table])).names
    kind = st.selectbox(
        "Chart",
        [
            "Bar",
            "Line",
            "Pie",
            "Scatter",
            "Box",
            "Histogram",
            "Heatmap",
            "Treemap",
            "Funnel",
            "Waterfall",
        ],
    )
    x = st.selectbox("X", fields, index=None)
    y = st.selectbox("Y", fields, index=None)
    agg = st.selectbox(
        "Aggregation", ["count", "sum", "mean", "median", "min", "max", "raw"]
    )
    group = st.selectbox("Group", fields, index=None)
    field = st.selectbox("Filter", fields, index=None)
    values = (
        st.multiselect("Keep values", frame(table)[field].dropna().unique())
        if field
        else []
    )
    if not x or not y:
        return
    st.caption(
        "Count uses row count labeled by Y. Use raw for distributions. Histogram bins Y. Waterfall uses X and Y only."
    )
    cfg = [table, x, y, agg, group, field, values, kind]
    fig = figure(cfg)
    plot(fig)
    name = st.text_input("Chart name")
    if st.button("Save chart", disabled=not name):
        S.charts[name] = cfg
        log("Dashboard", cfg)
    if st.button("Approve chart snapshot for HTML report", disabled=not name):
        S.snapshots[name] = (
            S.context,
            fig.to_html(full_html=False, include_plotlyjs=False),
        )
        log("Dashboard", "Snapshot " + name)


def views():
    st.caption(
        "Select in display order. Remove and reselect a widget to move it to the end."
    )
    name = st.selectbox("View", ["New"] + list(S.views))
    title = st.text_input("View name", "" if name == "New" else name)
    available = ["KPI • " + k for k in S.cards] + ["Chart • " + k for k in S.charts]
    widgets = st.multiselect(
        "Widgets",
        available,
        default=[k for k in S.views.get(name, []) if k in available],
        key="view" + name + str(S.revision),
    )
    if st.button("Save view", disabled=not title or title == "New"):
        S.views[title] = widgets
        log("Dashboard", widgets)
    if st.button("Restore default views"):
        S.views = {}
        st.rerun()
    st.download_button(
        "Export configuration",
        json.dumps({"charts": S.charts, "views": S.views}, default=str),
        "dashboard.json",
    )
    for i, w in enumerate(widgets):
        kind, k = w.split(" • ", 1)
        if kind == "KPI":
            st.metric(k, S.cards[k][2], border=True)
            st.caption(S.cards[k][4])
        else:
            st.subheader(k)
            plot(figure(S.charts[k]), "custom" + str(i))


def tracker(titles):
    statuses = {
        "Inspection": S.get("inspected", False),
        "Cleaning approved": "clean" in S.tables,
        "All questions": len(S.answers) == 12,
        "All nine metrics approved": len(S.cards) == 9,
        "Custom dashboard": any(S.views.values()),
        "CFO memo": bool(S.notes.get("CFO memo", "").strip()),
        "Report download requested": bool(S.exports),
    }
    statuses["Quality reviewed"] = (
        "quality" in S and S.get("quality_score", 0) >= S.gate
    )
    statuses["Interview practice"] = all(S.interview.values()) and len(S.interview) == 8
    statuses["Conclusions reviewed"] = bool(S.reviewed)
    for label in [
        "Public repository URL",
        "Public dashboard URL",
        "Public report URL",
        "Project description",
    ]:
        value = st.text_input(label, S.checks.get(label, ""))
        S.checks[label] = value
        statuses[label] = (
            value.startswith("https://") and len(value) > 10
            if "URL" in label
            else bool(value.strip())
        )
    st.caption("Links are self-reported. Check public access in a signed-out browser.")
    for name in [
        "Repository reviewed",
        "Deployment verified",
        "Dashboard tested",
        "Report export verified",
        "Public links tested",
    ]:
        statuses[name] = S.checks[name] = st.checkbox(
            name, value=S.checks.get(name, False)
        )
    st.progress(sum(statuses.values()) / len(statuses))
    st.dataframe(pd.Series(statuses, name="Complete"))
    for q in titles:
        a = S.answers.get(q)
        with st.expander(q + (" • approved" if a else " • pending")):
            st.code(
                a[0] if a else S.saved.get(q, S.attempts.get(q, ("", ""))[0]),
                language="sql",
            )
            if a:
                st.dataframe(a[1])
                st.write("Structural checks passed • analyst approved", a[3], a[4])
            elif q in S.attempts:
                st.write(S.attempts[q][1])
            else:
                st.write("No validated result")
    st.subheader("Interview practice")
    for q in [
        "How did you verify the IST boundary and launch date?",
        "How did you prevent duplicate joins and include idle nights?",
        "What happens to assignment denominators after filtering?",
        "How would you detect leakage and validate a forecast?",
        "Which assumption most changes the CFO recommendation?",
    ]:
        st.write("• " + q)


def download(kind):
    S.exports.append(kind)
    log("Report", "Download requested • " + kind)


def html_report(body, imgs):
    import base64

    result = (
        '<meta charset="utf-8"><style>body{max-width:980px;margin:5% auto;font:16px system-ui;color:#133448}pre{white-space:pre-wrap;overflow-wrap:anywhere}img{max-width:100%}</style><h1>Zippto · Night Owl</h1><pre>'
        + html.escape(body)
        + "</pre>"
    )
    for img in imgs:
        result += (
            '<img src="data:'
            + ("image/png" if img.name.lower().endswith(".png") else "image/jpeg")
            + ";base64,"
            + base64.b64encode(img.getvalue()).decode()
            + '">'
        )
    if S.snapshots:
        from plotly.offline import get_plotlyjs

        result += "<script>" + get_plotlyjs() + "</script>"
        for name, (ctx, fragment) in S.snapshots.items():
            result += "<h2>" + html.escape(name) + "</h2>" + html.escape(ctx) + fragment
    return result


def extras():
    return "\n".join(
        [
            "\n## Source and quality",
            S.source,
            S.digest,
            S.get("quality", "Pending review"),
            "## Experiment diagnostics",
            S.get("experiment_summary", "Pending"),
            "## Hypothetical scenarios",
            pd.DataFrame(S.scenarios).T.to_string() if S.scenarios else "None saved",
            "## Decision notes",
            json.dumps(S.decisions, indent=2),
            "## Model evaluation",
            S.get("forecast_summary", "No model selected"),
            "Short histories and estimated uncertainty limit interpretation.",
        ]
    )


extra = {
    "Predictive Lab": lab,
    "What-if Simulator": scenario,
    "Break-even": lambda: scenario(True),
    "Customer Intelligence": intelligence,
    "Anomaly Review": anomalies,
    "Pipeline & Lineage": pipeline,
    "Quality Scorecard": quality,
    "Chart Builder": builder,
    "Custom Dashboards": views,
    "Store Intelligence": store,
    "Rider Intelligence": rider,
    "Business Alerts": alerts,
    "Decision Centre": decision,
}
