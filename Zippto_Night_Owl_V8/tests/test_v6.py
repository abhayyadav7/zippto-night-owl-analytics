import pandas as pd
import numpy as np
from src.competition import lookup, DIMS
from src.v5 import ROOT
from streamlit.testing.v1 import AppTest


def frame(k):
    return pd.read_csv(ROOT / "outputs" / (k + ".csv"))


def test_aggregate_grains():
    d = frame("summary")
    assert len(d) == 405 and not d.duplicated(DIMS).any()
    for dim in DIMS:
        subset = d[(d[[k for k in DIMS if k != dim]] == "All").all(axis=1)]
        assert np.allclose(
            subset[subset[dim] != "All"][["orders", "gross", "cm"]].sum(),
            subset[subset[dim] == "All"][["orders", "gross", "cm"]].iloc[0],
        )
    assert np.isclose(frame("city_hour").cm.sum(), frame("band").cm.sum())


def test_query():
    result, sql, args = lookup("Weekly AOV in Mumbai")
    assert len(result) == 8 and "Mumbai" in args and "Mumbai" not in sql
    assert lookup("Night margin by city")[0].unit_cm.min() < 0
    assert lookup("night margin by city; drop table summary") is None
    assert lookup("predict AOV in Mumbai") is None


def test_offline(monkeypatch):
    monkeypatch.setenv("ZIP_PTO_OFFLINE", "1")
    a = AppTest.from_file("../app.py", default_timeout=30).run()
    assert not a.exception and len(a.metric) == 9
    a.sidebar.selectbox[1].select("Night").run()
    assert float(a.metric[0].value.replace(",", "")) == frame("band").iloc[1].orders
    assert float(a.metric[4].value) == round(frame("band").iloc[1].unit_cm, 2)
    a.sidebar.selectbox[0].select("Mumbai").run()
    assert (
        not a.exception
        and float(a.metric[0].value.replace(",", ""))
        == frame("city").query("city=='Mumbai' and band=='Night'").orders.iloc[0]
    )


def test_sensitivity():
    adj = frame("adjusted")
    assert (
        len(adj) == 7
        and (adj.low95 < adj.adjusted_difference).all()
        and (adj.high95 > adj.adjusted_difference).all()
    )
    week = frame("weekly_effects").difference
    assert np.isclose(
        week[4:].mean() - week[:4].mean(), frame("novelty").difference.iloc[0]
    )
    assert (frame("habit").iloc[:2][["free", "control"]] <= 1).all().all()
