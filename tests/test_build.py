import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from build import ROOT, build, metadata
from fishway_pages import label_fishways, related_fishways


class BuildTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        shutil.copytree(ROOT / "web", self.root / "web")
        shutil.copyfile(ROOT / "tool.json", self.root / "tool.json")

    def edit(self, **changes):
        tool = json.loads((self.root / "tool.json").read_text())
        tool.update(changes)
        (self.root / "tool.json").write_text(json.dumps(tool))

    def test_build_is_scoped_to_web_and_escapes_metadata(self):
        (self.root / "private.txt").write_text("must not publish")
        self.edit(title='<img src=x onerror="bad()">')
        build(self.root)
        page = (self.root / "dist/index.html").read_text()
        self.assertIn('&lt;img', page)
        self.assertNotIn('<img', page)
        self.assertNotIn('{{', page)
        self.assertIn('href="./style.css"', page)
        self.assertFalse((self.root / "dist/private.txt").exists())
        self.assertTrue((self.root / "dist/.nojekyll").exists())
        self.assertTrue((self.root / 'dist/data/water.json').is_file())
        self.assertFalse((self.root / 'dist/data/water.json.gz').exists())

    def test_fishway_labels_and_related_records(self):
        base = dict(name='Unnamed fishway', type='Unknown', municipality='Town <A>',
                    river='', watershed='Blue', province_code='NS', species=[])
        rows = [dict(base, id='12345100-01'), dict(base, id='12345200-01'),
                dict(base, id='a1', name='East River Dam', river='East River', type='Denil'),
                dict(base, id='a2', name='East River Dam', river='East River', type='Pool and weir'),
                dict(base, id='a3', name='Only dam', river='East River')]
        label_fishways(rows)
        self.assertEqual(len(set(r['label'] for r in rows)), len(rows))
        self.assertIn('Blue watershed, Town <A> · CABD 12345100', rows[0]['label'])
        self.assertEqual(rows[2]['label'], 'East River Dam · Town <A> · Denil')
        self.assertEqual(rows[4]['label'], rows[4]['name'])
        links = related_fishways(rows[2], rows, rows[2:4])
        self.assertNotIn('href="../a1/"', links)
        self.assertEqual(links.count('href="../a2/"'), 1)
        self.assertIn('Town &lt;A&gt;', links)
        self.assertLess(links.index('Only dam'), links.index('Unnamed fishway'))
        self.assertEqual(related_fishways(rows[0], [], []), '')

    def test_url_matches_tool_id(self):
        self.edit(url="/different/")
        with self.assertRaises(ValueError): metadata(self.root)

    def test_browser_access_is_explicit(self):
        self.edit(access="install")
        with self.assertRaisesRegex(ValueError, "immediately usable"):
            metadata(self.root)

    def test_failed_build_keeps_existing_output(self):
        build(self.root)
        existing = (self.root / "dist/index.html").read_bytes()
        self.edit(source="javascript:bad()")
        with self.assertRaises(ValueError): build(self.root)
        self.assertEqual((self.root / "dist/index.html").read_bytes(), existing)


if __name__ == "__main__": unittest.main()
