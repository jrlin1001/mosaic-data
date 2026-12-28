"""Exercise the Python client over a real loopback bridge, without opening tabs."""
import csv
import io
from pathlib import Path
import sys
import tempfile
import unittest
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / 'demo'
sys.path.insert(0, str(ROOT / 'python'))
from mosaicdata import Viewer


def read(v, suffix):
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(v.url + suffix, timeout=10) as res:
        return res.read()


class Clients(unittest.TestCase):
    def test_real_files_and_cross_client(self):
        with Viewer(DEMO / 'Exemplar-001.html', mask=DEMO / 'cell.ome.tif',
                    nuclei=DEMO / 'nuclei.ome.tif', table=DEMO / 'quantification.csv',
                    color_by='CD45', id_column='CellID', open_browser=False) as owner:
            self.assertEqual(owner.state()['colorBy'], 'CD45')
            self.assertEqual(owner.get_selection(), [])
            with Viewer.attach(owner.url.rstrip('/')) as other:
                owner.select(13)
                self.assertEqual(other.get_selection(), [13])
                other.color_by('ECAD')
                self.assertEqual(owner.state()['colorBy'], 'ECAD')
                other.select([3, 9, 9, 4294967295])
                self.assertEqual(owner.get_selection(), [3, 9, 4294967295])
                owner.command(mask='nucleus', mode='both', opacity=0.45, channels='DNA_6',
                              viewport=[300, 200, 1000, 800], visible=True, imageOnly=False)
                self.assertEqual(other.state()['channels'], ['DNA_6'])
                revision = owner.zoom_to([3, 9])['revision']
                self.assertEqual(other.state()['revision'], revision)
            with self.assertRaises(RuntimeError):
                other.state()
            owner.select([])
            self.assertEqual(owner.get_selection(), [])
            owner.close()
            with self.assertRaises(RuntimeError):
                owner.state()

    def test_table_replacement_and_special_characters(self):
        rows = [dict(CellID=9, Type='CD45+, CD3+'), dict(CellID=42, Type='αβ')]
        with tempfile.TemporaryDirectory() as folder:
            story = Path(folder) / 'a & b – 測試.html'
            story.write_text('<html></html>', encoding='utf-8')
            with Viewer(story, table=rows, open_browser=False) as v:
                self.assertIn('αβ', read(v, 'file/table').decode())
                v.select(42)
                rows[1]['Type'] = 'CD8+ "T"'
                rev = v.update_table(rows)['revision']
                self.assertEqual(v.state()['tableRevision'], rev)
                self.assertEqual(v.get_selection(), [42])
                data = list(csv.DictReader(io.StringIO(read(v, 'updated').decode())))
                self.assertEqual(data[1]['Type'], 'CD8+ "T"')
            self.assertTrue(story.exists())

    def test_invalid_inputs(self):
        for url in ['https://example.org/', 'http://localhost:99/key/',
                    'http://127.0.0.1:8888/token/?bad=1']:
            with self.assertRaises(ValueError):
                Viewer.attach(url)
        with self.assertRaises(FileNotFoundError):
            Viewer(DEMO / 'does-not-exist.ome.tif', open_browser=False)
        with self.assertRaises(ValueError):
            Viewer(DEMO / 'Exemplar-001.html', bounds=[0, 0, 0, 8], open_browser=False)
        with Viewer(DEMO / 'Exemplar-001-4x.html', open_browser=False) as v:
            for bad_id in [0, -1, 1.1, 4294967296, True, '9']:
                with self.assertRaises(ValueError):
                    v.select(bad_id)
            with self.assertRaises(RuntimeError):
                v.command(opacity=1.5)

    def test_optional_matrix_and_dataframe(self):
        try:
            import numpy as np
            import pandas as pd
            import tifffile
        except ImportError:
            self.skipTest('Requires numpy, pandas and tifffile')
        values = np.array([[9, 0, 4294967295], [5, 65536, 1]], dtype=np.uint32)
        cells = pd.DataFrame({'CellID': [9, 4294967295], 'ECAD': [1.5, 7.5]})
        with Viewer(DEMO / 'Exemplar-001-4x.html', mask=values, nuclei=values,
                    bounds=[0, 0, 3, 2], table=cells, open_browser=False) as v:
            for role in ('mask', 'nuclei'):
                copied = tifffile.imread(io.BytesIO(read(v, 'file/' + role)))
                np.testing.assert_array_equal(copied, values)
            self.assertTrue(read(v, 'file/table').startswith(b'CellID,ECAD'))
            v.select(cells.CellID.to_numpy())
            self.assertEqual(v.get_selection(), [9, 4294967295])
            v.update_table(cells.assign(score=1))
            self.assertTrue(read(v, 'updated').startswith(b'CellID,ECAD,score'))
        for invalid in [[[1.5]], [[np.nan]], [[-1]], [[2**32]], []]:
            with self.assertRaises(ValueError):
                Viewer(DEMO / 'Exemplar-001.html', mask=invalid, open_browser=False)


if __name__ == '__main__':
    unittest.main()
