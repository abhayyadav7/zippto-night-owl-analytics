from src.v5 import ROOT, build, audit, questions
from src.verify import verify
from src.study import study, forecast
import pandas as pd, json


def generate():
    db = build()
    out = ROOT / "outputs"
    out.mkdir(exist_ok=True)
    (ROOT / "reports").mkdir(exist_ok=True)
    frames = dict(audit=audit(db), answers=verify(db), **study(db), **forecast(db))
    from src.competition import cube

    frames["fees"] = db.table("fee_check").df()
    frames["summary"] = cube(db)
    frames["city_hour"] = db.sql(
        "select city,band,hr,sum(n) orders,sum(gmv) gross,sum(discount) discounts,sum(fee) fees,sum(revenue) revenue,sum(rider) rider,sum(packaging) packaging,sum(fixed) fixed,sum(cm) cm,sum(cm)/sum(n) unit_cm from post group by all order by 1,3"
    ).df()
    for k in ("city", "store_id", "hr", "wk", "band"):
        cols = k + ",band" if k != "band" else k
        frames[k] = db.sql(
            f"""select {cols},sum(n) orders,sum(gmv) gross,sum(refund) refunds,sum(net_gmv) net,
  sum(discount) discounts,sum(fee) fees,sum(revenue) revenue,sum(rider) rider,sum(packaging) packaging,
  sum(fixed) fixed,sum(cm) cm,sum(cm)/sum(n) unit_cm from post group by all order by 1,2"""
        ).df()
    frames["calendar"] = db.sql(
        "select city,count(*) nights,count(*) filter(n=0) idle,sum(fixed) fixed from (select city,store_id,dt,sum(n) n,sum(fixed) fixed from post where band='Night' group by all) group by city order by city"
    ).df()
    frames["reconciliation"] = pd.DataFrame(
        dict(
            metric=["Raw", "Delivered", "Exact duplicates", "Explicit UTC"],
            reference=[340249, 316981, 1133, 102224],
            computed=[
                db.sql(q).fetchone()[0]
                for q in [
                    "select count(*) from raw",
                    list(questions())[0][2],
                    "select (select count(*) from raw)-count(*) from exact_rows",
                    list(questions())[10][2],
                ]
            ],
        )
    )
    frames["reconciliation"]["delta"] = (
        frames["reconciliation"].computed - frames["reconciliation"].reference
    )
    from src.diagnostics import extensions

    frames.update(extensions(db, frames))
    for name, frame in frames.items():
        frame.to_csv(out / (name + ".csv"), index=False, float_format="%.10g")
    db.close()
    from src.publish import publish

    publish(frames)


if __name__ == "__main__":
    generate()
