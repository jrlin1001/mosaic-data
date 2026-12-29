"""Exercise one-click X/Y swaps without rewriting the Exemplar-001 gates."""
import os

from playwright.sync_api import sync_playwright

from focus_ui import counts, pixels
from gating_v03 import BOTH, ROWS, RULES, download, log_cut
from integration import DEMO, Viewer, applied, idle, until


SELECTED = {int(r['CellID']) for r in ROWS if float(r['CD45']) >= 1500 and float(r['ECAD']) >= 1500}


def gate_axis(page, suffix):
    return tuple(page.input_value('#' + name + suffix)
                 for name in ('marker', 'cut', 'gateScale', 'gateOp'))


def check_gates(page, viewer, saved):
    page.click('#gate2D')
    page.select_option('#markerY', 'ECAD')
    page.check('#gateLock')
    assert page.is_visible('#swapGate') and page.is_disabled('#swapGate')
    page.uncheck('#gateLock')
    page.click('#qPP')
    until(lambda: set(viewer.get_selection()) == SELECTED)

    # Swapping an applied AND gate changes the plot, never its output column.
    page.click('#swapGate')
    assert counts(page) == (3396, 5397, 1688, 510)
    assert page.inner_text('#pairName') == BOTH
    assert page.is_hidden('#gateRevert')
    assert download(page, '#exportAll') == saved
    page.click('#swapGate')
    assert counts(page) == (3396, 1688, 5397, 510)

    # Deliberately use different cutoffs, comparisons and axis scales.
    page.select_option('#gateScale', 'raw')
    page.select_option('#gateOp', '>')
    page.fill('#cut', log_cut(872.0919))
    page.fill('#cutY', log_cut(3906.315))
    x, y = gate_axis(page, ''), gate_axis(page, 'Y')
    assert x == ('CD45', log_cut(872.0919), 'raw', '>')
    assert y == ('ECAD', log_cut(3906.315), 'ln', '>=')
    before = pixels(page, '#gateScatter')
    page.click('#swapGate')
    assert (gate_axis(page, ''), gate_axis(page, 'Y')) == (y, x)
    assert counts(page) == (5619, 448, 4706, 218)
    assert page.is_visible('#gateRevert') and pixels(page, '#gateScatter') != before
    assert set(viewer.get_selection()) == SELECTED
    page.click('#swapGate')
    assert (gate_axis(page, ''), gate_axis(page, 'Y')) == (x, y)
    assert counts(page) == (5619, 4706, 448, 218)
    assert pixels(page, '#gateScatter') == before
    page.click('#gateRevert')


def check_scatter(page, viewer):
    page.click('#plotTab')
    page.select_option('#xCol', 'CD45')
    page.select_option('#yCol', 'ECAD')
    page.select_option('#plotScale', 'ln')
    page.check('#plotRawTicks')

    def swap(x, y):
        page.click('#swapPlot')
        canvas = pixels(page, '#plot')
        assert (page.input_value('#xCol'), page.input_value('#yCol')) == (x, y)
        assert page.inner_text('#plotXLabel').endswith(x) and page.inner_text('#plotYLabel').endswith(y)
        assert page.input_value('#plotScale') == 'ln' and page.is_checked('#plotRawTicks')
        assert set(viewer.get_selection()) == SELECTED
        return canvas

    before = pixels(page, '#plot')
    assert swap('ECAD', 'CD45') != before
    # Fixed measurement colors isolate threshold lines from gate-based point colors.
    # Compare the same scatter pixels with both axis cutoffs, CD45 alone and no gates.
    def scatter_pixels(rules):
        state = applied(viewer, viewer.command(gates=rules, colorBy='CD45'))
        assert state['gates'] == rules and set(viewer.get_selection()) == SELECTED
        result = []
        for mode in ('table', 'density'):
            page.select_option('#plotInk', mode)
            result.append(pixels(page, '#plot'))
        assert result[0] != result[1]
        return result

    baseline = scatter_pixels([])
    assert scatter_pixels(RULES[:1]) == baseline
    assert scatter_pixels(RULES) == baseline
    assert swap('CD45', 'ECAD') == before
    page.set_viewport_size({'width': 900, 'height': 720})
    idle(page)
    swap('ECAD', 'CD45')


def check_story(browser, story):
    with Viewer(story, mask=DEMO/'cell.ome.tif', table=DEMO/'quantification.csv', open_browser=False) as viewer:
        page = browser.new_page(viewport={'width': 1440, 'height': 900})
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))
        command = viewer.command(gates=RULES, group='Tissue')
        page.goto(viewer.url)
        applied(viewer, command)
        idle(page)
        page.click('#gateTab')
        page.select_option('#marker', 'CD45')
        assert page.is_visible('#hist') and page.is_hidden('#swapGate')
        saved = download(page, '#exportAll')
        check_gates(page, viewer, saved)
        check_scatter(page, viewer)
        page.click('#gateTab')
        assert download(page, '#exportAll') == saved
        assert viewer.state()['gates'] == RULES and set(viewer.get_selection()) == SELECTED
        assert not errors, errors
        page.close()
        print(story.name, 'passed Scatter without cutoff lines, axis swaps, 2D gates, lock, drafts, selections and CSV stability')


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv('CHROMIUM'), args=['--disable-gpu'])
        for name in ('Exemplar-001-4x.html', 'Exemplar-001.html'):
            check_story(browser, DEMO/name)
        browser.close()
