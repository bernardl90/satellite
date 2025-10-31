from typing import Dict, Any, List, Optional
import pystac_client
import stackstac
import rioxarray
from shapely.geometry.base import BaseGeometry
import logging
import xarray as xr
from scipy.ndimage import uniform_filter
from datetime import datetime

# Note: Local processing is significantly more complex than GEE.
# This implementation provides a simplified but functional equivalent.
# Terrain correction is particularly challenging and is omitted here for brevity,
# but a full implementation would require a DEM like SRTM.

def _lee_filter(image: xr.DataArray, size: int) -> xr.DataArray:
    """A simple implementation of the Lee speckle filter."""
    img_mean = uniform_filter(image, size)
    img_sqr_mean = uniform_filter(image**2, size)
    img_var = img_sqr_mean - img_mean**2

    overall_var = xr.ufuncs.nanvar(image)

    img_weights = img_var / (img_var + overall_var)
    img_output = img_mean + img_weights * (image - img_mean)
    return img_output

def search_stac_catalog(
    config: Dict[str, Any], aoi: BaseGeometry, start_date: str, end_date: str
) -> List[Dict[str, Any]]:
    """Searches the STAC catalog for relevant Sentinel imagery."""
    stac_url = config['backends']['stac_url']
    catalog = pystac_client.Client.open(stac_url)

    start_dt = datetime.strptime(start_date, '%Y-%m-%d')
    end_dt = datetime.strptime(end_date, '%Y-%m-%d')
    date_range = f"{start_dt.isoformat()}Z/{end_dt.isoformat()}Z"

    search = catalog.search(
        collections=["sentinel-1-grd"],
        bbox=aoi.bounds,
        datetime=date_range,
        query={
            "sar:instrument_mode": {"eq": config['sar']['acquisition_mode']},
            "sar:polarizations": {"in": config['sar']['polarizations']},
            "sat:orbit_state": {"in": [d.lower() for d in config['sar']['orbit_directions']]},
        },
    )
    items = list(search.get_items())
    logging.info(f"Found {len(items)} Sentinel-1 items in STAC catalog.")
    return items

def create_stac_composite(
    config: Dict[str, Any],
    aoi: BaseGeometry,
    start_date: str,
    end_date: str,
    valid_dates: List[str]
) -> Optional[xr.DataArray]:
    """
    Creates a composite from Sentinel-1 data using a STAC catalog and local processing.
    """
    logging.info("Creating data composite using STAC fallback.")
    items = search_stac_catalog(config, aoi, start_date, end_date)
    if not items:
        return None

    # Filter items by valid dates
    valid_items = [
        item for item in items
        if item.datetime.strftime('%Y-%m-%d') in valid_dates
    ]
    if not valid_items:
        logging.warning("No STAC items found on valid (rain-free) dates.")
        return None

    # Create a DataArray stack from the STAC items
    data_stack = stackstac.stack(
        valid_items,
        assets=config['sar']['polarizations'],
        bounds_latlon=aoi.bounds,
        resolution=config['sar']['target_resolution_m'],
        epsg=4326, # Default to WGS84, will be reprojected
    )

    # --- Local Preprocessing ---
    # 1. Radiometric calibration (simplified to digital number to gamma naught)
    # This is a placeholder. A proper implementation would use calibration vectors.
    gamma0_stack = data_stack / (xr.ufuncs.cos(xr.ufuncs.radians(data_stack['sar:incidence_angle'])))

    # 2. Speckle filtering
    if config['sar']['speckle_filter'] == 'lee_5x5':
        gamma0_stack = gamma0_stack.groupby('time').apply(_lee_filter, size=5)

    # 3. Convert to dB
    db_stack = 10 * xr.ufuncs.log10(gamma0_stack)

    # 4. Create median composite
    median_composite = db_stack.median(dim='time', skipna=True)

    # Add CRS info for rioxarray
    median_composite.rio.write_crs("EPSG:4326", inplace=True)

    logging.info("Successfully created STAC-based composite.")
    return median_composite
