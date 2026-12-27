import streamlit as st
import plotly.express as px, plotly.graph_objects as go
import pandas as pd, numpy as np, json, os
from src.v5 import ROOT, build, LAUNCH
from src.competition import offline, lookup
from src.dashboard import metrics, scope, ask, followup
from src import views, experience as ui

st.set_page_config(page_title="Night Owl | Zippto", layout="wide")


def read(k):
    return pd.read_csv(ROOT / "outputs" / f"{k}.csv")


@st.cache_resource(show_spinner="Reconciling the original orders and nightly costs…")
def load():
    db = build()
    d = db.sql("select * exclude(order_id) from ledger").df()
    a = db.sql("select city,experiment_group from users").df()
    db.close()
    for k in ["city", "store_id", "experiment_group", "band", "customer_id"]:
        d[k] = d[k].astype("category")
    return d, a


ui.theme()
page = st.sidebar.radio(
    "Explore",
    [
        "Operations",
        "Decision lab",
        "Store explorer",
        "Data quality",
        "Unit economics",
        "City & store",
        "Experiment",
        "Customer behaviour",
        "Demand & retention",
        "Ask the data",
        "Evidence",
    ],
)
ui.headline(page)
st.sidebar.caption("V8   /   16 weeks   ·   INR")


def table(k):
    st.dataframe(read(k), hide_index=True, width="stretch")


if page == "Decision lab":
    ui.lab()
    ui.pilot()
elif page == "Store explorer":
    ui.explorer()
elif page == "Operations":
    ui.verdict()
    st.sidebar.divider()
    st.sidebar.subheader("Filter results")
    if st.sidebar.toggle(
        "Use offline summaries", value=os.getenv("ZIP_PTO_OFFLINE", "1") == "1"
    ):
        offline(st)
        st.stop()
    try:
        d, a = load()
    except Exception:
        st.warning("Detailed data unavailable. Showing verified summaries.")
        offline(st)
        st.stop()

    def reset_filters():
        for key in ["city", "band", "store_id", "wk", "experiment_group", "dates"]:
            st.session_state.pop("ops_" + key, None)

    def pick_band(b):
        st.session_state.ops_band = [b] if b else []

    def clear_store():
        st.session_state.ops_store_id = []

    st.sidebar.button("Reset filters", on_click=reset_filters, width="stretch")
    dates = st.sidebar.date_input(
        "Dates",
        key="ops_dates",
        value=(LAUNCH.date(), d.dt.max().date()),
        min_value=d.dt.min().date(),
        max_value=d.dt.max().date(),
    )
    if len(dates) != 2:
        st.stop()
    choices = {}
    for k, label in [
        ("city", "City"),
        ("store_id", "Store"),
        ("band", "Hour band"),
        ("wk", "Week"),
        ("experiment_group", "Experiment group"),
    ]:
        options = d[k].dropna().unique()
        if k == "store_id" and choices["city"]:
            options = d.loc[d.city.isin(choices["city"]), k].unique()
        choices[k] = st.sidebar.multiselect(
            label,
            sorted(options),
            key="ops_" + k,
            on_change=clear_store if k == "city" else None,
            format_func=lambda v: (
                str(v)[:10] if isinstance(v, pd.Timestamp) else str(v)
            ),
        )
    with st.container(horizontal=True):
        for label, band in [
            ("All hours", ""),
            ("Night only", "Night"),
            ("Day only", "Day"),
        ]:
            st.button(
                label,
                on_click=pick_band,
                args=(band,),
                type=(
                    "primary"
                    if choices["band"] == ([band] if band else [])
                    else "secondary"
                ),
            )
    x = scope(d, dates, choices)
    applied = [
        ", ".join(str(v)[:10] for v in vals) for vals in choices.values() if vals
    ]
    st.caption(
        f"{dates[0]:%d %b} – {dates[1]:%d %b %Y}  ·  "
        + ("  /  ".join(applied) if applied else "All cities and stores · Both groups")
    )
    with st.expander("How the metrics respond to filters"):
        st.write(
            "Repeat means two or more deliveries within the selection. Lift measures post-launch night orders per assigned user in selected cities. Store selection changes the numerator. Single-arm and day-only views omit lift. The launch review above is fixed."
        )
    if choices["experiment_group"]:
        st.info(
            "Group margin includes allocated active-night costs. Idle nights have no customer assignment."
        )
    if not x.n.sum():
        st.info(f"No deliveries. Selected fixed costs INR {x.fixed.sum():,.0f}")
        st.stop()
    m = metrics(x, a, choices["city"])
    with st.container(key="kpis"):
        for i, (k, v) in enumerate(m.items()):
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
                    "Lift %",
                ][i],
                "—" if pd.isna(v) else f"{v:,.2f}" if i else f"{v:,}",
                border=False,
            )
    ui.pulse(x)
    st.info(
        f"Selected contribution ₹{x.cm.sum():,.0f} across {int(x.n.sum()):,} deliveries. Store cost ₹{x.fixed.sum():,.0f}."
    )
    dim = st.selectbox(
        "Compare by", ["band", "city", "store_id", "wk", "hr", "experiment_group", "dt"]
    )
    sums = [
        "n",
        "gmv",
        "net_gmv",
        "refund",
        "discount",
        "fee",
        "revenue",
        "rider",
        "packaging",
        "fixed",
        "cm",
    ]
    g = x.groupby(dim, observed=True, dropna=False)[sums].sum().reset_index()
    g["CM per order"] = g.cm / g.n.replace(0, np.nan)
    with st.expander("Trace GMV to contribution · INR"):
        rate = (x.revenue.sum() - x.fee.sum()) / (x.gmv.sum() - x.discount.sum())
        st.caption(
            f"Goods margin {rate:.0%} after discounts. Refunds reduce net GMV separately under the supplied cost sheet."
        )
        st.dataframe(
            pd.DataFrame(
                {
                    "Step": [
                        "Gross GMV",
                        "Discounts",
                        "After discounts",
                        "Goods margin",
                        "Fees",
                        "Net revenue",
                        "Riders",
                        "Packaging",
                        "Store costs",
                        "Contribution",
                    ],
                    "INR": [
                        x.gmv.sum(),
                        -x.discount.sum(),
                        x.gmv.sum() - x.discount.sum(),
                        x.revenue.sum() - x.fee.sum(),
                        x.fee.sum(),
                        x.revenue.sum(),
                        -x.rider.sum(),
                        -x.packaging.sum(),
                        -x.fixed.sum(),
                        x.cm.sum(),
                    ],
                }
            ),
            hide_index=True,
        )
    l, r = st.columns(2)
    l.plotly_chart(
        px.bar(
            g,
            x=dim,
            y="CM per order",
            color="CM per order",
            color_continuous_scale="Tealrose_r",
            title="Contribution per delivery",
            hover_data=["n", "fixed", "cm"],
        )
    )
    r.plotly_chart(
        go.Figure(
            go.Waterfall(
                x=["Revenue", "Riders", "Packing", "Stores", "CM"],
                measure=["relative"] * 4 + ["total"],
                y=[
                    x.revenue.sum(),
                    -x.rider.sum(),
                    -x.packaging.sum(),
                    -x.fixed.sum(),
                    0,
                ],
            )
        ).update_layout(title="Contribution bridge · INR")
    )
    heat = (
        x[x.n == 1].groupby(["city", "hr"], observed=True).size().unstack(fill_value=0)
    )
    st.plotly_chart(
        px.imshow(
            heat,
            aspect="auto",
            color_continuous_scale="Teal",
            title="Orders by hour of placement · IST",
        )
    )
    st.caption(
        "Unassigned rows carry idle costs. Hourly margins allocate active costs only."
    )
    st.dataframe(g, hide_index=True)
    st.download_button(
        "Download filtered summary", g.to_csv(index=False), "selection.csv"
    )
elif page == "Data quality":
    views.quality()
elif page == "Unit economics":
    views.finance()
elif page == "City & store":
    views.geography()
elif page == "Customer behaviour":
    views.cohorts()
elif page == "Experiment":
    st.header("Free delivery versus control")
    st.caption(
        "Full assignment cohort • 28 Sep to 22 Nov • Free minus control. Rates are fractions. Intervals use Welch and user bootstrap. See report for sensitivity and assumptions."
    )
    ui.experiment_plot()
    with st.expander("Statistical definitions"):
        st.write(
            "MDE80 is the detectable difference at 80% power and a two-sided 5% threshold. Scenario power assumes a change of 10% of the absolute control mean. Holm adjustments are separate for core outcomes, weekly contrasts, baseline means, habit and adjusted results."
        )
    with st.expander("Did the fee waiver reach buyers?"):
        table("fees")
        st.caption(
            "Fees are observed on delivered orders. All assigned customers, including non-buyers, remain in the experiment denominator."
        )
    st.subheader("Did the waiver build a habit?")
    st.caption(
        "Multi-week means a night purchase in at least two distinct weeks. Late active means at least one night purchase in weeks 5–8. Both use all assigned users. Daytime counts post-launch day orders per assignee."
    )
    table("habit")
    st.caption(
        "Novelty compares the weekly frequency change from the first four weeks to the last four, free minus control."
    )
    table("novelty")
    st.subheader("Sensitivity to baseline differences")
    st.caption(
        "Adjusted for pre-launch day orders, signup age and city with HC3 robust intervals. Shared store costs are excluded from variable CM."
    )
    for k in ["adjusted", "effects", "checks", "weekly_effects"]:
        table(k)
elif page == "Demand & retention":
    ui.forecast_panel()
    st.subheader("All cities · next four weeks")
    st.plotly_chart(
        px.bar(read("forecast"), x="week", y="orders", color="city", barmode="group")
    )
    st.caption(
        "Bounds use the 90th percentile of absolute weekly backtest errors. Eight weeks of history limit reliability."
    )
    st.caption(
        "WAPE measures total absolute error as a percentage of actual volume. One-week interval coverage has just three holdouts per model."
    )
    table("forecast")
    table("backtest")
    st.subheader("Day orders per user, before and after launch")
    st.caption(
        "Converted means at least one night order. Standardization matches pre-launch day counts. Descriptive only."
    )
    table("behavior")
elif page == "Ask the data":
    st.caption(
        "Full competition window • Choose one topic. External providers receive your question only plus topic names. Leave personal information out."
    )
    provider = st.selectbox(
        "Routing",
        ["Offline"]
        + (["Gemini"] if os.getenv("GEMINI_API_KEY") else [])
        + (["Ollama"] if os.getenv("ENABLE_OLLAMA") == "1" else []),
    )

    def suggest(q):
        st.session_state.q_text = q

    for col, q in zip(
        st.columns(3),
        ["Night margin by city", "Weekly AOV in Mumbai", "Experiment lift"],
    ):
        col.button(q, on_click=suggest, args=(q,), width="stretch")
    prompt = st.text_input(
        "Business question",
        key="q_text",
        placeholder="Which city has the worst night margin?",
    )
    st.caption(
        "Try 'Night margin by city', 'Weekly AOV in Mumbai' or 'Night repeat rate'. City and weekly queries use post-launch data."
    )

    def reset_chat():
        st.session_state["q_text"] = ""
        st.session_state.pop("history", None)

    if st.button("Clear question history", on_click=reset_chat):
        st.session_state.pop("history", None)
        prompt = ""
    history = st.session_state.setdefault("history", [])
    if history:
        with st.expander("Previous questions"):
            for entry in history:
                st.text(entry)
    if prompt:
        prompt = followup(prompt, history[-1] if history else "")
        st.caption("Interpreted question · " + prompt)
        answer = lookup(prompt)
        if answer is not None:
            result, query, args = answer
            st.write("Post-launch results · INR or percentages as labelled")
            if not history or history[-1] != prompt:
                st.session_state.history = (history + [prompt])[-6:]
            st.dataframe(result, hide_index=True)
            if len(result) > 1:
                axis = "wk" if result.wk.nunique() > 1 else "city"
                st.plotly_chart(px.bar(result, x=axis, y=result.columns[-1]))
            st.code(query, "sql")
            st.caption(
                f"Parameters {args} · outputs/summary.csv · distinct buyers recomputed for each selection"
            )
            st.stop()
        i = ask(prompt, provider)
        if i is None:
            st.warning(
                "No single verified topic matched. Ask without numbers or choose a topic from Evidence."
            )
        else:
            if not history or history[-1] != prompt:
                st.session_state.history = (history + [prompt])[-6:]
            row = read("answers").iloc[i]
            st.subheader(row.Question)
            st.write(row.Definition)
            st.dataframe(pd.DataFrame(json.loads(row.Result)), hide_index=True)
            st.code(row.SQL, "sql")
            st.caption(row.Validation)
else:
    ui.evidence()
