"""Rebuild the Google My Maps overlay from the Tarnów GeoJSON inventory.

Run from the repo root: python3 tarnow-geojson-to-kml.py
"""
import json
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parent
STEM = ROOT / 'tarnow-historical-addresses'
NS = 'http://www.opengis.net/kml/2.2'
ET.register_namespace('', NS)
kml = ET.Element(f'{{{NS}}}kml')
document = ET.SubElement(kml, 'Document')
geojson = json.loads(STEM.with_suffix('.geojson').read_text(encoding='utf-8'))
ET.SubElement(document, 'name').text = geojson['name']
for feature in geojson['features']:
    geometry = feature['geometry']
    if geometry is None:
        continue
    if geometry['type'] != 'Point':
        raise ValueError(f"Expected a point for {feature['id']}")
    props = feature['properties']
    mark = ET.SubElement(document, 'Placemark')
    ET.SubElement(mark, 'name').text = props['title']
    ET.SubElement(mark, 'description').text = '\n'.join(filter(None, [
        props['location_meaning'], props['identified_place'],
        props['evidence_note_en'], props['evidence_note_he'],
    ]))
    fields = {
        'record_id': feature['id'], 'precision': props['precision'],
        'status': props['status'], 'years': props['years'],
        'source_ids': '; '.join(item['id'] for item in props['tree_sources']),
        'tree_sources': '; '.join(item['url'] for item in props['tree_sources']),
        'map_references': '; '.join(item['url'] for item in props['map_references']),
    }
    extended = ET.SubElement(mark, 'ExtendedData')
    for key, value in fields.items():
        ET.SubElement(ET.SubElement(extended, 'Data', name=key), 'value').text = value
    lon, lat = geometry['coordinates']
    ET.SubElement(ET.SubElement(mark, 'Point'), 'coordinates').text = f'{lon},{lat},0'
ET.indent(kml)
ET.ElementTree(kml).write(STEM.with_suffix('.kml'), encoding='utf-8', xml_declaration=True)
