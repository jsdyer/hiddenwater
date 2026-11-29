import io,json,sys,unittest,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from refresh_toronto import convert

class HistoricalWaterTests(unittest.TestCase):
    def test_converted_layers_are_real_geography_and_identify_source(self):
        for year in (1802,1834):
            layer=json.loads((ROOT/f'web/toronto-waterfront/{year}.geojson').read_text())
            self.assertEqual(layer['type'],'FeatureCollection')
            self.assertGreaterEqual(len(layer['features']),30)
            self.assertIn('Fortin',layer['source'])
            line=next(x for x in layer['features'] if x['geometry']['type']=='LineString')
            lon,lat=line['geometry']['coordinates'][0]
            self.assertTrue(-80<lon<-79 and 43<lat<44)
    def test_incomplete_layer_fails_before_replacing_data(self):
        archive=io.BytesIO()
        with zipfile.ZipFile(archive,'w') as z:z.writestr('doc.kml','<kml xmlns="http://www.opengis.net/kml/2.2"><Document/></kml>')
        with self.assertRaisesRegex(ValueError,'Unexpectedly few'):convert(1802,archive.getvalue())
