import io, zipfile
import pandas as pd
import pytest
from src.core import load, run, pack, clean, ledger, experiment, validate
from src.report import pdf


def archive(name):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr(name, "id,x\n001,2")
        z.writestr("cost.json", '{"fixed":12}')
        z.writestr("questions.md", "Brief")
    return b.getvalue()


def test_zip_sql():
    t, d = load(archive("a/orders.csv"))
    assert "questions.md" in d and run("select id from orders", t).iloc[0, 0] == "001"
    with pytest.raises(ValueError):
        load(archive("../orders.csv"))
    for query in [
        "select * from read_csv('/etc/passwd')",
        "drop table orders",
        "select 1;select 2",
    ]:
        with pytest.raises(Exception):
            run(query, t)


def sample():
    d = pd.DataFrame(
        dict(
            oid=["1", "1", "2"],
            uid=["a"] * 3,
            city=["A"] * 3,
            status=["ok"] * 3,
            stamp=["2026-09-27T18:30:00Z"] * 2 + ["2026-09-28T04:00:00"],
        )
    ).astype("string")
    r = pd.DataFrame(dict(oid=["1", "1"], rid=["x", "y"], amount=["2", "4"]))
    return clean(
        d,
        {**{k: k for k in d}, "test": None},
        dict(
            exact=True,
            statuses=["ok"],
            normalize=False,
            missing=False,
            zone="IST",
            invalid=False,
            first=False,
        ),
        r,
    )


def test_time_duplicates_refunds():
    d, a = sample()
    validate(d)
    assert d.period.tolist() == ["Night", "Day"] and d.launched.all()
    assert d.refund_total.tolist() == [6, 0] and a.flagged.iloc[0] == 1
    assert len(run("select * from clean", {"clean": pack(d)})) == 2


def test_calendar():
    d, _ = sample()
    f = pd.DataFrame(
        dict(
            oid=["1", "2"],
            store=["s"] * 2,
            revenue=[10, 20],
            rider=[1, 2],
            packaging=[1, 1],
        )
    )
    s = pd.DataFrame(
        dict(
            store=["s", "s", "t"],
            city=["A"] * 3,
            date=["2026-09-28"] * 3,
            period=["Night", "Day", "Night"],
            fixed=[4, 0, 4],
        )
    )
    assert ledger(d, f, s).margin.sum() == 17
    with pytest.raises(ValueError):
        ledger(d, f, pd.concat([s, s]))


def test_zero_orders():
    d, _ = sample()
    out, stats = experiment(
        d, pd.DataFrame(dict(uid=list("abcd"), arm=list("ffcc"))), ["f", "c"]
    )
    assert out.set_index("arm")["mean"]["f"] == 0.5 and stats["Lift (%)"] is None


def test_export():
    assert pdf("# Test\nabc", []).startswith(b"%PDF")
