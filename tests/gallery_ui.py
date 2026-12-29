"""Verify real, registered thumbnails and navigation on both Exemplar stories."""
import base64
import csv
import io
import os
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright
import tifffile as tif

from integration import DEMO, Viewer, applied, idle, until


CELL = 2221
SELECTED = [CELL, 2191, 2278, 2184, 2249, 2200]
with (DEMO / 'quantification.csv').open(encoding='utf-8-sig') as file:
    data = {int(r['CellID']):r for r in csv.DictReader(file)}
row = data[CELL]
ZERO_8 = {key for key, r in data.items() if float(r['DNA_8']) == 0}
CENTER = np.array([float(row[k]) + .5 for k in ('X_centroid', 'Y_centroid')])


def ready(p):
    p.locator('#galleryGrid[aria-busy=false]').wait_for(timeout=60000)
    assert not p.locator('#galleryGrid [data-error]').count()
    return p.locator('#galleryGrid button').evaluate_all('els => els.map(e => +e.dataset.cell)')


def pixels(p):
    url = p.locator(f'#galleryGrid [data-cell="{CELL}"] canvas').evaluate('c => c.toDataURL()')
    return np.asarray(Image.open(io.BytesIO(base64.b64decode(url.split(',')[1]))))[:, :, :3]


def check_border(p, mask, angle):
    """Independent projection of the label's pixel corners onto a 40 µm field."""
    marked = pixels(p)
    p.uncheck('#galleryOutline')
    ready(p)
    raw = pixels(p)
    assert np.std(raw) > 2 and raw.shape == marked.shape
    y, x = np.where(tif.imread(DEMO / mask) == CELL)
    corners = np.column_stack((x, y))[:, None, :] + np.array([[0, 0], [1, 0], [1, 1], [0, 1]])
    a = np.radians(angle)
    rotation = np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]])
    projected = ((corners.reshape(-1, 2) - CENTER) @ rotation.T * (.65 / 40) + .5) * len(raw)
    y, x = np.where(np.any(marked != raw, axis=2))
    observed = np.array([[x.min(), y.min()], [x.max() + 1, y.max() + 1]])
    np.testing.assert_allclose(observed, [projected.min(axis=0), projected.max(axis=0)], atol=4)


def check(browser, story):
    with Viewer(DEMO / story, mask=DEMO / 'cell.ome.tif', nuclei=DEMO / 'nuclei.ome.tif',
                table=DEMO / 'quantification.csv', open_browser=False) as v:
        p = browser.new_page(viewport={'width': 1440, 'height': 900})
        errors = []
        p.on('pageerror', lambda e: errors.append(str(e)))
        command = v.command(waypoint=0, ids=SELECTED)
        p.goto(v.url)
        applied(v, command)
        idle(p)
        p.click('#galleryButton')
        assert set(ready(p)) == set(SELECTED)
        assert p.input_value('#gallerySource') == 'selected'
        assert p.inner_text('#galleryField option:checked') == '40 µm'
        check_border(p, 'cell.ome.tif', 0)
        assert v.get_selection() == SELECTED
        p.click(f'#galleryGrid [data-cell="{CELL}"]')
        until(lambda: v.get_selection() == [CELL])
        x, y, w, h = v.state()['viewport']
        np.testing.assert_allclose([x + w / 2, y + h / 2], CENTER, atol=.01)

        applied(v, v.command(waypoint=3, group='DNA cycles', ids=SELECTED, mask='nucleus'))
        idle(p)
        p.click('#galleryButton')
        p.check('#galleryOutline')
        assert set(ready(p)) == set(SELECTED)
        assert p.locator('#galleryChannels span').all_text_contents() == ['DNA_6', 'DNA_7', 'DNA_8']
        check_border(p, 'nuclei.ome.tif', -32)
        p.select_option('#gallerySource', 'all')
        first = ready(p)
        assert len(set(first)) == 25 and '10,991' in p.inner_text('#galleryPage')
        assert p.locator('#gallery').evaluate('e=>e.scrollWidth<=e.clientWidth && e.scrollHeight<=e.clientHeight')
        p.click('#galleryNext')
        second = p.locator('#galleryGrid button').evaluate_all('els=>els.map(e=>+e.dataset.cell)')
        assert len(set(second)) == 25 and not set(first).intersection(second)
        # Change the page mid-load, then change the field and cell list. Older
        # tile reads must never land on cells from the new page.
        p.click('#galleryShuffle')
        assert p.is_disabled('#galleryPrev')
        p.select_option('#galleryField', label='80 µm')
        p.select_option('#gallerySource', 'selected')
        assert set(ready(p)) == set(SELECTED)
        p.keyboard.press('Escape')
        assert p.is_hidden('#gallery')
        applied(v, v.command(waypoint=0, viewport=[914, 1220, 84, 84], ids=[]))
        idle(p)
        p.click('#cellScope')
        count = int(p.inner_text('#count').replace(',', ''))
        assert 0 < count < 10991
        p.click('#galleryButton')
        assert p.input_value('#gallerySource') == 'scope'
        assert p.inner_text('#galleryPage').endswith(f'of {count:,}')
        p.click('#galleryDone')
        p.click('#cellScope')
        p.click('#qcTab')
        assert p.is_disabled('#qcGallery')
        p.check('#qcEnable-cycle')
        p.click('#qcGallery')
        assert p.input_value('#gallerySource') == 'flagged'
        assert p.inner_text('#galleryPage').endswith('of 196')
        assert not p.locator('#galleryGrid [data-qc="pass"]').count()
        p.select_option('#gallerySource', 'review')
        assert set(ready(p)) == ZERO_8 and len(ZERO_8) == 15
        assert p.locator('#galleryGrid [data-qc="review"]').count() == len(ZERO_8)
        target = min(ZERO_8)
        tile = p.locator(f'#galleryGrid [data-cell="{target}"]')
        tile.hover()
        assert 'DNA_8 zero' in p.inner_text('#galleryInfo')
        tile.click()
        until(lambda: v.get_selection() == [target])
        assert p.is_hidden('#gallery') and not errors, errors
        p.close()
        print(story, 'verified gallery crops, registered cell and rotated nuclear boundaries, paging, scope, centering and QC review.')


def flat_image(browser):
    """An RGB file has no tile queue or label mask. Its gallery still uses the active image."""
    with TemporaryDirectory() as directory:
        root = Path(directory)
        Image.new('RGB', (100, 100), (134, 45, 26)).save(root/'sample.png')
        (root/'table.csv').write_text('CellID,X_centroid,Y_centroid,Area\n2221,50,50,75\n', encoding='utf8')
        with Viewer(root/'sample.png', table=root/'table.csv', open_browser=False) as v:
            p = browser.new_page()
            p.goto(v.url)
            until(lambda: v.state()['ready'])
            idle(p)
            p.click('#galleryButton')
            assert ready(p) == [CELL] and p.is_disabled('#galleryOutline')
            crop = pixels(p)
            assert np.allclose(crop[crop.shape[0]//2, crop.shape[1]//2], [134, 45, 26], atol=2)
            p.close()


if __name__ == '__main__':
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=os.environ.get('CHROMIUM'), args=['--disable-gpu'])
        for filename in ('Exemplar-001-4x.html', 'Exemplar-001.html'):
            check(browser, filename)
        flat_image(browser)
        browser.close()
