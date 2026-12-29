"""Compare visible cells and gate percentages to an independent CSV projection."""
import csv
import io
import math
import os

from playwright.sync_api import sync_playwright

from focus_ui import counts
from gating_v03 import ROWS, RULES, download, log_cut
from integration import DEMO, Viewer, applied, idle, until


def projected(page, box, angle):
    # The API box is in full mask pixels, even on the downsampled story.
    left, top, w, h = box
    width, height = page.locator('#field').evaluate('el=>[el.clientWidth,el.clientHeight]')
    c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    scale = min(width/(abs(c)*w + abs(s)*h), height/(abs(s)*w + abs(c)*h))
    rows = []
    for row in ROWS:
        dx = float(row['X_centroid']) + .5 - (left + w/2)
        dy = float(row['Y_centroid']) + .5 - (top + h/2)
        if (0 <= width/2 + scale*(dx*c - dy*s) < width and
                0 <= height/2 + scale*(dx*s + dy*c) < height):
            rows.append(row)
    return rows


def check_counts(page, rows, threshold=1500):
    q = [set() for _ in range(4)]
    for r in rows:
        code = (float(r['CD45']) >= threshold) + 2*(float(r['ECAD']) >= 1500)
        q[code].add(int(r['CellID']))
    assert counts(page) == tuple(map(len, q)), (counts(page), list(map(len, q)))
    assert page.inner_text('#count') == f'{len(rows):,}'
    for code, key in enumerate(('NN', 'PN', 'NP', 'PP')):
        expected = f'{100*len(q[code])/len(rows):.1f}%' if rows else '—'
        assert page.inner_text('#q'+key+' small') == expected
    return q[-1]


def check_story(browser, name):
    with Viewer(DEMO/name, mask=DEMO/'cell.ome.tif', nuclei=DEMO/'nuclei.ome.tif',
                table=DEMO/'quantification.csv', open_browser=False) as viewer:
        page = browser.new_page(viewport={'width':1440, 'height':900})
        errors = []
        page.on('pageerror', lambda exc: errors.append(str(exc)))
        first = [640, 1000, 740, 600]
        setup = viewer.command(gates=RULES, waypoint=0, group='Tissue')
        page.goto(viewer.url)
        applied(viewer, setup)
        idle(page)
        assert page.get_attribute('#cellScope', 'aria-pressed') == 'false'
        page.click('#gateTab')
        page.select_option('#marker', 'CD45')
        page.click('#gate2D')
        page.select_option('#markerY', 'ECAD')
        idle(page)
        check_counts(page, ROWS)
        applied(viewer, viewer.command(viewport=first))
        page.click('#cellScope')
        idle(page)
        local = projected(page, first, 0)
        ids = check_counts(page, local)
        assert 0 < len(ids) < 510
        page.click('#qPP')
        until(lambda: set(viewer.get_selection()) == ids)
        page.uncheck('#gateLock')
        page.fill('#cut', log_cut(1200))
        check_counts(page, local, 1200)
        # Keep the draft and selected IDs as the tissue zoom changes.
        page.click('#plus')
        idle(page)
        left, top, w, h = first
        zoomed = [left+w*.1, top+h*.1, w*.8, h*.8]
        check_counts(page, projected(page, zoomed, 0), 1200)
        assert set(viewer.get_selection()) == ids
        assert page.input_value('#cut') == log_cut(1200)
        # Gates and the CSV still refer to the whole sample.
        page.click('#saveGate')
        idle(page)
        # All cells CSV serializes numeric measurements with JS formatting.
        data = csv.DictReader(io.StringIO(download(page, '#exportAll').decode('utf-8-sig')))
        for r, saved in zip(ROWS, data, strict=True):
            assert all(float(saved[key]) == float(v) for key, v in r.items())
            x, y = float(r['CD45']) >= 1200, float(r['ECAD']) >= 1500
            assert int(saved['CD45p']) == x and int(saved['ECADp']) == y
            assert int(saved['CD45pECADp']) == (x and y)
        page.click('#gate1D')
        idle(page)
        # Switching panel layouts changes the tissue aspect ratio. Frame
        # the same mask box after each resize before comparing counts.
        applied(viewer, viewer.command(viewport=zoomed))
        idle(page)
        in_view = projected(page, zoomed, 0)
        assert page.inner_text('#positive b') == f"{sum(float(r['CD45']) >= 1200 for r in in_view):,}"
        page.click('#gate2D')
        page.select_option('#markerY', 'ECAD')
        turned = [760, 1100, 580, 490]
        applied(viewer, viewer.command(waypoint=3, viewport=turned))
        idle(page)
        rotated = projected(page, turned, -32)
        check_counts(page, rotated, 1200)
        print(name, len(local), 'centroids,', len(ids), 'double positives,', len(rotated), 'in rotated view')
        page.click('#plotTab')
        page.select_option('#xCol','ECAD')
        page.select_option('#yCol','CD45')
        idle(page)
        applied(viewer, viewer.command(viewport=turned))
        idle(page)
        plot_rows = projected(page, turned, -32)
        positive = sum(float(r['CD45']) > 0 and float(r['ECAD']) > 0 for r in plot_rows)
        assert f'{positive:,} plotted' in page.inner_text('#plotTools small')
        page.click('#gridTab')
        idle(page)
        applied(viewer, viewer.command(waypoint=0, viewport=first))
        idle(page)
        listed = projected(page, first, 0)
        assert page.inner_text('#count') == f'{len(listed):,}'
        assert int(page.locator('#body [data-cell]').first.get_attribute('data-cell')) in {
            int(r['CellID']) for r in listed}
        page.click('#gateTab')
        idle(page)
        applied(viewer, viewer.command(viewport=[0, 0, 70, 70]))
        idle(page)
        check_counts(page, [])
        assert page.is_disabled('#gateAuto')
        page.click('#cellScope')
        check_counts(page, ROWS, 1200)
        assert page.is_enabled('#gateAuto')
        page.click('#cellScope')
        page.click('#resetView')
        idle(page)
        assert page.get_attribute('#cellScope', 'aria-pressed') == 'false'
        check_counts(page, ROWS, 1200)
        assert not errors, errors
        page.close()
        print(name, 'passed visible cells, live counts, rotation, empty field, global CSV and reset')


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv('CHROMIUM'), args=['--disable-gpu'])
        for story in ('Exemplar-001-4x.html', 'Exemplar-001.html'):
            check_story(browser, story)
        browser.close()
