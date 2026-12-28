"""Optional browser integration test. Requires Playwright with Chromium."""
import csv
import os
from pathlib import Path
import subprocess
import sys
import time

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / 'demo'
sys.path.insert(0, str(ROOT / 'python'))
from mosaicdata import Viewer


def wait(page, client, errors, revision=0, cleared=False):
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        state = client.state()
        assert not state['error'], state['error']
        assert not errors, errors
        if state['ready'] and state['applied'] >= revision and (not cleared or not state['ids']):
            return state
        page.wait_for_timeout(100)
    raise RuntimeError(f'Browser did not apply revision {revision}.')


def test_viewer(viewer, page):
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.goto(viewer.url)
    initial = wait(page, viewer, errors)
    with Viewer.attach(viewer.url) as attached:
        attached.select([1, 2, 3])
        attached.zoom_to([1, 2, 3])
        change = attached.command(colorBy='ECAD', mask='nucleus', channels=['DNA_6', 'ECAD'],
                                  mode='both', opacity=0.68)
        state = wait(page, viewer, errors, change['revision'])
        assert state['ids'] == [1, 2, 3] and state['mask'] == 'nucleus'
        assert state['channels'] == ['DNA_6', 'ECAD'] and state['colorBy'] == 'ECAD'
        assert state['mode'] == 'both' and state['opacity'] == 0.68
        with (DEMO / 'quantification.csv').open(encoding='utf-8-sig', newline='') as f:
            rows = list(csv.DictReader(f))
        assert len(rows) == initial['dataset']['rows']
        for n, row in enumerate(rows):
            row['NewMeasure'] = n + 1
        viewer.update_table(rows)
        rev = viewer.color_by('NewMeasure')['revision']
        state = wait(page, viewer, errors, rev)
        assert state['colorBy'] == 'NewMeasure' and state['ids'] == [1, 2, 3]
        assert state['dataset']['columns'][-1] == 'NewMeasure'
        if os.environ.get('RSCRIPT'):
            # Pass the token in the child environment to keep it off the command line.
            r_code = """
            source("R/mosaicdata.R")
            v <- mosaicData(url = Sys.getenv("MOSAIC_TEST_URL"))
            stopifnot(identical(v$getSelection(), c(1, 2, 3)))
            cells <- read.csv("demo/quantification.csv", check.names = FALSE)
            cells$LogCD45 <- log1p(cells$CD45)
            v$updateTable(cells)
            v$command(ids = 7, colorBy = "LogCD45", mask = "cell", mode = "outline")
            v$close()
            """
            subprocess.run([os.environ['RSCRIPT'], '-e', r_code], cwd=ROOT,
                           env=dict(os.environ, MOSAIC_TEST_URL=viewer.url),
                           check=True, timeout=30)
            rev = viewer.state()['revision']
            state = wait(page, viewer, errors, rev)
            assert state['ids'] == [7] and state['colorBy'] == 'LogCD45'
            assert state['mask'] == 'cell' and state['mode'] == 'outline'
            print('R read the Python selection and updated the shared browser session.')
        page.locator('#clear').click()
        wait(page, viewer, errors, rev, cleared=True)
        assert attached.get_selection() == []
        print('Browser and two clients synchronized with', len(rows), 'measurement rows.')


if __name__ == '__main__':
    with Viewer(DEMO / 'Exemplar-001.html', mask=DEMO / 'cell.ome.tif',
                nuclei=DEMO / 'nuclei.ome.tif', table=DEMO / 'quantification.csv',
                color_by='CD45', id_column='CellID', open_browser=False) as v:
        with sync_playwright() as p:
            chromium = p.chromium.launch(executable_path=os.getenv('CHROMIUM'))
            test_viewer(v, chromium.new_page(viewport={'width': 1480, 'height': 900}))
            chromium.close()
