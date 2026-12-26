import json
import pandas as pd
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.utils import simpleSplit
from .v5 import ROOT


def workbook(frames):
    with pd.ExcelWriter(ROOT / "outputs/answers.xlsx", engine="xlsxwriter") as writer:
        for name in [
            "answers",
            "reconciliation",
            "audit",
            "effects",
            "city",
            "forecast",
            "backtest",
            "break_even",
            "cohorts",
            "habit",
            "weekly_effects",
            "fees",
            "adjusted",
            "city_hour",
        ]:
            df = frames[name].copy()
            if name == "answers":
                df.Result = df.Result.map(
                    lambda s: "\n".join(
                        "  ".join(f"{k} = {v}" for k, v in row.items())
                        for row in json.loads(s)
                    )
                )
            df.to_excel(writer, sheet_name=name, index=False)
            ws = writer.sheets[name]
            ws.freeze_panes(1, 1)
            ws.hide_gridlines(2)
            ws.autofilter(0, 0, len(df), len(df.columns) - 1)
            for i, k in enumerate(df):
                width = (
                    [7, 23, 42, 34, 60, 24][i]
                    if name == "answers"
                    else max(
                        17, min(48, max(df[k].astype(str).map(len).max(), len(k)) + 4)
                    )
                )
                ws.set_column(i, i, width)
                ws.write(
                    0,
                    i,
                    k,
                    writer.book.add_format(
                        dict(
                            bold=True,
                            font_color="white",
                            bg_color="#10364B",
                            valign="vcenter",
                        )
                    ),
                )
            if name == "effects":
                for col in ["p", "p_holm"]:
                    ix = df.columns.get_loc(col)
                    ws.conditional_format(
                        1,
                        ix,
                        len(df),
                        ix,
                        dict(
                            type="cell",
                            criteria="<",
                            value=0.05,
                            format=writer.book.add_format(
                                {"bg_color": "#CBF0E9", "num_format": "0.00E+00"}
                            ),
                        ),
                    )
            ws.set_row(0, 30)
            for j in range(1, len(df) + 1):
                fmt = writer.book.add_format(
                    dict(
                        text_wrap=True,
                        valign="vcenter",
                        bg_color="#EBF6F4" if j % 2 else "#FFFFFF",
                        font_color="#153548",
                        num_format="[>=0.0001]#,##0.######;[<=-0.0001]-#,##0.######;0.00E+00",
                    )
                )
                ws.set_row(j, 98 if name == "answers" else 30, fmt)


def publish(f):
    workbook(f)
    r = ROOT / "reports"

    def value(i, key, row=0):
        return json.loads(f["answers"].Result.iloc[i - 1])[row][key]

    n = f["band"].iloc[1]
    day = f["band"].iloc[0]
    e = f["effects"].set_index("metric")
    o = e.loc["orders"]
    m = e.loc["variable_cm"]
    w = f["weekly_effects"]
    b = f["behavior"]
    t = f["checks"].iloc[0]
    cities = f["city"].query("band=='Night'").sort_values("unit_cm", ascending=False)
    worst = cities.iloc[-1]
    best = cities.iloc[0]
    nights = f["calendar"].nights.sum()
    unit = (n.cm + n.fixed) / n.orders
    decision = (
        "Pause expansion and retest pricing"
        if n.cm < 0
        else "Expand in stages with margin checks"
    )
    multi, late = f["habit"].iloc[:2].itertuples(index=False)
    adj = f["adjusted"].iloc[0]
    target = f["break_even"].query("level=='network' and rider_change==0").iloc[0]
    fees = f["fees"].set_index("experiment_group")
    pages = [
        (
            decision,
            [
                (
                    "Night contribution",
                    f'{n.orders:,.0f} night deliveries generated INR {n.cm:,.0f} after store costs. Each contributed INR {n.unit_cm:,.2f}, compared with INR {day.unit_cm:,.2f} by day. Nights accounted for {value(3,"pct"):.1f}% of orders.',
                ),
                (
                    "Store economics",
                    f"Across {nights} enabled store-nights, volume averaged {n.orders/nights:.1f} orders. Break-even requires {n.fixed/nights/unit:.1f} at the current mix and INR {unit:.2f} per order before store costs. Target at least {target.minimum_profitable:.0f} deliveries per store-night. Higher rider costs raise this threshold.",
                ),
                (
                    "Where to intervene",
                    f"{worst.city} recorded INR {worst.unit_cm:.2f} per night order. {best.city} came closest to break-even at INR {best.unit_cm:.2f}. Test consolidating shifts where demand is thin. Track coverage and delivery promises before cutting capacity.",
                ),
                (
                    "Free delivery",
                    f"Orders per assignee rose {o.lift_pct:.1f}% but contribution before fixed costs changed by INR {m.difference:.2f} per assignee. Weekly lift fell from {w.lift_pct.iloc[0]:.1f}% to {w.lift_pct.iloc[-1]:.2f}%. Run a four-week minimum-basket pilot against a paid control. Require positive CM and no decline in on-time service.",
                ),
                (
                    "Retention and next decision",
                    f'{value(8,"pct"):.1f}% of night buyers returned within the window. Ordering in multiple weeks was more common with free delivery ({multi.free:.2%} vs {multi.control:.2%}). The final four weeks showed no clear active-user gain (p={late.p:.2f}). Measure retention after the waiver ends before expanding.',
                ),
            ],
        ),
        (
            "From orders to contribution",
            [
                (
                    "Population",
                    f"From {f['audit'].Before.iloc[0]:,} rows, remove {value(10,'removed'):,} repeated event rows, then tests, refunds and cancellations. {value(1,'orders'):,} deliveries remain across 3 Aug to 22 Nov 2026. Normalize UTC to IST before applying the midnight launch on 28 Sep and the 00:00 to 03:59 night window.",
                ),
                (
                    "Refund treatment",
                    f"Match negative refunds to original IDs after removing the -R suffix. Night GMV of INR {n.gross:,.0f} less INR {n.refunds:,.0f} in refunds gives INR {n.net:,.0f} net. Refund rates were {value(9,'pct',1):.2f}% at night and {value(9,'pct'):.2f}% by day.",
                ),
                (
                    "Night revenue",
                    f"Apply the sheet's 22% to gross less INR {n.discounts:,.0f} discounts, then add INR {n.fees:,.0f} fees. Revenue is INR {n.revenue:,.0f}. Refunds reduce net GMV only under the supplied rule.",
                ),
                (
                    "Cost bridge",
                    f"Deduct INR {n.rider:,.0f} hourly rider costs, INR {n.packaging:,.0f} packaging and INR {n.fixed:,.0f} store costs. Of {nights} scheduled store-nights, {f['calendar'].idle.sum()} had no orders. Idle costs stay in the ledger without a customer.",
                ),
                (
                    "Night contribution by city",
                    "    /    ".join(
                        f"{x.city} {x.unit_cm:.2f}" for x in cities.itertuples()
                    )
                    + " INR per delivery.",
                ),
                (
                    "Service",
                    f"Night on-time delivery was {value(5,'pct',1):.1f}% versus {value(5,'pct'):.1f}% by day. Gross baskets averaged INR {value(4,'aov',1):.2f} versus INR {value(4,'aov'):.2f}.",
                ),
            ],
        ),
        (
            "What the experiment supports",
            [
                (
                    "Assignment",
                    f'{o.assigned_free:,.0f} free and {o.assigned_control:,.0f} control customers include zero buyers. The equal-split check gives p={t.SRM_equal_split:.3f} assuming 50:50 assignment. City balance p={t.city_balance:.3f}, prior day orders p={e.loc["pre"].p:.3f}. Mean fees on night purchases were INR {fees.loc["free_delivery"].average_fee:.0f} vs {fees.loc["control"].average_fee:.0f}.',
                ),
                (
                    "Causal limits",
                    f'Signup age differed by {e.loc["signup_days"].difference:.2f} days (p={e.loc["signup_days"].p:.3f}). Verify assignment and spillovers. Adjusting for city, signup age and prior orders gives {adj.adjusted_difference:.4f} extra orders (HC3 95% CI {adj.low95:.4f} to {adj.high95:.4f}). Secondary tests are exploratory.',
                ),
                (
                    "Intention to treat",
                    f"Night orders per user were {o.free:.4f} versus {o.control:.4f}. Difference {o.difference:.4f}, Welch 95% CI [{o.low95:.4f}, {o.high95:.4f}], p={o.p:.2g}. Within-arm user bootstrap, 1,000 resamples, gives [{o.boot_low:.4f}, {o.boot_high:.4f}]. Holm p={o.p_holm:.2g} across five outcomes. At 80% power, the estimated detectable change is {o.MDE80:.3f}.",
                ),
                (
                    "Conversion and basket",
                    f'Conversion was {e.loc["converted"].free:.2%} versus {e.loc["converted"].control:.2%} (p={e.loc["converted"].p:.3f}). AOV difference INR {e.loc["sales_per_order"].difference:.2f} uses user-level ratio linearization. Buyer composition may change.',
                ),
                (
                    "Costs and timing",
                    f'Allocated margin changed by INR {e.loc["margin"].difference:.2f} per user. Before shared costs the change was INR {m.difference:.2f} (95% CI {m.low95:.2f} to {m.high95:.2f}). The last four versus first four weeks show attenuation (user-level change test p={t.late_minus_early:.2g}). Novelty is one possible explanation.',
                ),
            ],
        ),
        (
            "Retention and demand planning",
            [
                (
                    "Daytime activity",
                    f"Across equal eight-week windows, night buyers moved from {b.before[1]:.3f} to {b.after[1]:.3f} day orders per user. Other users moved from {b.before[0]:.3f} to {b.after[0]:.3f}.",
                ),
                (
                    "Baseline adjustment",
                    f"Standardizing to the pooled distribution of prior day counts on shared support gives {b.standardized_after[1]:.3f} versus {b.standardized_after[0]:.3f}. There is little evidence of a daytime premium. Selection into night buying prevents causal attribution.",
                ),
                (
                    "Four weeks from 23 November",
                    f"Expected total night orders through 20 December are {f['forecast'].orders.sum():,.0f} if weekly patterns hold. Weekday averages imply flat weekly totals. No holiday or pricing change is modeled.",
                ),
                (
                    "Weekly plan and daily validation error",
                    "  /  ".join(
                        f"{x.city} {x.orders:.0f} orders (MAE {f['backtest'].query('selected').set_index('city').loc[x.city,'daily_MAE']:.1f})"
                        for x in f["forecast"].drop_duplicates("city").itertuples()
                    ),
                ),
                (
                    "Validation",
                    "Train on at least three weeks, forecast up to four weeks ahead and advance one week. Rank seasonal naive, moving and expanding averages, smoothing and trend regression by daily MAE. Overlapping folds and model selection make errors optimistic.",
                ),
                (
                    "Uncertainty",
                    "Bounds use the 90th percentile absolute weekly error across available horizons. Just eight weeks of history make these planning ranges exploratory. One-step interval coverage uses only three tests per model. See outputs/backtest.csv.",
                ),
            ],
        ),
    ]
    (r / "Final_Report.md").write_text(
        "\n\n".join(
            "# "
            + title
            + "\n\n"
            + "\n\n".join("## " + h + "\n\n" + p for h, p in sections)
            for title, sections in pages
        ),
        encoding="utf8",
    )
    for name, content in [("CFO_Memo", pages[:1]), ("Final_Report", pages)]:
        pdf = Canvas(str(r / (name + ".pdf")), pagesize=(595, 842))
        pdf.setTitle("Zippto | " + name)
        for i, (title, sections) in enumerate(content):

            def line(x, y, s, size=11, color="#153247", bold=False):
                pdf.setFillColor(color)
                pdf.setFont("Helvetica-Bold" if bold else "Helvetica", size)
                pdf.drawString(x, y, s)

            pdf.setFillColor("#103448")
            pdf.rect(0, 711, 595, 131, fill=1, stroke=0)
            line(
                42,
                795,
                "ZIPPTO    /    NIGHT OWL                                 "
                + ("CFO MEMO" if not i else "ANALYSIS")
                + "    /    28 SEP - 22 NOV 2026",
                10,
                "#88E2CE",
                True,
            )
            line(42, 745, title, 24, "#FFFFFF", True)
            y = 670
            for h, p in sections:
                line(42, y, h, 14, "#067869", True)
                y -= 21
                for s in simpleSplit(p, "Helvetica", 11, 505):
                    line(42, y, s)
                    y -= 15
                y -= 18
            assert y > 171, y
            # Compact comparison charts use a common zero line per panel.
            panels = [
                (
                    "Contribution per order  /  INR",
                    ["Day", "Night"],
                    [day.unit_cm, n.unit_cm],
                ),
                (
                    "Night contribution per order  /  INR",
                    cities.city.tolist(),
                    cities.unit_cm.tolist(),
                ),
                (
                    "Night orders per assignee  /  weekly difference x 1,000",
                    [f"W{j+1}" for j in range(len(w))],
                    (1000 * w.difference).tolist(),
                ),
                (
                    "Weekly night orders  /  forecast",
                    f["forecast"].city.unique().tolist(),
                    f["forecast"].drop_duplicates("city").orders.tolist(),
                ),
            ]
            label, keys, vals = panels[i]
            pdf.setFillColor("#EDF5F4")
            pdf.rect(42, 55, 511, 112, fill=1, stroke=0)
            line(54, 145, label, 10, bold=True)
            width = 482 / len(keys)
            for j, (key, v) in enumerate(zip(keys, vals)):
                x = 57 + j * width
                line(x, 69, key, 9)
                line(x, 124, f"{v:,.2f}", 9, bold=True)
                pdf.setFillColor("#08796D" if v >= 0 else "#C75B42")
                pdf.rect(
                    x, 100, width - 12, 18 * v / max(map(abs, vals)), stroke=0, fill=1
                )
                pdf.setStrokeColor("#8595A1")
                pdf.line(x, 100, x + width - 12, 100)
            line(
                42,
                28,
                "India AI Open   /   Zippto v1.1     •     All amounts in INR     /     Verified queries in outputs/answers.csv",
                9,
            )
            line(525, 28, f"{i+1:02}", 10, bold=True)
            pdf.showPage()
        pdf.save()
    snapshot = dict(
        metadata={"version": 8},
        pipeline={"source": "v1.1"},
        metrics=f["band"].set_index("band").to_dict("index"),
        queries=dict(zip(f["answers"].Question, f["answers"].SQL)),
        forecasts=json.loads(f["forecast"].to_json(date_format="iso")),
        quality=f["reconciliation"].set_index("metric").to_dict("index"),
    )
    (ROOT / "private").mkdir(exist_ok=True)
    (ROOT / "private/snapshot.json").write_text(json.dumps(snapshot))
