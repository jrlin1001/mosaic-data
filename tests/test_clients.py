"""Exercise the Python client over a real loopback bridge, without opening tabs."""
import csv
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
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
    def test_demo_modes_and_version(self):
        has_full = (DEMO / 'Exemplar-001.html').is_file()
        gate = dict(marker='CD45', threshold=1500)
        for flags, name, synthetic in (([], 'Exemplar-001-4x.html', False),
                                       (['--exemplar'], 'Exemplar-001.html', False),
                                       (['--low-res'], 'Exemplar-001-4x.html', False),
                                       (['--synthetic'], 'story.html', True)):
            with self.subTest(flags=flags), tempfile.TemporaryDirectory() as tmp:
                ready = Path(tmp) / 'ready.json'
                args = [sys.executable, ROOT / 'bridge.py', '--ready', ready, *flags]
                proc = subprocess.Popen(args)
                try:
                    deadline = time.monotonic() + 15
                    while not ready.exists() and proc.poll() is None and time.monotonic() < deadline:
                        time.sleep(0.05)
                    info = json.loads(ready.read_text(encoding='utf-8'))
                    if flags == ['--exemplar'] and not has_full:
                        self.assertIn('prepare_demo.py', info['error'])
                        self.assertEqual(proc.wait(timeout=5), 1)
                        continue
                    self.assertNotIn('error', info)
                    with Viewer.attach(info['url']) as v:
                        self.assertEqual(v._request('version'), {'apiVersion': 1, 'version': '0.5.0'})
                        self.assertEqual(v.state()['version'], '0.5.0')
                        cfg = v._request('config')
                        self.assertEqual(cfg['inputs']['story']['name'], name)
                        self.assertEqual(cfg.get('synthetic'), True if synthetic else None)
                        self.assertEqual(cfg.get('demoGate'), gate if name == 'Exemplar-001-4x.html' else None)
                        self.assertEqual(read(v, 'gates.js'), (ROOT / 'src/gates.js').read_bytes())
                        for source in ('full', 'low', 'synthetic'):
                            if source == 'full' and not has_full:
                                continue
                            demo = v._request(source + '/config')
                            self.assertEqual(demo.get('demoGate'), gate if source == 'low' else None)
                            if source != 'synthetic':
                                self.assertNotIn('synthetic', demo)
                                continue
                            self.assertIs(demo['synthetic'], True)
                            for role, file in [('story','story.html'), ('mask','cell.tif'),
                                               ('nuclei','nuclei.tif'), ('table','cells.csv')]:
                                self.assertEqual(demo['inputs'][role]['name'], file)
                                self.assertEqual(read(v, 'synthetic/' + role),
                                                 (DEMO / 'synthetic' / file).read_bytes())
                        v._request('close', {})
                    self.assertEqual(proc.wait(timeout=5), 0)
                finally:
                    if proc.poll() is None:
                        proc.kill()
                        proc.wait()

    def test_queued_gates_and_browser_report(self):
        base = DEMO / 'synthetic'
        with Viewer(base/'story.html', mask=base/'cell.tif', nuclei=base/'nuclei.tif',
                    table=base/'cells.csv', open_browser=False) as v:
            self.assertTrue(v._request('config')['synthetic'])
            v.command(ids=[7], channels=['DNA'])
            gates = [dict(marker='CD3', threshold=0.5), dict(marker='CD8', threshold=0)]
            rev = v.command(gates=gates, selectGate='CD3p', group='T cells',
                            linkGroup=True)['revision']
            self.assertEqual(v.get_selection(), [7])
            self.assertNotIn('selectGate', v.state())
            self.assertEqual(v._request('changes')['command'], dict(
                gates=gates, selectGate='CD3p', group='T cells', linkGroup=True))
            view = dict(ids=[1, 3], gates=gates, group='T cells', linkGroup=True)
            self.assertFalse(v._request('report', dict(seen=rev-1, view=view))['ok'])
            self.assertEqual(v.get_selection(), [7])
            v._request('report', dict(seen=rev, view=view, ready=True))
            self.assertEqual(v.get_selection(), [1, 3])
            self.assertEqual(v._request('changes')['command'], {})
            v.select_gate('CD3p=0')
            v.select([2])
            self.assertEqual(v._request('changes')['command'], {'ids': [2]})
            v.select_gate('CD3p=1')
            v.set_gates([])
            self.assertEqual(v._request('changes')['command'], {'gates': []})
            self.assertEqual(v.state()['gates'], [])
            self.assertEqual(v.get_selection(), [2])
            v.update_table([{'CellID': 2, 'CD3': 0}])
            rev = v.command(gates=gates, selectGate='Unknownp')['revision']
            v._request('report', dict(seen=rev, ready=True, error='Unknown marker',
                                      view=dict(ids=[2], gates=[], group='', linkGroup=False)))
            state = v.state()
            self.assertEqual(state['applied'], rev)
            self.assertEqual(state['error'], 'Unknown marker')
            self.assertEqual(state['ids'], [2])
            self.assertEqual(state['gates'], [])
            self.assertEqual(v._request('changes')['command'], {})

    def test_reject_invalid_gate_commands_atomically(self):
        with Viewer(DEMO/'Exemplar-001-4x.html', open_browser=False) as v:
            v.select([2, 5])
            v.set_gates([dict(marker='CD3', threshold=0.5)])
            state, pending = v.state(), v._request('changes')
            gate = dict(marker='CD3', threshold=0)
            for fields in [dict(group=' '), dict(group=1), dict(linkGroup=1),
                           dict(linkGroup='true'), dict(selectGate=''), dict(selectGate='p'),
                           dict(selectGate='CD3p=2'), dict(selectGate='CD3p', ids=[7]),
                           dict(gates=gate), dict(gates=[None]), dict(gates=[{}]),
                           dict(gates=[dict(gate, marker=' ')]), dict(gates=[dict(gate, threshold='0')]),
                           dict(gates=[dict(gate, threshold=True)]), dict(gates=[dict(gate, extra=0)]),
                           dict(gates=[gate, dict(gate, marker=' cd3 ')], ids=[7])]:
                with self.subTest(fields=fields), self.assertRaises(RuntimeError):
                    v.command(**fields)
            # Exercise nonfinite input at the HTTP boundary even if client JSON encoding rejects it.
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
            for value in ('NaN', 'Infinity', '-Infinity', '1e309'):
                body = '{"ids":[7],"gates":[{"marker":"CD3","threshold":' + value + '}]}'
                request = urllib.request.Request(v.url+'command', body.encode(),
                                                 {'Content-Type':'application/json'})
                with self.assertRaises(urllib.error.HTTPError) as error:
                    opener.open(request, timeout=5)
                self.assertEqual(error.exception.code, 400)
                error.exception.close()
            self.assertEqual(v.state(), state)
            self.assertEqual(v._request('changes'), pending)

    def test_real_files_and_cross_client(self):
        story = DEMO / 'Exemplar-001.html'
        if not story.is_file():
            story = DEMO / 'Exemplar-001-4x.html'
        with Viewer(story, mask=DEMO / 'cell.ome.tif',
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
            Viewer(DEMO / 'Exemplar-001-4x.html', bounds=[0, 0, 0, 8], open_browser=False)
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
                Viewer(DEMO / 'Exemplar-001-4x.html', mask=invalid, open_browser=False)


if __name__ == '__main__':
    unittest.main()
