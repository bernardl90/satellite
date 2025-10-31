import pytest
from src.ingest.kml import _parse_html_description
from bs4 import BeautifulSoup

def test_parse_html_description():
    """
    Tests the parsing of the HTML description from a KML placemark.
    """
    html_desc = """
    <html xmlns:fo="http://www.w3.org/1999/XSL/Format" xmlns:msxsl="urn:schemas-microsoft-com:xslt">
    <head>
    <META http-equiv="Content-Type" content="text/html">
    </head>
    <body style="margin:0px 0px 0px 0px;overflow:auto;background:#FFFFFF;">
    <table style="font-family:Arial,Verdana,Times;font-size:12px;text-align:left;width:100%;border-collapse:collapse;padding:3px 3px 3px 3px">
    <tr style="text-align:center;font-weight:bold;background:#9CBCE2">
    <td>RDA_GRCTN</td>
    </tr>
    <tr>
    <td>
    <table style="font-family:Arial,Verdana,Times;font-size:12px;text-align:left;width:100%;border-spacing:0px; padding:3px 3px 3px 3px">
    <tr bgcolor="#D4E4F3">
    <td>rda_id</td>
    <td>12345</td>
    </tr>
    <tr bgcolor="#FFFFFF">
    <td>rda_anoimplantacao</td>
    <td>2005</td>
    </tr>
    <tr bgcolor="#D4E4F3">
    <td>rda_material</td>
    <td>PVC</td>
    </tr>
    </table>
    </td>
    </tr>
    </table>
    </body>
    </html>
    """

    attributes = _parse_html_description(html_desc)

    assert attributes['rda_id'] == '12345'
    assert attributes['rda_anoimplantacao'] == '2005'
    assert attributes['rda_material'] == 'PVC'
