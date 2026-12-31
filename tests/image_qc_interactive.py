"""Exercise interactive image QC with real Exemplar-001 pixels and full-size labels."""
import base64
import io
import os

import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright
import tifffile as tif

from gating_v03 import download
from image_qc_ui import foreground, report, stats, story_pixels
from integration import DEMO, Viewer, applied, idle, until


STORY = DEMO / 'Exemplar-001-4x-ROIs.html'
MASK = DEMO / 'cell.ome.tif'
MARKERS = ['ECAD', 'CD45']


def settings(p):
    p.click('#iqSettings summary')
    assert '4 checked ROIs' in p.inner_text('#iqInfo')
    p.select_option('#iqMode', 'pick')
    for box in p.locator('#iqChoices input').all():
        if box.input_value() not in MARKERS:
            box.uncheck()
    assert p.locator('#iqChoices :checked').count() == 2
    # An unreported marker can still determine the shared tissue mask.
    p.select_option('#iqFilter', 'tissue')
    p.select_option('#iqRef', 'DNA_6')
    rows, pairs = report(p, 'both', 5, 10)
    assert {r['Channel'] for r in rows} == set(MARKERS)
    assert all(r['Filter'].startswith('DNA_6 > ') for r in rows)
    assert len(pairs) == 15 and p.is_disabled('#iqCyclesCsv')
    return rows, pairs


def check_filtered(rows, pairs, planes, include):
    slide = [r for r in rows if r['Scope'] == 'slide']
    assert len(slide) == 2 and 0 < include.sum() < include.size
    for row in slide:
        assert int(row['RegionSamples']) == include.size
        stats(row, np.where(include, planes[row['Channel']], np.nan), 8)
    pair, = (r for r in pairs if r['Scope'] == 'slide' and r['ChannelA'] != r['ChannelB'])
    assert int(pair['N']) == include.sum()
    expected = np.corrcoef([planes[name][include] for name in MARKERS])[0, 1]
    np.testing.assert_allclose(float(pair['Pearson']), expected, atol=1e-9)


def display(p):
    before = download(p, '#iqSummaryCsv')
    p.select_option('#iqMetric', 'range')
    assert 'P99 − P01' in p.inner_text('.iqSummary h3')
    p.click('#iqTabs [data-tab="channels"]')
    p.select_option('#iqRegion', '1')
    assert 'CD45-rich field' in p.inner_text('.iqActive > h3')
    assert p.locator('.iqCard:visible').count() == 2
    p.click('#iqDisplay')
    limits = p.locator('.iqCard:has(img[alt="CD45"]) .iqExpand + div span:last-child')
    assert len(set(limits.all_text_contents())) > 1
    p.select_option('#iqContrast', 'shared')
    p.select_option('#iqWindow', 'p05,p95')
    assert len(set(limits.all_text_contents())) == 1 and limits.count() == 5
    path = p.locator('.iqActive .iqHist path:last-child').first
    initial = path.get_attribute('d')
    p.check('#iqLogX')
    log_x = path.get_attribute('d')
    p.uncheck('#iqLogY')
    assert len({initial, log_x, path.get_attribute('d')}) == 3
    p.select_option('#iqTile', 'meanGradient')
    tiles = p.locator('.iqActive .iqCard').first.locator('.iqMap [data-tile]')
    assert tiles.count() == 64 and tiles.first.get_attribute('title').startswith('Local gradient')
    p.click('#iqTabs [data-tab="compare"]')
    p.select_option('#iqMarker', '1')
    assert p.locator('#iqCompare .iqMatch img[alt="CD45"]:visible').count() == 5
    assert p.locator('#iqCompare .iqHist path[fill=none]').count() == 5
    assert download(p, '#iqSummaryCsv') == before
    p.click('#iqDisplay')


def pair_detail(p):
    p.click('#iqTabs [data-tab="correlation"]')
    p.click('.iqActive .iqPair[title^="ECAD × CD45"]')
    assert 'CD45-rich field' in p.inner_text('#iqInspection h3')
    assert p.is_hidden('#iqOverlay') and p.is_visible('#iqLocate')
    images = p.locator('#iqInspection .iqPairs img')
    assert images.count() == 4
    channels = []
    for image in images.all()[:3]:
        data = base64.b64decode(image.get_attribute('src').split(',')[1])
        channels.append(np.asarray(Image.open(io.BytesIO(data))))
    x, y, overlay = channels
    assert overlay[:, :, 3].any()
    np.testing.assert_array_equal(overlay[:, :, 1], x[:, :, 0])
    np.testing.assert_array_equal(overlay[:, :, 0], y[:, :, 0])
    assert not overlay[:, :, 2].any()
    p.click('#iqBack')
    assert p.is_hidden('#iqDetail') and p.is_visible('#imageQc')


def segmented(p, planes):
    p.click('#iqSettings summary')
    p.select_option('#iqFilter', 'mask')
    assert p.is_hidden('#iqRef') and p.is_disabled('#iqHtml')
    # A second image cannot inherit the current slide's mask.
    p.set_input_files('#iqFiles', STORY)
    assert p.input_value('#iqFilter') == 'all' and p.locator('#iqFilter option[value=mask]:disabled').count() == 1
    p.click('#iqClear')
    p.select_option('#iqFilter', 'mask')
    rows, pairs = report(p, 'slide', 1, 2)
    assert all(r['Filter'] == 'cell labels' for r in rows)
    labels = tif.imread(MASK)
    h, w = planes['ECAD'].shape
    y = np.minimum(np.arange(h)*4 + 2, labels.shape[0]-1)
    x = np.minimum(np.arange(w)*4 + 2, labels.shape[1]-1)
    include = labels[np.ix_(y, x)] > 0
    check_filtered(rows, pairs, planes, include)
    return int(include.sum())


def navigate(p, v):
    p.click('#iqTabs [data-tab="channels"]')
    p.locator('.iqActive .iqExpand').first.click()
    tiles = p.locator('#iqInspection .iqMap button')
    assert tiles.count() == 64
    p.uncheck('#iqOverlay input')
    assert tiles.first.is_hidden()
    p.check('#iqOverlay input')
    # Tile 27 is column 3, row 3. Its bounds are rounded down in story
    # coordinates, then projected to the full-resolution mask.
    p.click('#iqInspection [data-tile="27"]')
    assert p.is_hidden('#iqDetail') and p.is_hidden('#imageQc')
    def center():
        x, y, w, h = v.state()['viewport']
        return np.allclose([x+w/2, y+h/2], [(628*3//8 + 628*4//8)*2, (785*3//8 + 785*4//8)*2])
    until(center)
    p.click('#imageQcButton')
    assert p.is_visible('#iqReport') and p.input_value('#iqFilter') == 'mask'
    p.click('#iqDone')
    assert p.is_hidden('#imageQc')


def test_controls(browser):
    planes = story_pixels(STORY)
    with Viewer(STORY, mask=MASK, table=DEMO/'quantification.csv', open_browser=False) as v:
        errors = []
        p = browser.new_page(viewport={'width': 1366, 'height': 768})
        p.on('pageerror', lambda error: errors.append(str(error)))
        command = v.command(waypoint=0, ids=[2221], channels=['DNA_6'])
        p.goto(v.url)
        applied(v, command)
        idle(p)
        p.click('#imageQcButton')
        rows, pairs = settings(p)
        dna = planes['DNA_6']
        included = dna > int(rows[0]['Filter'].split('> ')[1])
        np.testing.assert_allclose(included.mean(), foreground(dna.ravel()))
        check_filtered(rows, pairs, planes, included)
        display(p)
        pair_detail(p)
        labeled = segmented(p, planes)
        navigate(p, v)
        assert v.get_selection() == [2221]
        p.close()
        assert not errors, errors
        print('Verified QC controls, shared display, overlays, tiles and navigation,',
              int(included.sum()), 'tissue and', labeled, 'labeled positions')


if __name__ == '__main__':
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=os.environ.get('CHROMIUM'), args=['--disable-gpu'])
        test_controls(chromium)
        chromium.close()
