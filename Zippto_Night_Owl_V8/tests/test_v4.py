import io, json, zipfile
import pandas as pd, numpy as np, pytest
from src.engine import guard, geo, utc_mask, simulate, optimize, split_time
from src.analysis import Scenario
from src.core import clean, validate, load, run
from src.agents import index, retrieve, route
from src.studio import train


def sample():
    return Scenario(
        basket=100,
        rider=10,
        packaging=2,
        fee=2,
        gross=50,
        discount=5,
        stores=3,
        nights=2,
        fixed=20,
        volume=100,
    )


def test_launch_utc_test_records():
    d = pd.DataFrame(
        dict(
            oid=list("abcde"),
            uid=list("abcde"),
            stamp=[
                "2026-09-27T18:29:59Z",
                "2026-09-27T18:30:00+00:00",
                "2026-09-28T03:59:59",
                "2026-09-28T04:00:00",
                "bad",
            ],
            city="C",
            status="ok",
            test=["N"] * 4 + ["Y"],
        )
    ).astype("string")
    assert utc_mask(d.stamp).sum() == 2
    x, a = clean(
        d,
        {k: k for k in d},
        dict(
            exact=True,
            tests=["Y"],
            statuses=["ok"],
            normalize=False,
            missing=False,
            zone="IST",
            invalid=False,
            first=False,
        ),
    )
    validate(x)
    assert x.launched.tolist() == [False, True, True, True]
    assert x.period.tolist() == ["Day", "Night", "Night", "Day"]
    assert len(x) == 4 and a.iloc[1].flagged == 1
    with pytest.raises(ValueError):
        validate(pd.concat([x, x]))


def test_metric_gate():
    d = pd.DataFrame({"a": [1]})
    with pytest.raises(ValueError):
        guard(12, "select 1 from clean", {}, "orders", d)
    with pytest.raises(ValueError):
        guard(11, "select 1 from clean", {}, "orders", d)
    assert "orders" in guard(11, "select 1 from orders", {}, "orders", d)


def test_net_gmv():
    d = pd.DataFrame(
        dict(
            city=["A", "A"],
            period=["Day", "Night"],
            oid=["a", "b"],
            uid=["u", "u"],
            net_gmv=[95.0, 80.0],
        )
    )
    assert geo(d).net_gmv.iloc[0] == 175


def test_mc():
    s = sample()
    widths = dict(volume=10, rider=2, refund=2, gross=1, fee=1, fixed=2)
    pd.testing.assert_frame_equal(
        simulate(s, widths, 2, 21), simulate(s, widths, 2, 21)
    )
    assert (
        simulate(s, dict.fromkeys(widths, 0), 0, 1)
        .profit.eq(s.compute()["margin"])
        .all()
    )


def test_solver():
    s = sample()
    assert optimize(s, 25, 10, 5, 10000, 100, [2]).iloc[0].stores == 2
    assert optimize(s, 25, 10, 4, 10000, 100, [2]).empty
    assert optimize(s, 25, 10, 5, 1, 100, [2]).empty


def test_retrieval():
    assert route("explain SQL") == "SQL"
    assert (
        retrieve(index({"rules": "night hours", "schema": "orders"}, False), "night")[
            0
        ][0]
        == "rules #1"
    )


def test_time_training():
    pytest.importorskip("sklearn")
    d = pd.DataFrame(
        {
            "t": np.repeat(pd.date_range("2025-01-01", periods=40), 2),
            "x": range(80),
            "y": np.arange(80) * 3.0,
        }
    )
    m = split_time(d, "t")
    assert d[m].t.max() < d[~m].t.min()
    _, _, _, score, _ = train(d, ["x"], "y", "t", "Linear", False, False)
    assert score < 1e-6
    with pytest.raises(ValueError):
        train(d, ["y"], "y", "t", "Linear", False, False)


def test_api(monkeypatch, tmp_path):
    pytest.importorskip("fastapi")
    pytest.importorskip("httpx")
    from fastapi.testclient import TestClient
    from api import app

    client = TestClient(app)
    assert client.get("/health").status_code == 200
    token = "a" * 40
    monkeypatch.setenv("ZIP_PTO_API_TOKEN", token)
    assert client.get("/v1/metrics").status_code == 401
    client.headers.update({"Authorization": "Bearer " + token})
    p = tmp_path / "snapshot.json"
    monkeypatch.setenv("SNAPSHOT_PATH", str(p))
    assert client.get("/v1/metrics").status_code == 503
    p.write_text(
        json.dumps(
            dict.fromkeys(
                ["metrics", "pipeline", "metadata", "queries", "forecasts", "quality"],
                {},
            )
        )
    )
    for name in ["metadata", "pipeline", "queries", "forecasts", "metrics", "quality"]:
        assert client.get("/v1/" + name).status_code == 200
    assert client.post("/v1/simulation", json={}).status_code == 422
    assert client.post("/v1/simulation", json=sample().model_dump()).status_code == 200
    assert client.post(
        "/v1/report", json={"title": "test", "reviewed": True}
    ).content.startswith(b"%PDF")


def test_cached_member_conversion():
    from src.core import csv_parquet
    from functools import lru_cache

    cached = lru_cache(maxsize=2)(csv_parquet)
    for note in ["one", "two"]:
        b = io.BytesIO()
        with zipfile.ZipFile(b, "w") as z:
            z.writestr("sales.csv", "id\n001")
            z.writestr("readme.md", note)
        tables, docs = load(b.getvalue(), cached)
        assert docs["readme.md"] == note
    assert cached.cache_info().hits == 1


def test_weekly_forecast():
    pytest.importorskip("statsmodels")
    pytest.importorskip("sklearn")
    from src.analysis import forecast

    x = pd.Series(
        range(16), index=pd.date_range("2026-01-05", periods=16, freq="W-MON")
    )
    f, _, _ = forecast(x, "Linear regression", 3, False, 4, "W-MON")
    assert f.future.count() == 3 and f.index[-1].weekday() == 0


def test_seasonal_fit():
    pytest.importorskip("statsmodels")
    pytest.importorskip("sklearn")
    from src.analysis import forecast

    x = pd.Series(
        50
        + np.sin(np.arange(100) * 2 * np.pi / 7) * 3
        + np.random.default_rng(4).normal(size=100),
        index=pd.date_range("2026-01-01", periods=100),
    )
    frame, _, _ = forecast(x, "SARIMA", 4)
    assert frame.future.notna().sum() == 4
