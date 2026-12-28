"""Regenerate Mosaic Data's Exemplar-001 mask and cell table in a fresh folder.

Source: Schapiro et al., Nature Methods (2022), doi:10.1038/s41592-021-01308-y.
See https://mcmicro.org/datasets/ for the raw data. This script starts from
registered and probability images, not the raw ZIP. Download both inputs:
  https://mcmicro.s3.amazonaws.com/test/exemplar-001/registration/exemplar-001.ome.tif
  https://mcmicro.s3.amazonaws.com/ci/exemplar-001-cycle6_Probabilities_1.tif
From https://github.com/HMS-IDAC/S3segmenter at the pinned revision below,
put S3segmenter.py, rowit.py and save_tifffile_pyramid.py in this same folder.
In a clean Python environment, install:
  python -m pip install numpy==2.3.5 scipy==1.17.0 scikit-image==0.26.0 tifffile==2026.12.12 matplotlib opencv-python-headless ome-types joblib threadpoolctl
Then run python regenerate_exemplar.py. Approx. 2 GB available RAM recommended.

This is a fresh S3segmenter run for illustration. The published CI CSV comes
from a different run. Never join that CSV to these labels by ID. Centroids
are zero-based, X = column and Y = row. Areas are pixel counts. Marker values
are the arithmetic means of each cell's registered, full-resolution pixels.
"""
import csv
import hashlib
from pathlib import Path

import numpy as np
from skimage.filters import gaussian, threshold_otsu
import tifffile

REVISION = '21c2931b64ac96a43b8aecb59ea2366876315506'
IMAGE = 'exemplar-001.ome.tif'
PROBS = 'exemplar-001-cycle6_Probabilities_1.tif'
# https://mcmicro.s3.amazonaws.com/exemplars/001/exemplar-001/markers.csv, channels 21–32
MARKERS = 'DNA_6 ELANE CD57 CD45 DNA_7 CD11B SMA CD16 DNA_8 ECAD FOXP3 NCAM'.split()
SHA256 = {
    IMAGE: '9180c81883fef343992d1d43fe4ee8ebe3248a1bc4d32774374715b303fcd5ba',
    PROBS: '92ca7f1e58c7c9e3ceb41ffbde78c9052df2725a64749fc8a9b974b9a9ef85d6',
    'S3segmenter.py': '86f230d746df7e757a3b8069cdcf5c5fc2a86d47ff43babead0239d7b483134b',
    'rowit.py': '64df7148b49b4c958e34478ca6671082ef7fa5d6b70479c6432f8320ea0dd753',
    'save_tifffile_pyramid.py': 'ef5d16f1e18ef1db4722dcc66ac05180f7e73fdcdf4e0feb78558e303d335344',
}


def segment(tif):
    import S3segmenter as s3
    s3.numWorkers = 1
    s3.joblibVerbose = 0
    dna, cyto = [tif.pages[i].asarray() for i in (0, 1)]
    prob = tifffile.imread(PROBS).transpose(1, 2, 0)
    # Same tissue preprocessing as S3segmenter noCrop mode.
    tissue = np.zeros(dna.shape, dtype=np.uint16)
    for plane in (cyto, dna):
        blurred = np.log2(gaussian(plane, 1) + 1)
        tissue |= blurred > threshold_otsu(blurred)
    nuclei = s3.S3NucleiSegmentationWatershed(
        prob, dna, [3, 60], tissue, 'IntPM', 'watershedContourInt')
    print('Nuclei:', nuclei.max())
    _, nuclear_cells, cells = s3.S3CytoplasmSegmentation(nuclei, cyto, tissue, 'distanceTransform', 5)
    if not np.array_equal(np.unique(nuclear_cells), np.unique(cells)):
        raise ValueError('Cell and nucleus IDs do not match')
    assert np.all((nuclear_cells == 0) | (nuclear_cells == cells))
    save_labels('nuclei.tif', nuclear_cells)
    return cells


def save_labels(name, labels):
    tifffile.imwrite(name, labels.astype(np.uint32), tile=(256, 256),
                     compression='deflate', photometric='minisblack',
                     metadata={'axes': 'YX'}, software='S3segmenter ' + REVISION)


def quantify(tif, cells):
    y, x = np.nonzero(cells)
    ids = cells[y, x]
    n = np.bincount(ids)[1:]
    if not len(n) or np.any(n == 0):
        raise ValueError('Expected contiguous S3 labels from 1 through N')
    def mean(values):
        return np.bincount(ids, weights=values)[1:] / n
    means = [mean(tif.pages[i].asarray()[y, x]) for i in range(len(MARKERS))]
    with open('quant.csv', 'w', newline='', encoding='utf-8') as stream:
        out = csv.writer(stream, lineterminator='\n')
        out.writerow(['CellID', *MARKERS, 'X_centroid', 'Y_centroid', 'Area'])
        out.writerows(zip(range(1, len(n) + 1), *means, mean(x), mean(y), n))
    print(f'{len(n):,} cells, {n.sum():,} labeled pixels')


if __name__ == '__main__':
    for filename, sha in SHA256.items():
        h = hashlib.sha256()
        with Path(filename).open('rb') as data:
            for block in iter(lambda: data.read(2**20), b''):
                h.update(block)
        if h.hexdigest() != sha:
            raise ValueError(f'Unexpected file hash: {filename}')
    with tifffile.TiffFile(IMAGE) as tif:
        labels = segment(tif)
        save_labels('cells.tif', labels)
        quantify(tif, labels)
