"""Verify 2D Auto against whole-cell Exemplar-001 in both image resolutions."""
import csv
import io
import os

from playwright.sync_api import sync_playwright

from focus_ui import counts
from gating_v03 import RULES, ROWS, check_cut, download, log_cut
from integration import DEMO, Viewer, applied, idle, until


def check_story(browser, story):
    with Viewer(story, mask=DEMO/'cell.ome.tif', table=DEMO/'quantification.csv', open_browser=False) as viewer:
        page = browser.new_page(viewport={'width': 1440, 'height': 900})
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))
        pending = viewer.command(gates=RULES, group='Tissue', ids=[4278])
        page.goto(viewer.url)
        applied(viewer, pending)
        idle(page)
        page.click('#gateTab')
        page.select_option('#marker', 'CD45')
        assert page.is_hidden('#gateMethod')
        page.click('#gate2D')
        page.select_option('#markerY', 'ECAD')
        page.check('#gateLock')
        assert page.input_value('#gateMethod') == 'detect'
        original = (3396, 1688, 5397, 510)
        assert counts(page) == original
        saved = download(page, '#exportAll')
        advice = page.locator('#gateAdvice')
        page.click('#gateAuto')
        assert 'Exclusive' in advice.inner_text() and '28.6%' in advice.inner_text() and '69.1%' in advice.inner_text()
        check_cut(page, 1500)
        check_cut(page, 1355.6619730611615, '#cutY')
        assert counts(page) == (2716, 1570, 6077, 628)
        assert page.is_checked('#gateLock') and viewer.state()['gates'] == RULES
        assert download(page, '#exportAll') == saved
        page.click('#gateRevert')
        assert advice.is_hidden() and counts(page) == original
        page.select_option('#gateMethod', 'coexpress')
        page.click('#gateAuto')
        assert 'warning' in advice.get_attribute('class') and 'unsupported' in advice.inner_text()
        assert counts(page) == original and page.is_hidden('#gateRevert')
        page.select_option('#gateMethod', 'exclusive')
        page.click('#gateAuto')
        assert counts(page) == (2716, 1570, 6077, 628)
        page.click('#gateRevert')
        applied(viewer, viewer.command(waypoint=0, viewport=[1034, 1051, 60, 60]))
        idle(page)
        page.click('#cellScope')
        idle(page)
        field = counts(page)
        assert 2 <= sum(field) and min(field[0]+field[2], field[1]+field[3]) < 20, field
        page.click('#gateAuto')
        assert 'at least 20' in advice.inner_text() and counts(page) == field
        page.click('#cellScope')
        assert counts(page) == original
        page.select_option('#gateMethod', 'independent')
        page.click('#gateAuto')
        check_cut(page, 1500)
        assert advice.is_hidden() and page.is_visible('#gateRevert')
        page.click('#gateRevert')
        page.uncheck('#gateLock')
        page.select_option('#marker', 'CD11B')
        page.select_option('#markerY', 'CD16')
        page.fill('#cut', log_cut(1500))
        page.select_option('#gateMethod', 'coexpress')
        page.click('#gateAuto')
        assert 'Co-express' in advice.inner_text()
        check_cut(page, 1500)
        check_cut(page, 615.6657525007474, '#cutY')
        assert counts(page) == (6637, 371, 2385, 1598)
        assert viewer.state()['gates'] == RULES and viewer.get_selection() == [4278]
        assert download(page, '#exportAll') == saved
        assert not page.is_checked('#gatePair')
        page.click('#saveGate')
        until(lambda: 'CD16p' in viewer.state()['dataset']['gateCounts'])
        columns = list(ROWS[0]) + ['CD45p', 'ECADp', 'CD45pECADp', 'CD11Bp', 'CD16p']
        assert viewer.state()['dataset']['columns'] == columns
        assert counts(page)[3] == 1598
        output = csv.DictReader(io.StringIO(download(page, '#exportAll').decode('utf-8-sig')))
        assert output.fieldnames == columns
        for cell, row in zip(ROWS, output, strict=True):
            x, y = float(cell['CD11B']) >= 1500, float(cell['CD16']) >= 615.6657525007474
            assert row['CD11Bp'] == str(int(x)) and row['CD16p'] == str(int(y))
            assert all(float(row[key]) == float(value) for key, value in cell.items())
            assert row["CD45pECADp"] == str(int(float(cell["CD45"]) >= 1500 and float(cell["ECAD"]) >= 1500))
        assert not errors, errors
        page.close()
        print(story.name, 'passed 2D Auto, both directions, field support, X lock, preview and 10,991 CSV rows')


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv('CHROMIUM'), args=['--disable-gpu'])
        for name in ('Exemplar-001-4x.html', 'Exemplar-001.html'):
            check_story(browser, DEMO/name)
        browser.close()
