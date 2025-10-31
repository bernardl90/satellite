from typing import Tuple
import xarray as xr
import logging

def calculate_anomaly(
    base_median: xr.DataArray,
    recent_median: xr.DataArray,
    base_std_dev: xr.DataArray
) -> Tuple[xr.DataArray, xr.DataArray]:
    """
    Calculates the moisture anomaly using the robust z-score method.

    Args:
        base_median: The historical (base) median composite.
        recent_median: The recent median composite.
        base_std_dev: The standard deviation of the base period imagery.

    Returns:
        A tuple containing:
        - The difference in decibels (diff_db).
        - The robust z-score.
    """
    logging.info("Calculating moisture anomaly (diff_db and robust z-score).")

    # Align all three rasters to ensure they have the same grid
    recent_aligned, base_aligned, base_std_aligned = xr.align(
        recent_median, base_median, base_std_dev, join="inner"
    )

    # Calculate difference (recent - base)
    diff_db = recent_aligned - base_aligned
    diff_db.name = 'diff_db'

    # Calculate robust z-score: (recent - base_mean) / base_std_dev
    # We use the median as a robust estimator for the mean.
    # To avoid division by zero, we replace zeros in std dev with a small number.
    base_std_aligned = base_std_aligned.where(base_std_aligned > 0, 1e-6)

    z_score = (recent_aligned - base_aligned) / base_std_aligned
    z_score.name = 'z_score'

    logging.info(f"Anomaly calculation complete. Mean z-score: {z_score.mean(skipna=True).item():.2f}")

    return diff_db, z_score
