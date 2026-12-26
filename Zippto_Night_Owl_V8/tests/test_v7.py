import numpy as np
import pandas as pd
import pytest
from src.diagnostics import holm, design, rolling, predict
from src.competition import lookup
from src.dashboard import followup, ask
from src.v5 import ROOT
from streamlit.testing.v1 import AppTest


def read(k):
    return pd.read_csv(ROOT / "outputs" / f"{k}.csv")


def test_holm_and_power():
    np.testing.assert_allclose(holm([0.03, 0.01, 0.6]), [0.06, 0.03, 0.6])
    e = read("effects").iloc[0]
    assert np.isclose(e.MDE80 / e.SE, 2.801585, atol=1e-5)
    assert 0 < e.scenario_power < 1 and e.p_holm >= e.p


def test_future_independent_models():
    from src.v5 import build

    db = build()
    arr = (
        db.sql(
            "select dt,sum(n) n from post where band='Night' group by dt order by dt"
        )
        .df()
        .n.to_numpy()
        .reshape(-1, 7)
    )
    db.close()
    old, y, _ = rolling(arr)
    later = arr.copy()
    later[-1] *= 2
    new, _, _ = rolling(later)
    np.testing.assert_allclose(
        new[y.sum(1) != arr[-1].sum()], old[y.sum(1) != arr[-1].sum()]
    )
    np.testing.assert_allclose(predict(arr[:3], 2)[0], arr[2])
    scores = read("backtest")
    assert len(scores) == 20 and scores.coverage_trials.eq(3).all()
    for _, g in scores.groupby("city"):
        assert g[g.selected].daily_MAE.iloc[0] == g.daily_MAE.min()


def test_cost_and_cohort():
    b = read("break_even").query("area=='All'").sort_values("rider_change")
    assert b.minimum_profitable.is_monotonic_increasing
    assert (b.minimum_profitable > b.break_even).all()
    assert np.isclose(b.iloc[1].period_cm, read("band").iloc[1].cm)
    c = read("cohorts")
    assert len(c) == 36 and c.query("week_offset==0").retained_pct.eq(100).all()
    assert c.query("week_offset==0").buyers.sum() == read("behavior").iloc[1].users
    assert (c.active <= c.buyers).all()


def test_context():
    p = followup("What about Mumbai?", "Weekly night AOV in Hyderabad")
    result, q, args = lookup(p)
    assert len(result) == 8 and "Mumbai" in args and "Night" in args
    assert lookup("night margin by city; drop table summary") is None
    assert lookup("predict next week AOV in Mumbai") is None
    assert ask("is lift 99%") is None


def test_pages_and_chat():
    a = AppTest.from_file("../app.py", default_timeout=45).run()
    for page in [
        "Data quality",
        "Unit economics",
        "City & store",
        "Customer behaviour",
        "Ask the data",
    ]:
        a.sidebar.radio[0].set_value(page).run()
        assert not a.exception
    a.text_input[0].set_value("Weekly night AOV in Hyderabad").run()
    assert len(a.code) == 1 and not a.exception
    a.text_input[0].set_value("And Mumbai?").run()
    assert not a.exception and "Mumbai" in a.dataframe[0].value.city.values


def test_excel_and_report():
    from zipfile import ZipFile
    from pypdf import PdfReader

    with ZipFile(ROOT / "outputs/answers.xlsx") as z:
        assert z.testzip() is None
        assert (
            len(
                [
                    f
                    for f in z.namelist()
                    if f.startswith("xl/worksheets/sheet") and f.endswith(".xml")
                ]
            )
            == 14
        )
        assert b"Pandas matched" in z.read("xl/sharedStrings.xml")
    report = PdfReader(ROOT / "reports/Final_Report.pdf")
    assert len(report.pages) == 4 and "store-night" in report.pages[0].extract_text()
