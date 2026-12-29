"""Independent checks of Exemplar-001 ROI geometry in the original label frame."""
import csv
import json
from pathlib import Path
import sys
import unittest
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import demo_rois as demo

DATA = demo.DEMO
# Counts in this order are total, CD45+, ECAD+ and both, at raw cutoffs >= 1500.
EXPECTED = {
    'CD45-rich field': (406, 306, 97, 43),
    'ECAD-rich field': (221, 7, 193, 4),
    'Mixed interface': (451, 212, 253, 76),
    'Southern ring': (513, 228, 228, 56)
}


def cells():
    with (DATA / 'quantification.csv').open(encoding='utf-8-sig', newline='') as f:
        return {int(row['CellID']): (float(row['X_centroid']) + .5, float(row['Y_centroid']) + .5,
                                     float(row['CD45']) >= 1500, float(row['ECAD']) >= 1500)
                for row in csv.DictReader(f)}


def winding(ring, x, y):
    turns = 0
    for a, b in zip(ring, ring[1:] + ring[:1]):
        side = (b[0]-a[0]) * (y-a[1]) - (b[1]-a[1]) * (x-a[0])
        if a[1] <= y < b[1] and side > 0:
            turns += 1
        if b[1] <= y < a[1] and side < 0:
            turns -= 1
    return turns != 0


def contains(kind, rings, x, y):
    if kind == 'Polygon':
        return winding(rings[0], x, y) and not any(winding(ring, x, y) for ring in rings[1:])
    (a, b), (u, v) = rings[0]
    if kind == 'Rectangle':
        return a <= x <= u and b <= y <= v
    if kind == 'Oval':
        return ((2*x - u - a)/(u-a))**2 + ((2*y - v - b)/(v-b))**2 <= 1
    raise ValueError(kind)


def csv_regions():
    areas = {}
    with (DATA / 'Exemplar-001-rois.csv').open(encoding='utf8', newline='') as f:
        for row in csv.DictReader(f):
            name = row['name']
            _, rings = areas.setdefault(name, (row['shape'], []))
            if int(row['ring']) == len(rings):
                rings.append([])
            rings[-1].append((float(row['x']), float(row['y'])))
    return areas


def memberships():
    table = cells()
    return {name: {i for i, (x, y, *_) in table.items() if contains(kind, rings, x, y)}
            for name, (kind, rings) in csv_regions().items()}


class DemoRois(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.table = cells()
        cls.ids = memberships()

    def test_measured_contrasts_and_overlap(self):
        self.assertEqual(len(self.table), 10991)
        self.assertEqual(set(self.ids), set(EXPECTED))
        for name, members in self.ids.items():
            pairs = [self.table[i][2:] for i in members]
            self.assertEqual((len(pairs), sum(c for c, e in pairs), sum(e for c, e in pairs),
                              sum(c and e for c, e in pairs)), EXPECTED[name])
        self.assertEqual(len(set().union(*self.ids.values())), 1492)
        self.assertEqual(len(self.ids['CD45-rich field'] & self.ids['Mixed interface']), 99)
        _, rings = csv_regions()['Southern ring']
        self.assertEqual(sum(winding(rings[1], x, y) for x, y, *_ in self.table.values()), 107)

    def test_shared_formats(self):
        self.assertEqual((DATA / 'Exemplar-001-rois.csv').read_text(encoding='utf8'), demo.csv_text())
        doc = json.loads((DATA / 'Exemplar-001-rois.geojson').read_text(encoding='utf8'))
        self.assertEqual(doc, json.loads(demo.geojson_text()))
        self.assertEqual(len(doc['features']), 4)
        for feature in doc['features']:
            geometry = feature['geometry']
            self.assertEqual(geometry['type'], 'Polygon')
            for ring in geometry['coordinates']:
                self.assertEqual(ring[0], ring[-1])
            # Even readers that treat the oval as a 128-sided polygon
            # must recover the same set of cells on this particular tissue.
            members = {i for i, (x, y, *_) in self.table.items()
                       if contains('Polygon', geometry['coordinates'], x, y)}
            self.assertEqual(members, self.ids[feature['properties']['name']])

    def check_story(self, name, downsample):
        original = (DATA / name).read_bytes()
        annotated = demo.embed(original)
        start = original.index(b'{"mosaicSave":')
        end = original.index(b',"tiles":', start)
        self.assertEqual(annotated[:start], original[:start])
        self.assertEqual(annotated[end:], original[end:])
        settings = json.loads(annotated[start:end] + b'}')
        self.assertEqual(settings['mosaicSave']['room'], end - start)
        ex = settings['exhibit']
        self.assertEqual(ex['MosaicStart'], 1)
        self.assertEqual(ex['MosaicDownsample'], downsample)
        self.assertEqual(ex['Images'][0]['Height'], 785 if downsample == 4 else 3139)
        scale = ex['Images'][0]['Height'] * downsample
        wp = ex['Stories'][0]['Waypoints'][1]
        self.assertEqual(wp['MosaicMarkOrder'], ['box', 'ellipse', 'polygon', 'polygon'])
        names = []
        for kind, key in [('box', 'Overlays'), ('ellipse', 'MosaicEllipses'), ('polygon', 'MosaicPolygons')]:
            for idx, shape in enumerate(wp[key]):
                info = wp['MosaicRegionInfo'][kind][idx]
                names.append(info['name'])
                if kind == 'polygon':
                    typ, rings = 'Polygon', [shape] + info.get('holes', [])
                else:
                    x, y = shape['x'], shape['y']
                    if kind == 'box':
                        typ, corner = 'Rectangle', (x + shape['width'], y + shape['height'])
                    else:
                        typ, corner = 'Oval', (shape['u'], shape['v'])
                    rings = [[(x, y), corner]]
                members = {i for i, (x, y, *_) in self.table.items()
                           if contains(typ, rings, x / scale, y / scale)}
                self.assertEqual(members, self.ids[info['name']])
        self.assertEqual(names, list(EXPECTED))

    def test_preview_story(self):
        self.check_story('Exemplar-001-4x.html', 4)

    @unittest.skipUnless((DATA / 'Exemplar-001.html').exists(), 'Run tools/prepare_demo.py for the full story')
    def test_full_story(self):
        self.check_story('Exemplar-001.html', 1)

    def test_annotated_story_protects_user_edits(self):
        with TemporaryDirectory() as folder, patch.object(demo, 'DEMO', Path(folder)):
            name = 'Exemplar-001-4x.html'
            (demo.DEMO / name).write_bytes((DATA / name).read_bytes())
            path = demo.write_story()
            self.assertEqual(path, demo.write_story())
            path.write_bytes(b'edited')
            with self.assertRaises(ValueError):
                demo.write_story()
            self.assertEqual(path.read_bytes(), b'edited')


if __name__ == '__main__':
    unittest.main()
