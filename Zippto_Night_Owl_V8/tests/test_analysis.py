import numpy as np
import pandas as pd
import pytest
from src.analysis import Scenario, forecast, models, trial, detect
from src.core import run


def test_break_even():
    s = Scenario(
        basket=100,
        fee=5,
        gross=30,
        discount=10,
        packaging=5,
        rider=10,
        stores=2,
        nights=3,
        fixed=20,
        volume=12,
    )
    assert s.compute()["margin"] == 0
    assert s.compute()["break_even_orders"] == 12
    assert s.model_copy(update={"volume": 0}).compute()["margin"] == -120
    assert s.model_copy(update={"rider": 50}).compute()["break_even_orders"] is None


@pytest.mark.parametrize("method", ["Z-score", "IQR", "Rolling", "Isolation Forest"])
def test_outlier(method):
    if method == "Isolation Forest":
        pytest.importorskip("sklearn")
    x = pd.Series([3.0] * 50 + [300.0])
    assert detect(x, method, 3, 7).flag.iloc[-1]


@pytest.mark.parametrize("model", models)
def test_future_independent_holdout(model):
    pytest.importorskip("statsmodels")
    pytest.importorskip("sklearn")
    s = pd.Series(
        np.arange(40) + np.sin(np.arange(40)),
        index=pd.date_range("2026-01-01", periods=40),
    )
    frame, score, _ = forecast(s, model, 5)
    s.iloc[32:] += 100
    other, _, _ = forecast(s, model, 5)
    pd.testing.assert_series_equal(frame.holdout, other.holdout)
    assert score["MAE"] >= 0 and frame.future.count() == 5


def test_balance():
    r = trial([0, 0, 1], [1, 2, 3], 0.5, 0.1)
    assert r["SRM p"] == 1 and r["Cohen d"] < 0 and r["Target total N"] > 0


def test_plan():
    assert "PROJECTION" in run("select 1", {}, plan=True).iloc[0, -1]


@pytest.mark.parametrize(
    "kind",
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
def test_chart(monkeypatch, kind):
    from src import workspace

    data = pd.DataFrame(
        dict(city=["A", "B", "A"], period=["Night", "Night", "Day"], amount=[2, 4, 6])
    )
    monkeypatch.setattr(workspace, "frame", lambda _: data)
    fig = workspace.figure(["scope", "city", "amount", "sum", "period", None, [], kind])
    assert len(fig.data) > 0


def test_report(monkeypatch):
    from types import SimpleNamespace
    from src import workspace
    from src.report import pdf

    monkeypatch.setattr(workspace, "S", SimpleNamespace(snapshots={}))
    assert "&lt;script&gt;" in workspace.html_report("<script>", [])
    assert len(pdf("Title", [])) > 1500
