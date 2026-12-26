import io, json, re, zipfile, threading
from pathlib import PurePosixPath
import duckdb, pandas as pd, numpy as np, pyarrow.parquet as pq
import sqlglot as sg
from sqlglot import exp
from scipy.stats import ttest_ind


def require(condition, message):
    if not condition:
        raise ValueError(message)


def pack(df):
    out = io.BytesIO()
    df.to_parquet(out, index=False)
    return out.getvalue()


def csv_parquet(data):
    df = pd.read_csv(
        io.BytesIO(data), dtype="string", keep_default_na=False, na_values=[""]
    )
    require(len(df.columns) > 0, "Missing CSV columns")
    return pack(df)


def load(data, convert=None):
    require(len(data) <= 200_000_000, "Compressed upload exceeds 200 MB")
    tables, docs = {}, {}
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        require(
            len(z.infolist()) <= 150
            and sum(i.file_size for i in z.infolist()) <= 500_000_000,
            "Archive exceeds 150 entries or 500 MB expanded.",
        )
        for i in z.infolist():
            p = PurePosixPath(i.filename.replace(chr(92), "/"))
            require(
                not p.is_absolute()
                and ".." not in p.parts
                and ":" not in i.filename
                and not i.flag_bits & 1,
                "Unsafe path or encrypted file",
            )
            ext = p.suffix.lower()
            if i.is_dir() or ext not in [".csv", ".md", ".json"]:
                continue
            name = re.sub("[^a-z0-9_]", "_", p.stem.lower())
            require(
                name
                and name not in tables
                and name
                not in [
                    "clean",
                    "scope",
                    "audit",
                    "assigned",
                    "schedule",
                    "ledger",
                    "facts",
                ],
                "Rename duplicate or reserved table " + name,
            )
            if ext == ".csv":
                tables[name] = (convert or csv_parquet)(z.read(i))
                continue
            else:
                require(i.file_size <= 10000000, "Document over 10 MB")
                body = z.read(i).decode("utf-8-sig")
                docs[str(p)] = body
                if ext == ".md":
                    continue
                obj = json.loads(body)
                df = (
                    pd.json_normalize(obj)
                    if isinstance(obj, dict)
                    or isinstance(obj, list)
                    and all(isinstance(x, dict) for x in obj)
                    else pd.DataFrame({"value": [body]})
                )
                for c in df.select_dtypes("object"):
                    df[c] = df[c].map(
                        lambda x: json.dumps(x) if isinstance(x, (list, dict)) else x
                    )
            require(len(df.columns) > 0, "Empty table " + name)
            tables[name] = pack(df)
    require(tables, "No CSV or JSON tables found")
    return tables, docs


def run(sql, tables, plan=False):
    trees = sg.parse(sql, read="duckdb")
    require(
        len(trees) == 1 and isinstance(trees[0], (exp.Select, exp.Union)),
        "Enter one SELECT or WITH … SELECT",
    )
    require(len(sql) < 100000, "SQL exceeds 100,000 characters")
    with duckdb.connect(
        config={
            "enable_external_access": "false",
            "allow_unsigned_extensions": "false",
            "threads": "2",
            "memory_limit": "384MB",
            "lock_configuration": "true",
        }
    ) as db:
        statements = db.extract_statements(sql)
        require(
            len(statements) == 1 and statements[0].type == duckdb.StatementType.SELECT,
            "Read-only queries only",
        )
        for k, v in tables.items():
            db.register(k, pq.read_table(io.BytesIO(v)) if isinstance(v, bytes) else v)
        timer = threading.Timer(20, db.interrupt)
        timer.start()
        try:
            cursor = db.execute(("EXPLAIN " if plan else "") + sql)
            result = cursor.fetch_df_chunk(200)
            require(
                cursor.fetchone() is None, "Output truncated. Aggregate or add LIMIT."
            )
            require(len(result) <= 400000, "Limit output to 400,000 rows")
            return result
        finally:
            timer.cancel()


def classify(s, zone):
    def parse(x):
        return pd.to_datetime(x, format="ISO8601", errors="coerce", utc=True)

    aware = s.str.contains(r"(?:Z|[+-]\d\d:?\d\d)$", na=False, case=False)
    ts = parse(s).dt.tz_convert("Asia/Kolkata").dt.tz_localize(None)
    if zone == "IST":
        ts = ts.where(aware, ts - np.timedelta64(330, "m"))
    return ts


def clean(raw, m, rules, refund=None):
    d = raw.copy()
    log = []

    def step(label, mask, remove=False):
        nonlocal d
        before = len(d)
        if remove:
            d = d.loc[~mask].copy()
        log.append(
            dict(operation=label, before=before, flagged=int(mask.sum()), after=len(d))
        )

    step("Exact duplicates", d.duplicated(), rules["exact"])
    step(
        "Test records",
        (
            d[m["test"]].isin(rules["tests"])
            if m["test"]
            else pd.Series(False, index=d.index)
        ),
        True,
    )
    step("Non-delivered", ~d[m["status"]].isin(rules["statuses"]), True)
    d = d.rename(columns={v: k for k, v in m.items() if v})
    require(
        d.columns.is_unique
        and not set(d) & {"ist", "period", "launched", "refund_total"},
        "Canonical names collide. Rename source fields.",
    )
    city = d.city.str.strip().replace(rules["cities"]) if rules["normalize"] else d.city
    step("City changes", city.ne(d.city).fillna(False))
    d["city"] = city
    step(
        "Missing required values",
        d[["oid", "uid", "city", "stamp"]].isna().any(axis=1),
        rules["missing"],
    )
    d["ist"] = classify(d.stamp, rules["zone"])
    step("Invalid ISO timestamps", d.ist.isna(), rules["invalid"])
    step("Duplicate order IDs", d.oid.duplicated(), rules["first"])
    d["period"] = np.where(d.ist.dt.hour.lt(4), "Night", "Day")
    d.loc[d.ist.isna(), "period"] = None
    d["launched"] = d.ist.ge("2026-09-28")
    if refund is not None:
        require(
            refund.oid.notna().all()
            and refund.rid.notna().all()
            and refund.rid.is_unique,
            "Refund IDs must be unique and keys present",
        )
        r = refund.assign(amount=pd.to_numeric(refund.amount, errors="raise"))
        require(np.isfinite(r.amount).fillna(False).all(), "Invalid refund amount")
        sums = r.groupby("oid").amount.sum()
        log.append(
            dict(
                operation="Unmatched refund rows",
                before=len(r),
                flagged=int((~r.oid.isin(d.oid)).sum()),
                after=int(r.oid.isin(d.oid).sum()),
            )
        )
        d["refund_total"] = d.oid.map(sums).fillna(0)
    return d, pd.DataFrame(log)


def validate(d):
    require(
        len(d) > 0
        and d.oid.is_unique
        and d[["oid", "uid", "city"]]
        .astype("string")
        .apply(lambda x: x.str.strip().ne("").fillna(False))
        .all()
        .all()
        and not d[["oid", "uid", "city", "ist"]].isna().any().any(),
        "Resolve missing keys, invalid times or duplicate orders first.",
    )


def experiment(scope, assigned, groups):
    require(
        assigned.uid.is_unique
        and not assigned[["uid", "arm"]].isna().any().any()
        and set(assigned.arm) == set(groups)
        and len(set(groups)) == 2,
        "Expected two arms and one assignment per user",
    )
    x = assigned.assign(
        orders=assigned.uid.map(scope.query("period=='Night'").uid.value_counts())
        .fillna(0)
        .astype(float)
    )
    a, b = [x.loc[x.arm == g, "orders"] for g in groups]
    out = x.groupby("arm").orders.agg(["size", "sum", "mean"]).reset_index()
    stats = {"Lift (%)": 100 * (a.mean() / b.mean() - 1) if b.mean() else None}
    if min(len(a), len(b)) > 1 and a.var() + b.var() > 0:
        test = ttest_ind(a, b, equal_var=False)
        ci = test.confidence_interval()
        stats.update(
            {
                "Difference": a.mean() - b.mean(),
                "95% lower": ci.low,
                "95% upper": ci.high,
                "Welch p": test.pvalue,
            }
        )
    return out, stats


def ledger(clean, facts, schedule):
    require(
        facts.oid.is_unique and set(facts.oid) == set(clean.oid),
        "Provide exactly one cost fact per cleaned order",
    )
    keys = ["store", "date", "period"]
    s = schedule.copy()
    s["date"] = pd.to_datetime(s.date, errors="raise").dt.normalize()
    require(
        not s[keys + ["city"]].isna().any().any()
        and not s.duplicated(keys).any()
        and s.period.isin(["Night", "Day"]).all(),
        "Check operating calendar keys and periods",
    )
    d = clean[["oid", "city", "ist", "period"]].merge(
        facts[["oid", "store", "revenue", "rider", "packaging"]],
        on="oid",
        validate="1:1",
    )
    d["date"] = d.ist.dt.normalize()
    keys += ["city"]
    require(
        d.merge(s[keys], how="left", indicator=True)._merge.eq("both").all(),
        "Operating calendar missing order coverage",
    )
    for frame, cols in [(d, ["revenue", "rider", "packaging"]), (s, ["fixed"])]:
        for col in cols:
            frame[col] = pd.to_numeric(frame[col])
            require(
                np.isfinite(frame[col]).fillna(False).all(), "Missing or invalid " + col
            )
    result = (
        s[keys + ["fixed"]]
        .merge(
            d.groupby(keys)[["revenue", "rider", "packaging"]].sum().reset_index(),
            how="left",
            on=keys,
        )
        .fillna(0)
    )
    result["margin"] = result.revenue - result.rider - result.packaging - result.fixed
    return result
