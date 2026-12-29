"""Verify a full write, repeat saves and rejected writes on disposable copies only."""
import csv
from hashlib import sha256
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / 'demo'
STORY = DEMO / 'Exemplar-001-4x.html'
sys.path[:0] = [str(ROOT), str(ROOT / 'python')]
import bridge
from mosaicdata import Viewer

SOURCE = ('\ufeff"Name",CellID,CD3,CD8,CD8p\r\n'
          '"A,α",02,001.20000000000000001234,4,"1"\r\n'
          '\r\n'
          '"B ""null""\r\ncell",4294967295,NA,2,0\r\n'
          'C,15,1E+03,9,TRUE').encode()


class Writeback(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.path = self.folder / 'data α.csv'
        self.path.write_bytes(SOURCE)

    def request(self, **fields):
        payload = dict(revision=sha256(SOURCE).hexdigest(), ids=[15,4294967295,2], idColumn='CellID',
                       columns={'CD3p':[1,None,0], 'CD3pCD8p':[1,None,0]})
        return dict(payload, **fields)

    def test_preserve_text_add_then_replace(self):
        with Viewer(STORY, table=self.path, open_browser=False) as v:
            cfg = v._request('config')
            self.assertIs(cfg['writableCsv'], True)
            self.assertEqual(cfg['csvRevision'], self.request()['revision'])
            payload = self.request(text=SOURCE.decode())
            del payload['revision']
            composed = v._request('compose', payload)
            self.assertEqual(self.path.read_bytes(), SOURCE)
            result = v._request('writeback', self.request())
            first = self.path.read_bytes()
            self.assertEqual(composed, dict(ok=True, text=first.decode()))
            self.assertEqual(first,
                ('\ufeff"Name",CellID,CD3,CD8,CD8p,CD3p,CD3pCD8p\r\n'
                 '"A,α",02,001.20000000000000001234,4,"1",0,0\r\n'
                 '\r\n'
                 '"B ""null""\r\ncell",4294967295,NA,2,0,,\r\n'
                 'C,15,1E+03,9,TRUE,1,1').encode())
            self.assertTrue(result['ok'])
            self.assertEqual(result['rows'], 3)
            self.assertEqual((self.folder/result['backup']).read_bytes(), SOURCE)
            cfg = v._request('config')
            self.assertEqual(cfg['csvRevision'], sha256(first).hexdigest())
            self.assertEqual(result['revision'], cfg['csvRevision'])
            self.assertEqual(cfg['inputs']['table']['size'], len(first))
            with self.assertRaisesRegex(RuntimeError, 'revision'):
                v._request('writeback', self.request())
            updated = self.request(revision=result['revision'],
                columns={'CD3p':[1,None,1], 'CD8p':[1,0,1], 'CD3pCD8p':[1,None,1]})
            with self.assertRaisesRegex(RuntimeError, 'Confirm'):
                v._request('writeback', updated)
            self.assertEqual(self.path.read_bytes(), first)
            second = v._request('writeback', dict(updated, replace=list(updated['columns'])))
            self.assertNotEqual(result['backup'], second['backup'])
            self.assertEqual((self.folder/second['backup']).read_bytes(), first)
            self.assertEqual(self.path.read_bytes(),
                             first.replace(b',"1",0,0', b',1,1,1').replace(b',TRUE,', b',1,'))

    def test_compose_browser_table_only(self):
        payload = dict(text='ID_Key\tCD3\tCD3p\r2\tNA\t0\r1\t2.1000\t1', ids=[1,2],
                       idColumn='ID_Key', columns={'CD3p':[0,None]}, replace=['CD3p'])
        s = bridge.Session(dict(story=STORY))
        with patch('pathlib.Path.open', side_effect=AssertionError('Unexpected file access')):
            self.assertEqual(s.post('compose', payload),
                             dict(ok=True, text='ID_Key\tCD3\tCD3p\r2\tNA\t\r1\t2.1000\t0'))
            for change in [dict(text=None), dict(path='file.csv'), dict(revision='xyz'), dict(replace=[]),
                           dict(ids=[1,3]), dict(columns={'CD3p':[0,1]}), dict(idColumn='Wrong'),
                           dict(text='ID_Key\tCD3\tCD3p\r2\tNA\t0\r1\t2.1000\tsNaN')]:
                with self.subTest(change=change), self.assertRaises(ValueError):
                    s.post('compose', dict(payload, **change))
        self.assertEqual(s.state['revision'], 0)
        self.assertNotIn('csvRevision', s.settings)

    def test_concurrent_and_stale_sessions(self):
        config = dict(story=STORY, table=self.path)
        first = bridge.Session(config)
        second = bridge.Session(config)
        lock = self.path.with_name('.' + self.path.name + '.mosaic.lock')
        lock.touch()
        with self.assertRaisesRegex(ValueError, 'in progress'):
            first.post('writeback', self.request())
        self.assertEqual(self.path.read_bytes(), SOURCE)
        lock.unlink()
        first.post('writeback', self.request())
        saved = self.path.read_bytes()
        with self.assertRaisesRegex(ValueError, 'changed'):
            second.post('writeback', self.request())
        self.assertEqual(self.path.read_bytes(), saved)
        self.assertEqual(len(list(self.folder.glob('*.bak'))), 1)

    def test_pair_with_supplied_calls(self):
        s = bridge.Session(dict(story=STORY))
        payload = dict(text='ID,CD3,CD-3P,pERK,pERKp\n9,12,1,22,true\n7,1,0,NA,', ids=[7,9],
                       idColumn='ID', columns={'CD3ppERKp':[None,1]})
        self.assertEqual(s.post('compose', payload)['text'],
                         'ID,CD3,CD-3P,pERK,pERKp,CD3ppERKp\n9,12,1,22,true,1\n7,1,0,NA,,')
        with self.assertRaises(ValueError):
            s.post('compose', dict(payload, columns={'CD3ppERKp':[0,1]}))

    def test_append_singles_in_requested_order_and_replace_in_place(self):
        raw = 'CellID,CD3,CD3p,CD8,CD45,Area\n1,8,0,0,9,123\n2,0,1,6,7,456\n'
        expected = 'CellID,CD3,CD3p,CD8,CD45,Area,CD45p,CD8p\n1,8,1,0,9,123,1,0\n2,0,0,6,7,456,1,1\n'
        self.path.write_bytes(raw.encode())
        session = bridge.Session(dict(story=STORY, table=self.path))
        payload = dict(ids=[1,2], idColumn='CellID', replace=['CD3p'],
                       columns={'CD45p':[1,1], 'CD3p':[1,0], 'CD8p':[0,1]})
        self.assertEqual(session.post('compose', dict(payload, text=raw))['text'], expected)
        session.post('writeback', dict(payload, revision=sha256(raw.encode()).hexdigest()))
        self.assertEqual(self.path.read_bytes(), expected.encode())

    def test_invalid_request_preserves_original(self):
        with Viewer(STORY, table=self.path, open_browser=False) as v:
            rogue = self.folder / 'another.csv'
            for change in [
                dict(path=str(rogue)), dict(ids=[15,15,2]), dict(ids=[15,1,2]),
                dict(ids=[15,2],columns={'CD3p':[0,0]}), dict(ids=[True,4294967295,2]),
                dict(ids=[15,0,2]), dict(idColumn='CD3'), dict(columns={}),
                dict(columns={'CD3p':[0,1,0]}), dict(columns={'CD3p':[0,None]}),
                dict(columns={'CD3p':[0,None,2]}), dict(columns={'CD3p':[True,None,0]}),
                dict(columns={'CD3p':[0,None,'0']}), dict(columns={'CD3':[0,None,0]}),
                dict(columns={'NewMarkerp':[0,None,0]}), dict(columns={'CellIDp':[0,None,0]}),
                dict(columns={'CD3p':[1,None,0], 'CD3pCD8p':[0,None,0]}),
                dict(columns={'CD3p':[1,None,0], 'CD3pCD8p':[1,0,0]}),
                dict(columns={'CD8p':[1,0,1]}), dict(columns={'CD3pCD8p':[0,None,0]}),
            ]:
                with self.subTest(change=change), self.assertRaises(RuntimeError):
                    v._request('writeback', self.request(**change))
                self.assertEqual(self.path.read_bytes(), SOURCE)
            self.assertEqual(list(self.folder.iterdir()), [self.path])

    def test_block_mismatched_source(self):
        for text in ('CellID,CD3,CD3p\n1,1,250', 'CellID,CD3,CD-3p\n1,1,0',
                     'CellID,CD3,CD3p\n1,1,0\n1,9,0', 'CellID,CD3,CD3p\n1.00000000000001,1,0',
                     'CellID,CD3,CD3p\n1,1', 'CellID,CD3,CD3p\n1,"broken,1'):
            raw = text.encode()
            self.path.write_bytes(raw)
            s = bridge.Session(dict(story=STORY, table=self.path))
            req = self.request(revision=sha256(raw).hexdigest(), ids=[1], columns={'CD3p':[1]},
                               replace=[] if 'CD-3p' in text else ['CD3p'])
            with self.subTest(text=text), self.assertRaises((ValueError, csv.Error)):
                s.post('writeback', req)
            self.assertEqual(self.path.read_bytes(), raw)

    def test_custom_key_tsv_quoted_header(self):
        path = self.path.with_suffix('.tsv')
        path.write_bytes(b'LabelKey\t"CD\"""\n1\t0.8\n')
        with Viewer(STORY, table=path, id_column='LabelKey', open_browser=False) as v:
            v._request('writeback', self.request(revision=v._request('config')['csvRevision'],
                ids=[1], columns={'CD"p':[1]}, idColumn='LabelKey'))
            self.assertEqual(path.read_bytes(), b'LabelKey\t"CD"""\t"CD""p"\n1\t0.8\t1\n')

    def test_stale_source_or_session(self):
        with Viewer(STORY, table=self.path, open_browser=False) as v:
            self.path.write_bytes(SOURCE+b'\n')
            with self.assertRaisesRegex(RuntimeError, 'changed'):
                v._request('writeback', self.request())
            self.assertEqual(self.path.read_bytes(), SOURCE+b'\n')
            self.path.write_bytes(SOURCE)
            v.update_table([dict(CellID=1, CD3=8)])
            self.assertNotIn('writableCsv', v._request('config'))
            with self.assertRaisesRegex(RuntimeError, 'Save As'):
                v._request('writeback', self.request())
            self.assertEqual(self.path.read_bytes(), SOURCE)

    def test_block_ephemeral_and_original_demo(self):
        for table in [DEMO/'quantification.csv', DEMO/'synthetic/cells.csv', [dict(CellID=1, CD3=10)]]:
            with Viewer(STORY, table=table, open_browser=False) as v:
                self.assertNotIn('csvRevision', v._request('config'))
                with self.assertRaisesRegex(RuntimeError, 'Save As'):
                    v._request('writeback', self.request())

    def test_failed_atomic_replace_leaves_source_intact(self):
        s = bridge.Session(dict(story=STORY, table=self.path))
        with patch('writeback.os.replace', side_effect=PermissionError), self.assertRaisesRegex(ValueError, 'Save As'):
            s.post('writeback', self.request())
        self.assertEqual(self.path.read_bytes(), SOURCE)
        self.assertEqual(s.settings['csvRevision'], self.request()['revision'])
        self.assertEqual(next(self.folder.glob('*.bak')).read_bytes(), SOURCE)
        self.assertFalse(list(self.folder.glob('*.lock')))

    def test_real_exemplar_write_and_reopen(self):
        shutil.copyfile(DEMO/'quantification.csv', self.path)
        with self.path.open(encoding='utf-8-sig', newline='') as f:
            rows = list(csv.DictReader(f))
        values = {k+'p':[int(float(row[k]) >= 1500) for row in rows] for k in ('CD45','ECAD')}
        values['CD45pECADp'] = [a & b for a,b in zip(values['CD45p'], values['ECADp'])]
        with Viewer(STORY, table=self.path, open_browser=False) as v:
            result = v._request('writeback', self.request(revision=v._request('config')['csvRevision'],
                           ids=[int(row['CellID']) for row in rows], columns=values))
        self.assertEqual(result['rows'], 10991)
        self.assertEqual((self.folder/result['backup']).read_bytes(), (DEMO/'quantification.csv').read_bytes())
        with self.path.open(encoding='utf-8-sig', newline='') as f:
            saved = list(csv.DictReader(f))
        self.assertEqual([sum(int(r[k]) for r in saved) for k in values], [2198,5907,510])
        self.assertEqual(len(saved), len(rows))
        for i,row in enumerate(saved):
            for k,v in values.items():
                self.assertEqual(row.pop(k), str(v[i]))
            self.assertEqual(row, rows[i])

    def test_gate_command_shape(self):
        single = dict(marker='CD45', threshold=1500)
        rules = [single, dict(marker='CD3', threshold=7, scale='cycif', op='>', replace=True),
                 dict(pair=['CD45','CD3'], replace=True)]
        self.assertEqual(bridge.check_gates(rules), rules)
        for bad in [dict(single, op='<'), dict(single, scale='other'), dict(single, replace=1),
                    dict(single, scale='cycif', op='>='), dict(single, scale='cycif', threshold=900),
                    dict(pair=['CD3','CD3']), dict(pair=['CD3','cd-3']),
                    dict(pair=['A']), dict(pair=['A','B'],threshold=1)]:
            with self.subTest(rule=bad), self.assertRaises(ValueError):
                bridge.check_gates([bad])


if __name__ == '__main__':
    unittest.main()
