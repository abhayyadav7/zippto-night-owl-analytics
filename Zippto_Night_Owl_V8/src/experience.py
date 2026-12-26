"""Streamlit presentation, decision charts and explicit scenario assumptions."""

from urllib.parse import quote
from functools import lru_cache
import json
import pandas as pd
import numpy as np
import plotly.graph_objects as go
import streamlit as st
from .v5 import ROOT

PURPLE = "#6348df"
TEAL = "#008677"
RED = "#d84b4b"
INK = "#182446"
PALETTE = ["#ad354c", "#ef886d", "#fffbef", "#69cbb8", "#05736b"]


def read(name):
    return pd.read_csv(ROOT / "outputs" / f"{name}.csv")


@lru_cache
def skyline():
    # Decorative skyline. Building geometry does not encode order volume.
    shapes = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 560 180">']
    for i in range(36):
        shapes.append(
            f'<circle fill="#f6f6ff" opacity=".65" cx="{(i*197)%550}" cy="{(i*39)%109}" r="{.6+i%3*.3}"/>'
        )
    for r in [67, 52, 38]:
        shapes.append(
            f'<circle fill="#ffeac1" opacity="{1 if r==38 else .08}" cx="410" cy="81" r="{r}"/>'
        )
    for layer, color in enumerate(["#7266cf", "#473b9f", "#201b59"]):
        x = layer * 36
        for i in range(22):
            w = 16 + (i * 13 + layer * 7) % 31
            h = int(
                (30 + ((i + 5 * layer) * 37) % 77)
                * min(1, x / 210)
                * (1 - layer * 0.26)
            )
            y = 180 - h
            shapes.append(f'<path d="M{x} 180V{y}h{w}V180" fill="{color}"/>')
            if i % 4 == 0:
                shapes.append(
                    f'<path d="M{x+w/2} {y}v-15" stroke="{color}" stroke-width="2"/>'
                )
            for col in range(x + 4, x + w - 3, 7):
                for row in range(y + 6, 178, 10):
                    if (row * 3 + col * 7) % 11 < 4:
                        shapes.append(
                            f'<rect x="{col}" y="{row}" width="3" height="4" fill="{["#ffdc93","#baa9ff"][(row+col)%2]}"/>'
                        )
            x += w + 2
    shapes.append("</svg>")
    return "data:image/svg+xml," + quote("".join(shapes), safe="")


def theme():
    st.markdown(
        """<style>
    .stMainBlockContainer{max-width:1570px;padding:3.7rem 3.1vw 4rem}
    [data-testid=stHeader]{background:transparent;height:2.75rem}
    [data-testid=stSidebar]{border-right:1px solid #dfe3f2;background:#fff}
    [data-testid=stSidebarUserContent]{padding:1.1rem 1.05rem}
    [data-testid=stSidebar] [role=radiogroup]{gap:2px}
    [data-testid=stSidebar] [role=radiogroup] label{border-radius:9px;padding:5px 10px;width:100%;margin:0}
    [data-testid=stSidebar] [role=radiogroup] label:hover{background:#f4f2ff}
    [data-testid=stSidebar] [role=radiogroup] label:has(input:checked){background:#edeaff;color:#5135bf;font-weight:700}
    [data-testid=stSidebar] [role=radiogroup] label p{font-size:.89rem}
    .brand{font-size:1.45rem;color:#211953;font-weight:800;display:flex;align-items:center;gap:11px;margin-bottom:10px;letter-spacing:-.6px}
    .badge{background:#5a42d8;color:#fff;border-radius:12px;width:40px;height:40px;display:grid;place-items:center;font-size:27px}
    .brand small{display:block;font-size:10px;color:#6f7090;letter-spacing:2px}
    .hero{background:url("SKYLINE") right bottom / auto 100% no-repeat,linear-gradient(105deg,#171646 30%,#4d3aad 72%,#7760df);border-radius:20px;padding:24px 30px;color:#eceaff;overflow:hidden;position:relative;margin-bottom:12px}
    .hero .hero-title{font-size:clamp(1.65rem,2.65vw,2.65rem);letter-spacing:-.04em;color:white;padding:.32rem 0;font-weight:760}
    .hero small{color:#bdb6ff;font-weight:700;letter-spacing:.16em;font-size:11px}
    .hero span{font-size:.87rem;color:#e1defb}
    .callout{margin-bottom:8px;background:white;border:1px solid #e1e3f3;border-left:4px solid #6652dd;border-radius:12px;padding:14px 18px;line-height:1.55;font-size:.92rem;color:#344368}
    .callout b{color:#2a215c}
    [data-testid=stMetric]{background:white;border:1px solid #e4e6f1;border-radius:14px;padding:13px 18px;box-shadow:0 3px 8px #15204a06}
    [data-testid=stMetricValue]{font-size:clamp(1.25rem,1.84vw,1.95rem);color:#1c2247;font-variant-numeric:tabular-nums;font-weight:700;letter-spacing:-.035em}
    [data-testid=stMetricValue] *{white-space:normal!important;overflow-wrap:anywhere}
    [data-testid=stMetricLabel] p{font-size:.84rem;color:#576386;font-weight:500}
    [data-testid=stPlotlyChart]{background:white;border-radius:15px;overflow:hidden;border:1px solid #e5e7f5}
    .stDownloadButton button,.stButton button{border-radius:10px}
    .st-key-kpis [data-testid=stVerticalBlock]{gap:.6rem}
    .st-key-kpis [data-testid=stHorizontalBlock]{gap:.7rem}
    @media(max-width:1150px){.hero{background-size:auto 75%,100% 100%;background-position:right -70px bottom,center}}
    @media(max-width:900px){.hero{background-size:auto 58%,100% 100%;background-position:right -100px bottom,center}.hero span{display:block;max-width:55%}}
    @media(max-width:680px){.stMainBlockContainer{padding:3.6rem .88rem 3rem}.hero{padding:18px 16px 55px;background-size:auto 50%,100% 100%;background-position:right bottom,center}.hero span{font-size:.76rem;max-width:78%}.hero .hero-title{font-size:1.55rem}.hero small{font-size:9px}
    .st-key-kpis [data-testid=stHorizontalBlock]{display:grid!important;grid-template-columns:repeat(3,minmax(0,1fr));gap:.32rem}
    .st-key-kpis [data-testid=stColumn]{min-width:0!important;width:100%!important;flex:none!important}
    [data-testid=stMetric]{padding:8px 5px;border-radius:9px}
    [data-testid=stMetricValue]{font-size:clamp(.68rem,3.1vw,1.12rem)}
    [data-testid=stMetricLabel] p{font-size:10px}
    .callout{font-size:13px;padding:11px}}
    </style>""".replace("SKYLINE", skyline()),
        unsafe_allow_html=True,
    )
    st.sidebar.markdown(
        '<div class="brand"><div class="badge">☾</div><div>Night Owl<small>ZIPPTO · INDIA</small></div></div>',
        unsafe_allow_html=True,
    )


def headline(page):
    title = {
        "Operations": "Executive overview",
        "Evidence": "Answers & reports",
        "Demand & retention": "Demand outlook",
        "Decision lab": "Break-even simulator",
        "Store explorer": "Store performance",
    }.get(page, page)
    st.markdown(
        f'<div class="hero"><small>NIGHT OWL &nbsp; / &nbsp; FINANCE + GROWTH</small><div class="hero-title" role="heading" aria-level="1">{title}</div><span>4 cities &nbsp; · &nbsp; Night hours 00:00–04:00 IST &nbsp; · &nbsp; Launch 28 Sep 2026</span></div>',
        unsafe_allow_html=True,
    )


def verdict():
    d = read("band").set_index("band")
    e = read("effects").set_index("metric")
    st.markdown(
        f"""<div class="callout"><b>Launch review &nbsp; · &nbsp; Pause expansion.</b> Night deliveries lost ₹{-d.loc['Night','unit_cm']:.2f} each. Free delivery lifted night orders per assignee by <b>{e.loc['orders','lift_pct']:.2f}%</b> but cut contribution before store costs by <b>₹{-e.loc['variable_cm','difference']:.2f}</b> per assignee. <br><small>Full experiment &nbsp; / &nbsp; 28 Sep – 22 Nov 2026 &nbsp; · &nbsp; The filters below apply to the operating results.</small></div>""",
        unsafe_allow_html=True,
    )


def style(fig, title, height=340):
    return fig.update_layout(
        title=dict(text=title, x=0.05, font=dict(size=16, color=INK)),
        font=dict(color=INK, size=12),
        height=height,
        paper_bgcolor="white",
        plot_bgcolor="white",
        margin=dict(l=55, r=23, b=55, t=65),
        hoverlabel=dict(bgcolor=INK, font_color="white"),
        legend=dict(orientation="h", y=-0.2),
        colorway=[PURPLE, TEAL, RED],
    )


def show(fig):
    st.plotly_chart(
        fig,
        theme=None,
        width="stretch",
        config={"displaylogo": False, "scrollZoom": False, "responsive": True},
    )


def pulse(d):
    """Input is selection-grain detail or the ledger, never a sum of distinct counts."""
    points = d.groupby(["wk", "band"], observed=True)[["n", "cm"]].sum().reset_index()
    points = points[points.n > 0]
    if points.empty:
        return
    points["wk"] = pd.to_datetime(points.wk)
    fig = go.Figure()
    for name, col in [("Day", TEAL), ("Night", RED)]:
        x = points[points.band == name]
        if len(x):
            fig.add_scatter(
                x=x.wk,
                y=x.cm / x.n,
                mode="lines+markers",
                name=name,
                line=dict(color=col, width=3),
                marker_size=8,
                customdata=x.n,
                hovertemplate="%{x|%d %b} · ₹%{y:.2f}<br>%{customdata:,.0f} orders<extra>"
                + name
                + "</extra>",
            )
    fig.add_hline(y=0, line_dash="dot", line_color="#8d93a9")
    fig.update_yaxes(tickprefix="₹", gridcolor="#edf0f7")
    fig.update_xaxes(
        tickformat="%d %b",
        tickvals=sorted(points.wk.unique())[
            :: max(1, int(np.ceil(points.wk.nunique() / 5)))
        ],
    )
    a, b = st.columns([1.25, 1])
    with a:
        show(style(fig, "Weekly margin per delivery", 304))
    with b:
        x = d.groupby("city", observed=True)[["n", "cm"]].sum().query("n>0")
        x = x.assign(unit=x.cm / x.n).sort_values("unit")
        fig = go.Figure(
            go.Bar(
                y=x.index,
                x=x.unit,
                orientation="h",
                marker_color=[TEAL if v >= 0 else RED for v in x.unit],
                text=[f"₹{v:,.2f}" for v in x.unit],
                textposition="outside",
                cliponaxis=False,
                hovertemplate="%{y} · ₹%{x:.2f}<extra></extra>",
            )
        )
        fig.update_xaxes(
            range=[min(0, x.unit.min() * 1.55), max(0, x.unit.max() * 1.55)],
            visible=False,
        )
        fig.update_yaxes(type="category", automargin=True)
        show(style(fig, "City margin per delivery", 304).update_layout(margin_l=94))


def simulate(area, delta=0):
    frame = read("break_even")
    r = frame[(frame.area == area) & (frame.rider_change == 0)].iloc[0]
    fixed = r.actual_per_night * r.variable_per_order - r.period_cm / r.store_nights
    data = read("store_hour")
    data = data[data.band == "Night"]
    if area != "All":
        data = data[(data.city == area) | (data.store_id == area)]
    rider = data.rider.sum() / data.orders.sum()
    volume = np.arange(10, 81)
    change = np.arange(-20, 21, 2)
    z = (r.variable_per_order + delta - rider * change[:, None] / 100) * volume[
        None, :
    ] - fixed
    return r, fixed, rider, volume, change, z


def lab():
    st.caption(
        "Night service · Eight weeks since launch · Change the assumptions to test a store-night. These scenarios hold basket mix and packaging rates constant."
    )
    data = read("store_hour").query("band=='Night'")
    a, b = st.columns(2)
    city = a.selectbox("City", ["All"] + sorted(data.city.unique()))
    subset = data if city == "All" else data[data.city == city]
    store = b.selectbox("Store", ["All"] + sorted(subset.store_id.unique()))
    area = store if store != "All" else city
    left, right = st.columns(2)
    fee = left.slider("Change in average fee per order (₹)", -10, 25, 0)
    change = right.slider("Rider cost change (%)", -20, 20, 0, 2)
    r, fixed, rider, x, y, z = simulate(area, fee)
    n = st.slider(
        "Orders per store-night",
        10,
        80,
        round(r.actual_per_night),
        key="volume_" + area,
    )
    unit = r.variable_per_order + fee - rider * change / 100
    target = int(np.floor(fixed / unit)) + 1 if unit > 0 else None
    profit = unit * n - fixed
    st.markdown(
        f'<div class="callout"><b>Scenario &nbsp; · &nbsp; ₹{profit:,.0f} per store-night</b> &nbsp; / &nbsp; ₹{profit/n:,.2f} per order. Positive contribution requires <b>{target if target else "no feasible number of"} orders</b> at these rates. Observed volume averaged {r.actual_per_night:.1f}.</div>',
        unsafe_allow_html=True,
    )
    mode = st.radio("Visualization", ["2D contours", "3D surface"], horizontal=True)
    fig = surface(x, y, z, n, change, profit, mode.startswith("3"))
    show(fig)
    st.caption(
        "The dark marker is your selection. Green indicates positive contribution and red indicates a loss. Drag the 3D chart to rotate. For mobile or devices without WebGL use 2D contours."
    )
    st.caption(
        f"Contribution = orders × (₹{r.variable_per_order:.2f} observed contribution before fixed costs + fee change − ₹{rider:.2f} × rider change) − ₹{fixed:,.0f}. Demand response is unknown."
    )
    out = (
        pd.DataFrame(z, index=y, columns=x)
        .rename_axis("rider_change_pct")
        .rename_axis("orders", axis=1)
    )
    st.download_button(
        "Download scenario grid (INR)", out.to_csv(), f"{area}_fee_{fee}_scenario.csv"
    )


def surface(x, y, z, n, change, profit, three):
    lim = np.abs(z).max()
    label = "Orders per night"
    hover = "%{x} orders · rider %{y}%<br>₹%{z:,.0f} per night<extra></extra>"
    if three:
        f = go.Figure(
            go.Surface(
                x=x,
                y=y,
                z=z,
                colorscale=PALETTE,
                cmin=-lim,
                cmax=lim,
                showscale=False,
                hovertemplate=hover,
                contours_z=dict(show=True, start=0, end=0, size=1, color=INK, width=3),
            )
        )
        f.add_scatter3d(
            x=[n],
            y=[change],
            z=[profit],
            mode="markers",
            marker=dict(size=7, color=INK, line=dict(color="white", width=2)),
            hovertemplate=hover,
            showlegend=False,
        )
        f.update_layout(
            scene=dict(
                xaxis_title=label,
                yaxis_title="Rider change %",
                zaxis_title="CM (₹)",
                camera=dict(eye=dict(x=-1.5, y=-1.5, z=1.05)),
                aspectmode="cube",
            )
        )
    else:
        f = go.Figure(
            go.Contour(
                x=x,
                y=y,
                z=z,
                zmin=-lim,
                zmax=lim,
                colorscale=PALETTE,
                showscale=False,
                hovertemplate=hover,
                contours=dict(
                    showlabels=True, labelformat=",.0f", start=-5000, end=5000, size=500
                ),
                line_width=0.6,
            )
        )
        f.add_scatter(
            x=[n],
            y=[change],
            mode="markers",
            marker=dict(size=14, color=INK, line=dict(color="white", width=2)),
            hovertemplate=f"₹{profit:,.0f}<extra>Selection</extra>",
            showlegend=False,
        )
        f.update_layout(xaxis_title=label, yaxis_title="Rider change %")
    return style(f, "Contribution per store-night · ₹", 475)


def explorer():
    st.caption(
        "Observed results · 28 Sep – 22 Nov 2026 · Select a city or compare all enabled stores. Each point represents one store and hour across eight weeks."
    )
    df = read("store_hour")
    l, r = st.columns(2)
    city = l.selectbox("Market", ["All"] + sorted(df.city.unique()))
    band = r.radio("Service window", ["Night", "Day"], horizontal=True)
    d = df[df.band == band].copy()
    if city != "All":
        d = d[d.city == city]
    mode = st.radio("Visualization", ["2D matrix", "3D bubbles"], horizontal=True)
    show(store_chart(d, mode.startswith("3")))
    which = st.selectbox("Inspect a store", sorted(d.store_id.unique()))
    sub = d[d.store_id == which]
    st.info(
        f"{which} · {sub.orders.sum():,.0f} deliveries · ₹{sub.cm.sum():,.0f} total contribution · ₹{sub.cm.sum()/sub.orders.sum():,.2f} per delivery"
    )
    st.dataframe(sub, hide_index=True, width="stretch")
    st.download_button(
        "Download store detail", sub.to_csv(index=False), which + "_hourly.csv"
    )
    st.caption(
        "Store costs are allocated over the store’s night orders. Hours with no deliveries have no unit margin. Whole-night expenses remain in the financial ledger."
    )


def store_chart(d, three):
    d = d[d.orders > 0].copy()
    limit = max(1, abs(d.unit_cm).max())
    if three:
        f = go.Figure(
            go.Scatter3d(
                x=d.hr,
                y=d.store_id,
                z=d.unit_cm,
                mode="markers",
                marker=dict(
                    size=3 + 11 * np.sqrt(d.orders / d.orders.max()),
                    color=d.unit_cm,
                    colorscale=PALETTE,
                    cmin=-limit,
                    cmax=limit,
                    opacity=0.88,
                ),
                customdata=d[["city", "orders", "cm"]].to_numpy(),
                hovertemplate="%{customdata[0]} · %{y} · %{x}:00 IST<br>%{customdata[1]:,} orders<br>₹%{z:.2f} / order<br>Total ₹%{customdata[2]:,.0f}<extra></extra>",
            )
        )
        f.update_layout(
            scene=dict(
                xaxis=dict(title="Hour IST", dtick=1 if d.hr.max() < 4 else 3),
                yaxis_title="Store",
                zaxis_title="CM / order (₹)",
                camera=dict(eye=dict(x=1.6, y=-1.55, z=1.2)),
            )
        )
        return style(f, "Margin · bubble size shows orders", 520)
    a = d.pivot(index="store_id", columns="hr", values="unit_cm")
    f = go.Figure(
        go.Heatmap(
            x=a.columns,
            y=a.index,
            z=a.values,
            colorscale=PALETTE,
            zmin=-limit,
            zmax=limit,
            texttemplate="%{z:.1f}" if len(a.columns) <= 4 else None,
            xgap=3,
            ygap=3,
            hovertemplate="%{y} · %{x}:00 IST<br>₹%{z:.2f} / order<extra></extra>",
            showscale=False,
        )
    )
    f.update_xaxes(title="Placement hour · IST", dtick=1)
    return style(f, "Contribution per delivery · ₹", max(300, 110 + len(a) * 29))


def evidence():
    q = read("answers")
    st.caption(
        "12 business questions · Select a result to inspect the definition, SQL and independent check."
    )
    idx = st.selectbox(
        "Question",
        list(range(len(q))),
        format_func=lambda i: f"{i+1:02}   {q.iloc[i].Question}",
    )
    row = q.iloc[idx]
    st.subheader(row.Question)
    st.write(row.Definition)
    st.dataframe(pd.DataFrame(json.loads(row.Result)), hide_index=True, width="stretch")
    st.code(row.SQL, language="sql")
    st.caption(row.Validation)
    if idx == 9:
        st.info(
            "All repeated event IDs are included. Exact copies are a subset. Refer to Data quality for the two-stage reconciliation."
        )
    st.subheader("Downloads")
    for col, (file, label) in zip(
        st.columns(3),
        [
            ("reports/Final_Report.pdf", "Full report · PDF"),
            ("reports/CFO_Memo.pdf", "CFO memo · PDF"),
            ("outputs/answers.xlsx", "Answer book · XLSX"),
        ],
    ):
        col.download_button(
            label,
            (ROOT / file).read_bytes(),
            file.split("/")[-1],
            width="stretch",
            type="primary",
        )
    with st.expander("AI judgment and verification"):
        st.markdown((ROOT / "reports/AI_Judgment.md").read_text(encoding="utf8"))
    with st.expander("SQL files and supporting tables"):
        for path in (
            sorted((ROOT / "sql").glob("*.sql"))
            + sorted((ROOT / "outputs").glob("*.csv"))
            + [ROOT / "reports/AI_Judgment.md"]
        ):
            st.download_button(path.name, path.read_bytes(), path.name)


def experiment_plot():
    d = read("effects").set_index("metric")
    a = d.loc["orders"]
    b = d.loc["variable_cm"]
    st.markdown(
        f'<div class="callout"><b>More orders, lower contribution.</b> The fee waiver generated {a.difference:.3f} extra night orders per assigned user. Contribution before fixed costs fell by ₹{-b.difference:.2f} per user. The final week’s order difference was close to zero.</div>',
        unsafe_allow_html=True,
    )
    w = read("weekly_effects")
    f = go.Figure()
    for field in ["low95", "high95"]:
        f.add_scatter(
            x=w.week,
            y=w[field],
            mode="lines",
            line_width=0,
            showlegend=False,
            fill="tonexty" if field == "high95" else None,
            fillcolor="rgba(99,72,223,.16)",
            hoverinfo="skip",
        )
    f.add_scatter(
        x=w.week,
        y=w.difference,
        mode="lines+markers",
        line=dict(width=3, color=PURPLE),
        customdata=w[["low95", "high95", "p_holm"]],
        hovertemplate="%{x|%d %b} · %{y:.4f}<br>95% CI [%{customdata[0]:.4f}, %{customdata[1]:.4f}]<br>Holm p %{customdata[2]:.3g}<extra></extra>",
        showlegend=False,
    )
    f.add_hline(y=0, line_dash="dash", line_color=INK)
    f.update_xaxes(tickformat="%d %b")
    show(style(f, "Extra orders per assignee · 95% CI"))
    key = st.selectbox(
        "Inspect treatment effect",
        ["orders", "converted", "sales_per_order", "variable_cm", "margin"],
        format_func=lambda k: dict(
            orders="Frequency",
            converted="Conversion",
            sales_per_order="Average basket",
            variable_cm="CM before stores",
            margin="Allocated CM",
        )[k],
    )
    row = d.loc[key]
    scale = 100 if key == "converted" else 1
    units = (
        "percentage points"
        if key == "converted"
        else (
            "orders per user"
            if key == "orders"
            else "INR per order" if key == "sales_per_order" else "INR per user"
        )
    )
    st.write(
        f"Free minus control **{row.difference*scale:+.4f} {units}** · 95% CI [{row.low95*scale:.4f}, {row.high95*scale:.4f}] · Holm p = {row.p_holm:.3g}"
    )
    st.caption(
        "The shaded band shows pointwise intervals. A declining effect is consistent with novelty. Later purchase behavior after the offer ends remains unknown."
    )


def pilot_table():
    b = read("break_even").query("level=='store_id' and rider_change==0").copy()
    cities = read("store_hour")[["store_id", "city"]].drop_duplicates()
    d = b.merge(cities, left_on="area", right_on="store_id", validate="one_to_one")
    d["gap_per_night"] = d.break_even - d.actual_per_night
    d["extra_orders_56_nights"] = (
        (np.floor(-d.period_cm / d.variable_per_order) + 1).clip(lower=0).astype(int)
    )
    d["share_of_loss_pct"] = (
        100 * (-d.period_cm).clip(lower=0) / (-d.period_cm).clip(lower=0).sum()
    )
    return d[
        [
            "city",
            "store_id",
            "actual_per_night",
            "break_even",
            "gap_per_night",
            "extra_orders_56_nights",
            "period_cm",
            "share_of_loss_pct",
        ]
    ].sort_values("gap_per_night")


def pilot():
    d = pilot_table()
    profitable = d[d.period_cm > 0]
    near = d[d.period_cm <= 0].iloc[0]
    risk = d.loc[d.period_cm.idxmin()]
    st.subheader("Which stores should enter the pilot?")
    st.markdown(
        f'<div class="callout"><b>{len(profitable)} of {len(d)} stores</b> finished above zero. Of the loss-making stores, {near.store_id} in {near.city} was closest to break-even by nightly volume. At its observed mix it needed {near.extra_orders_56_nights} more orders across 56 nights. {risk.store_id} recorded the largest total loss of ₹{-risk.period_cm:,.0f}.</div>',
        unsafe_allow_html=True,
    )
    f = go.Figure()
    for col, label, color in [
        ("actual_per_night", "Observed", PURPLE),
        ("break_even", "Break-even", TEAL),
    ]:
        f.add_scatter(
            x=d[col],
            y=d.store_id,
            name=label,
            mode="markers",
            marker=dict(size=11, color=color),
            customdata=d.city,
            hovertemplate="%{y} · %{customdata}<br>%{x:.2f} orders<extra>"
            + label
            + "</extra>",
        )
    for row in d.itertuples():
        f.add_shape(
            type="line",
            x0=row.actual_per_night,
            x1=row.break_even,
            y0=row.store_id,
            y1=row.store_id,
            line=dict(color="#c1c5db", width=2),
            layer="below",
        )
    f.update_yaxes(autorange="reversed", automargin=True)
    f.update_xaxes(gridcolor="#edf0fa")
    show(style(f, "Orders per store-night", 535))
    st.caption(
        "This is a volume sensitivity check across the full launch period. It assumes unchanged contribution per order, operating nights and capacity. Loss share excludes the profitable stores. Test any pricing change against a paid control."
    )
    st.download_button(
        "Download pilot analysis", d.to_csv(index=False), "store_pilot.csv"
    )


def projection(city):
    summary = read("summary")
    past = summary[
        (summary.city == city)
        & (summary.band == "Night")
        & (summary.wk != "All")
        & (summary.experiment_group == "All")
    ].sort_values("wk")
    f = read("forecast").query("city==@city").sort_values("week").copy()
    r, fixed, _, *_ = simulate(city)
    stores = r.store_nights / len(past)
    f["break_even_orders"] = stores * fixed / r.variable_per_order
    for col in ["orders", "lower", "upper"]:
        f["cm_" + col] = f[col] * r.variable_per_order - stores * fixed
    return past, f


def forecast_panel():
    city = st.selectbox("Forecast city", sorted(read("forecast").city.unique()))
    past, f = projection(city)
    fig = go.Figure()
    fig.add_scatter(
        x=past.wk,
        y=past.orders,
        name="Actual",
        mode="lines+markers",
        line=dict(color=INK, width=3),
    )
    for col in ["lower", "upper"]:
        fig.add_scatter(
            x=f.week,
            y=f[col],
            line_width=0,
            mode="lines",
            showlegend=False,
            fill="tonexty" if col == "upper" else None,
            fillcolor="rgba(99,72,223,.2)",
            hoverinfo="skip",
        )
    fig.add_scatter(
        x=f.week,
        y=f.orders,
        name="Forecast",
        line=dict(color=PURPLE, width=3, dash="dot"),
        mode="lines+markers",
        customdata=f[["lower", "upper"]],
        hovertemplate="%{x|%d %b}<br>%{y:,.0f} orders<br>Range %{customdata[0]:,.0f}–%{customdata[1]:,.0f}<extra></extra>",
    )
    fig.add_hline(
        y=f.break_even_orders.iloc[0],
        line_dash="dot",
        line_color=RED,
        annotation_text="Break-even",
        annotation_position="top left",
    )
    fig.update_xaxes(tickformat="%d %b", nticks=6)
    fig.update_yaxes(rangemode="tozero", automargin=True)
    show(style(fig, "Weekly night deliveries", 380))
    st.markdown(
        f'<div class="callout"><b>{city} · {f.orders.sum():,.0f} forecast orders over four weeks.</b> At the observed order mix and nightly cost, projected contribution is ₹{f.cm_orders.sum():,.0f}. The weekly break-even threshold is {f.break_even_orders.iloc[0]:,.0f} orders. Selected model · {f.model.iloc[0]}.</div>',
        unsafe_allow_html=True,
    )
    st.caption(
        "The shaded range reflects historical forecast error. Projected contribution assumes the same enabled stores, fee mix and unit costs. It is a planning scenario."
    )
    st.download_button(
        "Download city forecast and scenarios",
        f.to_csv(index=False),
        city + "_plan.csv",
    )
