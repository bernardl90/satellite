import geopandas as gpd
import pandas as pd
from fastkml import kml
from bs4 import BeautifulSoup
from shapely.geometry import LineString
import logging
import hashlib
from typing import Dict, Any, List

def _parse_html_description(description: str) -> Dict[str, Any]:
    """Parses the HTML table in the KML description field."""
    soup = BeautifulSoup(description, 'html.parser')
    attributes = {}
    table = soup.find('table')
    if not table:
        return attributes

    for row in table.find_all('tr'):
        cols = row.find_all('td')
        if len(cols) == 2:
            key = cols[0].text.strip()
            value = cols[1].text.strip()
            attributes[key] = value
    return attributes

def _generate_stable_id(geom: LineString, rda_id: Any, index: int) -> str:
    """Generates a stable ID for a pipe segment."""
    if pd.notna(rda_id) and rda_id != '':
        return f"{rda_id}_{index}"
    else:
        # If rda_id is missing, use a hash of the geometry
        geom_hash = hashlib.md5(geom.wkt.encode()).hexdigest()[:8]
        return f"geom_{geom_hash}_{index}"

def read_kml(kml_path: str) -> gpd.GeoDataFrame:
    """
    Reads a KML file, parses its contents, and returns a GeoDataFrame.

    Args:
        kml_path: Path to the KML file.

    Returns:
        A GeoDataFrame with the pipe network data.
    """
    logging.info(f"Reading KML file from: {kml_path}")

    with open(kml_path, 'rt', encoding="utf-8") as f:
        doc = f.read().encode('utf-8')

    k = kml.KML()
    k.from_string(doc)

    placemarks_data = []

    # KML structure can be nested. We need to find all placemarks.
    features = list(k.features())
    if not features:
        raise ValueError("No features found in the KML file.")

    for feature in features:
        if isinstance(feature, kml.Document):
            for doc_feature in feature.features():
                 if isinstance(doc_feature, kml.Folder):
                    for folder_feature in doc_feature.features():
                        if isinstance(folder_feature, kml.Placemark):
                            placemarks_data.append(folder_feature)
        elif isinstance(feature, kml.Folder):
            for folder_feature in feature.features():
                if isinstance(folder_feature, kml.Placemark):
                    placemarks_data.append(folder_feature)
        elif isinstance(feature, kml.Placemark):
            placemarks_data.append(feature)

    if not placemarks_data:
        raise ValueError("No Placemarks found in the KML file.")

    parsed_records = []
    for i, pm in enumerate(placemarks_data):
        if not hasattr(pm, 'geometry') or not isinstance(pm.geometry, LineString):
            continue

        attributes = _parse_html_description(pm.description)
        attributes['geometry'] = pm.geometry

        # Extract and normalize required attributes
        record = {
            'geometry': pm.geometry,
            'rda_id': attributes.get('rda_id'),
            'rda_anoimplantacao': pd.to_numeric(attributes.get('rda_anoimplantacao'), errors='coerce'),
            'rda_material': attributes.get('rda_material'),
            'rda_diametro': pd.to_numeric(attributes.get('rda_diametro'), errors='coerce'),
            'original_id': i
        }
        parsed_records.append(record)

    if not parsed_records:
        raise ValueError("No valid LineString placemarks found to process.")

    gdf = gpd.GeoDataFrame(parsed_records, crs="EPSG:4326")
    gdf['id_trecho'] = [_generate_stable_id(row.geometry, row.rda_id, row.original_id) for _, row in gdf.iterrows()]

    logging.info(f"Successfully parsed {len(gdf)} pipe segments from KML.")
    return gdf
