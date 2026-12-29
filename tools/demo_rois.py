"""Regenerate Exemplar-001 practice areas in full-resolution source pixels.

Run with no arguments for the CSV, GeoJSON and annotated 4× story. Add --full
to create a separate annotated native-resolution story. Base stories stay intact.
"""
import argparse
import csv
import io
import json
import math
from pathlib import Path
from uuid import UUID, uuid5

DEMO = Path(__file__).resolve().parents[1] / 'demo'
# The Viewer CSV uses two bounding corners for rectangles and ovals. Polygon
# rings are open here, in exterior-first order. The last area has an exclusion.
AREAS = [
    ('Rectangle', 'CD45-rich field', 'CD45 rich', '#ff758e', 'Marker fields',
     [[(1065, 1235), (1435, 1505)]]),
    ('Oval', 'ECAD-rich field', 'ECAD rich', '#47e7c0', 'Marker fields',
     [[(150, 1690), (550, 2010)]]),
    ('Polygon', 'Mixed interface', 'Mixed', '#ffcf59', 'Marker fields',
     [[(800, 1250), (1070, 1260), (1180, 1410), (1135, 1605), (935, 1695), (765, 1495)]]),
    ('Polygon', 'Southern ring', 'Exclusion', '#b6a1ff', 'Geometry',
     [[(985, 2100), (1300, 2030), (1480, 2210), (1430, 2490), (1125, 2590), (910, 2390)],
      [(1110, 2210), (1080, 2380), (1250, 2430), (1340, 2280), (1260, 2170)]])
]
WAYPOINT = 2  # All tissue. Viewer CSV uses 1-based waypoint numbers.
HEADER = 'roi_id,waypoint,shape,name,category,color,ring,vertex,x,y,layer,author,note,number,length_px,length_um,style'


def csv_text():
    out = io.StringIO()
    writer = csv.writer(out, lineterminator='\n')
    writer.writerow(HEADER.split(','))
    for key, (shape, name, category, color, layer, rings) in enumerate(AREAS, 1):
        for index, ring in enumerate(rings):
            for vertex, (x, y) in enumerate(ring):
                writer.writerow([key, WAYPOINT, shape, name, category, color, index,
                                 vertex, x, y, layer, '', '', '', '', '', ''])
    return out.getvalue()


def geojson_text():
    features = []
    for shape, name, category, color, layer, rings in AREAS:
        if shape == 'Rectangle':
            (x, y), (u, v) = rings[0]
            rings = [[(x, y), (u, y), (u, v), (x, v)]]
        elif shape == 'Oval':
            (x, y), (u, v) = rings[0]
            # Match the 128-point outline used by Mosaic Viewer's GeoJSON.
            angles = (math.tau * i / 128 for i in range(128))
            rings = [[(round((x + u + (u - x) * math.cos(a)) / 2, 8),
                       round((y + v + (v - y) * math.sin(a)) / 2, 8)) for a in angles]]
        features.append(dict(
            type='Feature',
            properties=dict(name=name, layer=layer, author='', category=category,
                            color=color, shape=shape, waypoint=WAYPOINT),
            geometry=dict(type='Polygon', coordinates=[ring + [ring[0]] for ring in rings])))
    return json.dumps(dict(type='FeatureCollection', features=features), separators=(',', ':')) + '\n'


def embed(data: bytes) -> bytes:
    """Create a sibling Mosaic story. Replace only the reserved settings bytes."""
    tag = b'<script id="payload" type="application/json">'
    start = data.index(tag) + len(tag)
    end = data.index(b',"tiles":', start)
    settings = json.loads(data[start:end].rstrip() + b'}')
    save, exhibit = settings['mosaicSave'], settings['exhibit']
    wp = exhibit['Stories'][0]['Waypoints'][WAYPOINT - 1]
    if (end - start != save['room'] or wp['Name'] != 'All tissue' or
            exhibit['MosaicRegion'] != dict(x=0, y=0, w=2511, h=3139) or
            any(wp.get(k) for k in ('MosaicPolygons', 'Overlays', 'MosaicEllipses', 'MosaicRegionInfo')) or
            exhibit.get('MosaicCategories')):
        raise ValueError('Use the original unannotated Exemplar-001 demo story.')
    # Viewer and Slideport normalize both axes by the stored, possibly padded
    # image height. The 4× story uses 785 × 4 = 3140, not 3139.
    scale = exhibit['Images'][0]['Height'] * exhibit['MosaicDownsample']
    exhibit['MosaicStart'] = WAYPOINT - 1
    exhibit['MosaicCategories'] = []
    wp.update(Overlays=[], MosaicEllipses=[], MosaicPolygons=[], MosaicMarkOrder=[],
              MosaicRegionInfo=dict(box=[], ellipse=[], polygon=[]))
    for shape, name, category, color, layer, rings in AREAS:
        exhibit['MosaicCategories'].append(dict(name=category, color=color))
        info = dict(name=name, category=category, layer=layer, author='')
        points, *holes = [[(x / scale, y / scale) for x, y in ring] for ring in rings]
        kind = {'Rectangle': 'box', 'Oval': 'ellipse', 'Polygon': 'polygon'}[shape]
        if kind == 'polygon':
            wp['MosaicPolygons'].append(points)
            if holes:
                info['holes'] = holes
        else:
            (x, y), (u, v) = points
            if kind == 'box':
                wp['Overlays'].append(dict(x=x, y=y, width=u-x, height=v-y))
            else:
                wp['MosaicEllipses'].append(dict(x=x, y=y, u=u, v=v))
        wp['MosaicRegionInfo'][kind].append(info)
        wp['MosaicMarkOrder'].append(kind)
    # Give annotated copies their own save identity and a repeatable revision.
    save['id'] = uuid5(UUID(hex=save['id']), 'Exemplar-001 practice ROIs').hex
    save['revision'] = uuid5(UUID(hex=save['revision']), csv_text()).hex
    header = json.dumps(settings, ensure_ascii=False, separators=(',', ':'), allow_nan=False)
    prefix = header[:-1].replace('<', r'\u003c').encode()
    if len(prefix) > save['room']:
        raise ValueError('The ROI settings exceed the reserved space.')
    return data[:start] + prefix.ljust(save['room']) + data[end:]


def write_story(full=False):
    """Assemble the annotated story for packaging. Never replace user edits."""
    stem = 'Exemplar-001' if full else 'Exemplar-001-4x'
    story = DEMO / (stem + '-ROIs.html')
    data = embed((DEMO / (stem + '.html')).read_bytes())
    if story.exists():
        if story.read_bytes() != data:
            raise ValueError(f'{story} has different content. Move it aside before regenerating.')
    else:
        with story.open('xb') as out:
            out.write(data)
    return story


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--full', action='store_true',
                        help='Also build the native-resolution story after running tools/prepare_demo.py')
    args = parser.parse_args()
    print(write_story())
    if args.full:
        print(write_story(full=True))
    for ext, content in [('csv', csv_text()), ('geojson', geojson_text())]:
        (DEMO / ('Exemplar-001-rois.' + ext)).write_bytes(content.encode())


if __name__ == '__main__':
    main()
