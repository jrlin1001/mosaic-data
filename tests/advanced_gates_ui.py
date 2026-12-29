"""Review and apply the v1.1 estimators on both Exemplar-001 images."""
import csv
import io
import math
import os

from playwright.sync_api import sync_playwright

from focus_ui import counts
from gating_v03 import RULES, ROWS, check_cut, download, log_cut
from integration import DEMO, Viewer, applied, idle, until


def compare(page, two):
    page.click('#gateCompare')
    page.locator("#compareStatus").filter(has_text="draft only").wait_for(state="visible")
    panel = page.locator('#gateComparison')
    assert panel.is_visible()
    assert panel.locator('tbody tr').count() == (7 if two else 3)
    for score in panel.locator('tr:not([data-method=current]) .gc-score').all_inner_texts():
        matched, total = map(int, score.split('/'))
        assert 0 <= matched <= total == 12
    assert panel.locator('[data-method=mixture] button').is_visible()
    return panel


def check_story(browser, story):
    with Viewer(story, mask=DEMO/'cell.ome.tif', table=DEMO/'quantification.csv', open_browser=False) as viewer:
        page = browser.new_page(viewport={'width': 1366, 'height': 768})
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)))
        cmd = viewer.command(gates=RULES, ids=[4278], group='Tissue')
        page.goto(viewer.url)
        applied(viewer, cmd)
        idle(page)
        assert page.get_attribute('#toggleInspector', 'aria-pressed') == 'false'
        page.click('#gateTab')
        page.select_option('#marker', 'ECAD')
        assert page.is_hidden('#gateOdds')
        saved = download(page, '#exportAll')
        panel = compare(page, False)
        panel.locator('[data-method=mixture] button').click()
        assert page.input_value('#gateMethod1') == 'mixture'
        assert page.inner_text('#positive b') == '6,400'
        check_cut(page, math.exp(7.250834373316492))
        page.click('#gateRevert')
        page.select_option('#marker', 'CD11B')
        before = page.input_value('#cut')
        page.click('#gateAuto')
        assert page.is_visible('#gateAdvice.warning') and page.input_value('#cut') == before
        page.select_option('#marker', 'CD45')
        page.click('#gate2D')
        page.select_option('#markerY', 'ECAD')
        page.uncheck('#gateLock')
        odds = page.locator('#gateOdds')
        assert odds.inner_text() == 'OR 0.190'
        page.click('#swapGate')
        assert odds.inner_text() == 'OR 0.190'
        page.click('#swapGate')
        page.check('#gateLock')
        panel = compare(page, True)
        assert '0.190' in panel.locator('[data-method=current]').inner_text()
        assert '22.4%' in panel.locator('[data-method=conditional]').inner_text()
        assert '0.473' in panel.locator('[data-method=negative]').inner_text()
        assert panel.locator('[data-method=coexpress] .gc-skip').is_visible()
        assert viewer.state()['gates'] == RULES
        panel.locator('[data-method=negative] button').click()
        check_cut(page, 4721.672403217213, '#cutY')
        assert counts(page) == (8609, 2176, 184, 22) and odds.inner_text() == 'OR 0.473'
        assert 'P99' in page.inner_text('#gateAdvice')
        page.click('#gateOptions')
        page.select_option('#gateReference', '0')
        page.click('#gateOptionsClose')
        page.click('#gateAuto')
        check_cut(page, 5183.481160837647, '#cutY')
        assert counts(page) == (8705, 2185, 88, 13)
        page.click('#gateOptions')
        page.select_option('#gateReference', '1')
        page.select_option('#gateNegMode', 'mad')
        page.click('#gateOptionsClose')
        page.click('#gateAuto')
        check_cut(page, 1867.8500400842815, '#cutY')
        assert counts(page) == (4604, 1846, 4189, 352)
        page.select_option('#gateMethod', 'mixture')
        page.click('#gateAuto')
        assert counts(page) == (2966, 1625, 5827, 573)
        assert page.is_checked('#gateLock')
        check_cut(page, 1500)
        assert download(page, '#exportAll') == saved
        page.click('#gateRevert')
        applied(viewer, viewer.command(waypoint=0, viewport=[1034, 1051, 60, 60]))
        idle(page)
        page.click('#cellScope')
        idle(page)
        nn, pn, np, pp = counts(page)
        assert 2 <= nn+pn+np+pp < len(ROWS)
        if pn*np and nn*pp:
            measured = float(odds.inner_text().split()[1])
            assert math.isclose(measured, nn*pp/(pn*np), abs_tol=.0051)
        else:
            assert odds.inner_text() == ('OR 0' if pn*np else 'OR ∞' if nn*pp else 'OR —')
        page.select_option('#gateMethod', 'conditional')
        page.click('#gateAuto')
        assert page.is_visible('#gateAdvice.warning') and counts(page) == (nn, pn, np, pp)
        page.click('#cellScope')
        idle(page)
        # Conditional estimates and counts do not opt into a child column.
        applied(viewer, viewer.command(gates=RULES[:2]))
        idle(page)
        assert not page.is_checked('#gatePair')
        page.select_option('#gateMethod', 'conditional')
        page.click('#gateAuto')
        assert not page.is_checked('#gatePair')
        check_cut(page, 1528.4954806731398, '#cutY')
        assert counts(page) == (3508, 1705, 5285, 493)
        assert '493 / 2,198' in page.inner_text('#gateAdvice') and odds.inner_text() == 'OR 0.192'
        assert viewer.get_selection() == [4278] and viewer.state()['gates'] == RULES[:2]
        page.check('#gatePair')  # Explicit opt-in still works.
        page.click('#saveGate')
        until(lambda: viewer.state()['dataset']['gateCounts'].get('CD45pECADp', {}).get('positive') == 493)
        out = csv.DictReader(io.StringIO(download(page, '#exportAll').decode('utf-8-sig')))
        expected = set()
        for r, row in zip(ROWS, out, strict=True):
            x, y = float(r['CD45']) >= 1500, float(r['ECAD']) >= 1528.4954806731398
            assert int(row['CD45p']) == x and int(row['ECADp']) == y
            assert int(row['CD45pECADp']) == (x and y)
            if x and y:
                expected.add(int(r['CellID']))
        page.click('#gateManage')
        assert page.inner_text('#gmBody [data-gate="CD45pECADp"] small') == 'OR 0.192'
        page.click('#gmClose')
        page.click('#qPP')
        until(lambda: set(viewer.get_selection()) == expected)
        assert not errors, errors
        page.close()
        print(story.name, 'passed negative references, parent gate, mixtures, comparison, odds ratio and 10,991 CSV calls')


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv('CHROMIUM'), args=['--disable-gpu'])
        for name in ('Exemplar-001-4x.html', 'Exemplar-001.html'):
            check_story(browser, DEMO/name)
        browser.close()
