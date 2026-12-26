import time, pickle, json
import numpy as np, pandas as pd
import streamlit as st
import plotly.express as px
from . import workspace as w
from .core import require
from .engine import split_time
from .analysis import forecast, models

S = st.session_state


def estimator(name, classification):
    from sklearn import ensemble as e
    from sklearn.linear_model import LinearRegression, LogisticRegression

    if name == "Linear":
        return (
            LogisticRegression(max_iter=500) if classification else LinearRegression()
        ), {}
    if name == "Forest":
        cls = e.RandomForestClassifier if classification else e.RandomForestRegressor
    elif name == "Boosting":
        cls = (
            e.GradientBoostingClassifier
            if classification
            else e.GradientBoostingRegressor
        )
    elif name == "XGBoost":
        import xgboost as x

        cls = x.XGBClassifier if classification else x.XGBRegressor
    else:
        import lightgbm as l

        cls = l.LGBMClassifier if classification else l.LGBMRegressor
    return cls(random_state=7, n_estimators=50), {"model__max_depth": [3, 6]}


def train(d, cols, target, t, name, classification, tune, gap=0):
    from sklearn.preprocessing import StandardScaler
    from sklearn.pipeline import Pipeline
    from sklearn.model_selection import GridSearchCV, TimeSeriesSplit
    from sklearn.metrics import balanced_accuracy_score, mean_absolute_error

    require(
        target not in cols and t not in cols, "Exclude target and time from predictors"
    )
    d = d.copy()
    d[t] = pd.to_datetime(d[t], utc=True, errors="raise")
    d = d.sort_values(t).reset_index(drop=True)
    X = d[cols].apply(pd.to_numeric, errors="raise")
    X = X.assign(calendar_hour=d[t].dt.hour, calendar_weekday=d[t].dt.weekday)
    require(
        np.isfinite(X).all().all() and d[target].notna().all(),
        "Resolve missing values before fitting",
    )
    y = pd.to_numeric(d[target])
    if classification:
        require(set(y) == {0, 1}, "Binary target must contain 0 and 1")
    require(not any(X[c].eq(y).all() for c in X), "A predictor duplicates the target")
    mask = split_time(d, t)
    delta = pd.Timedelta(hours=gap)
    cutoff = d.loc[~mask, t].min()
    train = d[t] < cutoff - delta
    times = d.loc[train, t].unique()
    folds = []
    for a, b in TimeSeriesSplit(n_splits=3).split(times):
        i = d.index[train & (d[t] < times[b[0]] - delta)]
        j = d.index[d[t].isin(times[b])]
        require(
            len(i) > 1 and (not classification or y.iloc[i].nunique() == 2),
            "Insufficient earlier outcomes for validation",
        )
        folds.append((i.to_numpy(), j.to_numpy()))
    model, params = estimator(name, classification)
    pipe = Pipeline([("scale", StandardScaler()), ("model", model)])
    search = GridSearchCV(
        pipe,
        params if tune else {},
        cv=folds,
        scoring="balanced_accuracy" if classification else "neg_mean_absolute_error",
        error_score="raise",
    )
    search.fit(X[train], y[train])
    pred = search.predict(X[~mask])
    score = (balanced_accuracy_score if classification else mean_absolute_error)(
        y[~mask], pred
    )
    return (
        search.best_estimator_,
        X[~mask],
        pd.DataFrame({"actual": y[~mask].values, "prediction": pred}),
        float(score),
        float(search.best_score_ if classification else -search.best_score_),
    )


def ml():
    st.caption(
        "Use Predictive Lab for time series and Anomaly Review for Isolation Forest. Install models.txt for training. Advanced estimators and SHAP require requirements-advanced.txt."
    )
    k = st.selectbox("Model input", list(S.tables))
    d = w.frame(k)
    task = st.radio(
        "Task", ["Regression", "Binary classification", "Clustering"], horizontal=True
    )
    cols = st.multiselect("Numeric predictors known at decision time", d.columns)
    if task == "Clustering":
        method = st.radio("Algorithm", ["K-Means", "DBSCAN"])
        n = st.slider("Clusters", 2, 12, 3)
        eps = st.number_input("DBSCAN radius", 0.01, 10.0, 0.5)
        if st.button("Cluster", disabled=not cols):
            from sklearn.cluster import KMeans, DBSCAN
            from sklearn.preprocessing import StandardScaler
            from sklearn.pipeline import make_pipeline

            require(
                len(d) <= 10000 or method == "K-Means", "Limit DBSCAN to 10,000 records"
            )
            x = d[cols].apply(pd.to_numeric)
            m = make_pipeline(
                StandardScaler(),
                (
                    KMeans(n_clusters=n, random_state=1, n_init=10)
                    if method == "K-Means"
                    else DBSCAN(eps=eps)
                ),
            )
            start = time.perf_counter()
            labels = m.fit_predict(x)
            st.dataframe(x.groupby(labels).agg(["size", "mean"]))
            record(k, task, method, cols, m, start, None)
    else:
        t = st.selectbox("Event timestamp", d.columns, index=None)
        target = st.selectbox("Numeric target", d.columns, index=None)
        choices = st.multiselect(
            "Compare models",
            ["Linear", "Forest", "Boosting", "XGBoost", "LightGBM"],
            default=["Linear"],
        )
        gap = st.number_input("Outcome maturity gap in hours", 0, 87600, 0)
        tune = st.checkbox("Compare tree depths on training folds")
        explain = st.checkbox("Compute tree SHAP on up to 100 holdout rows")
        ok = st.checkbox(
            "Verified feature availability, absence of outcome proxies and mature labels"
        )
        st.caption(
            "Three expanding time folds before a final 20% holdout by distinct timestamp. Adds hour and weekday in UTC. Use an appropriate maturity gap. Compare MAE for regression or balanced accuracy for classification. Repeated tuning on the final test biases scores."
        )
        if st.button(
            "Fit selected models",
            disabled=not (cols and target and t and choices and ok),
        ):
            results = []
            for name in choices:
                start = time.perf_counter()
                model, X, p, score, cv = train(
                    d, cols, target, t, name, task != "Regression", tune, gap
                )
                results.append(dict(model=name, validation=cv, holdout=score))
                record(k, task, name, [*cols, t, target, gap], model, start, score)
                w.plot(
                    px.line(p.head(250), title=name + " • chronological predictions")
                )
                est = model[-1]
                imp = getattr(est, "feature_importances_", getattr(est, "coef_", None))
                if imp is not None:
                    st.dataframe(pd.Series(np.ravel(imp), index=X.columns))
                if explain and name != "Linear":
                    import shap

                    values = shap.TreeExplainer(est)(
                        model[0].transform(X.head(100))
                    ).values
                    st.dataframe(
                        pd.Series(
                            abs(values)
                            .reshape(len(values), len(X.columns), -1)
                            .mean(axis=(0, 2)),
                            index=X.columns,
                            name="Mean absolute SHAP",
                        )
                    )
            st.dataframe(pd.DataFrame(results))
    if S.runs:
        st.dataframe(pd.DataFrame(S.runs))
        if S.get("artifact"):
            st.download_button(
                "Download last fitted model • trusted environments only",
                S.artifact,
                "model.pkl",
            )


def record(k, task, name, cols, model, start, score):
    entry = dict(
        version=len(S.runs) + 1,
        utc=w.now(),
        table=k,
        revision=S.revision,
        task=task,
        name=name,
        fields=str(cols),
        filters=S.context,
        score=score,
        seconds=time.perf_counter() - start,
    )
    S.runs.append(entry)
    S.artifact = pickle.dumps({"metadata": entry, "model": model})
    w.log("Model", entry, seconds=entry["seconds"])


def centre():
    w.needs("scope")
    d = w.orders()
    target = st.selectbox(
        "Target",
        ["Orders", "Revenue", "Rider equivalents", "Refund volume", "Night orders"],
    )
    freq = st.radio("Frequency", ["Daily", "Hourly", "Weekly"])
    city = st.selectbox("City", d.city.unique(), index=None)
    if city is not None:
        d = d[d.city == city]
    if target == "Revenue":
        w.needs("facts")
    if target == "Refund volume" and "refund_total" not in d:
        st.info("Approve refund mapping first.")
        return
    if d.empty:
        return
    x = pd.Series(1.0, index=d.index)
    if target == "Night orders":
        x = d.period.eq("Night").astype(float)
    if target == "Revenue":
        x = d.revenue
    if target == "Refund volume":
        x = d.refund_total.ne(0).astype(float)
    if target == "Rider equivalents":
        x = x / st.number_input("Orders per rider per period", 0.1, 10000.0, 1.0)
    rule = {"Daily": "D", "Hourly": "h", "Weekly": "W-MON"}[freq]
    series = (
        pd.Series(x.values, index=d.ist)
        .resample(rule, label="left", closed="left")
        .sum()
    )
    st.warning(
        "Exploratory. Sixteen weeks cannot identify yearly seasonality. Zero-filled interior bins assume complete coverage. Exclude partial bins. Refund volume is affected orders, not refund events."
    )
    st.line_chart(series)
    selected = st.multiselect("Estimators", models + ["SARIMA"], default=models[:1])
    horizon = st.slider("Forecast periods", 1, 30, 5)
    cycle = st.number_input(
        "Season length in bins",
        2,
        24,
        24 if freq == "Hourly" else 7 if freq == "Daily" else 4,
    )
    st.caption(
        "The weekly default is a hypothetical four-week cycle. Validate the cycle against the data. Two expanding backtests use the final fifth of each history. Bands use absolute errors, without a coverage guarantee."
    )
    if st.button("Backtest and forecast"):
        results = []
        for name in selected:
            start = time.perf_counter()
            for frac in [0.8, 1.0]:
                clip = series.iloc[: int(len(series) * frac)]
                frame, scores, _ = forecast(
                    clip, name, horizon, freq == "Hourly", cycle, rule
                )
                results.append(dict(model=name, end=str(clip.index[-1]), **scores))
            w.plot(px.line(frame, title=name))
            st.bar_chart((frame.actual - frame.holdout).dropna())
            S.forecasts[name] = dict(
                target=target,
                scope=S.context,
                city=city,
                frequency=freq,
                season=cycle,
                errors=scores,
                forecast=json.loads(
                    frame.tail(horizon)
                    .reset_index()
                    .to_json(orient="records", date_format="iso")
                ),
            )
            w.log("Model", name, seconds=time.perf_counter() - start)
        S.forecast_summary = json.dumps(S.forecasts, default=str)
        st.dataframe(pd.DataFrame(results))
