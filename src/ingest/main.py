import geopandas as gpd
from typing import Tuple

from src.ingest.kml import read_kml
from src.ingest.segment import segment_gdf
from src.utils.geo import get_aoi_from_gdf
from shapely.geometry.base import BaseGeometry

def process_kml_to_segments(kml_path: str, segment_min_length_m: float, pipe_buffer_m: float, aoi_buffer_m: float) -> Tuple[gpd.GeoDataFrame, BaseGeometry]:
    """
    Main workflow for ingesting KML data.

    Args:
        kml_path: Path to the input KML file.
        segment_min_length_m: Minimum length for pipe segments in meters.
        pipe_buffer_m: Buffer to apply around pipes for sampling, in meters.
        aoi_buffer_m: Buffer to expand the AOI around the pipe network.

    Returns:
        A tuple containing:
        - A GeoDataFrame of the segmented and buffered pipe network.
        - A Shapely geometry for the Area of Interest (AOI).
    """
    # 1. Read KML
    gdf = read_kml(kml_path)

    # 2. Segment geometries
    segmented_gdf = segment_gdf(gdf, segment_min_length_m)

    # 3. Create pipe buffers
    utm_crs = segmented_gdf.estimate_utm_crs()
    segmented_gdf['buffer_geom'] = segmented_gdf.to_crs(utm_crs).buffer(pipe_buffer_m).to_crs(segmented_gdf.crs)

    # 4. Create AOI
    aoi = get_aoi_from_gdf(segmented_gdf, aoi_buffer_m)

    return segmented_gdf, aoi
