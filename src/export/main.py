import geopandas as gpd
from typing import Dict, Any

from src.export.kml import export_to_kml
from src.export.geojson_csv import export_to_geojson, export_to_csv

def export_results(
    segments_gdf: gpd.GeoDataFrame,
    pois_gdf: gpd.GeoDataFrame,
    config: Dict[str, Any]
):
    """
    Main workflow to export all results.

    Args:
        segments_gdf: GeoDataFrame of the classified pipe segments.
        pois_gdf: GeoDataFrame of the Points of Interest (POIs).
        config: The configuration dictionary.
    """
    # 1. Export to KML
    export_to_kml(segments_gdf, pois_gdf, config)

    # 2. Export to GeoJSON
    export_to_geojson(segments_gdf, config)

    # 3. Export to CSV
    export_to_csv(segments_gdf, pois_gdf, config)
