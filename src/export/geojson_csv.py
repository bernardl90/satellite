import geopandas as gpd
from typing import Dict, Any
import logging
import pandas as pd

def export_to_geojson(
    segments_gdf: gpd.GeoDataFrame,
    config: Dict[str, Any]
):
    """
    Exports the classified segments to a GeoJSON file.

    Args:
        segments_gdf: GeoDataFrame of the classified pipe segments.
        config: The configuration dictionary.
    """
    output_path = config['data']['output_geojson']
    logging.info(f"Exporting results to GeoJSON file: {output_path}")

    # Select relevant columns and ensure GeoJSON-compatible types
    export_gdf = segments_gdf.copy()
    for col in export_gdf.columns:
        if isinstance(export_gdf[col].dtype, pd.core.dtypes.dtypes.DatetimeTZDtype):
            export_gdf[col] = export_gdf[col].astype(str)

    export_gdf.to_file(output_path, driver='GeoJSON')
    logging.info("GeoJSON export complete.")


def export_to_csv(
    segments_gdf: gpd.GeoDataFrame,
    pois_gdf: gpd.GeoDataFrame,
    config: Dict[str, Any]
):
    """
    Exports the final scores and metrics to a CSV file.

    Args:
        segments_gdf: GeoDataFrame of the classified pipe segments.
        pois_gdf: GeoDataFrame of the Points of Interest.
        config: The configuration dictionary.
    """
    output_path = config['data']['output_scores_csv']
    logging.info(f"Exporting results to CSV file: {output_path}")

    # Prepare the data for CSV export
    export_df = segments_gdf.copy().drop(columns=['geometry', 'buffer_geom'])

    # Add hotspot coordinates
    poi_coords = pois_gdf[['id_trecho', 'geometry']].copy()
    poi_coords['lat_hotspot'] = poi_coords.geometry.y
    poi_coords['lon_hotspot'] = poi_coords.geometry.x
    poi_coords.rename(columns={'id_trecho': 'id_trecho_poi'}, inplace=True)

    # A simple way to associate a hotspot to its main segment
    export_df['id_trecho_base'] = export_df['id_trecho'].apply(lambda x: '_'.join(x.split('_')[:-1]))
    poi_coords['id_trecho_base'] = poi_coords['id_trecho_poi'].apply(lambda x: '_'.join(x.split('_')[:-1]))

    merged_df = pd.merge(export_df, poi_coords[['id_trecho_base', 'lat_hotspot', 'lon_hotspot']], on='id_trecho_base', how='left')

    # Select and rename columns to match the specification
    final_cols = {
        'id_trecho': 'id_trecho',
        'risco_classe': 'risco_classe',
        'score_final': 'score_final',
        'zscore_mean': 'zscore_medio',
        'p95_db_diff': 'p95_db_diff',
        'idade_anos': 'idade_anos',
        'material_normalizado': 'material',
        # Add other columns as needed
        'lat_hotspot': 'lat_hotspot',
        'lon_hotspot': 'lon_hotspot'
    }

    final_df = merged_df.rename(columns=final_cols)
    final_df = final_df[final_cols.values()] # Ensure correct column order

    final_df.to_csv(output_path, index=False)
    logging.info("CSV export complete.")
