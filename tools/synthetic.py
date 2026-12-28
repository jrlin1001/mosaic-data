"""Generate a small synthetic fluorescence field for testing channel groups and gates.

Run python tools/synthetic.py from the project. Requires numpy, scipy, tifffile
and Pillow. All cell positions, marker amplitudes and images are simulated.
"""
import csv
import hashlib
import re
import sys
import tempfile
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter, distance_transform_edt
import tifffile

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'demo' / 'synthetic'
sys.path.insert(0, str(ROOT / 'vendor' / 'mosaic'))
import mosaic

H, W = 768, 1024
MARKERS = 'DNA CD3 CD8 FOXP3 CD20 CD68 PanCK Ki67'.split()
GROUPS = [
    ('T cells', 'DNA CD3 CD8 FOXP3', '747aff 0ed99d ff1c74 ffc62f'),
    ('B cells', 'DNA CD20 CD3 Ki67', '747aff ff4687 00f5c1 ffd94d'),
    ('Myeloid', 'DNA CD68 CD20 CD3', '747aff ffa128 e542a5 14e8b2'),
    ('Epithelium', 'DNA PanCK CD68 Ki67', '747aff 08dacb ff4075 ffe664'),
]
SEED = 7301


def arrange(rng):
    """Greedy disk packing with an irregular T-rich band, B islands and epithelial rings."""
    points = []
    occupied = np.zeros((H, W), bool)
    for x, y in rng.integers([17, 17], [W - 17, H - 17], size=(16000, 2)):
        if occupied[y, x]:
            continue
        curve = 378 + 70*np.sin(x/115) + 0.21*(x - 512)
        band = abs(y - curve)
        island = min(np.hypot((x-294)/1.25, y-194), np.hypot(x-770, (y-572)/1.1))
        ring = min(np.hypot((x-694)/1.5, y-196), np.hypot((x-271)/1.55, y-614))
        if ring < 53 or 115 < ring < 127:
            continue
        u = rng.random()
        if ring < 120 and u < .92:
            kind = 'Epithelial'
        elif island < 145 + 14*np.sin(y/40) and u < .86:
            kind = 'B cell'
        elif band < 100 + 28*np.cos(y/57) and u < .83:
            kind = rng.choice(['T cell', 'CD8 T', 'FOXP3 T'], p=[.42, .43, .15])
        elif u < .38:
            kind = 'Myeloid'
        elif u < .55:
            kind = rng.choice(['T cell', 'CD8 T', 'FOXP3 T', 'B cell'])
        else:
            kind = 'Other'
        r = rng.uniform(10.7, 14.5)
        if kind in ('Epithelial', 'Myeloid', 'Other'):
            r *= 1.32
        points.append((x, y, r, kind))
        a, b = max(x-40, 0), max(y-40, 0)
        patch = occupied[b:y+41, a:x+41]
        v, h = np.ogrid[:patch.shape[0], :patch.shape[1]]
        patch |= (h+a-x)**2 + (v+b-y)**2 < (1.75*r)**2
    # Keep the four test cases near the opening camera.
    points.sort(key=lambda p: np.hypot(p[0]-496, p[1]-346))
    return points


def simulate(rng, points):
    """Assign marker amplitudes, then rasterize distorted ellipses without overlaps."""
    n = len(points)
    levels = rng.uniform(.008, .14, (n+1, len(MARKERS)))
    levels[0] = 0
    for i, (_, _, _, kind) in enumerate(points, 1):
        on = ['DNA']
        if kind in ('T cell', 'CD8 T', 'FOXP3 T'):
            on.append('CD3')
        k = {'CD8 T':'CD8', 'FOXP3 T':'FOXP3', 'B cell':'CD20',
             'Myeloid':'CD68', 'Epithelial':'PanCK'}.get(kind)
        if k:
            on.append(k)
        if rng.random() < (.32 if kind == 'Epithelial' else .11):
            on.append('Ki67')
        for marker in on:
            levels[i, MARKERS.index(marker)] = rng.uniform(.62, .99)
    levels[1:5, 1] = [.5, 0, 0, 1]  # Cell 3 has a blank CSV value.
    levels = levels.round(4)

    cells = np.zeros((H, W), np.uint16)
    nearest = np.ones((H, W))
    radius = np.full((H, W), 2.)
    def noise(scale):
        field = gaussian_filter(rng.normal(size=(H, W)), scale)
        return field / field.std()
    dx, dy = noise(4.2), noise(4.2)
    for i, (x, y, r, kind) in enumerate(points, 1):
        ys, xs = slice(max(y-38, 0), y+39), slice(max(x-38, 0), x+39)
        a, b = np.ogrid[:cells[ys, xs].shape[0], :cells[ys, xs].shape[1]]
        du = b + xs.start - x + dx[ys, xs]
        dv = a + ys.start - y + dy[ys, xs]
        theta = rng.uniform(0, np.pi)
        shape = rng.uniform(1, 1.28)
        u = (du*np.cos(theta) + dv*np.sin(theta)) / (r*shape)
        v = (dv*np.cos(theta) - du*np.sin(theta)) * shape/r
        d = np.hypot(u, v)
        hit = d < nearest[ys, xs]
        cells[ys, xs][hit] = i
        nearest[ys, xs][hit] = d[hit]
        size = rng.uniform(.51, .72) if kind not in ('Myeloid', 'Other') else rng.uniform(.38, .5)
        offset = rng.uniform(-.15, .15, size=2)
        nuc = np.hypot(u-offset[0], v-offset[1])/size
        radius[ys, xs][hit] = nuc[hit]
    nuclei = np.where(radius <= 1, cells, 0)
    if not np.array_equal(np.unique(nuclei), np.arange(n+1)):
        raise ValueError('A simulated cell lacks its nucleus.')

    # A soft optical edge, chromatin texture, membrane arcs and cytoplasmic granules.
    core = np.clip((1.11-radius)*4.8, 0, 1)
    inside = cells > 0
    dist = distance_transform_edt(inside)
    border = np.exp(-.5*((dist-2.4)/1.45)**2)
    membrane = np.maximum(border, np.exp(-.5*((nearest-.82)/.12)**2))
    chromatin = core * np.clip(.87 + .22*noise(1.1) + .16*noise(2.7), .1, 1.45)
    cytoplasm = inside * (1 - .78*core)
    granules = np.clip(noise(1.0) + .25, 0, 2)
    structures = [
        chromatin,
        .14*cytoplasm + .97*membrane,
        .40*cytoplasm + .77*np.exp(-.5*((nearest-.58)/.11)**2),
        core * (.91 + .25*noise(1.1)),
        .30*cytoplasm + .9*membrane,
        cytoplasm * (.40 + .86*granules),
        cytoplasm * (.73 + .40*membrane),
        core * (.47 + .88*granules),
    ]
    planes = []
    for j, structure in enumerate(structures):
        signal = structure * levels[cells, j] * (1 + .19*noise(2.2) + .12*noise(5))
        blurred = gaussian_filter(np.maximum(0, signal), .85)
        planes.append(np.clip(blurred*255, 0, 255).astype(np.uint8))
    return cells, nuclei, levels, planes


def write_data(cells, nuclei, levels, points):
    for name, labels in [('cell', cells), ('nuclei', nuclei)]:
        tifffile.imwrite(OUT / (name+'.tif'), labels, photometric='minisblack',
                         compression='deflate', tile=(256, 256), metadata=None, software=False)
    y, x = np.nonzero(cells)
    ids = cells[y, x]
    area = np.bincount(ids)
    cx = np.bincount(ids, weights=x)[1:] / area[1:]
    cy = np.bincount(ids, weights=y)[1:] / area[1:]
    with (OUT / 'cells.csv').open('w', newline='', encoding='utf-8') as stream:
        rows = csv.writer(stream, lineterminator='\n')
        rows.writerow(['CellID', *MARKERS, 'X_centroid', 'Y_centroid', 'Area', 'Phenotype'])
        for i, (_, _, _, kind) in enumerate(points, 1):
            values = list(levels[i])
            if i == 3:
                values[1] = ''
            rows.writerow([i, *values, round(cx[i-1], 4), round(cy[i-1], 4), area[i],
                           'Control' if i <= 4 else kind])


def package(planes):
    groups = [dict(Name=name, Channels=markers.split(), Colors=colors.split())
              for name, markers, colors in GROUPS]
    views = [
        ('Synthetic T cells', 'T cells', 496, 346, 588,
         'Try a CD3 threshold of 0.5. Cell 1 sits exactly on the boundary.'),
        ('B-cell island', 'B cells', 305, 222, 475,
         'Compare CD20 with CD3 at the edge of the synthetic cluster.'),
        ('Mixed neighborhood', 'Myeloid', 621, 421, 517,
         'Switch between CD68, CD20 and CD3 in this mixed field.'),
        ('Epithelial ring', 'Epithelium', 699, 202, 494,
         'Compare membrane signal with simulated Ki67 in the nuclei.'),
    ]
    ways = [dict(Name=name, Group=group, Pan=[x/H, y/H], Zoom=H/width, Description=desc)
            for name, group, x, y, width, desc in views]
    ways.append(dict(Name='Whole synthetic field', Group='T cells', MosaicFit=True,
                     Description='All locations and signal levels are simulated.'))
    channels = []
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        for i, (name, plane) in enumerate(zip(MARKERS, planes)):
            window = mosaic.create_tiles(plane, root/'images'/f'c{i}', 1, None, window=(0, 255))
            channels.append(dict(Name=name, Path=f'c{i}', SourceChannel=i+1,
                                 Rendered=False, DisplayWindow=window))
        story = dict(Title='Synthetic immune field', Groups=groups, Channels=channels,
                     Images=[dict(Name='Synthetic', Path='images', Width=W, Height=H,
                                  MaxLevel=1, TileSize=[512, 512])],
                     Stories=[dict(Name='Synthetic cells', Waypoints=ways)],
                     Credit='Simulated image and cells for software testing only.')
        path = root/'story.html'
        mosaic.package(story, root, path)
        # Fix the two random save identifiers without changing the payload size.
        data = path.read_bytes().replace(b'\r\n', b'\n')
        revision = hashlib.sha256(b''.join(a.tobytes() for a in planes)).hexdigest()[:32]
        ids = ('"id":"cad6600129e7489f80228083798e4795","revision":"' + revision + '"').encode()
        data, count = re.subn(rb'"id":"[0-9a-f]{32}","revision":"[0-9a-f]{32}"', ids, data, count=1)
        if count != 1:
            raise ValueError('Unexpected story save format')
        (OUT/'story.html').write_bytes(data)


if __name__ == '__main__':
    OUT.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(SEED)
    pts = arrange(rng)
    cells, nuclei, levels, planes = simulate(rng, pts)
    write_data(cells, nuclei, levels, pts)
    package(planes)
    print(f'{len(pts)} synthetic cells, {sum(levels[1:, 1] >= .5)} at or above CD3 = 0.5')
