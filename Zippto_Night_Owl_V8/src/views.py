import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from .v5 import ROOT


def read(name):
    return pd.read_csv(ROOT / "outputs" / f"{name}.csv")


def export(df, name):
    st.dataframe(df, hide_index=True, width="stretch")
    st.download_button(
        "Download " + name.replace("_", " "), df.to_csv(index=False), name + ".csv"
    )


def bridge(v):
    return go.Figure(
        go.Waterfall(
            x=[
                "GMV",
                "Discount",
                "Goods cost",
                "Fees",
                "Revenue",
                "Rider",
                "Pack",
                "Store",
                "CM",
            ],
            measure=["relative"] * 4 + ["total"] + ["relative"] * 3 + ["total"],
            increasing={"marker": {"color": "#077767"}},
            decreasing={"marker": {"color": "#c35742"}},
            totals={"marker": {"color": "#174966"}},
            y=[
                v.gross,
                -v.discounts,
                -(v.gross - v.discounts - v.revenue + v.fees),
                v.fees,
                0,
                -v.rider,
                -v.packaging,
                -v.fixed,
                0,
            ],
        )
    ).update_layout(title="Gross basket to contribution · INR", margin=dict(l=10, r=10))


def finance():
    b = read("city")
    city = st.selectbox("City", ["All"] + sorted(b.city.unique()))
    band = st.radio("Service", ["Night", "Day"], horizontal=True)
    scope = b[b.band == band]
    if city != "All":
        scope = scope[scope.city == city]
    v = scope.sum(numeric_only=True)
    st.subheader(f"₹{v.cm/v.orders:,.2f} contribution per delivery")
    st.caption(
        "28 Sep through 22 Nov • Refunds reduce net GMV. The cost sheet bases revenue on discounted gross GMV plus fees."
    )
    st.plotly_chart(bridge(v))
    export(scope, "economics")
    if band == "Day":
        return
    change = st.select_slider(
        "Rider cost scenario", [-10, 0, 10], value=0, format_func=lambda x: f"{x:+d}%"
    )
    a = read("break_even")
    row = a[(a.area == city) & (a.rider_change == change / 100)].iloc[0]
    st.info(
        f"At the observed mix, a store needs {row.minimum_profitable:.0f} orders per night for positive contribution. Actual average {row.actual_per_night:.1f}. Scenario contribution ₹{row.period_cm:,.0f}. Volume and fees held constant."
    )
    export(a[a.area == city], "sensitivity")


def geography():
    d = read("store_hour")
    city = st.selectbox("City", sorted(d.city.unique()))
    band = st.radio("Service", ["Night", "Day"], horizontal=True)
    x = d[(d.city == city) & (d.band == band)]
    matrix = x.pivot(index="store_id", columns="hr", values="unit_cm")
    st.caption(
        "Post-launch contribution per delivery in INR. Blank cells have no deliveries."
    )
    st.plotly_chart(
        px.imshow(
            matrix,
            color_continuous_scale=["#b54432", "#f8f4ea", "#008779"],
            color_continuous_midpoint=0,
            aspect="auto",
            text_auto=".1f",
        )
    )
    store = st.selectbox("Inspect store", sorted(x.store_id.unique()))
    export(x[x.store_id == store], "store_hours")
    if band == "Night":
        a = read("break_even")
        export(a[a.area == store], "store_scenarios")


def cohorts():
    c = read("cohorts")
    st.subheader("Who came back in later weeks?")
    st.caption(
        "Rows group buyers by first night purchase. Each cell shows the percentage ordering at night in the indicated week. Blank cells fall beyond observation."
    )
    st.plotly_chart(
        px.imshow(
            c.pivot(index="cohort", columns="week_offset", values="retained_pct"),
            color_continuous_scale="Teal",
            text_auto=".1f",
            aspect="auto",
        )
    )
    a = read("behavior")
    st.write(
        f"After matching prior day-order counts, night buyers averaged {a.standardized_after.iloc[1]:.3f} daytime deliveries versus {a.standardized_after.iloc[0]:.3f} for other users. This comparison is descriptive."
    )
    export(c, "cohorts")


def quality():
    a = read("audit")
    st.subheader("From raw rows to unique deliveries")
    st.plotly_chart(
        px.funnel(
            a.iloc[:5], x="After", y="Issue", hover_data=["Before", "Affected", "Fix"]
        )
    )
    export(a, "cleaning_audit")
    export(read("reconciliation"), "reference_checks")
