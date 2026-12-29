"""Check that Reset view restores the workspace without changing the analysis."""
import json
import math
import os

from playwright.sync_api import sync_playwright

from focus_ui import counts
from gating_v03 import ORIGINAL, RULES, X, download, gate_button, log_cut
from integration import DEMO, Viewer, applied, idle, until
from overview_ui import height, width


def dimensions(page):
    """Measure the real panes so a stale divider label cannot hide a failure."""
    return (width(page, '#sidebar'), width(page, '#overview'), height(page, '#overview'),
            width(page, '#field'), height(page, '#field'), width(page, '.ge-left'))


def check_summary(page, draft, counts_first):
    assert page.get_attribute('#gateCountMode', 'aria-pressed') == str(counts_first).lower()
    assert counts(page) == draft
    assert page.inner_text('#qPP small') == f'{100*draft[-1]/sum(draft):.1f}%'
    # Verify the emphasis on the rendered quadrant.
    number, percent = page.locator('#qPP b, #qPP small').evaluate_all(
        'nodes => nodes.map(node => parseFloat(getComputedStyle(node).fontSize))')
    assert number > percent if counts_first else percent > number


def check_story(browser, filename):
    with Viewer(DEMO/filename, mask=DEMO/'cell.ome.tif', nuclei=DEMO/'nuclei.ome.tif',
                table=DEMO/'quantification.csv', open_browser=False) as viewer:
        page = browser.new_page(viewport={'width':1440, 'height':900})
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))
        setup = viewer.command(gates=RULES)
        page.goto(viewer.url)
        initial = applied(viewer, setup)
        idle(page)

        # Leave a resize preference in an inactive tab.
        cells = (width(page, '#overview'), height(page, '#drawer'))
        page.press('#divider', 'ArrowRight')
        page.press('#drawerDivider', 'ArrowUp')
        assert width(page, '#overview') > cells[0] and height(page, '#drawer') > cells[1]
        page.click('#gateTab')
        page.click('#gateManage')
        gate_button(page, X, 'Approve')
        gate_button(page, X, 'Lock')
        page.click('#gmClose')
        page.select_option('#marker', 'CD45')
        page.click('#gate2D')
        page.select_option('#markerY', 'ECAD')
        page.check('#gateLock')
        page.click('#qPP')
        until(lambda: len(viewer.get_selection()) == 510)
        selected = viewer.get_selection()
        saved = download(page, '#exportAll')
        page.fill('#cutY', log_cut(3906.315))
        draft = counts(page)
        assert page.is_visible('#gateRevert') and draft[-1] != 510
        check_summary(page, draft, counts_first=False)

        # Capture the starting waypoint at this layout's image size.
        page.click('#home')
        idle(page)
        until(lambda: abs(viewer.state()['viewport'][2] - 625) < 1)
        camera = viewer.state()['viewport']
        baseline = dimensions(page)
        for selector, key in (('#sidebarDivider', 'ArrowLeft'), ('#divider', 'ArrowRight'),
                              ('#heightDivider', 'ArrowDown'), ('#drawerDivider', 'ArrowUp'),
                              ('#controlDivider', 'ArrowLeft')):
            page.press(selector, key)
        assert dimensions(page) != baseline
        page.select_option('#waypoint', '3')
        page.select_option('#group', label='Epithelial')
        page.click('#plus')
        page.click('#nucleus')
        page.select_option('#mode', 'fill')
        page.press('#alpha', 'End')
        page.click('#gateCountMode')
        check_summary(page, draft, counts_first=True)
        page.click('#gateFocus')
        page.select_option('#gateFilter', 'both')
        page.click('#visible')
        page.click('#raw')
        page.click('#splitView')
        page.click('#toggleSidebar')
        page.click('#expand')
        until(lambda: viewer.state()['imageOnly'] and not viewer.state()['dataset']['splitView'])
        assert page.is_hidden('#sidebar') and page.is_hidden('#gateScatter')

        page.click('#resetView')
        page.locator('#gateScatter').wait_for(state='visible')
        idle(page)
        until(lambda: math.dist(viewer.state()['viewport'], camera) < 1)
        state = viewer.state()
        assert dimensions(page) == baseline
        assert state['dataset']['sidebarVisible'] and state['dataset']['splitView']
        assert state['dataset']['focusChannel'] is None and page.is_visible('#mixPanel')
        for key in ('waypoint', 'channels', 'group', 'mask', 'mode', 'opacity', 'visible', 'imageOnly'):
            assert state[key] == initial[key], (key, state[key], initial[key])
        assert page.input_value('#gateFilter') == 'all'
        check_summary(page, draft, counts_first=False)
        assert page.input_value('#marker') == 'CD45' and page.input_value('#markerY') == 'ECAD'
        assert page.is_checked('#gateLock') and page.is_visible('#gateRevert')
        assert page.input_value('#cutY') == log_cut(3906.315)
        assert state['gates'] == RULES and state['ids'] == selected
        assert download(page, '#exportAll') == saved
        page.click('#gateManage')
        doc = json.loads(download(page, '#gmJson'))
        assert doc['locks'] == doc['approved'] == ['CD45'] and doc['gates'] == RULES
        page.click('#gmClose')
        page.click('#gridTab')
        idle(page)
        assert (width(page, '#overview'), height(page, '#drawer')) == cells

        # A reset from a compact, collapsed drawer also restores its hidden controls.
        page.set_viewport_size({'width':900, 'height':820})
        page.click('#plotTab')
        idle(page)
        tools = width(page, '#plotTools')
        page.press('#plotDivider', 'ArrowRight')
        assert width(page, '#plotTools') > tools
        page.click('#collapse')
        page.click('#resetView')
        idle(page)
        assert page.is_visible('#plot') and width(page, '#plotTools') == tools
        assert viewer.get_selection() == selected and viewer.state()['gates'] == RULES
        assert (DEMO/'quantification.csv').read_bytes() == ORIGINAL
        assert not errors, errors
        page.close()
        print(filename, 'passed reset of layout and view with selections, drafts, locks and CSV intact')


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv('CHROMIUM'), args=['--disable-gpu'])
        for name in ('Exemplar-001-4x.html', 'Exemplar-001.html'):
            check_story(browser, name)
        browser.close()
