"""Phase 2 tests: Demand Forecasting Interface, 12-Month Dataset & Leakage-Free Splits."""

from datetime import date

import pandas as pd

from app.analytics.forecasting import (
    DemandForecaster,
    MovingAverageForecaster,
    build_lag_features,
    evaluate_baseline_on_split,
    prepare_chronological_splits,
)
from app.analytics.ml_dataset import (
    DEFAULT_ML_DATASET_PATH,
    generate_simulated_12m_consumption,
)


def test_moving_average_baseline_never_claims_trained_ml() -> None:
    forecaster = MovingAverageForecaster(window_days=30)
    assert isinstance(forecaster, DemandForecaster)
    assert forecaster.is_trained_ml_model is False

    res = forecaster.forecast(pd.Series([10.0] * 30), horizon_days=14)
    assert res.predicted_daily_demand == 10.0
    assert res.horizon_total_demand == 140.0
    assert res.is_trained_ml_model is False
    assert res.metadata["model_status"] == "baseline_only_no_ml_trained"


def test_simulated_12m_dataset_is_deterministic_and_over_one_year() -> None:
    df1 = generate_simulated_12m_consumption(num_days=400, end_date=date(2026, 12, 1))
    df2 = generate_simulated_12m_consumption(num_days=400, end_date=date(2026, 12, 1))

    assert df1.equals(df2)
    assert df1["date"].nunique() == 400
    assert (df1["units_consumed"] >= 1).all()
    assert df1["is_simulated"].all()
    assert DEFAULT_ML_DATASET_PATH.exists()


def test_lag_features_have_zero_future_leakage() -> None:
    df = generate_simulated_12m_consumption(num_days=365, end_date=date(2026, 12, 1))
    # Pick a single series and perturb the LAST day massively; earlier feature rows must be unchanged
    one_series = df[
        (df["facility_code"] == "SIM-FAC-01") & (df["medicine_sku"] == "SIM-MED-01")
    ].copy()
    perturbed = one_series.copy()
    perturbed.iloc[-1, perturbed.columns.get_loc("units_consumed")] = 999999

    feat_orig = build_lag_features(one_series)
    feat_pert = build_lag_features(perturbed)

    # All feature columns for every row before the last day must match identically
    feature_cols = ["lag_1", "lag_7", "lag_14", "rolling_mean_7", "rolling_mean_30", "rolling_std_30"]
    assert feat_orig.iloc[:-1][feature_cols].equals(feat_pert.iloc[:-1][feature_cols])


def test_chronological_split_ordering_and_baseline_eval() -> None:
    raw = generate_simulated_12m_consumption(num_days=400, end_date=date(2026, 12, 1))
    features = build_lag_features(raw)
    splits = prepare_chronological_splits(features, train_ratio=0.70, val_ratio=0.15)

    assert not splits.train.empty
    assert not splits.validation.empty
    assert not splits.test.empty

    assert splits.train["date"].max() < splits.validation["date"].min()
    assert splits.validation["date"].max() < splits.test["date"].min()
    assert splits.train_end_date < splits.validation_end_date

    metrics = evaluate_baseline_on_split(splits.test)
    assert metrics["is_trained_ml_model"] is False
    assert metrics["model_status"] == "baseline_only_no_ml_trained"
    assert metrics["mae"] >= 0.0
    assert metrics["rmse"] >= metrics["mae"]
