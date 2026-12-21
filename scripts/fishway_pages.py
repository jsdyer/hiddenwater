"""Publish source-attributed CABD fishway records and regional directories."""
from collections import Counter, defaultdict
from html import escape
import json
from pathlib import Path
import re
from urllib.parse import urlsplit
import xml.etree.ElementTree as ET

BASE = 'https://coolcode.ca/hiddenwater/'
ATTRIBUTION = 'Canadian Wildlife Federation and contributors, Canadian Aquatic Barriers Database, CC BY-SA 4.0.'


def render(title, url, body, prefix, description):
    return f'''<!doctype html><html lang="en-CA"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{escape(title)} · Hidden Water</title>
<meta name="description" content="{escape(description)}"><link rel="canonical" href="{url}">
<link rel="stylesheet" href="{prefix}style.css"><script defer src="/assets/tool-metrics.js" referrerpolicy="no-referrer"></script>
</head><body data-tool-id="hiddenwater"><header class="topbar"><a href="https://coolcode.ca/">CoolCode.ca</a><nav>
<a href="{prefix}">Hidden Water</a><a href="{prefix}fishways/">Fishway directory</a></nav></header>
<main class="fishway-page"><h1>{escape(title)}</h1>{body}
<footer>No CoolCode account · No ads · <a href="/about/#our-commitments">How CoolCode works</a></footer></main></body></html>'''


def attribution(data):
    return (f'<p class="fishway-source">Retrieved {escape(data["retrieved"])}. Adapted from the '
            f'<a href="{escape(data["source"])}">{ATTRIBUTION}</a> '
            '<a href="https://creativecommons.org/licenses/by-sa/4.0/">Licence</a>.</p>')


def select_filter(key, title, values):
    options = ''.join(f'<option>{escape(value)}</option>' for value in sorted(set(values), key=str.casefold) if value)
    return (f'<div><label for="fishway-{key}">{title}</label><select id="fishway-{key}" name="{key}">'
            f'<option value="">All</option>{options}</select></div>')


def label_fishways(records):
    """Use one label in both directories, related links and the record heading."""
    counts = Counter(r['name'].casefold() for r in records)
    for r in records:
        r['label'] = r['name']
        if counts[r['name'].casefold()] > 1 or r['name'] == 'Unnamed fishway':
            water = r['river'] or (r['watershed'] + ' watershed' if r['watershed'] else '')
            if water and water.casefold() in r['name'].casefold():
                water = ''
            location = ', '.join(filter(None, (water, r['municipality'] or r['province_code'])))
            r['label'] += ' · ' + location

    # CABD can list two different designs at one dam. Only use a shortened
    # record ID if the reported place and design still leave ambiguity.
    counts = Counter(r['label'].casefold() for r in records)
    for r in records:
        if counts[r['label'].casefold()] > 1 and r['type'] and r['type'] != 'Unknown':
            r['label'] += ' · ' + r['type']
    counts = Counter(r['label'].casefold() for r in records)
    for r in records:
        if counts[r['label'].casefold()] > 1:
            r['label'] += ' · CABD ' + r['id'][:8]
    if len({r['label'].casefold() for r in records}) != len(records):
        raise ValueError('Fishway labels still overlap after adding CABD identifiers')


def related_fishways(record, watershed, namesakes):
    def links(title, others):
        if not others:
            return ''
        items = ''.join(f'<li><a href="../{r["id"]}/">{escape(r["label"])}</a></li>' for r in others)
        return f'<h2>{escape(title)}</h2><ul>{items}</ul>'

    # A matching structure name alone does not imply a shared river or dam.
    matches = [r for r in namesakes if r['id'] != record['id']]
    shown = {r['id'] for r in matches} | {record['id']}
    species = set(record['species'])

    def rank(r):
        same_river = bool(record['river']) and r['river'] == record['river']
        return (-int(same_river), -len(species.intersection(r['species'])), r['label'].casefold())

    others = sorted((r for r in watershed if r['id'] not in shown), key=rank)
    return (links('Other records with this structure name', matches)
            + links('More fishways in the ' + record['watershed'] + ' watershed', others[:3]))


def directory_page(records, data, region='', region_links=''):
    prefix = '../../../' if region else '../'
    title = f'Fishways in {region}' if region else 'Fishways across Canada'
    species = {name for row in records for name in row['species']}
    watershed_count = len({r['watershed'] for r in records if r['watershed']})
    documented = sum(bool(row['species']) for row in records)
    count = len(records)
    description = (f'Explore {count} fishway {"record" if count == 1 else "records"} '
                   f'{"in " + region if region else "across Canada"}. '
                   'Search by watershed, fishway design and species recorded using a structure.')
    body = f'<p class="lede">{escape(description)}</p>'
    if region_links:
        body += '<h2>Browse by province or territory</h2><ul class="fishway-regions">' + region_links + '</ul>'
    else:
        body += '<p><a href="../../">All provinces and territories in the directory</a></p>'
    body += (f'<p>{watershed_count} named {"watershed" if watershed_count == 1 else "watersheds"} in these records. '
             f'The source lists species using the structure in {documented} of {count} records. '
             'A blank species field means the source supplied no list. Coverage varies by watershed.</p>')
    rows = []
    for r in records:
        href = prefix + 'fishways/' + r['id'] + '/'
        row = (f'<tr data-id="{r["id"]}" data-region="{escape(r["province_code"])}" '
               f'data-name="{escape(r["name"])}" data-municipality="{escape(r["municipality"])}" data-river="{escape(r["river"])}" '
               f'data-species="{escape(json.dumps(r["species"], ensure_ascii=False))}">'
               f'<th scope="row"><a href="{href}">{escape(r["label"])}</a></th>'
               f'<td>{escape(r["province"])}</td><td>{escape(r["watershed"])}</td><td>{escape(r["type"])}</td></tr>')
        rows.append(row)
    body += f'''<form class="fishway-filters" hidden><label>Find a name, river or place<input type="search" name="q"></label>
{select_filter('watershed', 'Watershed', (r['watershed'] for r in records))}
{select_filter('design', 'Fishway design', (r['type'] for r in records))}
{select_filter('species', 'Species recorded using the fishway', species)}
<div class="actions"><button type="button" id="fishway-clear">Clear filters</button><button type="button" id="fishway-export">Download matching CSV</button></div>
</form><p role="status" id="fishway-status"></p>
<div class="fishway-scroll" tabindex="0" role="region" aria-label="Fishway records"><table id="fishway-results"><caption>Fishway records</caption>
<thead><tr><th scope="col">Structure</th><th scope="col">Province or territory</th><th scope="col">Watershed</th><th scope="col">Design</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table></div>{attribution(data)}
<p><a href="{prefix}data/fishways.json">Download the Canadian fishway snapshot (JSON)</a></p>
<script type="module" src="{prefix}fishways.mjs"></script>'''
    path = 'fishways/' + (f'regions/{records[0]["province_code"].lower()}/' if region else '')
    return render(title, BASE + path, body, prefix, description)


def build_fishways(root, stage):
    data = json.loads((Path(root) / 'web/data/fishways.json').read_text(encoding='utf-8'))
    directory = Path(stage) / 'fishways'
    directory.mkdir()
    records = sorted(data['records'], key=lambda x: (x['name'].casefold(), x['id']))
    label_fishways(records)
    watersheds = defaultdict(list)
    namesakes = defaultdict(list)
    for record in records:
        if record['watershed']:
            watersheds[record['watershed']].append(record)
        if record['name'] != 'Unnamed fishway':
            namesakes[record['name'].casefold()].append(record)
    routes = [BASE, BASE + 'fishways/', BASE + 'toronto-waterfront/']
    regions = defaultdict(list)
    for record in records:
        identifier = record['id']
        if not re.fullmatch(r'[a-fA-F0-9-]+', identifier) or not re.fullmatch(r'[A-Z]{2}', record['province_code']):
            raise ValueError('Invalid fishway identifier or province code')
        region = record['province_code'].lower()
        regions[region].append(record)
        folder = directory / identifier
        folder.mkdir()
        source = record['url'] if urlsplit(record['url']).hostname == 'cabd-web.azurewebsites.net' and urlsplit(record['url']).scheme == 'https' else data['source']
        fields = [('Province or territory', record['province']), ('Municipality', record['municipality']), ('Watershed', record['watershed']), ('River', record['river']), ('Fishway type', record['type']), ('Year constructed', record['constructed']), ('Coordinates', ', '.join(filter(None, [record['latitude'], record['longitude']])))]
        facts = ''.join(f'<dt>{escape(label)}</dt><dd>{escape(str(value))}</dd>' for label, value in fields if value)
        species = ''.join(f'<li>{escape(name)}</li>' for name in record['species'])
        species_section = '<h2>Species recorded using this fishway</h2>'
        species_section += f'<ul>{species}</ul>' if species else '<p>The source provides no species list for this structure.</p>'
        field_sources = f'https://cabd-web.azurewebsites.net/cabd-api/features/datasources/{identifier}?fields=all'
        related = related_fishways(record, watersheds.get(record['watershed'], ()),
                                   namesakes.get(record['name'].casefold(), ()))
        body = f'''<p><a href="../regions/{region}/">Fishways in {escape(record['province'])}</a></p>
<dl class="fishway-facts">{facts}</dl>{species_section}{related}{attribution(data)}
<p><a href="{escape(source)}">Original fishway record</a> · <a href="{escape(field_sources)}">Field-level sources</a>
 · <a href="https://coolcode.ca/salmonlines/">Explore Salmon Lines</a></p>'''
        url = f'{BASE}fishways/{identifier}/'
        subject = record['label'] if record['label'] != record['name'] else f'{record["name"]} in {record["province"]}'
        description = f'{subject}. View the recorded fishway design, watershed, species information and original CABD record.'
        (folder / 'index.html').write_text(render(record['label'], url, body, '../../', description), encoding='utf-8')
        if record['name'] != 'Unnamed fishway':
            routes.append(url)
    links = []
    for code, group in sorted(regions.items(), key=lambda item: item[1][0]['province']):
        name = group[0]['province']
        path = f'regions/{code}/'
        folder = directory / path
        folder.mkdir(parents=True)
        (folder / 'index.html').write_text(directory_page(group, data, name), encoding='utf-8')
        routes.append(BASE + 'fishways/' + path)
        links.append(f'<li><a href="{path}">{escape(name)}</a> ({len(group)})</li>')
    (directory / 'index.html').write_text(directory_page(records, data, region_links=''.join(links)), encoding='utf-8')
    sitemap = ET.Element('urlset', xmlns='http://www.sitemaps.org/schemas/sitemap/0.9')
    for url in routes:
        ET.SubElement(ET.SubElement(sitemap, 'url'), 'loc').text = url
    ET.ElementTree(sitemap).write(Path(stage) / 'sitemap.xml', encoding='utf-8', xml_declaration=True)
