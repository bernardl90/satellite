from typing import Dict, Any
import xarray as xr
import rioxarray
import ee
from shapely.geometry.base import BaseGeometry
import logging

# Note: This module relies heavily on GEE for mask data sources.
# A full local implementation would require downloading and processing
# large datasets like SRTM, OSM, and global water bodies.

def _download_gee_mask(image: 'ee.Image', aoi: BaseGeometry, resolution: int) -> xr.DataArray:
    """Downloads a GEE binary mask image to a local xarray.DataArray."""
    url = image.getDownloadURL({
        'scale': resolution,
        'crs': 'EPSG:4326',
        'region': aoi.bounds,
        'format': 'GEO_TIFF'
    })
    mask_da = rioxarray.open_rasterio(url, masked=True)
    # Convert to a boolean mask (1 where the condition is true, 0 otherwise)
    return (mask_da > 0).astype('uint8')

def create_water_mask(aoi: BaseGeometry, resolution: int) -> xr.DataArray:
    """Creates a permanent water mask from the JRC Global Surface Water dataset."""
    logging.info("Creating permanent water mask from GEE.")
    try:
        ee.Initialize()
        water_image = ee.Image('JRC/GSW1_1/GlobalSurfaceWater').select('occurrence')
        # Mask where water occurrence is high (e.g., > 90%)
        permanent_water = water_image.gt(90)
        return _download_gee_mask(permanent_water, aoi, resolution)
    except Exception as e:
        logging.error(f"Failed to create water mask from GEE: {e}")
        raise

def create_slope_mask(aoi: BaseGeometry, resolution: int, slope_threshold: int) -> xr.DataArray:
    """Creates a mask for steep slopes using the SRTM DEM."""
    logging.info("Creating steep slope mask from GEE.")
    try:
        ee.Initialize()
        dem = ee.Image('USGS/SRTMGL1_003')
        slope = ee.Terrain.slope(dem)
        steep_slopes = slope.gt(slope_threshold)
        return _download_gee_mask(steep_slopes, aoi, resolution)
    except Exception as e:
        logging.error(f"Failed to create slope mask from GEE: {e}")
        raise

def create_urban_mask(aoi: BaseGeometry, resolution: int) -> xr.DataArray:
    """Creates an urban area mask from the GHSL Built-Up dataset."""
    logging.info("Creating urban mask from GEE (GHSL).")
    try:
        ee.Initialize()
        # Using the GHSL dataset for built-up areas
        ghsl = ee.Image('JRC/GHSL/P2016/BUILT_LDSMT_GLOBE_V1').select('built')
        urban_area = ghsl.gt(1) # Mask where built-up probability is > 1
        return _download_gee_mask(urban_area, aoi, resolution)
    except Exception as e:
        logging.error(f"Failed to create urban mask from GEE: {e}")
        raise

def create_local_water_mask(
    aoi: BaseGeometry,
    resolution: int,
    target_crs: Any,
    target_transform: Any,
    target_shape: tuple
) -> xr.DataArray:
    """Creates a water mask from a downloaded Natural Earth shapefile."""
    import cartopy.io.shapereader as shpreader
    import geopandas as gpd
    from rasterio.features import rasterize

    logging.info("Creating local water mask from Natural Earth.")
    try:
        shpfilename = shpreader.natural_earth(
            resolution='10m', category='physical', name='lakes'
        )
        lakes_gdf = gpd.read_file(shpfilename)

        # Reproject to match the target raster
        lakes_gdf = lakes_gdf.to_crs(target_crs)

        # Rasterize the geometries
        water_mask_np = rasterize(
            lakes_gdf.geometry,
            out_shape=target_shape,
            transform=target_transform,
            fill=0,
            default_value=1,
            dtype='uint8'
        )

        return xr.DataArray(water_mask_np, dims=('y', 'x'))
    except Exception as e:
        logging.error(f"Failed to create local water mask: {e}")
        # Return an empty mask on failure
        return xr.DataArray(np.zeros(target_shape, dtype='uint8'), dims=('y', 'x'))


def apply_masks(
    anomaly_zscore: xr.DataArray,
    config: Dict[str, Any],
    aoi: BaseGeometry,
    use_gee: bool
) -> xr.DataArray:
    """
    Applies all configured masks to the anomaly z-score DataArray.
    """
    logging.info("Applying masks to the anomaly z-score map.")
    resolution = config['sar']['target_resolution_m']
    masked_anomaly = anomaly_zscore.copy()

    if use_gee:
        if config['masks']['remove_permanent_water']:
            water_mask = create_water_mask(aoi, resolution)
            masked_anomaly = masked_anomaly.where(water_mask == 0)

        if config['masks']['remove_steep_slopes']:
            slope_mask = create_slope_mask(aoi, resolution, config['masks']['slope_threshold_degrees'])
            masked_anomaly = masked_anomaly.where(slope_mask == 0)

        if config['masks']['urban_mask_source'] == 'osm_and_ghsl': # simplified to just GHSL
            urban_mask = create_urban_mask(aoi, resolution)
            masked_anomaly = masked_anomaly.where(urban_mask == 0)
    else:
        # Local fallback implementations
        if config['masks']['remove_permanent_water']:
            water_mask = create_local_water_mask(
                aoi, resolution, anomaly_zscore.rio.crs, anomaly_zscore.rio.transform(), anomaly_zscore.shape
            )
            masked_anomaly = masked_anomaly.where(water_mask == 0)
        logging.warning("Local masking for slopes and urban areas is not implemented. Skipping.")

    logging.info("Successfully applied all masks.")
    return masked_anomaly
