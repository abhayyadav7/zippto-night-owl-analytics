from .v5 import source, LAUNCH, questions
import zipfile, pandas as pd, numpy as np, json


def verify(db):
    with zipfile.ZipFile(source()) as z:

        def read(name):
            return pd.read_csv(z.open(name + ".csv"))

        raw = read("orders")
        s = read("stores").set_index("store_id")
        a = read("experiment_assignment").set_index("customer_id")
        h = read("cost_rider_by_hour").set_index("hour")
        c = json.loads(z.read("cost_sheet.json"))
    ref = raw[~raw.is_test & raw.status.eq("REFUNDED")].drop_duplicates("order_id")
    d = (
        raw[~raw.is_test & raw.status.eq("DELIVERED")]
        .drop_duplicates("order_id", keep="last")
        .copy()
    )
    t = raw.created_at
    utc = t.str.endswith("Z")
    local = pd.to_datetime(t.str.rstrip("Z"), format="mixed") + pd.to_timedelta(
        utc.astype(int) * 330, unit="m"
    )
    assert raw.assign(local=local).groupby("order_id").local.nunique().max() == 1
    total = len(d)
    d = d.loc[local[d.index] >= LAUNCH].copy()
    d["city"] = d.store_id.map(s.city)
    d["hr"] = local[d.index].dt.hour
    d["refund"] = d.order_id.map(
        dict(zip(ref.order_id.str.removesuffix("-R"), -ref.gmv))
    ).fillna(0)
    d["net"] = d.gmv - d.refund
    d["cm"] = (
        (d.gmv - d.discount) * c["gross_margin_on_goods"]
        + d.delivery_fee
        - d.hr.map(h.rider_cost_per_order)
        - c["packaging_cost_per_order"]
    )
    night = d[d.hr < 4]
    day = d[d.hr >= 4]
    cost = (
        s[s.night_enabled].groupby("city").size()
        * ((local[d.index].max() - LAUNCH).days + 1)
        * c["night_store_cost_per_store_per_night_inr"]
    )
    city = (night.groupby("city").cm.sum() - cost) / night.city.value_counts()
    counts = night.customer_id.value_counts()
    f = counts.reindex(a.index, fill_value=0).groupby(a.experiment_group).mean()
    checks = [
        [[total]],
        d.groupby("city").net.sum().sort_values(ascending=False).reset_index().values,
        [[100 * len(night) / len(d)]],
        *[
            [[k, fun(x)] for k, x in [("Day", day), ("Night", night)]]
            for fun in [
                lambda x: x.gmv.mean(),
                lambda x: 100 * (x.delivered_minutes <= x.promised_minutes).mean(),
                lambda x: (x.cm.sum() - (cost.sum() if x is night else 0)) / len(x),
            ]
        ],
        [[city.idxmin(), city.min()]],
        [[100 * (counts >= 2).mean()]],
        [
            [k, 100 * x.refund.sum() / x.gmv.sum()]
            for k, x in [("Day", day), ("Night", night)]
        ],
        [[raw.order_id.duplicated().sum()]],
        [[utc.sum()]],
        [[f.free_delivery, f.control, 100 * (f.free_delivery / f.control - 1)]],
    ]
    rows = []
    for i, ((title, definition, q), expected) in enumerate(
        zip(questions(), checks, strict=True), 1
    ):
        result = db.sql(q).df()
        for actual, exp in zip(result.values, expected, strict=True):
            for x, y in zip(actual, exp, strict=True):
                assert (
                    x == y
                    if isinstance(y, str)
                    else np.isclose(x, y, rtol=1e-10, atol=1e-7)
                ), (i, x, y)
        rows.append(
            [
                i,
                title,
                result.to_json(orient="records", double_precision=7),
                definition,
                q,
                "Pandas matched • " + str(len(expected)) + " row(s) • src/verify.py",
            ]
        )
    return pd.DataFrame(
        rows, columns=["ID", "Question", "Result", "Definition", "SQL", "Validation"]
    )
