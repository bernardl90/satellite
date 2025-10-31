from typing import List, Dict, Optional
import ee
import pandas as pd
from shapely.geometry.base import BaseGeometry
import logging

def get_gee_precipitation(
    dataset_name: str,
    start_date: str,
    end_date: str,
    aoi: BaseGeometry
) -> Optional[pd.DataFrame]:
    """
    Fetches daily precipitation data from Google Earth Engine for a given dataset.

    Args:
        dataset_name: The GEE dataset to use ('gpm_imerg' or 'chirps').
        start_date: The start date in 'YYYY-MM-DD' format.
        end_date: The end date in 'YYYY-MM-DD' format.
        aoi: The area of interest as a Shapely geometry.

    Returns:
        A pandas DataFrame with 'date' and 'precipitation' columns, or None on failure.
    """
    try:
        ee.Initialize()
        logging.info(f"Fetching precipitation data from GEE dataset: {dataset_name}")

        coords = list(aoi.exterior.coords)
        ee_aoi = ee.Geometry.Polygon(coords)

        if dataset_name == 'gpm_imerg':
            collection = ee.ImageCollection('NASA/GPM_L3/IMERG_V06').select('precipitationCal')
        elif dataset_name == 'chirps':
            collection = ee.ImageCollection('UCSB-CHG/CHIRPS/DAILY').select('precipitation')
        else:
            raise ValueError(f"Unsupported GEE precipitation dataset: {dataset_name}")

        collection = collection.filterDate(start_date, end_date)

        def get_daily_mean(image):
            date = image.date().format('YYYY-MM-dd')
            mean_precip = image.reduceRegion(
                reducer=ee.Reducer.mean(),
                geometry=ee_aoi,
                scale=10000  # Scale appropriate for these datasets
            ).get('precipitation')
            return ee.Feature(None, {'date': date, 'precipitation': mean_precip})

        precip_data = collection.map(get_daily_mean).getInfo()

        records = [{'date': f['properties']['date'], 'precipitation': f['properties']['precipitation']} for f in precip_data['features']]

        if not records:
            logging.warning(f"No precipitation data found for the period {start_date} to {end_date} in {dataset_name}.")
            return None

        df = pd.DataFrame(records)
        df['date'] = pd.to_datetime(df['date'])
        df = df.dropna()

        logging.info(f"Successfully fetched {len(df)} precipitation records from GEE.")
        return df

    except Exception as e:
        logging.error(f"Failed to fetch precipitation data from GEE ({dataset_name}): {e}")
        return None
