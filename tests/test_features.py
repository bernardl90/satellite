import pytest
import xarray as xr
import numpy as np
from src.features.anomaly import calculate_anomaly

def test_calculate_anomaly():
    """
    Tests the robust anomaly calculation logic.
    """
    # Create sample data
    base_median_data = np.ones((10, 10)) * 5.0
    recent_median_data = np.ones((10, 10)) * 7.0 # A uniform 2dB increase
    base_std_dev_data = np.ones((10, 10)) * 2.0 # A uniform std dev of 2

    base_median_da = xr.DataArray(base_median_data, dims=('y', 'x'))
    recent_median_da = xr.DataArray(recent_median_data, dims=('y', 'x'))
    base_std_dev_da = xr.DataArray(base_std_dev_data, dims=('y', 'x'))

    diff_db, z_score = calculate_anomaly(base_median_da, recent_median_da, base_std_dev_da)

    # Check that the difference is correct (7.0 - 5.0 = 2.0)
    assert np.isclose(diff_db.mean().item(), 2.0)

    # Check that the z-score is correct: (7.0 - 5.0) / 2.0 = 1.0
    assert np.isclose(z_score.mean().item(), 1.0)
    assert np.isclose(z_score.std().item(), 0.0) # Should be uniform
