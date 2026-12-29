"""Compare overlapping regions on both Exemplar-001 images without altering source calls."""
import csv
import io
import math
import os

from playwright.sync_api import sync_playwright

from gating_v03 import BOTH, ROWS, RULES, X, Y, download
from integration import DEMO, Viewer, applied, idle, until
from roi_ui import project_rows


def check_comparison(page, first, second):
    page.locator('#compareTab[aria-pressed=true]').wait_for()
    matrix = page.locator('#cmpMatrix .cmp-row')
    matrix.first.wait_for()
    assert matrix.count() == 2 and page.input_value('#cmpGroup') == 'rois'
    names = ['Core, "A"', 'Edge']
    shared = len(first & second)
    assert page.inner_text('#cmpShared') == f'{shared} shared'
    page.select_option('#cmpMeasure', 'gates')
    calls = {}
    for row in ROWS:
        x, y = float(row['CD45']) >= 1500, float(row['ECAD']) >= 1500
        calls[int(row['CellID'])] = {X: x, Y: y, BOTH: x and y}
    expected = {}
    for i, ids in enumerate([first, second]):
        row = matrix.nth(i)
        assert row.locator('button').first.get_attribute('title') == f'{names[i]} · {len(ids)} cells'
        for marker in (X, Y, BOTH):
            positive = 100 * sum(calls[cid][marker] for cid in ids) / len(ids)
            expected[names[i], marker] = positive
            value = row.locator(f'[data-marker="{marker}"]').inner_text()
            assert value.endswith('%') and abs(float(value[:-1]) - positive) <= .051
    summary = csv.DictReader(io.StringIO(download(page, '#cmpSummaryCsv').decode('utf-8-sig')))
    records = {(r['Population'], r['Marker']): r for r in summary}
    assert set(expected) <= records.keys()
    for (name, marker), rate in expected.items():
        r = records[name, marker]
        assert r['Statistic'] == 'percent positive' and math.isclose(float(r['Value']), rate)
        assert int(r['Cells']) == int(r['Measured']) == len(first if name == names[0] else second)
        if name == names[0]:
            assert [r['A'], r['B']] == names and int(r['Shared']) == shared
            assert int(r['A_n']) == len(first) and int(r['B_n']) == len(second)
            assert math.isclose(float(r['A_value']), rate)
            assert math.isclose(float(r['B_value']), expected[names[1], marker])
        else:
            assert not r['Shared']


def check_story(browser, story):
    with Viewer(DEMO/story, mask=DEMO/'cell.ome.tif', table=DEMO/'quantification.csv',
                open_browser=False) as viewer:
        page = browser.new_page(viewport={'width': 1440, 'height': 900})
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))
        viewport = [720, 1120, 740, 600]
        command = viewer.command(gates=RULES, colorBy='CD45', waypoint=0, viewport=viewport)
        page.goto(viewer.url)
        applied(viewer, command)
        idle(page)
        page.evaluate("""() => {
          window.roiClicks=[];
          document.addEventListener('click', e => {
            if(e.target.id === 'field')window.roiClicks.push([e.offsetX,e.offsetY])
          },true)
        }""")

        def polygon(offset, add=False):
            field = page.locator('#field').bounding_box()
            x = field['x'] + field['width']/2 + offset
            y = field['y'] + field['height']/2
            page.click('#roiButton', modifiers=['Shift'] if add else [])
            page.evaluate('window.roiClicks=[]')
            for dx, dy in [(-92, -78), (92, -78), (92, 78), (-92, 78)]:
                page.mouse.click(x+dx, y+dy)
            page.keyboard.press('Enter')
            page.locator('#roiSummary').wait_for()
            cells, _ = project_rows(page, viewport, 0, page.evaluate('window.roiClicks'))
            return set(cells)

        first = polygon(-46)
        until(lambda: set(viewer.get_selection()) == first)
        second = polygon(46, add=True)
        assert first & second and first - second and second - first
        until(lambda: set(viewer.get_selection()) == first | second)
        regions = viewer.state()['dataset']['rois']
        assert [r['count'] for r in regions] == [len(first), len(second)]
        assert all(r['checked'] and r['area'] > 0 for r in regions)
        assert page.inner_text('#roiManage') == 'ROIs (2)'
        page.click('#roiManage')
        listing = page.locator('#roiList .roiItem')
        assert listing.count() == 2
        colors = listing.evaluate_all("els=>els.map(el=>el.style.getPropertyValue('--roi'))")
        assert len(set(colors)) == 2 and all(colors)
        names = listing.locator('input[type=text]')
        names.first.fill('Core, "A"')
        names.first.press('Enter')
        names.last.fill('Core, "A"')
        names.last.press('Enter')
        assert 'unique' in page.inner_text('#roiNotice') and names.last.input_value() == 'ROI 2'
        names.last.fill('Edge')
        names.last.press('Enter')
        assert f'{len(first | second):,} distinct cells' in page.inner_text('#roiNotice')
        data = csv.DictReader(io.StringIO(download(page, '#roiMembership').decode('utf-8-sig')))
        assert data.fieldnames == ['CellID', 'ROI_Core, "A"', 'ROI_Edge']
        for r, source in zip(data, ROWS, strict=True):
            assert r['CellID'] == source['CellID']
            cid = int(r['CellID'])
            assert int(r['ROI_Core, "A"']) == (cid in first)
            assert int(r['ROI_Edge']) == (cid in second)
        page.uncheck('#roiAll')
        assert all(page.is_disabled('#'+key) for key in ('roiCompareChecked', 'roiUnion', 'roiMembership'))
        listing.first.locator('input[type=checkbox]').check()
        page.click('#roiUnion')
        until(lambda: set(viewer.get_selection()) == first)
        updated = viewer.state()['dataset']['rois']
        assert [r['key'] for r in updated] == [r['key'] for r in regions]
        assert [r['checked'] for r in updated] == [True, False]
        assert [r['name'] for r in updated] == ['Core, "A"', 'Edge']
        page.click('#roiManage')
        page.check('#roiAll')
        page.click('#roiUnion')
        until(lambda: set(viewer.get_selection()) == first | second)
        page.click('#roiManage')
        listing.last.get_by_role('button', name='Select Edge').click()
        until(lambda: set(viewer.get_selection()) == second)
        assert page.inner_text('#roiSelect').startswith('Edge · ')
        page.click('#roiCompare')
        check_comparison(page, first, second)
        page.click('#gridTab')
        page.click('#resetView')
        assert page.inner_text('#roiManage') == 'ROIs (2)'
        page.click('#roiManage')
        listing.last.get_by_role('button', name='Remove Edge').click()
        assert listing.count() == 1
        page.click('#roiDone')
        assert page.inner_text('#roiSelect').startswith('Core, "A" · ')
        page.click('#roiSelect')
        until(lambda: set(viewer.get_selection()) == first)
        assert viewer.state()['gates'] == RULES
        # Changing the full-mask registration updates memberships, leaving
        # the polygon in the same story pixels. Undoing it restores every ID.
        for bounds, count in [('0,0,16,16', 0), ('', len(first))]:
            page.click('#alignment')
            page.fill('#reframe', bounds)
            page.click('#applyBounds')
            assert page.inner_text('#roiSelect').endswith(f'· {count} cells')
            page.click('#roiSelect')
            until(lambda: set(viewer.get_selection()) == (first if count else set()))
        applied(viewer, viewer.update_table([dict(CellID=1, X_centroid=900, Y_centroid=1200, CD45=2000)]))
        assert page.is_hidden('#roiPanel') and viewer.state()['dataset']['rois'] == []
        assert not errors, errors
        page.close()
        print(story, 'passed ROI membership,', len(first), '+', len(second),
              'cells with', len(first & second), 'overlap, union, CSV, Compare and cleanup')


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv('CHROMIUM'), args=['--disable-gpu'])
        for filename in ('Exemplar-001-4x.html', 'Exemplar-001.html'):
            check_story(browser, filename)
        browser.close()
