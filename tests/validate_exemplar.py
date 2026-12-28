"""Audit the packaged Exemplar-001 demo using NumPy and tifffile.

Run python tests/validate_exemplar.py /path/to/exemplar-001.ome.tif
using the registered OME image identified in tools/regenerate_exemplar.py.
"""
import argparse
import json
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
import tifffile

DEMO = Path(__file__).resolve().parents[1] / 'demo'
CHANNELS = 'DNA_6 ELANE CD57 CD45 DNA_7 CD11B SMA CD16 DNA_8 ECAD FOXP3 NCAM'.split()
N = 10_991


def spacing(tif):
    pixels = ET.fromstring(tif.ome_metadata).find('.//{*}Pixels')
    sizes = []
    for axis in 'XY':
        key = 'PhysicalSize' + axis
        np.testing.assert_equal(pixels.get(key + 'Unit', 'µm'), 'µm')
        sizes.append(float(pixels.attrib[key]))
    np.testing.assert_allclose(sizes, 0.65, rtol=0, atol=1e-7)
    return sizes


def read_mask(name):
    with tifffile.TiffFile(DEMO / (name + '.ome.tif')) as tif:
        spacing(tif)
        labels = tif.asarray()
    np.testing.assert_equal(labels.dtype, np.dtype('uint32'))
    np.testing.assert_array_equal(np.unique(labels), np.arange(N + 1))
    return labels


def check_story(suffix, scale, height, width):
    with (DEMO / f'Exemplar-001{suffix}.html').open(encoding='utf-8') as stream:
        header = stream.read(1_000_000)
    payload = header.split('<script id="payload" type="application/json">', 1)[1]
    # The tile index can span many megabytes. Decode only the exhibit object.
    exhibit, _ = json.JSONDecoder().raw_decode(payload.split('"exhibit":', 1)[1].lstrip())
    image = exhibit['Images'][0]
    np.testing.assert_equal(exhibit['MosaicDownsample'], scale)
    np.testing.assert_equal(exhibit['MosaicRegion'], dict(x=0, y=0, w=width, h=height))
    np.testing.assert_equal([image['Height'], image['Width']],
                            [(d + scale - 1) // scale for d in (height, width)])
    np.testing.assert_allclose(1 / exhibit['PixelsPerMicron'], 0.65 * scale)
    ordered = sorted((ch['SourceChannel'], ch['Name']) for ch in exhibit['Channels'])
    np.testing.assert_equal(ordered, list(enumerate(CHANNELS, 1)))


def validate(registered):
    table = np.genfromtxt(DEMO / 'quantification.csv', delimiter=',', names=True)
    table.sort(order='CellID')
    np.testing.assert_array_equal(table['CellID'], np.arange(1, N + 1))
    cells, nuclei = read_mask('cell'), read_mask('nuclei')
    np.testing.assert_equal(nuclei.shape, cells.shape)
    np.testing.assert_equal(np.count_nonzero((nuclei != 0) & (nuclei != cells)), 0)

    # Independently group pixels by label and sum contiguous runs as integers.
    flat = cells.ravel()
    pos = np.flatnonzero(flat)
    pos = pos[np.argsort(flat[pos], kind='stable')]
    starts = np.r_[0, 1 + np.flatnonzero(np.diff(flat[pos]))]
    areas = np.diff(np.r_[starts, pos.size])
    np.testing.assert_array_equal(areas, table['Area'])

    def check_mean(key, values):
        means = np.add.reduceat(values, starts, dtype=np.int64) / areas
        np.testing.assert_array_equal(means, table[key], err_msg=key)

    check_mean('X_centroid', pos % cells.shape[1])
    check_mean('Y_centroid', pos // cells.shape[1])
    with tifffile.TiffFile(registered) as tif:
        xy = spacing(tif)
        np.testing.assert_equal(tif.series[0].axes, 'CYX')
        np.testing.assert_equal(tif.series[0].shape, (len(CHANNELS), *cells.shape))
        for name, page in zip(CHANNELS, tif.series[0].pages):
            np.testing.assert_equal(page.dtype, np.dtype('uint16'))
            check_mean(name, page.asarray().ravel()[pos])
    check_story('', 1, *cells.shape)
    check_story('-4x', 4, *cells.shape)
    print(f'{N:,} matched cell and nuclear IDs, {pos.size:,} cell pixels, '
          f'{np.count_nonzero(nuclei):,} nuclear pixels')
    print(f'All areas, centroids and {N * len(CHANNELS):,} channel means match exactly.')
    print(f'OME spacing {xy} µm. Full and preview story calibrations verified.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('registered', type=Path)
    validate(parser.parse_args().registered)
