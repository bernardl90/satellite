import geopandas as gpd
import xarray as xr
from typing import Dict, Any, Tuple

from src.detect.sampling import sample_anomaly_per_segment
from src.detect.scoring import calculate_final_score, classify_risk

def _generate_pois(gdf: gpd.GeoDataFrame, config: Dict[str, Any]) -> gpd.GeoDataFrame:
    """
    Generates Points of Interest (POIs) from the highest-scoring segments.
    """
    hotspot_gdf = gdf[gdf['score_final'] > gdf['score_final'].quantile(config['detect']['hotspot_quantile'])].copy()

    # For simplicity, POI is the centroid of the hotspot segment
    hotspot_gdf['geometry'] = hotspot_gdf.geometry.centroid

    # Sort by score and limit to max_pois
    hotspot_gdf = hotspot_gdf.sort_values(by='score_final', ascending=False)
    max_pois = config['export']['max_pois']

    return hotspot_gdf.head(max_pois)


def run_detection(
    segments_gdf: gpd.GeoDataFrame,
    anomaly_zscore: xr.DataArray,
    diff_db: xr.DataArray,
    config: Dict[str, Any]
) -> Tuple[gpd.GeoDataFrame, gpd.GeoDataFrame]:
    """
    Main workflow for anomaly detection and scoring.

    Args:
        segments_gdf: GeoDataFrame of the pipe segments.
        anomaly_zscore: DataArray of anomaly z-scores.
        diff_db: DataArray of the difference in dB.
        config: The configuration dictionary.

    Returns:
        A tuple containing:
        - The GeoDataFrame of segments with final scores and risk classes.
        - A GeoDataFrame of the generated Points of Interest (POIs).
    """
    # 1. Sample anomaly data for each segment
    sampled_gdf = sample_anomaly_per_segment(segments_gdf, anomaly_zscore, diff_db, config)

    # 2. Calculate final scores
    scored_gdf = calculate_final_score(sampled_gdf, config)

    # 3. Classify risk
    classified_gdf = classify_risk(scored_gdf)

    # 4. Generate POIs
    pois_gdf = _generate_pois(classified_gdf, config)

    return classified_gdf, pois_gdf
