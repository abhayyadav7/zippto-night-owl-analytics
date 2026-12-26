from pathlib import Path
import os, io, hashlib, json, zipfile, tempfile
import duckdb, requests, pandas as pd, numpy as np

ROOT = Path(__file__).resolve().parents[1]
URL = "https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797833337810-zippto_night_owl_v1.1.zip"
SHA = "51695f151f550dbf3268389acac242c2fae7973002977125c353b34df342946e"
LAUNCH = pd.Timestamp("2026-09-28")


def source():
    p = Path(os.environ.get("ZIP_PTO_DATA") or (ROOT / "private/v11.zip"))
    if not p.exists():
        r = requests.get(URL, timeout=90)
        r.raise_for_status()
        if hashlib.sha256(r.content).hexdigest() != SHA:
            raise ValueError("Unexpected dataset version")
        p.parent.mkdir(exist_ok=True, parents=True)
        with tempfile.NamedTemporaryFile(dir=p.parent, delete=False) as f:
            f.write(r.content)
        os.replace(f.name, p)
    if hashlib.sha256(p.read_bytes()).hexdigest() != SHA:
        raise ValueError("Archive checksum mismatch")
    return p


def sql(i):
    return next((ROOT / "sql").glob(f"{i:02}_*")).read_text()


def questions():
    for pair in sql(3).strip().split("-- ")[1:]:
        title, q = pair.strip().split("\n", 1)
        yield *title.split(" | "), q


def build():
    db = duckdb.connect(config={"threads": 3, "memory_limit": "400MB"})
    with zipfile.ZipFile(source()) as z, tempfile.TemporaryDirectory() as tmp:
        for name in z.namelist():
            stem = Path(name).stem
            if name.endswith(".csv"):
                table = dict(
                    orders="raw",
                    experiment_assignment="assignment",
                    cost_rider_by_hour="hourly",
                ).get(stem, stem)
                file = Path(tmp) / Path(name).name
                file.write_bytes(z.read(name))
                db.read_csv(
                    str(file),
                    sample_size=-1,
                    dtype={"created_at": "VARCHAR"} if table == "raw" else None,
                ).create(table)
            elif stem == "cost_sheet":
                db.from_df(pd.DataFrame([json.loads(z.read(name))])).create("costs")
    for i in (1, 2, 4, 5):
        db.execute(sql(i))
    return db


def audit(db):
    def val(q):
        return db.execute(q).fetchone()[0]

    rows = []

    def step(label, b, a, fix):
        rows.append([label, b - a, b, fix, a])

    raw, exact, events, deliv = [
        val("select count(*) from " + t)
        for t in ["raw", "exact_rows", "events", "delivered"]
    ]
    step("Exact copies", raw, exact, "Distinct full rows")
    step("Repeated IDs", exact, events, "Prefer app, then source timestamp")
    left = val("select count(*) from events where not is_test")
    step("Test", events, left, "Exclude test flag")
    nr = val("select count(*) from refunds")
    step("Refund events", left, left - nr, "Separate by original ID")
    step("Other statuses", left - nr, deliv, "Exclude cancellations")
    for title, q, fix in [
        (
            "City variants",
            "select count(*) from raw r join stores s using(store_id) where r.city<>s.city",
            "Normalize case, spaces and aliases",
        ),
        ("UTC", list(questions())[10][2], "Convert to IST"),
    ]:
        rows.append([title, val(q), raw, fix, raw])
    for t, key in [
        ("customers", "customer_id"),
        ("assignment", "customer_id"),
        ("stores", "store_id"),
        ("riders", "rider_id"),
        ("hourly", "hour"),
        ("events", "order_id"),
        ("refunds", "original_id"),
    ]:
        total = val("select count(*) from " + t)
        assert total == val(f"select count(distinct {key}) from {t}")
        rows.append([t + " key", 0, total, "Unique and present", total])
        if t in ("customers", "assignment", "stores", "riders"):
            bad = val(f"select count(*) from raw anti join {t} using({key})")
            assert not val(
                f"select count(*) from raw anti join {t} using({key}) where not is_test"
            )
            rows.append([t + " FK", bad, raw, "Exclude unmatched QA rows", raw - bad])
    for t in ("raw", "customers", "stores", "riders", "assignment", "hourly"):
        for col in db.table(t).columns:
            missing = val(f'select count(*) from {t} where "{col}" is null')
            if missing:
                assert col in ("promo_code", "delivered_minutes")
                total = val("select count(*) from " + t)
                rows.append(
                    [t + "." + col, missing, total, "Optional or undelivered", total]
                )
    assert not val(
        "select count(*) from delivered where delivered_minutes is null or ist is null"
    )
    assert not val(
        "select count(*) from events e join stores s using(store_id) where e.city<>s.city"
    )
    assert val("select count(*) from users") == val(
        "select count(*) from assignment where assigned_at=date '2026-09-28'"
    )
    assert val("select sum(n) from ledger") == deliv
    assert (
        abs(val("select sum(fixed)-(select sum(fixed) from calendar) from ledger"))
        < 0.001
    )
    unmatched = val(
        "select count(*) from refunds anti join delivered on original_id=order_id"
    )
    step(
        "Unlinked refunds",
        nr,
        nr - unmatched,
        "Keep separately, omit from GMV",
    )
    for issue, query, base in [
        (
            "Conflicting duplicate fields",
            "select count(*) from conflicting_events",
            events,
        ),
        (
            "Delivery and customer city mismatch",
            "select count(*) from delivered d join customers c using(customer_id) where d.city<>c.city",
            deliv,
        ),
        (
            "Invalid refund amount",
            "select count(*) from refunds join delivered on original_id=order_id where refunds.refund>gmv or refunds.refund<=0",
            nr,
        ),
    ]:
        violations = val(query)
        if violations:
            raise ValueError(f"{issue} ({violations})")
        rows.append([issue, violations, base, "Stop on conflicts", base])
    return pd.DataFrame(rows, columns=["Issue", "Affected", "Before", "Fix", "After"])
