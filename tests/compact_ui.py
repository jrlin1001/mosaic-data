"""Check compact gate controls and both summary modes against Exemplar-001."""
import os
from playwright.sync_api import sync_playwright
from integration import DEMO, Viewer, applied, idle, until
from gating_v03 import ROWS, RULES


def check_cards(page, expected, counts_first=False):
    assert page.get_attribute('#gateCountMode', 'aria-pressed') == str(counts_first).lower()
    for key, count in expected.items():
        button = page.locator('#' + key)
        assert button.is_visible()
        assert button.locator('b').inner_text() == f'{count:,}'
        assert button.locator('small').inner_text() == f'{100*count/len(ROWS):.1f}%'
        assert button.evaluate("""(button, countsFirst) => {
            const [primary, secondary] = (countsFirst ? ['b','small'] : ['small','b'])
                .map(tag => button.querySelector(tag));
            const size = el => parseFloat(getComputedStyle(el).fontSize);
            return size(primary) > size(secondary) &&
                button.scrollWidth <= button.clientWidth + 1 &&
                button.scrollHeight <= button.clientHeight + 1;
        }""", counts_first), key


def check_layout(page, max_height):
    for selector in ('.ge-left', '.ge-right'):
        box = page.locator(selector).bounding_box()
        assert box['height'] <= max_height, box
        assert box['y'] + box['height'] <= page.viewport_size['height'] + 1
        assert page.locator(selector).evaluate("""panel =>
            Array.from(panel.children).filter(el => el.offsetHeight).every(el => {
                const r = el.getBoundingClientRect(), bounds = panel.getBoundingClientRect();
                return r.top >= bounds.top - 1 && r.bottom <= bounds.bottom + 1;
            })
        """), selector


def test_summary(browser):
    with Viewer(DEMO/'Exemplar-001-4x.html', mask=DEMO/'cell.ome.tif',
                table=DEMO/'quantification.csv', open_browser=False) as viewer:
        page = browser.new_page(viewport={'width':1366, 'height':768})
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)))
        command = viewer.command(gates=RULES, group='Tissue')
        page.goto(viewer.url)
        applied(viewer, command)
        idle(page)
        page.click('#gateTab')
        page.select_option('#marker', 'CD45')
        singles = {'positive':2198, 'negative':8793}
        check_layout(page, 140)
        check_cards(page, singles)
        page.click('#gateCountMode')
        check_cards(page, singles, counts_first=True)
        page.click('#gate2D')
        page.select_option('#markerY', 'ECAD')
        quads = {'qNN':3396, 'qPN':1688, 'qNP':5397, 'qPP':510}
        check_layout(page, 170)
        check_cards(page, quads, counts_first=True)
        page.click('#qPP')
        selected = {int(row['CellID']) for row in ROWS
                    if float(row['CD45']) >= 1500 and float(row['ECAD']) >= 1500}
        until(lambda: set(viewer.get_selection()) == selected)
        page.click('#gateCountMode')
        check_cards(page, quads)
        for width, height in [(1920,1080), (1024,768), (900,720)]:
            page.set_viewport_size({'width':width, 'height':height})
            idle(page)
            check_layout(page, 185)
            # Exercise the smallest available count area and control height.
            page.press('#controlDivider', 'End')
            page.press('#drawerDivider', 'Home')
            if page.is_visible('#chartDivider'):
                page.press('#chartDivider', 'Home')
            check_layout(page, 165)
            check_cards(page, quads)
            page.press('#controlDivider', 'Enter')
            page.press('#drawerDivider', 'Enter')
        assert set(viewer.get_selection()) == selected and viewer.state()['gates'] == RULES
        assert not errors, errors
        page.close()
        print('Exemplar-001 passed compact controls and both gate summary modes')


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv('CHROMIUM'), args=['--disable-gpu'])
        test_summary(browser)
        browser.close()
