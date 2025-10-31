from typing import Dict, Any, List, Optional, Tuple
from shapely.geometry.base import BaseGeometry
import logging
import datetime
import xarray as xr
import rioxarray
import numpy as np

from src.preprocess.gee import get_gee_statistics
from src.preprocess.stac import create_stac_composite

def _define_time_windows(config: Dict[str, Any]) -> Tuple[str, str, str, str]:
    """Defines the base and recent time windows for analysis."""
    end_date = datetime.datetime.now()
    if config['time']['end_date'] != 'auto':
        end_date = datetime.datetime.strptime(config['time']['end_date'], '%Y-%m-%d')

    recent_end = end_date
    recent_start = recent_end - datetime.timedelta(days=config['time']['recent_window_days'])

    base_end = recent_start - datetime.timedelta(days=config['time']['recent_to_base_gap_days'])
    base_start = base_end - datetime.timedelta(days=config['time']['base_window_days'])

    return (
        base_start.strftime('%Y-%m-%d'),
        base_end.strftime('%Y-%m-%d'),
        recent_start.strftime('%Y-%m-%d'),
        recent_end.strftime('%Y-%m-%d'),
    )

def _download_gee_image(image: 'ee.Image', aoi: BaseGeometry, resolution: int) -> xr.DataArray:
    """Downloads a GEE image to a local xarray.DataArray."""
    url = image.getDownloadURL({
        'scale': resolution,
        'crs': 'EPSG:4326',
        'region': aoi.bounds,
        'format': 'GEO_TIFF'
    })
    return rioxarray.open_rasterio(url)


def generate_composites(
    config: Dict[str, Any], aoi: BaseGeometry, valid_dates_base: List[str], valid_dates_recent: List[str]
) -> Tuple[Optional[xr.DataArray], Optional[xr.DataArray], Optional[xr.DataArray]]:
    """
    Main function to generate base and recent median composites and base std dev.
    """
    base_start, base_end, recent_start, recent_end = _define_time_windows(config)
    base_composite, recent_composite, base_std_dev = None, None, None

    if config['backends']['use_gee']:
        logging.info("Using GEE backend for preprocessing.")

        base_stats = get_gee_statistics(config, aoi, base_start, base_end, valid_dates_base, is_base_period=True)
        recent_stats = get_gee_statistics(config, aoi, recent_start, recent_end, valid_dates_recent, is_base_period=False)

        base_median_ee = base_stats.get('s1_median')
        base_stddev_ee = base_stats.get('s1_stdDev')
        recent_median_ee = recent_stats.get('s1_median')

        if not all([base_median_ee, base_stddev_ee, recent_median_ee]):
            logging.error("Failed to generate one or more statistical composites from GEE.")
            return None, None, None

        logging.info("Downloading composites from GEE...")
        resolution = config['sar']['target_resolution_m']
        base_composite = _download_gee_image(base_median_ee, aoi, resolution)
        recent_composite = _download_gee_image(recent_median_ee, aoi, resolution)
        base_std_dev = _download_gee_image(base_stddev_ee, aoi, resolution)

    elif config['backends']['use_stac_fallback']:
        logging.info("Using STAC fallback backend for preprocessing.")
        base_composite = create_stac_composite(config, aoi, base_start, base_end, valid_dates_base)
        recent_composite = create_stac_composite(config, aoi, recent_start, recent_end, valid_dates_recent)

    else:
        raise ValueError("No valid backend (GEE or STAC) is enabled in the configuration.")

    return base_composite, recent_composite
