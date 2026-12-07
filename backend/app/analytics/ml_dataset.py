"""Simulated 12+ month historical daily consumption dataset for ML pipeline preparation.

All records are deterministically generated and explicitly marked `is_simulated=True`.
No patient PII is included, and no ML model is trained here.
"""

from datetime import date, timedelta
import math
from pathlib import Path

import pandas as pd

DEFAULT_ML_DATASET_PATH = (
    Path(__file__).resolve().parents[2] / "data" / "simulated_12m_consumption.csv"
)

# (facility_code, medicine_sku, base_daily_demand, seasonal_amp, peak_day_of_year)
SIMULATED_ML_SERIES: list[tuple[str, str, float, float, int]] = [
    ("SIM-FAC-01", "SIM-MED-01", 30.0, 5.0, 210),  # Ceftriaxone at Mumbai Depot
    ("SIM-FAC-03", "SIM-MED-01", 38.0, 7.0, 215),  # Ceftriaxone at Thane Hospital
    ("SIM-FAC-05", "SIM-MED-06", 70.0, 20.0, 200), # ORS monsoon surge at Palghar PHC
    ("SIM-FAC-09", "SIM-MED-03", 12.0, 2.0, 260),  # Oxytocin at Satara CHC
    ("SIM-FAC-10", "SIM-MED-04", 17.0, 2.5, 30),   # Insulin Glargine at Aurangabad
    ("SIM-FAC-12", "SIM-MED-13", 11.0, 6.0, 225),  # Artesunate monsoon malaria surge
    ("SIM-FAC-08", "SIM-MED-02", 175.0, 25.0, 340),# Amoxicillin winter respiratory surge
    ("SIM-FAC-02", "SIM-MED-08", 48.0, 10.0, 195), # Ringer's Lactate at Pune
]


def generate_simulated_12m_consumption(
    num_days: int = 400,
    end_date: date = date(2026, 12, 1),
) -> pd.DataFrame:
    """Generate a deterministic >=12-month simulated daily consumption DataFrame.

    Includes annual seasonal waves, day-of-week outpatient effects, and gentle
    demand drift without any random number generation.
    """
    if num_days < 365:
        raise ValueError("num_days must be at least 365 (12 months) for ML experimentation.")

    start_date = end_date - timedelta(days=num_days - 1)
    rows: list[dict[str, object]] = []

    for series_idx, (fac_code, med_sku, base, amp, peak_doy) in enumerate(SIMULATED_ML_SERIES):
        for offset in range(num_days):
            current_date = start_date + timedelta(days=offset)
            doy = current_date.timetuple().tm_yday
            weekday = current_date.weekday()

            # Smooth annual seasonality + lower Sunday OPD volume + mild multi-month trend
            seasonal = amp * math.sin(2.0 * math.pi * (doy - peak_doy + 91.25) / 365.0)
            weekday_factor = 0.78 if weekday == 6 else (1.08 if weekday in (0, 1) else 1.0)
            trend = 0.012 * offset * (1 if series_idx % 2 == 0 else 0.5)
            micro_cycle = ((offset + series_idx * 2) % 5) - 2

            units = max(1, int(round((base + seasonal + trend) * weekday_factor + micro_cycle)))
            rows.append(
                {
                    "date": current_date.isoformat(),
                    "facility_code": fac_code,
                    "medicine_sku": med_sku,
                    "units_consumed": units,
                    "is_simulated": True,
                }
            )

    return pd.DataFrame(rows)


def materialize_simulated_12m_csv(path: Path | None = None) -> Path:
    """Write the deterministic 12+ month simulated dataset to CSV and return its path."""
    target = path or DEFAULT_ML_DATASET_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    df = generate_simulated_12m_consumption()
    df.to_csv(target, index=False)
    return target
