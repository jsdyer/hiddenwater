"""Publish a source-attributed directory of CABD fishway records."""
from html import escape
import json
from pathlib import Path
from urllib.parse import urlsplit
import xml.etree.ElementTree as ET

BASE = 'https://coolcode.ca/hiddenwater/'
ATTRIBUTION = 'Canadian Wildlife Federation and contributors, Canadian Aquatic Barriers Database, CC BY-SA 4.0.'


def render(title, url, body, prefix):
    return f'''<!doctype html><html lang="en-CA"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{escape(title)} · Hidden Water</title><meta name="description" content="{escape(title, quote=True)} in the Canadian Aquatic Barriers Database."><link rel="canonical" href="{url}"><link rel="stylesheet" href="{prefix}style.css"><script defer src="/assets/tool-metrics.js" referrerpolicy="no-referrer"></script></head><body data-tool-id="hiddenwater"><header class="topbar"><a href="https://coolcode.ca/">CoolCode.ca</a><nav><a href="{prefix}">Hidden Water</a><a href="{prefix}fishways/">Fishway directory</a></nav></header><main><section class="about"><h1>{escape(title)}</h1>{body}<p>No CoolCode account · No ads · <a href="/about/#our-commitments">How CoolCode works</a></p></section></main></body></html>'''


def build_fishways(root, stage):
    data = json.loads((Path(root) / 'web/data/fishways.json').read_text(encoding='utf-8'))
    directory = Path(stage) / 'fishways'
    directory.mkdir()
    routes, links = [], []
    for record in sorted(data['records'], key=lambda x: (x['name'], x['id'])):
        identifier = record['id']
        if not identifier or any(c not in '0123456789abcdef-' for c in identifier.lower()):
            raise ValueError('Invalid fishway identifier')
        folder = directory / identifier
        folder.mkdir()
        source = record['url'] if urlsplit(record['url']).hostname == 'cabd-web.azurewebsites.net' and urlsplit(record['url']).scheme == 'https' else data['source']
        fields = [('Province or territory', record['province']), ('Municipality', record['municipality']), ('Watershed', record['watershed']), ('River', record['river']), ('Fishway type', record['type']), ('Year constructed', record['constructed']), ('Coordinates', ', '.join(filter(None, [record['latitude'], record['longitude']]))) ]
        facts = ''.join(f'<dt>{escape(label)}</dt><dd>{escape(str(value))}</dd>' for label, value in fields if value)
        field_sources = f'https://cabd-web.azurewebsites.net/cabd-api/features/datasources/{identifier}?fields=all'
        body = f'''<dl>{facts}</dl><p>Province, location and other characteristics follow the source record. Details may be incomplete or contain errors; consult the original data. Retrieved {escape(data['retrieved'])}.</p><p>{ATTRIBUTION} <a href="https://creativecommons.org/licenses/by-sa/4.0/">Licence</a>.</p><p><a href="{escape(source, quote=True)}">Original fishway record</a> · <a href="{escape(field_sources, quote=True)}">Field-level sources</a> · <a href="../">Search fishways</a> · <a href="https://coolcode.ca/salmonlines/">Explore Salmon Lines</a></p>'''
        url = f'{BASE}fishways/{identifier}/'
        (folder / 'index.html').write_text(render(record['name'], url, body, '../../'), encoding='utf-8')
        if record['name'] != 'Unnamed fishway':
            routes.append(url)
        links.append(f'<li><a href="./{identifier}/">{escape(record["name"])}</a> · {escape(record["province"])}</li>')
    body = f'''<p>Search {len(data['records'])} fishways recorded by the Canadian Aquatic Barriers Database. Entries describe the source's reported structures and may be incomplete.</p><p>Retrieved {escape(data['retrieved'])}. {ATTRIBUTION} <a href="https://creativecommons.org/licenses/by-sa/4.0/">Licence</a>.</p><label for="fishway-query">Name, river, watershed or province <input id="fishway-query" type="search" value="Annapolis"></label><p id="fishway-status" role="status">Loading the directory…</p><ul id="fishway-results"></ul><h2>Browse all records</h2><ul>{''.join(links)}</ul><p><a href="../data/fishways.json">Download this adapted data</a> · <a href="{escape(data['source'], quote=True)}">About the database</a></p><script type="module" src="../fishways.mjs"></script>'''
    (directory / 'index.html').write_text(render('Fishways across Canada', BASE + 'fishways/', body, '../'), encoding='utf-8')
    sitemap = ET.Element('urlset', xmlns='http://www.sitemaps.org/schemas/sitemap/0.9')
    for url in [BASE, BASE + 'fishways/', BASE + 'toronto-waterfront/'] + routes:
        ET.SubElement(ET.SubElement(sitemap, 'url'), 'loc').text = url
    ET.ElementTree(sitemap).write(Path(stage) / 'sitemap.xml', encoding='utf-8', xml_declaration=True)
