import streamlit as st
import os, time, hashlib, json, io, base64
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from src.core import load, pack, run, clean, validate, experiment, ledger, require
from src.report import pdf
from src import workspace as w
import sqlglot
from src import enterprise as ent
from src.engine import guard

st.set_page_config(page_title="Zippto · Night Owl V4.0", page_icon="🌙", layout="wide")
st.html("""<style>
[data-testid="stMainBlockContainer"]{max-width:1500px;padding-top:3.7rem}
[data-testid="stMetric"]{border-top:3px solid #109887;padding:1rem;border-radius:12px}
h1,h2,h3{letter-spacing:-.035em}
@media(max-width:600px){h1{font-size:1.8rem!important}}
</style>""")
S = st.session_state
pages = [
    "Executive Dashboard",
    "Dataset Management",
    "Data Cleaning",
    "SQL Analytics Studio",
    "Profitability",
    "Customer Behaviour",
    "A/B Experiment",
    "AI Data Analyst",
    "Report Builder",
]
pages.extend([*w.extra, *ent.pages, "Readiness"])
questions = [
    (
        "Delivered orders · 16 weeks",
        "Check week coverage before counting unique orders.",
    ),
    ("Net GMV by city", "Rank cities since launch using the documented refund basis."),
    ("Night order percentage", "Use the full launched population as denominator."),
    ("Average order value", "Compare both periods with the same value definition."),
    ("On-time delivery percentage", "Check the documented SLA and missing times."),
    (
        "Contribution margin per order",
        "Aggregate the full operating calendar before division.",
    ),
    ("Lowest night contribution", "Review city totals including inactive nights."),
    ("Night repeat rate", "Document customer eligibility and observation window."),
    ("Refund rate", "Compare both periods using the documented refund unit."),
    ("Duplicates removed", "Reconcile audit counts across stages."),
    ("Raw UTC rows", "Inspect original timestamp offsets and source conventions."),
    (
        "Free delivery lift",
        "Start with assigned users. Keep zero counts and guard a zero control mean.",
    ),
]
metrics = [
    "Total delivered orders",
    "Net GMV",
    "Night order share",
    "Average order value",
    "On-time delivery",
    "Contribution margin",
    "Refund rate",
    "Customer repeat rate",
    "Experiment lift",
]
titles = [f"{i+1:02}  {v[0]}" for i, v in enumerate(questions)]


@st.cache_data(
    ttl=900, max_entries=2, show_spinner="Reading archive and building Parquet tables…"
)
def ingest(data):
    return load(data, member_parquet)


@st.cache_data(ttl=900, max_entries=10, show_spinner=False)
def member_parquet(data):
    from src.core import csv_parquet

    return csv_parquet(data)


def csv(d):
    return d.to_csv(index=False).encode("utf-8-sig")


def show(d, key):
    st.dataframe(d.head(500), hide_index=True, width="stretch")
    st.download_button("Download CSV", csv(d), key + ".csv", key="csv" + key)


def chart(fig):
    fig.update_layout(
        height=340,
        margin=dict(t=54, b=30, l=12, r=10),
        colorway=["#149d91", "#8973de", "#e79849"],
    )
    st.plotly_chart(fig, width="stretch")


def docs():
    for k, v in S.docs.items():
        with st.expander(k):
            st.code(v, language="json" if k.lower().endswith("json") else "markdown")


def frame(k):
    return pd.read_parquet(io.BytesIO(S.tables[k]))


def reset():
    S.cards = {}
    S.answers = {}
    S.pop("result", None)
    S.pop("preview", None)


def schema():
    import pyarrow.parquet as pq

    return {k: list(pq.read_schema(io.BytesIO(v)).names) for k, v in S.tables.items()}


def dataset():
    S.inspected = True
    k = st.selectbox("Inspect table", S.tables.keys())
    d = frame(k)
    cols = st.columns(3)
    for c, label, n in zip(
        cols,
        ["Rows", "Columns", "Duplicate candidates"],
        [len(d), len(d.columns), d.duplicated().sum()],
    ):
        c.metric(label, f"{n:,}", border=True)
    a, b, c, e = st.tabs(["Records", "Quality", "Relationships", "Brief & costs"])
    with a:
        show(d, "raw")
    with b:
        st.dataframe(
            pd.DataFrame(
                {
                    "type": d.dtypes.astype(str),
                    "missing": d.isna().sum(),
                    "distinct": d.nunique(),
                }
            )
        )
        st.dataframe(d.describe(include="all").astype(str))
        for field in ["status", "city"]:
            if field in d:
                st.write(field)
                st.dataframe(d[field].value_counts().head(100))
        if {"source_system", "created_at"} <= set(d):
            st.dataframe(
                d.groupby("source_system")
                .head(3)[["source_system", "created_at"]]
                .head(100)
            )
        test = st.selectbox("Check ISO timestamps", d.columns, index=None)
        if test:
            st.dataframe(
                d[
                    pd.to_datetime(
                        d[test], utc=True, format="ISO8601", errors="coerce"
                    ).isna()
                ].head(100)
            )
    with c:
        st.caption(
            "Shared column names are candidate links. Verify keys and cardinality before joining."
        )
        for table, fields in schema().items():
            if table != k:
                st.write(table, sorted(set(fields) & set(d)))
    with e:
        docs()


def cleaning():
    keys = list(S.raw)
    k = st.selectbox("Source orders", keys)
    d = frame(k)
    m = {}
    for field, label in zip(
        ["oid", "uid", "stamp", "city", "status", "test"],
        [
            "Order ID",
            "Customer ID",
            "Order timestamp",
            "City",
            "Delivery status",
            "Optional test flag",
        ],
    ):
        m[field] = st.selectbox(label, d.columns, index=None)
    if not all(list(m.values())[:5]):
        st.info("Map the five required fields to preview changes.")
        return
    fields = [v for v in m.values() if v]
    require(len(set(fields)) == len(fields), "Choose distinct fields")
    rules = {}
    rules["statuses"] = st.multiselect(
        "Delivered values", d[m["status"]].dropna().unique()
    )
    rules["tests"] = (
        st.multiselect("Exclude test values", d[m["test"]].dropna().unique())
        if m["test"]
        else []
    )
    rules["zone"] = st.radio(
        "Zone of ISO timestamps without offset (explicit offsets always respected)",
        ["IST", "UTC"],
        horizontal=True,
        index=None,
    )
    for key, label in [
        ("exact", "Drop exact duplicate rows"),
        ("normalize", "Trim and map city names"),
        ("missing", "Exclude missing required keys, city or time"),
        ("invalid", "Exclude invalid timestamps"),
        ("first", "Keep first surviving row per order ID in file order"),
    ]:
        rules[key] = st.checkbox(label)
    rules["cities"] = json.loads(st.text_input("City replacements as JSON", "{}"))
    ref = st.selectbox("Optional eligible refund events", keys, index=None)
    r = None
    rm = {}
    if ref:
        r = frame(ref)
        for name in ["oid", "rid", "amount"]:
            rm[name] = st.selectbox("Refund field · " + name, r.columns, index=None)
        require(
            all(rm.values()) and len(set(rm.values())) == 3,
            "Map three distinct refund fields",
        )
        r = r[list(rm.values())].rename(columns={v: k for k, v in rm.items()})
        st.caption(
            "Sum signed amounts by order, zero if unmatched. Verify eligibility and signs against the brief. No automatic GMV adjustment."
        )
    st.caption("Night covers 00:00–03:59:59… IST. Launch starts 28 Sep 2026 IST.")
    config = json.dumps([k, m, rules, ref, rm], default=str)
    if st.button("Preview changes"):
        S.recipe = config
        started = time.perf_counter()
        require(
            rules["statuses"] and rules["zone"],
            "Select delivered statuses and timezone",
        )
        S.preview = (config, *clean(d, m, rules, r))
        w.log("Validation", config, len(d), time.perf_counter() - started)
    if "preview" in S and S.preview[0] == config:
        _, x, a = S.preview
        st.dataframe(a)
        st.dataframe(x.head(50))
        validate(x)
        if st.button("Approve rules and replace analysis", type="primary"):
            w.approve(config, x, a)
            st.rerun()
    if "clean" in S.tables:
        st.subheader("Approved dataset")
        show(frame("clean"), "clean")
        st.code("\n".join(S.log))


def studio():
    with st.expander("Table and column explorer"):
        st.json(schema())
    slot = st.segmented_control(
        "Query tabs",
        ["Workbook", "Scratch B", "Scratch C"],
        default="Workbook",
        selection_mode="single",
    )
    q = (
        st.selectbox("Workbook", ["Scratch"] + titles)
        if slot == "Workbook" or not slot
        else slot
    )
    if q in titles:
        st.info(questions[titles.index(q)][1])
        with st.expander("Before approval"):
            st.write(
                "Inspect joins and null handling. Confirm the documented population and units. Compare totals against an independent control."
            )

    with st.expander("Insert field or format SQL"):
        choice = st.selectbox(
            "Schema suggestions",
            [
                f'"{t}"."{c.replace(chr(34),chr(34)*2)}"'
                for t, cols in schema().items()
                for c in cols
            ],
        )
        key = "editor" + q
        if st.button("Insert selection"):
            S[key] = S.get(key, S.saved.get(q, "")) + " " + choice
        if st.button("Format SQL"):
            S[key] = sqlglot.transpile(
                S.get(key, S.saved.get(q, "")),
                read="duckdb",
                write="duckdb",
                pretty=True,
            )[0]
    text = st.text_area("DuckDB SQL", S.saved.get(q, ""), height=170, key="editor" + q)
    S.saved[q] = text
    st.code(text, language="sql")
    if st.button("Explain plan"):
        st.code(w.execute(text, S.tables, plan=True).iloc[0, -1])
    a, b, c = st.columns(3)
    if a.button("Save draft"):
        S.saved[q] = text
        st.toast("Saved for this session")
    b.download_button("Export SQL", text, q[:2] + ".sql")
    st.caption(
        "Running a suggestion constitutes your approval to execute the displayed SQL. Verify every field first."
    )
    if c.button("Run SQL", type="primary"):
        S.pop("result", None)
        start = time.perf_counter()
        S.history.append((q, text))
        try:
            with st.spinner("Executing…"):
                d = w.execute(text, S.tables)
                S.attempts[q] = (text, d.head(50))
            S.result = (q, text, d, time.perf_counter() - start, S.context)
        except Exception as err:
            S.attempts[q] = (text, str(err))
            S.error = str(err)
            st.error(str(err))
            st.caption(
                "Check spelling and quoted identifiers in the explorer, explicit numeric casts and grouping. Only one read-only query is allowed."
            )
    with st.expander("History"):
        for name, sql in reversed(S.history):
            st.write(name)
            st.code(sql, language="sql")
    if "result" not in S or S.result[:2] != (q, text) or S.result[-1] != S.context:
        return
    _, _, d, elapsed, _ = S.result
    st.caption(f"{len(d):,} rows · {elapsed:.3f} s · first 500 shown")
    show(d, "result")
    st.download_button("Parquet", pack(d), "result.parquet")
    st.caption(
        f"Result memory {d.memory_usage(deep=True).sum()/1024:,.1f} KiB • execution time includes table registration"
    )
    if st.button("Pin for comparison"):
        S.prior = (text, d.head(500))
    if "prior" in S:
        with st.expander("Compare first 500 rows"):
            st.code(S.prior[0])
            st.dataframe(S.prior[1])
            st.dataframe(d.head(500))
    numeric = list(d.select_dtypes("number"))
    if numeric and len(d) > 1:
        x = st.selectbox("Category", d.columns)
        y = st.selectbox("Measure", numeric)
        if x != y:
            chart(px.bar(d.head(100), x=x, y=y))
    if q not in titles and "clean" not in S.tables:
        return
    require("clean" in S.tables, "Approve cleaning before signing off")
    require(
        len(d) > 0
        and numeric
        and not d.isna().any().any()
        and not d.duplicated().any(),
        "Review empty results, missing values, duplicates or missing numeric measures.",
    )
    st.caption(
        "Structural checks passed. Verify population, units and business logic manually."
    )
    if q in titles:
        guard(titles.index(q) + 1, text, S.raw, json.loads(S.approved_recipe)[0], d)
        check = st.checkbox(
            "Verified against the brief • " + questions[titles.index(q)][1],
            key="review"
            + hashlib.sha256(
                (q + text + S.context + str(S.revision)).encode()
            ).hexdigest(),
        )
    else:
        check = True
    row = st.number_input("Headline row (1-based)", 1, len(d))
    col = st.selectbox("Headline measure", numeric)
    definition = st.text_input(
        "Business definition", value=q if q in titles else "", key="def" + q
    )
    aggregation = st.text_input("Aggregation and required filters", key="agg" + q)
    assumptions = st.text_input("Assumptions and validation evidence", key="ass" + q)
    note = st.text_input("Units and scope of the selected value", key="note" + q)
    metric = st.selectbox(
        "Also publish selected value to dashboard", metrics, index=None
    )
    if st.button(
        "Approve result",
        disabled=not (definition and aggregation and assumptions)
        or not check
        or not note
        or len(d) > 1000
        or (q not in titles and not metric),
    ):
        w.log("Analytics", (q, text, col, row, metric, note, S.context))
        if metric:
            w.log("Dashboard", (metric, col, row, note, text, S.context))
        answer = (text, d, str(d[col].iloc[row - 1]), note, S.context)
        if q in titles:
            S.answers[q] = answer
            ent.publish(q, answer, definition, aggregation, assumptions)
        if metric:
            S.cards[metric] = answer
            ent.publish(metric, answer, definition, aggregation, assumptions)
        st.success("Approved snapshot saved to report")
    if len(d) > 1000:
        st.warning("Aggregate to 1,000 rows or fewer for approval.")


def dashboard():
    if "scope" in S.get("tables", {}) and upload:
        w.scope_status()
    st.caption(
        "Approved snapshots • expand a card to inspect the original filters and query. Changing filters requires a fresh run."
    )
    if not S.get("cards"):
        st.info(
            "Approve cleaning, then run and approve your analysis in SQL Analytics Studio."
        )
    for i, q in enumerate(metrics):
        if i % 3 == 0:
            cols = st.columns(3)
        with cols[i % 3]:
            answer = S.get("cards", {}).get(q)
            st.metric(q, answer[2] if answer else "—", border=True)
            if answer:
                st.caption(answer[3])
                with st.expander("Inspect"):
                    st.write(answer[4])
                    st.code(answer[0], language="sql")
                    st.dataframe(answer[1])


def customers():
    d = frame("scope").sort_values("ist").copy()
    require(len(d), "No matching orders")
    st.caption(
        "First observed order within scope defines new. Later orders count as repeat. Cohorts begin Monday. Partial weeks and short follow-up can depress retention."
    )
    d["week"] = d.ist.dt.to_period("W").dt.start_time
    d["kind"] = d.uid.duplicated().map({True: "Repeat", False: "New"})
    chart(
        px.bar(
            d.groupby(["week", "kind"]).size().reset_index(name="orders"),
            x="week",
            y="orders",
            color="kind",
            title="Weekly orders by customer history",
        )
    )
    chart(
        px.bar(
            d.groupby(["city", "kind"]).size().reset_index(name="orders"),
            x="city",
            y="orders",
            color="kind",
            title="City mix",
        )
    )
    chart(
        px.histogram(
            d.uid.value_counts().rename("orders").reset_index(),
            x="orders",
            title="Orders per customer",
        )
    )
    n = d[d.period == "Night"].copy()
    if n.empty:
        return
    n["cohort"] = n.groupby("uid").week.transform("min")
    n["weeks since first night"] = (n.week - n.cohort).dt.days // 7
    mat = n.pivot_table(
        index="cohort",
        columns="weeks since first night",
        values="uid",
        aggfunc="nunique",
    )
    chart(
        px.imshow(
            mat.div(mat[0], axis=0),
            text_auto=".0%",
            title="Night retention • active share of initial cohort",
            aspect="auto",
            color_continuous_scale="Teal",
        )
    )
    st.caption("Blank cells indicate no observed return or unavailable follow-up.")


def profit():
    docs()
    st.info(
        "Full population required for fixed costs. City and date filters apply to the operating calendar. No fixed costs are split between users. Provide store IDs and numeric amounts in a common currency from the cost sheet."
    )
    st.caption(
        "facts • oid, store, revenue, rider, packaging and optional signed net_gmv • one row per clean order. Costs positive. Revenue must reflect the documented refund treatment."
    )
    f = st.text_area("Order facts SQL", S.saved.get("facts", ""))
    st.caption(
        "schedule • store, city, date (IST), period (Night or Day), fixed • one row per operating period including zero-order nights. Supply documented day treatment."
    )
    s = st.text_area("Calendar SQL", S.saved.get("schedule", ""))
    basis = st.text_area(
        "Cost sheet reference, rates and coverage checks", S.get("basis", "")
    )
    if st.button("Approve cost inputs and calculate", disabled=not (basis and f and s)):
        a = w.execute(f, S.tables)
        b = w.execute(s, S.tables)
        if "net_gmv" in a:
            a["net_gmv"] = pd.to_numeric(a.net_gmv)
            require(a.net_gmv.notna().all(), "Missing net GMV")
        l = ledger(frame("clean"), a, b)
        S.tables.update(facts=pack(a), schedule=pack(b), ledger=pack(l))
        S.saved.update(facts=f, schedule=s)
        S.basis = basis
        ent.invalidate()
        S.cards = {}
        S.answers = {}
        S.exports = []
        S.snapshots = {}
        S.attempts = {}
        S.pop("experiment_summary", None)
        S.pop("forecast_summary", None)
        S.pop("prior", None)
        S.pop("result", None)
        st.rerun()
    if "ledger" not in S.tables:
        return
    st.write("Applied assumptions", S.basis)
    require(not arms, "Clear group filters to review full operating costs")
    l = filtered(frame("ledger"), "date")
    require(len(l) > 0, "No calendar entries in scope")
    measures = ["revenue", "rider", "packaging", "fixed"]
    chart(
        px.bar(
            l.groupby("period")[measures].sum().reset_index(),
            x="period",
            y=measures,
            barmode="group",
            title="Revenue and operating costs",
        )
    )
    for key in ["city", "date"]:
        x = l.groupby([key, "period"]).margin.sum().reset_index()
        chart(
            (px.bar if key == "city" else px.line)(
                x, x=key, y="margin", color="period", title="Contribution by " + key
            )
        )
    chart(
        px.histogram(
            x=frame("scope").ist.dt.hour, nbins=24, title="Orders by hour • IST"
        )
    )
    r = l[measures].sum()
    chart(
        go.Figure(
            go.Waterfall(
                x=measures + ["margin"],
                y=[r.revenue, -r.rider, -r.packaging, -r.fixed, 0],
                measure=["relative"] * 4 + ["total"],
            )
        ).update_layout(title="Revenue to contribution")
    )
    show(l, "ledger")


def ab():
    st.caption(
        "Return uid and arm for every assigned user, including those with no orders. Verify date eligibility. City filters restrict orders only. Arm filters are ignored for the comparison."
    )
    sql = st.text_area("Assignment SQL", S.saved.get("assigned", ""))
    if st.button("Approve assignments"):
        a = w.execute(sql, S.tables)
        require(
            a.arm.nunique() == 2
            and a.arm.notna().all()
            and a.uid.notna().all()
            and a.uid.is_unique,
            "Check assignment uniqueness and both arms",
        )
        S.tables["assigned"] = pack(a)
        S.saved["assigned"] = sql
        ent.invalidate()
        S.cards = {}
        S.answers = {}
        S.exports = []
        S.snapshots = {}
        S.attempts = {}
        S.pop("experiment_summary", None)
        S.pop("forecast_summary", None)
        S.pop("prior", None)
        S.pop("result", None)
        st.rerun()
    if "assigned" not in S.tables:
        return
    a = frame("assigned")
    free = st.selectbox("Free-delivery arm", a.arm.unique(), index=None)
    if free is None:
        return
    control = next(v for v in a.arm.unique() if v != free)
    out, stats = experiment(filtered(frame("clean"), "ist"), a, [free, control])
    S.experiment_summary = str((S.context, free, control, out.to_string(), stats))
    w.advanced_ab(filtered(frame("clean"), "ist"), a, free, control)
    show(out, "comparison")
    chart(px.bar(out, x="arm", y="mean", title="Night orders per assigned user"))
    st.write(stats)
    st.caption(
        "Lift is relative to control. Two-sided Welch test and 95% interval concern the absolute mean difference (free minus control). Requires independent users and adequate samples. Undefined tests are omitted. Causal interpretation requires verified randomization, exposure windows and no interference."
    )


def assistant():
    ent.copilot(schema())


def report():
    st.caption(
        "Drafts are session-only. Attach chart screenshots as PNG or JPEG for PDF and Markdown."
    )
    sections = [
        "Executive summary",
        "Dataset description",
        "Cleaning methodology",
        "Data quality audit",
        "Customer behaviour",
        "Business risks",
        "Evidence references",
        "Technical appendix",
        "Profitability analysis",
        "Experiment analysis",
        "Limitations",
        "Scenario analysis",
        "Forecasting limitations",
        "Appendix",
        "CFO memo",
        "Recommendations",
    ]
    for label in sections:
        S.notes[label] = st.text_area(label, S.notes.get(label, ""))
    imgs = st.file_uploader(
        "Verified visualizations",
        type=["png", "jpg", "jpeg"],
        accept_multiple_files=True,
    )
    body = "# Zippto Night Owl Analytics V4.0\n" + "".join(
        f"\n## {k}\n{v}\n" for k, v in S.notes.items()
    )
    body += (
        "\n## Audit trail\n~~~\n" + "\n".join(S.log) + "\n~~~\n" + S.get("basis", "")
    )
    for metric, (query, _, value, note, ctx) in S.cards.items():
        body += f"\n## {metric}\n{value} • {note}\n{ctx}\n~~~sql\n{query}\n~~~\n"
    rows = []
    for q in titles:
        if q in S.answers:
            sql, d, val, note, ctx = S.answers[q]
            body += f"\n## {q}\n{val} • {note}\n{ctx}\n~~~sql\n{sql}\n~~~\n~~~\n{d.to_string(index=False)}\n~~~\n"
            rows.append([q, val, note, ctx, sql])
        else:
            rows.append([q, "Pending", "", "", ""])
    summary = pd.DataFrame(
        rows, columns=["Question", "Value", "Scope and units", "Filters", "SQL"]
    )
    st.dataframe(summary)
    body += (
        "\n## Business answers\n~~~\n"
        + summary.iloc[:, :3].to_string(index=False)
        + "\n~~~"
    )
    for k in ["facts", "schedule", "assigned"]:
        if k in S.tables and k in S.saved:
            body += "\n## " + k + "\n~~~sql\n" + S.saved[k] + "\n~~~"
    body += w.extras()
    body += (
        "\n## Verified definitions\n"
        + json.dumps(S.active, indent=2)
        + "\n## Diagnostic evidence\n"
        + json.dumps(S.proofs, default=str)
        + "\n## Simulation trials\n"
        + json.dumps(S.saved_sims, default=str)
    )
    if S.forecasts:
        body += "\n## Forecast snapshots\n" + json.dumps(S.forecasts, default=str)

    body = body.replace(
        "V4.0\n",
        "V4.0\n## Contents\n"
        + "\n".join(line[3:] for line in body.splitlines() if line.startswith("## "))
        + "\n",
        1,
    )
    fingerprint = hashlib.sha256(
        body.encode() + b"".join(i.getvalue() for i in imgs) + str(S.snapshots).encode()
    ).hexdigest()
    if fingerprint != S.get("reviewed"):
        S.reviewed = None
        S.exports = []
    if st.checkbox("Review export"):
        st.text(body)
        if not st.checkbox(
            "I reviewed the evidence, unanswered questions and conclusions",
            key="final" + fingerprint,
        ):
            return
        S.reviewed = fingerprint
        st.download_button(
            "Excel",
            ent.excel(summary),
            "analysis.xlsx",
            on_click=w.download,
            args=("xlsx",),
        )
        w.log("Report preview", S.context)
        st.download_button(
            "Interactive HTML",
            w.html_report(body, imgs),
            "report.html",
            on_click=w.download,
            args=("HTML",),
        )
        st.download_button(
            "PDF",
            pdf(body, [i.getvalue() for i in imgs]),
            "report.pdf",
            on_click=w.download,
            args=("pdf",),
        )
        for img in imgs:
            body += f"\n![Chart](data:{img.type};base64,{base64.b64encode(img.getvalue()).decode()})\n"
        st.download_button(
            "Markdown", body, "report.md", on_click=w.download, args=("md",)
        )
        st.download_button(
            "Answers CSV",
            csv(summary),
            "answers.csv",
            on_click=w.download,
            args=("csv",),
        )


with st.sidebar:
    st.markdown("### 🌙  Zippto\nNight Owl Analytics • V4.0")
    page = st.selectbox("Workspace", pages)
    upload = st.file_uploader("Dataset ZIP", type="zip")
    if upload and "answers" in S:
        st.divider()
        st.caption("Assessment progress")
        st.progress(
            len(S.answers) / 12, text=f"{len(S.answers)} of 12 questions approved"
        )
    st.caption("Change light or dark theme in Settings.")
st.caption("ZIPPTO   /   NIGHT OWL ANALYTICS    •    V4.0")
st.title(page)


def filtered(d, key):
    mask = d[key].dt.date.between(*dates)
    if cities:
        mask &= d.city.isin(cities)
    if periods:
        mask &= d.period.isin(periods)
    return d.loc[mask]


try:
    if not upload:
        st.info(
            "Upload the original ZIP from the sidebar. Open Dataset Management to inspect its documents and tables."
        )
        if page == pages[0]:
            st.subheader("Start an analysis")
            for box, (title, detail) in zip(
                st.columns(3),
                [
                    (
                        "01   Inspect",
                        "Check source tables and review the quality scorecard.",
                    ),
                    (
                        "02   Prepare",
                        "Map fields, review exclusions and approve delivered orders.",
                    ),
                    (
                        "03   Publish",
                        "Verify your SQL and select metrics for this dashboard.",
                    ),
                ],
            ):
                with box.container(border=True):
                    st.markdown("**" + title + "**")
                    st.write(detail)
        st.stop()
    data = upload.getvalue()
    digest = hashlib.sha256(data).hexdigest()
    if S.get("digest") != digest:
        started = time.perf_counter()
        raw, documents = ingest(data)
        for key in ["last", "basis", "error"]:
            S.pop(key, None)
        S.update(
            digest=digest,
            raw=raw,
            tables=dict(raw),
            docs=documents,
            history=[],
            log=[],
            saved={},
            notes={},
        )
        reset()
        w.initialize(upload.name)
        ent.init()
        S.gate = 0.0
        S.pop("pending_filters", None)
        S.pop("quality_table", None)
        S.inspected = False
        S.pop("replayed", None)
        w.log("Source", "Ingest and Parquet", seconds=time.perf_counter() - started)
    else:
        S.cache_hits += 1
    S.context = "Raw tables"
    if "clean" in S.tables:
        d = frame("clean")
        with st.sidebar:
            st.subheader("Order scope")
            pending = S.pop("pending_filters", None)
            if pending:
                S["cityscope"], S["timescope"], S["perioddates"], S["armscope"] = (
                    pending[0],
                    pending[1],
                    tuple(pending[2:4]),
                    pending[4],
                )
            cities = st.multiselect("Cities", sorted(d.city.unique()), key="cityscope")
            periods = st.multiselect("Period", ["Night", "Day"], key="timescope")
            low, high = d.ist.min(), d.ist.max()
            if "ledger" in S.tables:
                calendar = frame("ledger")
                low = min(low, calendar.date.min())
                high = max(high, calendar.date.max())
            dates = st.date_input(
                "IST range", (low.date(), high.date()), key="perioddates"
            )
            if len(dates) != 2:
                st.stop()
            arms = []
            if "assigned" in S.tables:
                a = frame("assigned")
                arms = st.multiselect("Experiment arms", a.arm.unique(), key="armscope")
                if arms:
                    d = d[d.uid.isin(a[a.arm.isin(arms)].uid)]
            S.context = f'{dates[0]} – {dates[1]} IST • cities {cities or "all"} • periods {periods or "all"} • arms {arms or "all"}'
            S.range_start, S.range_end = dates
            S.city_filter, S.arm_filter, S.period_filter = cities, arms, periods
            if S.get("last") != S.context or "scope" not in S.tables:
                S.tables["scope"] = pack(filtered(d, "ist"))
                S.last = S.context
            st.caption(
                "Filters affect scope. clean always includes every approved delivered order."
            )
    elif page in [pages[4], pages[5], pages[6]]:
        st.info("Map and approve delivered orders in Data Cleaning first.")
        st.stop()
    if page not in ["Application Health", "Executive Dashboard"]:
        st.caption(
            f"Source {S.digest[:9]}   ·   Revision {S.revision}   ·   {len(S.answers)}/12 approved"
        )
    if page != "Business Alerts":
        w.evaluate()
    if page in ent.pages:
        ent.pages[page]()
    elif page in w.extra:
        if page in [
            "Predictive Lab",
            "Customer Intelligence",
            "Anomaly Review",
            "Store Intelligence",
            "Rider Intelligence",
        ]:
            w.needs("scope")
        w.extra[page]()
    elif page == "Readiness":
        w.tracker(titles)
    else:
        [
            dashboard,
            dataset,
            cleaning,
            studio,
            profit,
            customers,
            ab,
            assistant,
            report,
        ][pages.index(page)]()
except ModuleNotFoundError as exc:
    st.info(
        "Optional package missing. Use models.txt for standard models or requirements-advanced.txt for additional providers."
    )
except Exception as exc:
    w.log("Error", page + " • " + type(exc).__name__)
    if "incidents" in S and page in [
        "Data Cleaning",
        "Pipeline & Lineage",
        "ETL Control",
    ]:
        ent.flag("Pipeline failure", page + " • " + type(exc).__name__, "Critical")
    st.error(f"Check data and inputs • {exc}")
