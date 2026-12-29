"""Verify ROI exchange and scoped analysis in the extracted desktop application."""
import csv
import io
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import sync_playwright

from gating_v03 import ORIGINAL, ROWS, RULES, download
from integration import DEMO, Viewer, applied, idle, until
from test_demo_rois import EXPECTED, memberships, demo


EXPECTED_IDS = memberships()
ALL_IDS = set().union(*EXPECTED_IDS.values())


def members(page):
    data = download(page, '#roiMembership')
    reader = csv.DictReader(io.StringIO(data.decode('utf-8-sig')))
    assert reader.fieldnames == ['CellID'] + ['ROI_'+name for name in EXPECTED]
    observed = {key: set() for key in EXPECTED}
    for row, source in zip(reader, ROWS, strict=True):
        assert row['CellID'] == source['CellID']
        for key in EXPECTED:
            if row['ROI_'+key] == '1':
                observed[key].add(int(row['CellID']))
    assert observed == EXPECTED_IDS


def check_scope(p, v):
    p.click('#roiAnalyze')
    until(lambda: v.state()['dataset']['roiScope'])
    assert p.inner_text('#count') == '1,492'
    p.click('#gateTab')
    p.select_option('#marker', 'CD45')
    wanted = {int(r['CellID']) for r in ROWS if float(r['CD45']) >= 1500} & ALL_IDS
    assert p.inner_text('#positive b') == f'{len(wanted):,}'
    p.click('#plus')
    idle(p)
    assert p.inner_text('#positive b') == f'{len(wanted):,}'
    p.click('#roiMenu')
    p.uncheck('#roiAll')
    p.locator('#roiList input[type=checkbox]').first.check()
    p.click('#roiAnalyze')
    assert p.inner_text('#count') == '406'
    assert p.inner_text('#positive b') == '306'
    assert len(list(csv.DictReader(io.StringIO(download(p, '#exportAll').decode('utf-8-sig'))))) == 10991
    p.click('#umapTab')
    p.click('#joinExample')
    p.click('#joinApply')
    p.wait_for_function("document.querySelector('#umapInfo').textContent.startsWith('406 plotted')")
    p.click('#cellScope')
    p.wait_for_function("document.querySelector('#umapInfo').textContent.startsWith('10,991 plotted')")
    p.click('#roiMenu')
    p.check('#roiAll')
    p.click('#roiCompareChecked')
    assert p.input_value('#cmpGroup') == 'rois'
    assert p.locator('#cmpMatrix .cmp-row').count() == 4
    p.select_option('#cmpReference', label='Mixed interface')
    assert p.inner_text('#cmpShared') == '99 shared'
    p.click('#cmpA')
    until(lambda: set(v.get_selection()) == EXPECTED_IDS['CD45-rich field'])


def workspace(browser, temporary):
    paths = []
    errors = []
    with Viewer(DEMO/'Exemplar-001-4x-ROIs.html', mask=DEMO/'cell.ome.tif',
                table=DEMO/'quantification.csv', open_browser=False) as v:
        p = browser.new_page(viewport={'width': 1500, 'height': 925})
        p.on('pageerror', lambda exc: errors.append(str(exc)))
        command = v.command(gates=RULES[:2])
        p.goto(v.url)
        ds = applied(v, command)['dataset']
        idle(p)
        assert ds['scale'] == [4, 4] and ds['maskSize'] == [2511, 3139]
        assert [r['count'] for r in ds['rois']] == [406, 221, 451, 513]
        assert [r['type'] for r in ds['rois']] == ['box', 'ellipse', 'polygon', 'polygon']
        assert all(r['waypoint'] == 2 for r in ds['rois'])
        p.click('#roiMenu')
        members(p)
        assert '1,492 distinct' in p.inner_text('#roiNotice')
        for fmt in ('csv', 'geojson', 'qupath'):
            p.select_option('#roiFormat', fmt)
            target = temporary / ('regions.'+('qupath.geojson' if fmt == 'qupath' else fmt))
            target.write_bytes(download(p, '#roiSave'))
            paths.append(target)
        p.select_option('#roiFrame', 'story')
        p.select_option('#roiFormat', 'csv')
        reduced = list(csv.DictReader(io.StringIO(download(p, '#roiSave').decode())))
        source = list(csv.DictReader(io.StringIO(paths[0].read_text(encoding='utf8'))))
        for small, native in zip(reduced, source, strict=True):
            assert all(float(small[k])*4 == float(native[k]) for k in ('x', 'y'))
        p.select_option('#roiFrame', 'source')
        # A membership file or malformed geometry must not add any shapes.
        p.set_input_files('#roiFile', dict(name='membership.csv', mimeType='text/csv',
                                           buffer=b'CellID,ROI_Test\n1,1\n'))
        p.locator('#roiStatus.error').wait_for()
        assert p.locator('#roiList .roiItem').count() == 4
        check_scope(p, v)
        p.click('#openFiles')
        p.click('#demoFull')
        idle(p)
        until(lambda: v.state()['dataset']['scale'] == [1, 1])
        p.click('#roiMenu')
        assert p.locator('#roiList .roiItem').count() == 0
        p.set_input_files('#roiFile', paths[0])
        p.locator('#roiList .roiItem').nth(3).wait_for()
        members(p)
        p.click('#roiUnion')
        until(lambda: set(v.get_selection()) == ALL_IDS)
        p.click('#openFiles')
        p.click('#demoLow')
        idle(p)
        p.click('#roiMenu')
        p.set_input_files('#roiFile', paths[1])
        p.locator('#roiList .roiItem').nth(3).wait_for()
        members(p)
        p.locator('#roiList input[type=search]').first.fill('Review')
        p.locator('#roiList input[type=search]').first.press('Enter')
        p.select_option('#roiFormat', 'geojson')
        result = json.loads(download(p, '#roiSave'))
        assert result['features'][0]['properties']['category'] == 'Review'
        p.click('#roiDone')
        p.click('#openFiles')
        p.click('#demoRois')
        idle(p)
        p.click('#roiMenu')
        assert p.locator('#roiList .roiItem').count() == 4
        p.close()
    assert not errors, errors
    assert (DEMO/'quantification.csv').read_bytes() == ORIGINAL
    print('Verified ROI demo, exact 10,991 memberships, 1,492 unique, scoped gates, UMAP and Compare.')
    return paths


def viewer_reads_exports(browser, paths, temporary):
    # Run the unmodified Viewer shipped in the public, offline Exemplar demo.
    p = browser.new_page(offline=True, viewport={'width': 1450, 'height': 900})
    p.on('dialog', lambda d: d.accept())
    errors = []
    p.on('pageerror', lambda exc: errors.append(str(exc)))
    for path in paths:
        # Each Viewer story can retain an editing session. Open a fresh copy.
        clean = temporary/(path.name+'-native.html')
        clean.write_bytes((DEMO/'Exemplar-001.html').read_bytes())
        print('Checking full-resolution Viewer import of', path.name)
        p.goto(clean.resolve().as_uri())
        p.wait_for_function('()=>!!im&&!dirty&&!waiting')
        p.click('#roiManager')
        p.set_input_files('#roiFile', path)
        p.click('#appendRegions')
        p.wait_for_function('()=>marks.length>0')
        assert p.evaluate('marks.length===4&&marks[3].holes.length===1'), p.evaluate('marks.map(m=>m.name)')
        p.click('#roiManager')
        exported = csv.DictReader(io.StringIO(download(p, '#roiCSV').decode('utf-8-sig')))
        expected = csv.DictReader(io.StringIO(demo.csv_text()))
        for row, original in zip(exported, expected, strict=True):
            # Viewer appends to the active waypoint.
            assert dict(row, waypoint=original['waypoint']) == original
    assert not errors, errors
    p.close()
    print('Native Viewer read 4× Data exports in Mosaic CSV, GeoJSON and QuPath formats.')


if __name__ == '__main__':
    with sync_playwright() as playwright, TemporaryDirectory() as directory:
        chromium = playwright.chromium.launch(executable_path=os.environ.get('CHROMIUM'), args=['--disable-gpu'])
        folder = Path(directory)
        viewer_reads_exports(chromium, workspace(chromium, folder), folder)
        chromium.close()
