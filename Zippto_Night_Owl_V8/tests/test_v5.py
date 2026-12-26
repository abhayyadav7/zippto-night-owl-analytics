import pytest
import pandas as pd
import numpy as np
from src.v5 import build, audit, questions, sql, ROOT, LAUNCH
from src.verify import verify
from src.dashboard import ask
from src.study import study, forecast
from streamlit.testing.v1 import AppTest


@pytest.fixture(scope="module")
def db():
    d = build()
    yield d
    d.close()


def test_source(db):
    assert {
        "customers",
        "stores",
        "raw",
        "riders",
        "hourly",
        "costs",
        "assignment",
    } <= set(db.sql("show tables").df().name)
    assert audit(db).set_index("Issue").loc["Unlinked refunds", "Affected"] == 0


def test_dedup(db):
    assert (
        db.sql("select count(distinct order_id) from raw").fetchone()
        == db.sql("select count(*) from events").fetchone()
    )
    assert (
        db.sql("select count(*) from exact_rows").fetchone()[0]
        < db.sql("select count(*) from raw").fetchone()[0]
    )


def test_refunds(db):
    assert (
        db.sql(
            "select count(*) from refunds where original_id like '%-R' or refund<=0"
        ).fetchone()[0]
        == 0
    )
    assert np.isclose(
        db.sql("select sum(refund) from delivered").fetchone()[0],
        db.sql("select sum(refund) from refunds").fetchone()[0],
    )


def test_clock(db):
    db.execute("begin")
    try:
        db.execute(
            """create temp table raw as select r.* replace(v.id as order_id,v.t as created_at,'legacy_pos' as source_system) from
  (select * from main.raw where status='DELIVERED' and not is_test limit 1) r
  cross join (values ('a','2026-09-27T18:29:59Z'),('b','2026-09-27T18:30:00Z'),('c','2026-09-28T03:59:59+05:30'),('d','2026-09-28T04:00:00+05:30')) v(id,t)"""
        )
        db.execute(sql(1).replace("create table", "create temp table"))
        assert db.sql(
            "select band,dt>=date '2026-09-28' from delivered order by order_id"
        ).fetchall() == [
            ("Day", False),
            ("Night", True),
            ("Night", True),
            ("Day", True),
        ]
    finally:
        db.execute("rollback")


def test_idle(db):
    db.execute("begin")
    try:
        fixed = db.sql("select sum(fixed) from calendar").fetchone()[0]
        db.execute("delete from delivered where band='Night' and dt=date '2026-09-28'")
        db.execute(
            sql(2)
            .replace("create table", "create temp table")
            .replace("create view", "create temp view")
        )
        assert (
            db.sql("select count(*) from ledger where n=0").fetchone()
            == db.sql("select count(*) from stores where night_enabled").fetchone()
        )
        assert np.isclose(db.sql("select sum(fixed) from ledger").fetchone()[0], fixed)
    finally:
        db.execute("rollback")


def test_queries(db):
    assert len(verify(db)) == 12


def test_itt(db):
    assert (
        db.sql("select count(*) from users").fetchone()
        == db.sql("select count(*) from assignment").fetchone()
    )
    assert db.sql("select count(*) from users where orders=0").fetchone()[0] > 0
    assert (
        db.sql("select sum(n) from post where band='Night'").fetchone()
        == db.sql("select sum(orders) from users").fetchone()
    )


def test_stats(db):
    from scipy.stats import ttest_ind

    f = study(db)
    v = f["effects"].iloc[0]
    a, b = [
        db.sql(f"select orders from users where experiment_group='{k}'").df().orders
        for k in ["free_delivery", "control"]
    ]
    assert v.p == pytest.approx(ttest_ind(a, b, equal_var=False).pvalue, abs=1e-16)
    assert v.boot_low < v.difference < v.boot_high
    assert f["weekly_effects"].difference.sum() == pytest.approx(v.difference)


def test_forecast(db):
    f = forecast(db)
    assert len(f["forecast"]) == 16 and f["backtest"].selected.sum() == 4
    assert (
        f["forecast"].week > db.sql("select max(dt) from post").df().iloc[0, 0]
    ).all()


def test_bot():
    assert ask("Which city has the worst night margin?") == 6
    assert ask("Is lift 90%?") is None and ask("future salaries") is None


def test_ui():
    at = AppTest.from_file("../app.py", default_timeout=60).run()
    assert not at.exception and len(at.metric) == 9
    at.sidebar.date_input[0].set_value((LAUNCH.date(),LAUNCH.date())).run()
    assert not at.exception and 0<int(at.metric[0].value.replace(",",""))<10000
    at.sidebar.date_input[0].set_value((LAUNCH.date(),pd.Timestamp("2026-11-22").date())).run()
    old = at.metric[0].value
    at.sidebar.multiselect[3].select(at.sidebar.multiselect[3].options[9]).run()
    assert not at.exception and at.metric[0].value != old
    at.sidebar.multiselect[3].set_value([]).run()
    for i, v in [(0, "Bengaluru"), (1, "SBEN00"), (2, "Night"), (4, "control")]:
        at.sidebar.multiselect[i].select(v).run()
        assert not at.exception and at.metric[0].value != old
    assert at.metric[-1].value == "—"
    for page in ["Experiment", "Evidence", "Demand & retention", "Ask the data"]:
        at.sidebar.radio[0].set_value(page).run()
        assert not at.exception
    at.text_input[0].set_value("night repeat rate").run()
    assert not at.exception and len(at.code) == 1


def test_publish():
    from run import generate
    from pypdf import PdfReader
    import zipfile

    generate()
    for name, n in [("CFO_Memo", 1), ("Final_Report", 4)]:
        p = PdfReader(ROOT / "reports" / (name + ".pdf"))
        assert len(p.pages) == n and "contribution" in p.pages[0].extract_text()
    assert zipfile.ZipFile(ROOT / "outputs/answers.xlsx").testzip() is None
