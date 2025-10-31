from typing import List
import geopandas as gpd
from shapely.geometry import LineString, Point
import logging

def segment_linestring(line: LineString, segment_length_m: float, crs: str) -> List[LineString]:
    """
    Segments a LineString into smaller segments of a specified length.

    Args:
        line: The LineString to segment.
        segment_length_m: The desired length of each segment in meters.
        crs: The CRS of the input LineString.

    Returns:
        A list of LineString segments.
    """
    # Create a GeoSeries to work with projections
    gs = gpd.GeoSeries([line], crs=crs)

    # Reproject to a UTM CRS to work in meters
    utm_crs = gs.estimate_utm_crs()
    line_proj = gs.to_crs(utm_crs).iloc[0]

    length = line_proj.length
    if length <= segment_length_m:
        return [line]

    segments = []
    num_segments = int(length // segment_length_m) + 1

    for i in range(num_segments):
        start_dist = i * segment_length_m
        end_dist = start_dist + segment_length_m

        if start_dist >= length:
            continue

        start_point = line_proj.interpolate(start_dist)
        end_point = line_proj.interpolate(end_dist) if end_dist < length else Point(line_proj.coords[-1])

        # Extract the part of the original line between the start and end points
        points = [p for p in line_proj.coords if Point(p).distance(start_point) >= 0 and Point(p).distance(end_point) <= 0]

        coords = [start_point.coords[0]]
        coords.extend(points)
        coords.append(end_point.coords[0])

        if len(coords) < 2:
            continue

        segment_proj = LineString(coords)

        # Transform segment back to original CRS
        segment_gs = gpd.GeoSeries([segment_proj], crs=utm_crs)
        segment_orig_crs = segment_gs.to_crs(crs).iloc[0]
        segments.append(segment_orig_crs)

    return segments

def segment_gdf(gdf: gpd.GeoDataFrame, segment_min_length_m: float) -> gpd.GeoDataFrame:
    """
    Segments all LineStrings in a GeoDataFrame.

    Args:
        gdf: The input GeoDataFrame with LineString geometries.
        segment_min_length_m: The minimum length for each segment.

    Returns:
        A new GeoDataFrame with segmented LineStrings.
    """
    logging.info(f"Segmenting {len(gdf)} pipe geometries...")

    segmented_records = []
    for _, row in gdf.iterrows():
        segments = segment_linestring(row.geometry, segment_min_length_m, gdf.crs)
        for i, segment in enumerate(segments):
            new_row = row.to_dict()
            new_row['geometry'] = segment
            new_row['id_trecho'] = f"{row['id_trecho']}_{i}"
            segmented_records.append(new_row)

    segmented_gdf = gpd.GeoDataFrame(segmented_records, crs=gdf.crs)
    logging.info(f"Generated {len(segmented_gdf)} segments from the original geometries.")
    return segmented_gdf
