import requests
import gzip
import rasterio
from rasterio.mask import mask
import numpy as np
import pandas as pd
from shapely.geometry import mapping
from shapely.geometry.base import BaseGeometry
from datetime import timedelta, datetime
import os
import logging
from tenacity import retry, stop_after_attempt, wait_exponential

BASE_URL = "https://data.chc.ucsb.edu/products/CHIRPS-2.0/global_daily/tifs/p05"

@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=4, max=10))
def _download_and_process_day(date: datetime, aoi: BaseGeometry, cache_dir: str) -> float:
    """Downloads and processes CHIRPS data for a single day."""
    year = date.strftime('%Y')
    filename = f"chirps-v2.0.{date.strftime('%Y.%m.%d')}.tif.gz"
    url = f"{BASE_URL}/{year}/{filename}"

    cache_path = os.path.join(cache_dir, 'rain', filename)
    os.makedirs(os.path.dirname(cache_path), exist_ok=True)

    if not os.path.exists(cache_path):
        logging.debug(f"Downloading CHIRPS data from {url}")
        response = requests.get(url, stream=True)
        response.raise_for_status()
        with open(cache_path, 'wb') as f:
            for chunk in response.iter_content(chunk_size=8192):
                f.write(chunk)

    with gzip.open(cache_path, 'rb') as gz_file:
        with rasterio.open(gz_file) as src:
            # Clip raster to AOI
            try:
                out_image, out_transform = mask(src, [mapping(aoi)], crop=True, nodata=-9999)
                out_image = out_image.astype(float)
                out_image[out_image == -9999] = np.nan
                mean_precip = np.nanmean(out_image)
                return mean_precip if not np.isnan(mean_precip) else 0.0
            except ValueError as e:
                logging.warning(f"Could not extract data for date {date.strftime('%Y-%m-%d')}. AOI might be outside the raster bounds. {e}")
                return 0.0


def get_local_chirps_precipitation(
    start_date: str,
    end_date: str,
    aoi: BaseGeometry,
    cache_dir: str
) -> pd.DataFrame:
    """
    Fetches daily CHIRPS precipitation data by direct download.

    Args:
        start_date: The start date in 'YYYY-MM-DD' format.
        end_date: The end date in 'YYYY-MM-DD' format.
        aoi: The area of interest as a Shapely geometry.
        cache_dir: Directory to cache downloaded files.

    Returns:
        A pandas DataFrame with 'date' and 'precipitation' columns.
    """
    logging.info("Fetching precipitation data from local CHIRPS download.")

    start = datetime.strptime(start_date, '%Y-%m-%d')
    end = datetime.strptime(end_date, '%Y-%m-%d')
    date_range = [start + timedelta(days=x) for x in range((end - start).days + 1)]

    records = []
    for date in date_range:
        try:
            mean_precip = _download_and_process_day(date, aoi, cache_dir)
            records.append({'date': date, 'precipitation': mean_precip})
        except Exception as e:
            logging.error(f"Failed to download or process CHIRPS data for {date.strftime('%Y-%m-%d')}: {e}")
            records.append({'date': date, 'precipitation': 0.0}) # Assume no rain on failure

    df = pd.DataFrame(records)
    df['date'] = pd.to_datetime(df['date'])
    logging.info(f"Successfully processed {len(df)} local CHIRPS records.")
    return df
