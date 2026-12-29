"""Regenerate demo/Exemplar-001-umap.csv with python tools/demo_umap.py.

This offline example implements UMAP with exact Euclidean neighbors, a fuzzy
union graph, spectral initialization and sampled cross-entropy optimization.
It uses mini-batches rather than sequential updates. Coordinates can differ
from umap-learn. Group labels come from independent K-means on the same nine
marker features. They illustrate color linking and have no biological labels.

The viewer only reads the CSV. To repeat the calculation, use Python 3.12,
NumPy 2.3.5, SciPy 1.17.0 and scikit-learn 1.8.0. Floating point differences
between platforms can change the layout even with the same random seed.
"""
import csv
from pathlib import Path

import numpy as np
from scipy.optimize import curve_fit
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import laplacian
from scipy.sparse.linalg import eigsh
from scipy.spatial import cKDTree
from sklearn.cluster import KMeans
from threadpoolctl import threadpool_limits

DEMO = Path(__file__).resolve().parents[1] / 'demo'
MARKERS = ('ELANE', 'CD57', 'CD45', 'CD11B', 'SMA', 'CD16', 'ECAD', 'FOXP3', 'NCAM')
SEED = 42


def features():
    with (DEMO / 'quantification.csv').open(encoding='utf-8-sig', newline='') as f:
        rows = list(csv.DictReader(f))
    ids = [int(row['CellID']) for row in rows]
    x = np.array([[float(row[m]) for m in MARKERS] for row in rows])
    if len(ids) != 10991 or len(set(ids)) != len(ids) or not np.isfinite(x).all() or x.min() < 0:
        raise ValueError('Expected the original Exemplar-001 quantification table.')
    # Reduce the influence of extreme intensities and zeros, then weight
    # each marker equally. Exclude DNA, physical coordinates, area and IDs.
    x = np.log1p(x)
    x = np.clip(x, *np.quantile(x, [.005, .995], axis=0))
    return ids, (x - x.mean(axis=0)) / x.std(axis=0)


def fuzzy_graph(x, k=15):
    # k includes self. Set membership to 1 for the nearest other cell and
    # choose a per-cell bandwidth so outgoing strengths sum to log2(k).
    d, idx = cKDTree(x).query(x, k=k)
    if not np.array_equal(idx[:, 0], np.arange(len(x))):
        raise ValueError('Expected distinct feature vectors in this demo.')
    gap = d[:, 1:] - d[:, 1:2]
    lo = np.zeros((len(x), 1))
    hi = d[:, -1:]
    for _ in range(36):
        sigma = (lo + hi) / 2
        weights = np.exp(-gap / sigma)
        small = weights.sum(axis=1, keepdims=True) < np.log2(k)
        lo, hi = np.where(small, sigma, lo), np.where(small, hi, sigma)
    directed = csr_matrix((weights.ravel(), (np.repeat(np.arange(len(x)), k-1),
                                              idx[:, 1:].ravel())), shape=(len(x), len(x)))
    return directed + directed.T - directed.multiply(directed.T)


def embed(x, epochs=200, min_dist=.1, spread=1.0):
    rng = np.random.default_rng(SEED)
    graph = fuzzy_graph(x)
    graph.data[graph.data < 1 / epochs] = 0
    graph.eliminate_zeros()
    _, vectors = eigsh(laplacian(graph, normed=True), k=3, which='SM',
                       v0=rng.normal(size=len(x)), tol=1e-7)
    xy = vectors[:, 1:].copy()
    xy *= np.sign(xy[np.abs(xy).argmax(axis=0), [0, 1]])
    xy *= 10 / np.max(np.abs(xy))
    xy += rng.normal(scale=1e-4, size=xy.shape)

    # Fit the UMAP low-dimensional similarity curve to the requested falloff.
    distances = np.linspace(0, 3 * spread, 300)
    target = np.exp(-np.maximum(0, distances - min_dist) / spread)
    (a, b), _ = curve_fit(lambda r, a, b: 1 / (1 + a * r ** (2*b)), distances, target)
    edges = graph.tocoo()
    # An edge with membership w is sampled about w * epochs times.
    interval = 1 / edges.data
    due = interval.copy()
    for epoch in range(1, epochs+1):
        alpha = 1 - (epoch-1) / epochs
        sampled = np.flatnonzero(due <= epoch)
        due[sampled] += interval[sampled]
        rng.shuffle(sampled)
        for batch in range(0, len(sampled), 1024):
            take = sampled[batch:batch+1024]
            i, j = edges.row[take], edges.col[take]
            delta = xy[i] - xy[j]
            r2 = np.maximum(np.einsum('ij,ij->i', delta, delta), 1e-12)
            attractive = -2*a*b * r2**(b-1) / (1 + a * r2**b)
            step = alpha * np.clip(attractive[:, None] * delta, -4, 4)
            np.add.at(xy, i, step)
            np.add.at(xy, j, -step)

            # Five uniformly sampled negatives per positive edge.
            negatives = rng.integers(len(x), size=(len(i), 5))
            delta = xy[i, None] - xy[negatives]
            r2 = np.einsum('ijk,ijk->ij', delta, delta)
            repulsive = 2*b / ((.001 + r2) * (1 + a * r2**b))
            step = np.clip(repulsive[:, :, None] * delta, -4, 4)
            np.add.at(xy, i, alpha * step.sum(axis=1))
    return xy - xy.mean(axis=0)


def main():
    with threadpool_limits(limits=1):
        ids, x = features()
        groups = KMeans(n_clusters=8, n_init=10, random_state=SEED).fit_predict(x)
        xy = embed(x)
    if not np.isfinite(xy).all():
        raise ValueError('Invalid coordinates.')
    path = DEMO / 'Exemplar-001-umap.csv'
    with path.open('w', encoding='utf-8', newline='') as f:
        writer = csv.writer(f, lineterminator='\n')
        writer.writerow(['CellID', 'UMAP1', 'UMAP2', 'Cluster'])
        for key, (u, v), label in zip(ids, xy, groups, strict=True):
            writer.writerow([key, f'{u:.6f}', f'{v:.6f}', f'Group {label+1}'])
    print('Wrote', len(ids), 'rows to', path.name)


if __name__ == '__main__':
    main()
