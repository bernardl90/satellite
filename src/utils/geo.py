import geopandas as gpd
from shapely.geometry import box

def get_aoi_from_gdf(gdf: gpd.GeoDataFrame, buffer_m: float = 500) -> box:
    """
    Creates an Area of Interest (AOI) bounding box from a GeoDataFrame.

    Args:
        gdf: A GeoDataFrame with geometries.
        buffer_m: A buffer in meters to expand the bounding box.

    Returns:
        A Shapely box geometry representing the AOI.
    """
    # Ensure the GeoDataFrame is in a projected CRS to buffer in meters
    if gdf.crs.is_geographic:
        # Reproject to a suitable UTM zone
        utm_crs = gdf.estimate_utm_crs()
        gdf_proj = gdf.to_crs(utm_crs)
        buffered_geom = gdf_proj.buffer(buffer_m)
        total_bounds = buffered_geom.total_bounds
        # Convert bounds back to the original CRS
        min_x, min_y, max_x, max_y = total_bounds
        bbox = box(min_x, min_y, max_x, max_y)
        buffered_gdf = gpd.GeoDataFrame([1], geometry=[bbox], crs=utm_crs)
        aoi = buffered_gdf.to_crs(gdf.crs).geometry.iloc[0]

    else:
        buffered_geom = gdf.buffer(buffer_m)
        aoi = box(*buffered_geom.total_bounds)

    return aoi
