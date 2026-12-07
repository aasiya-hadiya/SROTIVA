"""Deterministic supply-chain analytics engines and forecasting baseline."""

from app.analytics.expiry import (
    BatchExpiryAssessment,
    analyze_batch_expiry_for_pair,
    analyze_network_expiry,
    classify_expiry_status,
)
from app.analytics.forecasting import (
    ChronologicalSplit,
    DemandForecaster,
    DemandForecastResult,
    MovingAverageForecaster,
    build_lag_features,
    evaluate_baseline_on_split,
    prepare_chronological_splits,
)
from app.analytics.ml_dataset import (
    DEFAULT_ML_DATASET_PATH,
    generate_simulated_12m_consumption,
    materialize_simulated_12m_csv,
)
from app.analytics.procurement import (
    ProcurementPlanItem,
    analyze_procurement_for_pair,
    generate_procurement_plan,
)
from app.analytics.redistribution import (
    RedistributionRecommendation,
    estimate_transit_hours,
    generate_redistribution_recommendations,
    haversine_km,
)
from app.analytics.stockout import (
    StockoutPrediction,
    analyze_network_stockouts,
    analyze_stockout_for_pair,
    classify_stockout_risk,
)

__all__ = [
    "BatchExpiryAssessment",
    "ChronologicalSplit",
    "DEFAULT_ML_DATASET_PATH",
    "DemandForecastResult",
    "DemandForecaster",
    "MovingAverageForecaster",
    "ProcurementPlanItem",
    "RedistributionRecommendation",
    "StockoutPrediction",
    "analyze_batch_expiry_for_pair",
    "analyze_network_expiry",
    "analyze_network_stockouts",
    "analyze_procurement_for_pair",
    "analyze_stockout_for_pair",
    "build_lag_features",
    "classify_expiry_status",
    "classify_stockout_risk",
    "estimate_transit_hours",
    "evaluate_baseline_on_split",
    "generate_procurement_plan",
    "generate_redistribution_recommendations",
    "generate_simulated_12m_consumption",
    "haversine_km",
    "materialize_simulated_12m_csv",
    "prepare_chronological_splits",
]
