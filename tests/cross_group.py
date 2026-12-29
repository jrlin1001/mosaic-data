"""Exercise a pair of Exemplar-001 markers that never share a channel group."""
import os

from playwright.sync_api import sync_playwright

from focus_ui import counts, focus
from gates_browser import headers
from gating_v03 import ROWS, check_cut, gate_button, log_cut
from integration import DEMO, Viewer, applied, idle, until


X, Y = 'CD11B', 'ECAD'
PAIR = 'CD11BpECADp'
RULES = [dict(marker=X, threshold=1200), dict(marker=Y, threshold=1500), dict(pair=[X, Y])]
MARKERS = set(ROWS[0]) - {'CellID', 'X_centroid', 'Y_centroid'}
DOUBLE_POSITIVE = {int(row['CellID']) for row in ROWS
                   if float(row[X]) >= 1200 and float(row[Y]) >= 1500}


def options(page, selector):
    return set(page.locator(selector + ' option').evaluate_all('items => items.map(i => i.value)'))


def check_pair(page):
    assert page.input_value('#marker') == X and page.input_value('#markerY') == Y
    check_cut(page, 1200)
    check_cut(page, 1500, '#cutY')
    assert counts(page) == (2752, 2332, 3507, 2400)


def check_story(browser, story):
    errors = []
    with Viewer(story, mask=DEMO/'cell.ome.tif', table=DEMO/'quantification.csv', open_browser=False) as v:
        page = browser.new_page(viewport={'width': 1440, 'height': 900})
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.goto(v.url)
        until(lambda: v.state()['ready'], 45)
        idle(page)
        assert v.state()['linkGroup'] and v.state()['group'] == 'Tissue'
        assert X not in headers(page) and Y in headers(page)
        page.click('#gateTab')
        assert options(page, '#marker') == MARKERS
        page.select_option('#marker', 'Area')
        assert page.is_disabled('#gateFocus') and page.is_editable('#cut')
        page.select_option('#marker', X)
        page.fill('#cut', log_cut(1200))
        page.select_option('#group', label='Lymphocytes')
        assert page.input_value('#marker') == X
        check_cut(page, 1200)
        assert not {X, Y} & headers(page)

        # Preserve the working pair, including unsaved changes, while the table follows the mix.
        page.click('#gate2D')
        assert MARKERS - {X} <= options(page, '#markerY')
        page.select_option('#markerY', Y)
        page.check('#gateLock')
        page.press('#gate2D', 'ArrowRight')
        assert page.input_value('#markerY') != Y
        page.press('#gate2D', 'ArrowLeft')
        assert page.input_value('#markerY') == Y
        targets = set()
        for _ in range(len(MARKERS) - 1):
            page.click('#gateNext')
            targets.add(page.input_value('#markerY'))
        assert targets == MARKERS - {X} and page.input_value('#markerY') == Y
        page.fill('#cutY', log_cut(1500))
        page.uncheck('#gatePair')
        page.select_option('#group', label='Myeloid')
        assert X in headers(page) and Y not in headers(page)
        check_pair(page)
        page.click('#linkGroup')
        assert MARKERS <= headers(page)
        page.click('#linkGroup')
        assert Y not in headers(page)
        assert page.is_disabled('#cut') and not page.is_checked('#gatePair')
        check_pair(page)
        page.check('#gatePair')
        assert not v.state()['gates']

        # The Y plane can be focused in grayscale without adding it to the saved mix.
        page.click('#gateFocus')
        page.click('#raw')
        focus(page, v, Y)
        assert Y not in v.state()['channels']
        state = applied(v, v.command(group='DNA cycles'))
        assert not {X, Y} & set(state['channels']) and state['linkGroup']
        focus(page, v, Y)
        page.click('#endFocus')
        page.click('#raw')
        assert page.is_checked('#gateLock')
        check_pair(page)
        page.click('#saveGate')
        until(lambda: v.state()['gates'] == RULES)
        assert v.state()['dataset']['gateCounts'][PAIR]['positive'] == len(DOUBLE_POSITIVE)
        page.click('#qPP')
        until(lambda: set(v.get_selection()) == DOUBLE_POSITIVE)

        # Scatter and manager edits must leave the chosen group and linked columns intact.
        page.click('#plotTab')
        page.select_option('#xCol', X)
        page.select_option('#yCol', Y)
        page.select_option('#waypoint', label='All tissue')
        assert page.input_value('#xCol') == X and page.input_value('#yCol') == Y
        page.click('#manageGates')
        gate_button(page, PAIR, 'Edit')
        check_pair(page)
        page.fill('#cutY', log_cut(1900))
        page.press('#cutY', 'Escape')
        check_pair(page)
        assert options(page, '#marker') == MARKERS  # Excludes derived columns.
        assert page.locator('#group option:checked').inner_text() == 'Tissue'
        assert X not in headers(page) and Y in headers(page)
        assert not errors, errors
        page.close()
        print(story.name, 'passed cross-group gating, draft retention, focus, scatter and manager edits')


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv('CHROMIUM'), args=['--disable-gpu'])
        for filename in ('Exemplar-001-4x.html', 'Exemplar-001.html'):
            check_story(browser, DEMO/filename)
        browser.close()
