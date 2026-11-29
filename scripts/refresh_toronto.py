#!/usr/bin/env python3
"""Convert two University of Toronto historical-hydrography KMZ layers to GeoJSON."""
from pathlib import Path
from io import BytesIO
import json
from urllib.request import Request, urlopen
from zipfile import ZipFile
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
NS = {'k':'http://www.opengis.net/kml/2.2'}
FILES = {1802: 83857, 1834: 83859}

def coordinates(text):
    points=[]
    for point in (text or '').split():
        xy=point.split(',')
        if len(xy)<2: continue
        longitude,latitude=float(xy[0]),float(xy[1])
        if not (-180<=longitude<=180 and -90<=latitude<=90): raise ValueError('Invalid coordinates')
        points.append([longitude,latitude])
    return points

def convert(year, raw):
    with ZipFile(BytesIO(raw)) as archive:
        root=ET.fromstring(archive.read('doc.kml'))
    features=[]
    for placemark in root.findall('.//k:Placemark',NS):
        label=placemark.findtext('k:name',default='',namespaces=NS)
        for line in placemark.findall('.//k:LineString',NS):
            coords=coordinates(line.findtext('k:coordinates',namespaces=NS))
            if len(coords)>=2:
                features.append({'type':'Feature','properties':{'year':year,'kind':'watercourse','source_name':label},'geometry':{'type':'LineString','coordinates':coords}})
        for polygon in placemark.findall('.//k:Polygon',NS):
            rings=[]
            for ring in polygon.findall('./k:outerBoundaryIs/k:LinearRing',NS)+polygon.findall('./k:innerBoundaryIs/k:LinearRing',NS):
                coords=coordinates(ring.findtext('k:coordinates',namespaces=NS))
                if len(coords)>=4: rings.append(coords)
            if rings:
                features.append({'type':'Feature','properties':{'year':year,'kind':'water or marsh','source_name':label},'geometry':{'type':'Polygon','coordinates':rings}})
    if len(features)<10: raise ValueError(f'Unexpectedly few features in {year}')
    return {'type':'FeatureCollection','name':f'Toronto historical hydrography {year}', 'source':'Marcel Fortin, University of Toronto Map & Data Library; DOI 10.5683/SP2/IYS0K9', 'license':'CC BY-SA 4.0', 'adaptation':'Converted from KMZ to GeoJSON', 'features':features}

def main():
    out=ROOT/'web/toronto-waterfront'
    for year,file_id in FILES.items():
        request=Request(f'https://borealisdata.ca/api/access/datafile/{file_id}',headers={'User-Agent':'CoolCode HiddenWater historical maps'})
        with urlopen(request,timeout=60) as response: raw=response.read()
        data=convert(year,raw)
        (out/f'{year}.geojson').write_text(json.dumps(data,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf-8')
        print(year,len(data['features']),'features')

if __name__=='__main__':main()
