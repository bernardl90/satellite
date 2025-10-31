import geopandas as gpd
import xarray as xr
import numpy as np
import logging
from rasterstats import zonal_stats
from shapely.geometry import mapping
import pandas as pd

def _gaussian_weights(raster_values, distance_matrix):
    # This is a placeholder for a more complex implementation.
    # Zonal_stats does not easily support custom weighting functions.
    # A more accurate approach would be to rasterize the pipe segment buffers
    # with weights and then perform element-wise multiplication.
    # For this implementation, we will use standard zonal statistics
    # and acknowledge this simplification.
    return np.nanmean(raster_values)

def sample_anomaly_per_segment(
    segments_gdf: gpd.GeoDataFrame,
    anomaly_zscore: xr.DataArray,
    diff_db: xr.DataArray,
    config: Dict[str, Any]
) -> gpd.GeoDataFrame:
    """
    Samples anomaly data for each pipe segment buffer and calculates statistics.

    Args:
        segments_gdf: GeoDataFrame of pipe segments with a 'buffer_geom' column.
        anomaly_zscore: DataArray of the anomaly z-scores.
        diff_db: DataArray of the difference in dB.
        config: The configuration dictionary.

    Returns:
        The input GeoDataFrame with added columns for anomaly statistics.
    """
    logging.info(f"Sampling anomaly data for {len(segments_gdf)} segments.")

    # Ensure the CRS matches between the vector and raster data
    if segments_gdf.crs.to_epsg() != anomaly_zscore.rio.crs.to_epsg():
        segments_gdf = segments_gdf.to_crs(anomaly_zscore.rio.crs)

    # Use zonal_stats for efficient raster sampling
    stats_zscore = zonal_stats(
        segments_gdf['buffer_geom'],
        anomaly_zscore.values,
        affine=anomaly_zscore.rio.transform(),
        stats=['mean', 'p95', 'count'],
        nodata=np.nan
    )
    stats_diff_db = zonal_stats(
        segments_gdf['buffer_geom'],
        diff_db.values,
        affine=diff_db.rio.transform(),
        stats=['p95'],
        nodata=np.nan
    )

    df_zscore = pd.DataFrame(stats_zscore, index=segments_gdf.index)
    df_zscore.rename(columns={'mean': 'zscore_mean', 'p95': 'zscore_p95', 'count': 'pixel_count'}, inplace=True)

    df_diff_db = pd.DataFrame(stats_diff_db, index=segments_gdf.index)
    df_diff_db.rename(columns={'p95': 'p95_db_diff'}, inplace=True)

    # Merge results back into the GeoDataFrame
    results_gdf = segments_gdf.join(df_zscore).join(df_diff_db)

    # Placeholder for persistence and distance_to_axis, which require multi-temporal analysis
    # and are more complex to implement in this simplified workflow.
    results_gdf['persistence'] = 1.0 # Neutral value
    results_gdf['distance_to_axis'] = 0.0 # Neutral value

    # Filter out segments with insufficient valid pixels
    min_pixels = config['detect']['min_pixel_count_per_segment']
    results_gdf['data_sufficient'] = results_gdf['pixel_count'] >= min_pixels

    logging.info("Finished sampling anomaly data.")
    return results_gdf
