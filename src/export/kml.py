import simplekml
import geopandas as gpd
from typing import Dict, Any
import logging

def _create_style(kml: simplekml.Kml, color: str, width: int) -> simplekml.Style:
    """Creates a KML style."""
    style = simplekml.Style()
    style.linestyle.color = color
    style.linestyle.width = width
    return style

def export_to_kml(
    segments_gdf: gpd.GeoDataFrame,
    pois_gdf: gpd.GeoDataFrame,
    config: Dict[str, Any]
):
    """
    Exports the results to a KML file.

    Args:
        segments_gdf: GeoDataFrame of the classified pipe segments.
        pois_gdf: GeoDataFrame of the Points of Interest (POIs).
        config: The configuration dictionary.
    """
    output_path = config['data']['output_kml']
    logging.info(f"Exporting results to KML file: {output_path}")

    kml = simplekml.Kml(name="Resultados de Deteccao de Vazamentos")

    # Define styles for each risk class
    color_map = {
        "Baixo": "ff71cc2e", # AABBGGRR format
        "Médio": "ff0fc4f1",
        "Alto": "ff227ee6",
        "Muito Alto": "ff3c4ce7",
        "Dados Insuficientes": "ffcccccc"
    }

    # Export Segments
    for risk_class in color_map.keys():
        folder = kml.newfolder(name=f"Segmentos - {risk_class}")
        gdf_subset = segments_gdf[segments_gdf['risco_classe'] == risk_class]

        for _, row in gdf_subset.iterrows():
            ls = folder.newlinestring(name=row['id_trecho'])
            ls.coords = list(row.geometry.coords)
            ls.style.linestyle.color = color_map[risk_class]
            ls.style.linestyle.width = 4

            # Create a detailed HTML description
            desc = "<h3>Detalhes do Segmento</h3>"
            desc += f"<p><b>ID:</b> {row['id_trecho']}</p>"
            desc += f"<p><b>Classe de Risco:</b> {row['risco_classe']}</p>"
            desc += f"<p><b>Escore Final:</b> {row['score_final']:.3f}</p>"
            desc += f"<p><b>Idade:</b> {row['idade_anos']} anos</p>"
            desc += f"<p><b>Material:</b> {row['material_normalizado']}</p>"
            ls.description = desc

    # Export POIs
    poi_folder = kml.newfolder(name="Pontos de Interesse (POIs)")
    for _, row in pois_gdf.iterrows():
        pnt = poi_folder.newpoint(name=f"POI - {row['id_trecho']}", coords=[(row.geometry.x, row.geometry.y)])
        pnt.style.iconstyle.icon.href = 'http://maps.google.com/mapfiles/kml/shapes/water.png'

        # Add details to POI description
        desc = "<h3>Detalhes do Ponto de Interesse</h3>"
        desc += f"<p><b>Associado ao Segmento:</b> {row['id_trecho']}</p>"
        desc += f"<p><b>Escore:</b> {row['score_final']:.3f}</p>"
        pnt.description = desc

    kml.save(output_path)
    logging.info("KML export complete.")
