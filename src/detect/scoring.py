import geopandas as gpd
import numpy as np
from typing import Dict, Any
from sklearn.preprocessing import minmax_scale
import logging

def _normalize_metrics(gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Normalizes the scoring metrics to a 0-1 range."""
    gdf['zscore_mean_norm'] = minmax_scale(gdf['zscore_mean'])
    gdf['p95_db_diff_norm'] = minmax_scale(gdf['p95_db_diff'])
    gdf['persistence_norm'] = minmax_scale(gdf['persistence'])

    # Inverse scaling for distance (higher distance is worse, so we invert)
    gdf['dist_penalty'] = 1 - minmax_scale(gdf['distance_to_axis'])

    return gdf

def calculate_final_score(
    gdf: gpd.GeoDataFrame,
    config: Dict[str, Any]
) -> gpd.GeoDataFrame:
    """
    Calculates the final weighted score for each pipe segment.
    """
    logging.info("Calculating final scores for pipe segments.")

    gdf_scored = gdf[gdf['data_sufficient']].copy()
    if gdf_scored.empty:
        logging.warning("No segments with sufficient data to score.")
        return gdf

    # Normalize metrics before weighting
    gdf_scored = _normalize_metrics(gdf_scored)

    # Get weights from config
    weights = config['scoring']

    # Calculate base score
    base_score = (
        gdf_scored['zscore_mean_norm'] * weights['w_zscore_mean'] +
        gdf_scored['p95_db_diff_norm'] * weights['w_p95_diff_db'] +
        gdf_scored['persistence_norm'] * weights['w_persistencia'] +
        gdf_scored['dist_penalty'] * weights['w_distancia_ao_eixo']
    )

    # Apply age factor
    age_weight = config['pipe_age']['age_weight']
    final_score = base_score * (1 + age_weight * (gdf_scored['age_factor'] - 0.5) * 2)

    # Apply adaptive thresholds (simplified)
    # A full implementation would adjust persistence requirements here
    is_old = gdf_scored['idade_anos'] / gdf_scored['vida_ref_anos'] >= 1.0
    hotspot_quantile_old = config['pipe_age']['adaptive_hotspot_quantile']
    hotspot_quantile_young = config['detect']['hotspot_quantile']

    # This logic would typically be used to define 'hotspots', not just adjust the score.
    # For simplicity, we merge the score calculation here.
    gdf_scored['score_final'] = final_score

    # Merge back into the original GDF
    gdf['score_final'] = gdf_scored['score_final']
    gdf['score_final'].fillna(0, inplace=True) # Segments with insufficient data get 0 score

    return gdf


def classify_risk(gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """
    Classifies segments into risk categories based on the final score.
    """
    logging.info("Classifying segments into risk categories.")

    score = gdf['score_final']
    quantiles = score[score > 0].quantile([0.25, 0.50, 0.75]).to_dict()

    if not quantiles:
        gdf['risco_classe'] = "Baixo"
        return gdf

    conditions = [
        score <= quantiles[0.25],
        (score > quantiles[0.25]) & (score <= quantiles[0.50]),
        (score > quantiles[0.50]) & (score <= quantiles[0.75]),
        score > quantiles[0.75]
    ]
    classes = ["Baixo", "Médio", "Alto", "Muito Alto"]

    gdf['risco_classe'] = np.select(conditions, classes, default="Indeterminado")
    gdf.loc[gdf['score_final'] == 0, 'risco_classe'] = "Dados Insuficientes"

    logging.info("Finished risk classification.")
    return gdf
