"""Demand forecasting interface, moving-average baseline, and leakage-free chronological splits.

Design note:
- `DemandForecaster` defines the pluggable forecasting contract used by the
  stockout intelligence engine.
- `MovingAverageForecaster` is the active deterministic baseline (`is_trained_ml_model=False`).
- Chronological split and lag-feature utilities prepare a leakage-free pipeline
  for future ML experimentation (no XGBoost or trained ML model is deployed yet).
"""

from dataclasses import dataclass, field
from datetime import date
from typing import Any, Protocol, runtime_checkable

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class DemandForecastResult:
    """Standardized forecast output consumed by deterministic supply-chain engines."""

    predicted_daily_demand: float
    daily_demand_std: float
    recent_7d_adc: float
    prior_23d_adc: float
    demand_trend_pct: float
    trend_direction: str
    horizon_days: int
    horizon_total_demand: float
    window_days_used: int
    model_name: str
    is_trained_ml_model: bool
    metadata: dict[str, Any] = field(default_factory=dict)


@runtime_checkable
class DemandForecaster(Protocol):
    """Protocol allowing baseline or future ML forecasters to plug into stockout analytics."""

    @property
    def name(self) -> str: ...

    @property
    def is_trained_ml_model(self) -> bool: ...

    def forecast(
        self,
        daily_consumption: pd.Series,
        horizon_days: int = 14,
    ) -> DemandForecastResult: ...


class MovingAverageForecaster:
    """Deterministic trailing moving-average demand forecaster (baseline)."""

    def __init__(self, window_days: int = 30) -> None:
        if window_days < 7:
            raise ValueError("window_days must be at least 7 to compute 7-day trend.")
        self._window_days = window_days

    @property
    def name(self) -> str:
        return f"moving_average_{self._window_days}d_baseline"

    @property
    def is_trained_ml_model(self) -> bool:
        return False

    def forecast(
        self,
        daily_consumption: pd.Series,
        horizon_days: int = 14,
    ) -> DemandForecastResult:
        """Estimate daily demand, volatility, and short-term trend from ordered daily history.

        `daily_consumption` must be ordered chronologically (oldest -> newest) with
        non-negative numeric values.
        """
        if horizon_days <= 0:
            raise ValueError("horizon_days must be positive.")

        if daily_consumption.empty:
            return DemandForecastResult(
                predicted_daily_demand=0.0,
                daily_demand_std=0.0,
                recent_7d_adc=0.0,
                prior_23d_adc=0.0,
                demand_trend_pct=0.0,
                trend_direction="NO_DEMAND",
                horizon_days=horizon_days,
                horizon_total_demand=0.0,
                window_days_used=0,
                model_name=self.name,
                is_trained_ml_model=False,
                metadata={"model_status": "baseline_only_no_ml_trained"},
            )

        clean_series = pd.to_numeric(daily_consumption, errors="coerce").fillna(0.0).clip(lower=0.0)
        window = clean_series.tail(self._window_days)
        values = window.to_numpy(dtype=float)

        adc = float(np.mean(values))
        std = float(np.std(values, ddof=0))

        recent_7 = values[-7:] if len(values) >= 7 else values
        prior = values[:-7] if len(values) > 7 else np.array([], dtype=float)

        recent_7d_adc = float(np.mean(recent_7)) if len(recent_7) > 0 else 0.0
        prior_23d_adc = float(np.mean(prior)) if len(prior) > 0 else recent_7d_adc

        if adc == 0.0:
            trend_pct = 0.0
            trend_direction = "NO_DEMAND"
        elif prior_23d_adc > 0.0:
            trend_pct = round(((recent_7d_adc - prior_23d_adc) / prior_23d_adc) * 100.0, 2)
            if trend_pct >= 15.0:
                trend_direction = "SURGING"
            elif trend_pct >= 5.0:
                trend_direction = "RISING"
            elif trend_pct <= -5.0:
                trend_direction = "DECLINING"
            else:
                trend_direction = "STABLE"
        else:
            trend_pct = 100.0 if recent_7d_adc > 0 else 0.0
            trend_direction = "RISING" if recent_7d_adc > 0 else "STABLE"

        return DemandForecastResult(
            predicted_daily_demand=round(adc, 4),
            daily_demand_std=round(std, 4),
            recent_7d_adc=round(recent_7d_adc, 4),
            prior_23d_adc=round(prior_23d_adc, 4),
            demand_trend_pct=trend_pct,
            trend_direction=trend_direction,
            horizon_days=horizon_days,
            horizon_total_demand=round(adc * horizon_days, 2),
            window_days_used=len(values),
            model_name=self.name,
            is_trained_ml_model=False,
            metadata={"model_status": "baseline_only_no_ml_trained"},
        )


@dataclass(frozen=True)
class ChronologicalSplit:
    """Strictly time-ordered train/validation/test DataFrames with zero data leakage."""

    train: pd.DataFrame
    validation: pd.DataFrame
    test: pd.DataFrame
    train_end_date: date
    validation_end_date: date


def build_lag_features(df: pd.DataFrame) -> pd.DataFrame:
    """Create leakage-free lag and rolling features per (facility_code, medicine_sku).

    Every rolling statistic is shifted by 1 day so day `t` features only depend
    on days `<= t - 1`.
    """
    required_cols = {"date", "facility_code", "medicine_sku", "units_consumed"}
    missing = required_cols - set(df.columns)
    if missing:
        raise ValueError(f"Missing required columns for feature engineering: {sorted(missing)}")

    work = df.copy()
    work["date"] = pd.to_datetime(work["date"]).dt.date
    work = work.sort_values(["facility_code", "medicine_sku", "date"]).reset_index(drop=True)

    grouped = work.groupby(["facility_code", "medicine_sku"], sort=False)["units_consumed"]
    work["lag_1"] = grouped.shift(1)
    work["lag_7"] = grouped.shift(7)
    work["lag_14"] = grouped.shift(14)
    work["rolling_mean_7"] = grouped.transform(lambda s: s.shift(1).rolling(7, min_periods=7).mean())
    work["rolling_mean_30"] = grouped.transform(lambda s: s.shift(1).rolling(30, min_periods=30).mean())
    work["rolling_std_30"] = grouped.transform(
        lambda s: s.shift(1).rolling(30, min_periods=30).std(ddof=0)
    )

    dt_series = pd.to_datetime(work["date"])
    work["day_of_week"] = dt_series.dt.day_of_week
    work["month"] = dt_series.dt.month

    feature_df = work.dropna(
        subset=["lag_1", "lag_7", "lag_14", "rolling_mean_7", "rolling_mean_30", "rolling_std_30"]
    ).reset_index(drop=True)
    return feature_df


def prepare_chronological_splits(
    feature_df: pd.DataFrame,
    train_ratio: float = 0.70,
    val_ratio: float = 0.15,
) -> ChronologicalSplit:
    """Split engineered dataset chronologically by unique dates (no random shuffling)."""
    if not (0.0 < train_ratio < 1.0) or not (0.0 < val_ratio < 1.0):
        raise ValueError("train_ratio and val_ratio must be strictly between 0 and 1.")
    if train_ratio + val_ratio >= 1.0:
        raise ValueError("train_ratio + val_ratio must leave room (< 1.0) for the test split.")
    if feature_df.empty:
        raise ValueError("feature_df cannot be empty.")

    work = feature_df.copy()
    work["date"] = pd.to_datetime(work["date"]).dt.date
    unique_dates = sorted(work["date"].unique())
    if len(unique_dates) < 3:
        raise ValueError("Need at least 3 distinct dates for train/validation/test chronological split.")

    train_idx = max(1, int(len(unique_dates) * train_ratio))
    val_idx = max(train_idx + 1, int(len(unique_dates) * (train_ratio + val_ratio)))
    if val_idx >= len(unique_dates):
        val_idx = len(unique_dates) - 1

    train_end = unique_dates[train_idx - 1]
    val_end = unique_dates[val_idx - 1]

    train_df = work[work["date"] <= train_end].copy()
    val_df = work[(work["date"] > train_end) & (work["date"] <= val_end)].copy()
    test_df = work[work["date"] > val_end].copy()

    return ChronologicalSplit(
        train=train_df,
        validation=val_df,
        test=test_df,
        train_end_date=train_end,
        validation_end_date=val_end,
    )


def evaluate_baseline_on_split(test_df: pd.DataFrame) -> dict[str, Any]:
    """Evaluate the leakage-free 30-day moving-average baseline (`rolling_mean_30`) on a test split."""
    if test_df.empty:
        raise ValueError("test_df cannot be empty.")
    if "rolling_mean_30" not in test_df.columns or "units_consumed" not in test_df.columns:
        raise ValueError("test_df must include 'rolling_mean_30' and 'units_consumed'.")

    y_true = test_df["units_consumed"].to_numpy(dtype=float)
    y_pred = test_df["rolling_mean_30"].to_numpy(dtype=float)
    errors = y_true - y_pred

    mae = float(np.mean(np.abs(errors)))
    rmse = float(np.sqrt(np.mean(errors ** 2)))
    return {
        "model_name": "moving_average_30d_baseline",
        "is_trained_ml_model": False,
        "model_status": "baseline_only_no_ml_trained",
        "num_test_rows": int(len(test_df)),
        "mae": round(mae, 4),
        "rmse": round(rmse, 4),
    }
