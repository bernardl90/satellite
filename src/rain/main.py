from typing import List, Dict, Any
import pandas as pd
from shapely.geometry.base import BaseGeometry
import logging
from datetime import timedelta

from src.rain.gee import get_gee_precipitation
from src.rain.local_chirps import get_local_chirps_precipitation

def get_precipitation_data(
    config: Dict[str, Any],
    start_date: str,
    end_date: str,
    aoi: BaseGeometry
) -> pd.DataFrame:
    """
    Fetches precipitation data from the best available source.
    """
    provider_priority = config['rain_filter']['provider_priority']

    for provider in provider_priority:
        logging.info(f"Attempting to fetch precipitation data using provider: {provider}")
        if provider == 'gee_gpm':
            df = get_gee_precipitation('gpm_imerg', start_date, end_date, aoi)
            if df is not None: return df
        elif provider == 'gee_chirps':
            df = get_gee_precipitation('chirps', start_date, end_date, aoi)
            if df is not None: return df
        elif provider == 'local_chirps':
            df = get_local_chirps_precipitation(start_date, end_date, aoi, config['data']['cache_dir'])
            if df is not None: return df

    logging.warning("All precipitation providers failed. Proceeding without rain filtering.")
    return pd.DataFrame(columns=['date', 'precipitation'])


def get_valid_dates(
    config: Dict[str, Any],
    start_date: str,
    end_date: str,
    aoi: BaseGeometry
) -> List[str]:
    """
    Gets a list of valid dates for satellite imagery analysis after filtering for rain.

    Args:
        config: The configuration dictionary.
        start_date: The start date for the period.
        end_date: The end date for the period.
        aoi: The area of interest.

    Returns:
        A list of dates in 'YYYY-MM-DD' format that are suitable for analysis.
    """
    precip_df = get_precipitation_data(config, start_date, end_date, aoi)

    if precip_df.empty:
        # If no data, assume all dates are valid but log a warning
        date_range = pd.date_range(start=start_data, end=end_date)
        return [d.strftime('%Y-%m-%d') for d in date_range]

    threshold = config['rain_filter']['daily_rain_mm_threshold']
    exclusion_days = config['rain_filter']['post_rain_exclusion_days']

    invalid_dates = set()

    for _, row in precip_df.iterrows():
        if row['precipitation'] >= threshold:
            invalid_date = row['date']
            invalid_dates.add(invalid_date)
            for i in range(1, exclusion_days + 1):
                invalid_dates.add(invalid_date + timedelta(days=i))

    all_dates = pd.to_datetime(pd.date_range(start=start_date, end=end_date))
    valid_dates_dt = [d for d in all_dates if d not in invalid_dates]

    valid_dates_str = [d.strftime('%Y-%m-%d') for d in valid_dates_dt]
    logging.info(f"Identified {len(valid_dates_str)} valid dates for analysis out of a possible {len(all_dates)}.")

    return valid_dates_str
