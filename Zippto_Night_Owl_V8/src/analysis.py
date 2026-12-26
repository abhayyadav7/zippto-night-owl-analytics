import math
import numpy as np
import pandas as pd
from scipy.stats import chisquare, norm
from pydantic import BaseModel, Field, NonNegativeFloat, NonNegativeInt
from .core import require


class Scenario(BaseModel):
    model_config = {"allow_inf_nan": False}
    basket: NonNegativeFloat
    fee: NonNegativeFloat
    rider: NonNegativeFloat
    packaging: NonNegativeFloat
    fixed: NonNegativeFloat
    discount: float = Field(ge=0, le=100)
    gross: float = Field(ge=0, le=100)
    volume: NonNegativeInt
    stores: NonNegativeInt
    nights: int = Field(gt=0)

    def compute(self):
        fixed = self.fixed * self.stores * self.nights
        variable = self.rider + self.packaging + self.basket * self.discount / 100
        revenue = self.basket * self.gross / 100 + self.fee
        unit = revenue - variable
        n = self.volume
        need = math.ceil(fixed / unit) if unit > 0 else (0 if fixed == 0 else None)
        return dict(
            revenue=n * revenue,
            variable_cost=n * variable,
            fixed_cost=fixed,
            unit_contribution=unit,
            margin=n * unit - fixed,
            break_even_orders=need,
            required_revenue=need * revenue if need is not None else None,
            required_unit=fixed / n if n else None,
            minimum_fee=max(0, self.fee - unit + fixed / n) if n else None,
        )


def detect(s, method, k, window):
    x = s.dropna().astype(float)
    require(len(x) > 2, "Need at least three observations")
    if method == "IQR":
        a, b = x.quantile([0.25, 0.75])
        lo = a - k * (b - a)
        hi = b + k * (b - a)
    elif method == "Isolation Forest":
        from sklearn.ensemble import IsolationForest

        model = IsolationForest(random_state=42, contamination=min(0.49, k / 100)).fit(
            x.to_frame()
        )
        return pd.DataFrame(
            dict(
                value=x,
                score=model.decision_function(x.to_frame()),
                flag=model.predict(x.to_frame()) < 0,
            )
        )
    else:
        base = x.shift().rolling(window) if method == "Rolling" else x
        lo, hi = base.mean() - k * base.std(), base.mean() + k * base.std()
    return pd.DataFrame(dict(value=x, lower=lo, upper=hi, flag=(x < lo) | (x > hi)))


def trial(x, y, ratio, mde):
    x, y = np.asarray(x, float), np.asarray(y, float)
    require(min(len(x), len(y)) >= 2, "At least two assignments per arm required")
    n = len(x) + len(y)
    p = chisquare([len(x), len(y)], [n * ratio, n * (1 - ratio)]).pvalue
    rng = np.random.default_rng(12)

    def boot(a):
        values, counts = np.unique(a, return_counts=True)
        return rng.multinomial(len(a), counts / len(a), size=1000) @ values / len(a)

    low, high = np.quantile(boot(x) - boot(y), [0.025, 0.975])
    sd = np.sqrt(
        ((len(x) - 1) * x.var(ddof=1) + (len(y) - 1) * y.var(ddof=1)) / (n - 2)
    )
    z = mde / sd / np.sqrt(1 / len(x) + 1 / len(y)) if sd else None
    return {
        "SRM p": p,
        "Bootstrap low": low,
        "Bootstrap high": high,
        "Cohen d": (x.mean() - y.mean()) / sd if sd else None,
        "Estimated power": norm.sf(1.96 - z) + norm.cdf(-1.96 - z) if sd else None,
        "Target total N": (
            math.ceil(((1.96 + norm.ppf(0.8)) * sd / mde) ** 2 / (ratio * (1 - ratio)))
            if sd
            else None
        ),
    }


models = [
    "Linear regression",
    "Random forest",
    "Gradient boosting",
    "Exponential smoothing",
    "Seasonal Holt-Winters",
]


def forecast(series, name, horizon, hourly=False, cycle=None, frequency=None):
    from sklearn.linear_model import LinearRegression
    from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor
    from statsmodels.tsa.holtwinters import ExponentialSmoothing

    n = len(series)
    split = int(n * 0.8)
    season = cycle or (24 if hourly else 7)
    require(
        split >= 2 * season and np.isfinite(series).all(),
        "Need two complete training cycles and finite observations",
    )
    idx = pd.date_range(
        series.index[0], periods=n + horizon, freq=frequency or ("h" if hourly else "D")
    )
    require(series.index.equals(idx[:n]), "Series must be regular")
    t = np.arange(len(idx))
    X = pd.DataFrame(
        dict(
            trend=t,
            weekday=idx.weekday,
            sine=np.sin(2 * np.pi * t / season),
            cosine=np.cos(2 * np.pi * t / season),
        )
    )

    def fit(end, count):
        train = series.iloc[:end].astype(float)
        if name == "SARIMA":
            from statsmodels.tsa.statespace.sarimax import SARIMAX

            mean = train.mean()
            scale = train.std()
            require(scale > 0, "SARIMA requires variable observations")
            specification = SARIMAX(
                (train - mean) / scale,
                order=(1, 0, 0),
                seasonal_order=(1, 0, 0, season),
                trend="c",
            )
            fit_model = specification.fit(disp=False, maxiter=100)
            if not fit_model.mle_retvals["converged"]:
                fit_model = specification.fit(method="powell", disp=False, maxiter=100)
            require(fit_model.mle_retvals["converged"], "SARIMA did not converge")
            return mean + scale * np.asarray(fit_model.forecast(count)), {}
        if name in models[3:]:
            seasonal = name == models[4]
            model = ExponentialSmoothing(
                train,
                trend="add",
                seasonal="add" if seasonal else None,
                seasonal_periods=season,
            ).fit()
            return np.asarray(model.forecast(count)), {}
        model = [
            LinearRegression(),
            RandomForestRegressor(n_estimators=60, random_state=7),
            GradientBoostingRegressor(random_state=7),
        ][models.index(name)]
        model.fit(X.iloc[:end], train)
        return model.predict(X.iloc[end : end + count]), dict(
            zip(
                X.columns,
                getattr(model, "feature_importances_", getattr(model, "coef_", [])),
            )
        )

    pred, importance = fit(split, n - split)
    err = series.iloc[split:].values - pred
    future, _ = fit(n, horizon)
    width = np.quantile(abs(err), 0.9)
    frame = pd.DataFrame(
        index=idx,
        data={
            "actual": series.reindex(idx),
            "holdout": np.r_[np.full(split, np.nan), pred, np.full(horizon, np.nan)],
            "future": np.r_[np.full(n, np.nan), future],
        },
    )
    frame["low"] = frame.future - width
    frame["high"] = frame.future + width
    return frame, dict(MAE=np.mean(abs(err)), RMSE=np.sqrt(np.mean(err**2))), importance
