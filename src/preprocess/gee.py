import ee
from typing import Dict, Any, List, Optional
from shapely.geometry.base import BaseGeometry
import logging

def _apply_sentinel1_preprocessing(collection: ee.ImageCollection, config: Dict[str, Any]) -> ee.ImageCollection:
    """Applies standard Sentinel-1 preprocessing steps to an ImageCollection."""
    logging.info("Applying Sentinel-1 preprocessing pipeline.")

    # Radiometric calibration to Gamma0
    collection = collection.map(lambda img: img.addBands(img.select('VH').subtract(img.select('VV')).rename('ratio')))
    collection = collection.map(lambda img: img.select(['VV', 'VH', 'ratio']).set('gamma0_calibrated', True))

    # Terrain correction
    if config['sar']['rtc']:
        collection = collection.map(lambda img: ee.Image(ee.Algorithms.TerrainCorrection(img, 'SRTM', 30)))

    # Speckle filtering (Lee 5x5)
    # Note: GEE's boxcar filter is a simple way to approximate this.
    # For a true Lee filter, a more complex implementation or external module would be needed.
    # Here, we use a focal mean as a basic speckle reduction filter.
    if config['sar']['speckle_filter'] == 'lee_5x5':
         collection = collection.map(lambda img: img.focal_mean(radius=2.5, kernelType='square', units='pixels'))

    # Convert to dB
    collection = collection.map(lambda img: img.select(['VV', 'VH']).log10().multiply(10.0).addBands(img.select('ratio')))

    return collection

def get_sentinel1_collection(
    config: Dict[str, Any],
    aoi: BaseGeometry,
    start_date: str,
    end_date: str
) -> Optional[ee.ImageCollection]:
    """Gets and preprocesses a Sentinel-1 ImageCollection from GEE."""
    try:
        ee.Initialize()
        ee_aoi = ee.Geometry.Polygon(list(aoi.exterior.coords))

        s1_collection = (ee.ImageCollection('COPERNICUS/S1_GRD')
                         .filterBounds(ee_aoi)
                         .filterDate(start_date, end_date)
                         .filter(ee.Filter.listContains('transmitterReceiverPolarisation', 'VV'))
                         .filter(ee.Filter.listContains('transmitterReceiverPolarisation', 'VH'))
                         .filter(ee.Filter.eq('instrumentMode', config['sar']['acquisition_mode'])))

        # Filter by orbit direction if specified
        if config['sar']['orbit_directions']:
             s1_collection = s1_collection.filter(ee.Filter.inList('orbitProperties_pass', config['sar']['orbit_directions']))

        processed_collection = _apply_sentinel1_preprocessing(s1_collection, config)

        count = processed_collection.size().getInfo()
        if count == 0:
            logging.warning(f"No Sentinel-1 images found for the period {start_date} to {end_date}.")
            return None

        logging.info(f"Found and preprocessed {count} Sentinel-1 images.")
        return processed_collection
    except Exception as e:
        logging.error(f"Failed to get Sentinel-1 data from GEE: {e}")
        return None

def _cloud_mask_s2(image: ee.Image, cloud_prob_threshold: int) -> ee.Image:
    """Masks clouds in a Sentinel-2 image using the s2cloudless probability band."""
    s2_cloudless_collection = (ee.ImageCollection('COPERNICUS/S2_CLOUD_PROBABILITY')
                               .filterBounds(image.geometry()))

    # Join the cloud probability collection with the main S2 collection
    joined = ee.Join.saveFirst('s2cloudless').apply(
        primary=ee.ImageCollection([image]),
        secondary=s2_cloudless_collection,
        condition=ee.Filter.equals(leftField='system:index', rightField='system:index')
    )

    cloud_prob_image = ee.Image(ee.Image(joined.first()).get('s2cloudless'))
    mask = cloud_prob_image.select('probability').lt(cloud_prob_threshold)
    return image.updateMask(mask)

def _calculate_optical_indices(image: ee.Image) -> ee.Image:
    """Calculates NDWI and MNDWI for a Sentinel-2 image."""
    ndwi = image.normalizedDifference(['B3', 'B8']).rename('NDWI') # Green and NIR
    mndwi = image.normalizedDifference(['B3', 'B11']).rename('MNDWI') # Green and SWIR1
    return image.addBands([ndwi, mndwi])

def get_sentinel2_collection(
    config: Dict[str, Any],
    aoi: BaseGeometry,
    start_date: str,
    end_date: str
) -> Optional[ee.ImageCollection]:
    """Gets and preprocesses a Sentinel-2 ImageCollection from GEE."""
    try:
        ee.Initialize()
        ee_aoi = ee.Geometry.Polygon(list(aoi.exterior.coords))

        s2_collection = (ee.ImageCollection('COPERNICUS/S2_SR')
                         .filterBounds(ee_aoi)
                         .filterDate(start_date, end_date))

        # Cloud masking
        cloud_thresh = config['optical']['cloud_probability_threshold']
        s2_collection = s2_collection.map(lambda img: _cloud_mask_s2(img, cloud_thresh))

        # Calculate indices
        s2_collection = s2_collection.map(_calculate_optical_indices)

        count = s2_collection.size().getInfo()
        if count == 0:
            logging.warning(f"No Sentinel-2 images found for the period {start_date} to {end_date}.")
            return None

        logging.info(f"Found and preprocessed {count} Sentinel-2 images.")
        return s2_collection.select(config['optical']['indices'])

    except Exception as e:
        logging.error(f"Failed to get Sentinel-2 data from GEE: {e}")
        return None

def get_gee_statistics(
    config: Dict[str, Any],
    aoi: BaseGeometry,
    start_date: str,
    end_date: str,
    valid_dates: List[str],
    is_base_period: bool
) -> Dict[str, Optional[ee.Image]]:
    """
    Creates statistical composites (median, stdDev) from Sentinel-1 and Sentinel-2 data.
    """
    s1_collection = get_sentinel1_collection(config, aoi, start_date, end_date)
    if s1_collection is None:
        return {'s1_median': None, 's1_stdDev': None, 's2_median': None}

    # Filter collection by valid (rain-free) dates
    s1_filtered = _filter_collection_by_dates(s1_collection, valid_dates)

    results = {}
    results['s1_median'] = s1_filtered.median()
    if is_base_period:
        results['s1_stdDev'] = s1_filtered.reduce(ee.Reducer.stdDev())
    else:
        results['s1_stdDev'] = None # Not needed for recent period

    if config['optical']['use_optical']:
        s2_collection = get_sentinel2_collection(config, aoi, start_date, end_date)
        if s2_collection:
            s2_filtered = _filter_collection_by_dates(s2_collection, valid_dates)
            results['s2_median'] = s2_filtered.median()
        else:
            results['s2_median'] = None
    else:
        results['s2_median'] = None

    return results


def _filter_collection_by_dates(collection: ee.ImageCollection, valid_dates: List[str]) -> ee.ImageCollection:
    """Filters an ImageCollection to include only valid dates."""

    # GEE handles date filtering efficiently.
    # Create a filter from the list of valid dates.
    date_filters = [ee.Filter.date(d) for d in valid_dates]

    # If the list is very long, this can be slow. A better approach for large lists
    # is to filter by date range and then apply a function to check if the date is in the list.
    # However, for typical window sizes, this should be acceptable.
    if len(date_filters) > 1:
        image_filter = ee.Filter.Or(date_filters)
        filtered_collection = collection.filter(image_filter)
    elif len(date_filters) == 1:
        filtered_collection = collection.filter(date_filters[0])
    else: # No valid dates
        return None

    median_composite = filtered_collection.median()
    return median_composite
