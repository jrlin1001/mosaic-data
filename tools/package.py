"""Package local sources and optionally a prebuilt Windows x64 runtime."""
import argparse
from hashlib import sha256
from pathlib import Path
import sys
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bridge import VERSION
from demo_rois import write_story

NAME = 'Mosaic-Data-' + VERSION
FOLDERS = ('src', 'vendor/mosaic', 'matlab', 'python', 'R', 'launcher', 'demo', 'tests', 'tools')
FILES = ('README.md', 'API.md', 'TESTING.md', 'bridge.py', 'writeback.py', '.gitignore')


def tree(root, folder):
    paths = {}
    for path in (root / folder).rglob('*'):
        relative = path.relative_to(root)
        if (relative.parts[:2] != ('demo', 'parts') and
                path.is_file() and not path.is_symlink() and path.suffix != '.pyc' and
                all(not s.startswith('.') and s != '__pycache__' for s in relative.parts)):
            paths[relative.as_posix()] = path
    return paths


def package(target, files, root=NAME):
    manifest = []
    with ZipFile(target, 'w', ZIP_DEFLATED, compresslevel=6) as zipfile:
        for name, source in sorted(files.items()):
            data = source.read_bytes()
            zipfile.writestr(f'{root}/{name}', data)
            manifest.append(sha256(data).hexdigest() + '  ' + name)
        zipfile.writestr(f'{root}/SHA256SUMS', '\n'.join(manifest) + '\n')
    with ZipFile(target) as zipfile:
        if zipfile.testzip():
            raise RuntimeError('ZIP verification failed')
    print(target.name, len(manifest), 'files', target.stat().st_size,
          'bytes', sha256(target.read_bytes()).hexdigest(), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--windows', type=Path, help='Launcher build folder containing MosaicData.exe and runtime')
    args = parser.parse_args()
    dest = args.destination
    dest.mkdir(parents=True, exist_ok=True)
    write_story()
    files = {f: ROOT / f for f in FILES}
    for folder in FOLDERS:
        files.update(tree(ROOT, folder))
    # An optional full-size annotated copy may contain local edits.
    files.pop('demo/Exemplar-001-ROIs.html', None)
    for name in ('demo/Exemplar-001.html', 'demo/Exemplar-001-4x.html', 'demo/cell.ome.tif',
                 'demo/nuclei.ome.tif', 'demo/quantification.csv', 'src/index.html', 'vendor/mosaic/codecs.js',
                 'demo/synthetic/story.html', 'demo/synthetic/cell.tif', 'demo/synthetic/nuclei.tif',
                 'demo/synthetic/cells.csv', 'src/gates.js', 'src/overview.js', 'src/density.js', 'src/workbench.js', 'src/workbench.css',
                 'src/contrast.js', 'src/contrast.css', 'src/hover.js', 'src/hover.css', 'src/plot-nav.css',
                 'src/gate-ledger.js', 'src/gate-book.js', 'src/gate-records.js', 'src/manager.js', 'src/manager.css', 'src/join.js', 'src/join.css',
                 'src/compare.js', 'src/compare-stats.js', 'src/compare.css', 'src/annotations.js', 'src/annotations.css',
                 'src/roi-exchange.js', 'src/roi-story.js', 'src/roi-geometry.js', 'demo/Exemplar-001-4x-ROIs.html',
                 'demo/Exemplar-001-rois.geojson', 'demo/Exemplar-001-rois.csv',
                 'src/qc-math.js', 'src/qc.js', 'src/qc.css', 'src/gallery.js', 'src/gallery.css',
                 'src/image-stats.js', 'src/image-survey.js', 'src/image-report.js', 'src/image-qc.js', 'src/image-qc.css',
                 'src/pdf-writer.js', 'src/image-pdf.js',
                 'src/roi.js', 'src/roi.css', 'src/embedding.js', 'src/analysis.css', 'demo/Exemplar-001-umap.csv', 'src/gate-math.js',
                 'src/gate-mixture.js', 'src/gate-analysis.js', 'src/gate-compare.js', 'src/csv.js'):
        if name not in files:
            raise FileNotFoundError(name)
    demo = {name: files['demo/' + name] for name in (
        'Exemplar-001-4x-ROIs.html', 'Exemplar-001-rois.csv', 'Exemplar-001-rois.geojson',
        'Exemplar-001.html', 'Exemplar-001-4x.html', 'cell.ome.tif', 'nuclei.ome.tif',
        'quantification.csv', 'Exemplar-001-umap.csv', 'Exemplar-001.gates.json', 'README.md')}
    demo['NOTICE.txt'] = files['vendor/mosaic/NOTICE.txt']
    demo['Inter-OFL.txt'] = files['src/Inter-OFL.txt']
    package(dest / (NAME+'-Exemplar-001.zip'), demo, NAME+'-Exemplar-001')
    package(dest / (NAME+'-Source.zip'), files)
    if args.windows:
        files['MosaicData.exe'] = args.windows / 'MosaicData.exe'
        files.update(tree(args.windows, 'runtime'))
        for name in ('python.exe', 'python314.dll', 'python314._pth', 'python314.zip', 'LICENSE.txt'):
            if 'runtime/' + name not in files:
                raise FileNotFoundError(name)
        package(dest / (NAME+'-Win64.zip'), files)


if __name__ == '__main__':
    main()
