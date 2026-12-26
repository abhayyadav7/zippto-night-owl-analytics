import pandas as pd, numpy as np, re
from .v5 import LAUNCH, questions
from .agents import respond


def scope(d, dates, filters):
    out = d[d.dt.between(*map(pd.Timestamp, dates))]
    for col, values in filters.items():
        if values:
            out = out[out[col].isin(values)]
    return out


def metrics(d, a, cities):
    n = d.n.sum()
    freq = (
        d.loc[(d.band == "Night") & (d.dt >= LAUNCH)]
        .groupby("experiment_group", observed=True)
        .n.sum()
    )
    assigned = a[a.city.isin(cities)] if cities else a
    rate = (
        freq.reindex(["control", "free_delivery"], fill_value=0)
        / assigned.groupby("experiment_group").size()
    )
    repeat = d.customer_id.value_counts()
    repeat = repeat[repeat > 0]
    return dict(
        Delivered=n,
        GMV=d.gmv.sum(),
        Net_GMV=d.net_gmv.sum(),
        AOV=d.gmv.sum() / n,
        CM_per_order=d.cm.sum() / n,
        Repeat_pct=100 * (repeat >= 2).mean(),
        On_time_pct=100 * d.timely.sum() / n,
        Refund_pct=100 * d.refund.sum() / d.gmv.sum(),
        Lift_pct=(
            100 * (rate.free_delivery / rate.control - 1)
            if rate.control > 0 and d.experiment_group.nunique() == 2
            else np.nan
        ),
    )


def ask(prompt, provider="Offline"):
    if re.search(
        r"\d|;|--|forecast|tomorrow|predict|future|weekly|by city|mumbai|gurugram|hyderabad|bengaluru|drop |delete |select ",
        prompt.lower(),
    ):
        return
    patterns = [
        "delivered|total orders",
        "net gmv|rank",
        "share",
        "aov|average order",
        "on.time|promise",
        "margin|profit",
        "worst|lowest|negative",
        "repeat|retention",
        "refund",
        "duplicate",
        "utc",
        "lift|assigned|experiment|free delivery",
    ]
    matches = [i for i, p in enumerate(patterns) if re.search(p, prompt.lower())]
    if 6 in matches and 5 in matches:
        matches.remove(5)
    if len(matches) != 1:
        return
    i = matches[0]
    if provider != "Offline":
        try:
            msg = (
                "Return only the zero-based index for the closest topic or X if unrelated. "
                + str([q[0] for q in questions()])
                + " User question: "
                + prompt[:250]
            )
            if respond([dict(role="user", content=msg)], provider).strip() != str(i):
                return
        except Exception:
            pass
    return i


def followup(prompt, previous=""):
    """Only carry filters across explicit references to the prior question."""
    p = prompt.strip().lower().rstrip("?")
    if not previous or not re.match(
        r"^(and |what about |how about |same |now |instead )", p
    ):
        return p
    extra = re.sub(r"^(and |what about |how about |same |now |instead )", "", p).strip()
    old = previous.lower()
    for pattern in [
        r"\b(mumbai|gurugram|hyderabad|bengaluru)\b",
        r"\b(day|night)\b",
        r"\b(control|free delivery)\b",
        r"\b(weekly|by week|by city)\b",
    ]:
        if re.search(pattern, extra):
            old = re.sub(pattern, "", old)
    if re.search(r"mumbai|gurugram|hyderabad|bengaluru", extra):
        old = old.replace("by city", "")
    if "by city" in extra:
        old = re.sub("mumbai|gurugram|hyderabad|bengaluru", "", old)
    metric = r"average order value|gross gmv|net gmv|order count|aov|margin|profit|repeat|refund|on.time"
    if re.search(metric, extra):
        old = re.sub(metric, "", old)
    return " ".join((old + " " + extra).split())
