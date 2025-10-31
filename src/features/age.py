import pandas as pd
import numpy as np
import geopandas as gpd
from typing import Dict, Any
from datetime import datetime
import logging

def _normalize_material(material: str, mapping: Dict[str, str]) -> str:
    """Normalizes pipe material names."""
    if not isinstance(material, str):
        return "UNKNOWN"

    material_upper = material.upper()
    for key, value in mapping.items():
        if key in material_upper:
            return value
    return "DEFAULT"

def calculate_age_features(
    gdf: gpd.GeoDataFrame,
    config: Dict[str, Any],
    end_date_str: str
) -> gpd.GeoDataFrame:
    """
    Calculates age-related features for the pipe network GeoDataFrame.

    Args:
        gdf: The GeoDataFrame of pipe segments.
        config: The configuration dictionary containing material lifespan info.
        end_date_str: The end date of the analysis period, for age calculation.

    Returns:
        The GeoDataFrame with added age-related columns.
    """
    logging.info("Calculating pipe age-related features.")

    # Material normalization mapping
    material_mapping = {
        "PVC": "PVC", "PEAD": "PEAD",
        "FOFO": "FoFo", "FERRO FUNDIDO": "FoFo",
        "FD": "FD", "FERRO DUCTIL": "FD",
        "ACO": "ACO", "AÇO": "ACO",
        "CA": "CA", "CONCRETO": "CA",
        "PRFV": "PRFV"
    }

    gdf['material_normalizado'] = gdf['rda_material'].apply(lambda x: _normalize_material(x, material_mapping))

    # Calculate pipe age
    end_year = datetime.strptime(end_date_str, '%Y-%m-%d').year
    gdf['idade_anos'] = end_year - gdf['rda_anoimplantacao']
    gdf['idade_anos'] = gdf['idade_anos'].apply(lambda x: max(x, 0) if pd.notna(x) else np.nan) # No negative ages

    # Get lifespan from config
    lifespan_map = config['pipe_age']['material_lifespan']
    gdf['vida_ref_anos'] = gdf['material_normalizado'].apply(lambda x: lifespan_map.get(x, lifespan_map['DEFAULT']))

    # Calculate age factor (logistic function)
    k_years = 10 # Steepness of the curve, can be added to config
    gdf['age_factor'] = 1 / (1 + np.exp(-(gdf['idade_anos'] - gdf['vida_ref_anos']) / k_years))

    # Handle cases where age is unknown
    gdf['age_factor'].fillna(0.5, inplace=True) # Assume neutral factor for unknown age

    logging.info("Successfully calculated age features.")
    return gdf
