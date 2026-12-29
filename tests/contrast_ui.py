"""Exercise per-channel display levels on both Exemplar-001 stories."""
import os

from playwright.sync_api import sync_playwright

from focus_ui import pixels
from gating_v03 import RULES, download
from integration import DEMO, Viewer, applied, idle


def panes(page):
    idle(page)
    page.locator('#overview[aria-busy=false]').wait_for(state='visible')
    return pixels(page), pixels(page, '#overview')


def levels(page):
    return tuple(float(page.input_value('#level-' + k)) for k in ('black', 'white', 'gamma'))


def set_level(page, name, value):
    page.locator('#level-' + name).evaluate("""(e,v)=>{
        e.value=v; e.dispatchEvent(new Event('input'));
    }""", value)


def test_story(browser, story):
    errors = []
    with Viewer(DEMO/story, mask=DEMO/'cell.ome.tif', nuclei=DEMO/'nuclei.ome.tif',
                table=DEMO/'quantification.csv', open_browser=False) as viewer:
        page = browser.new_page(viewport={'width':1440, 'height':900})
        page.on('pageerror', lambda error: errors.append(str(error)))
        command = viewer.command(gates=RULES, group='Tissue', imageOnly=True, ids=[4278])
        page.goto(viewer.url)
        applied(viewer, command)
        idle(page)
        page.click('#gateTab')
        page.select_option('#marker', 'CD45')
        if page.get_attribute('#raw', 'aria-pressed') == 'false':
            page.click('#raw')
        saved = download(page, '#exportAll')
        start = panes(page)
        button = '#channels button[aria-label="Contrast for CD45"]'
        page.click(button)
        assert levels(page) == (0, 255, 1)
        set_level(page, 'black', 18)
        dark = panes(page)
        assert all(a != b for a, b in zip(start, dark))
        set_level(page, 'white', 165)
        bright = panes(page)
        assert all(a != b for a, b in zip(dark, bright))
        set_level(page, 'gamma', 1.65)
        adjusted = panes(page)
        assert all(a != b for a, b in zip(bright, adjusted))
        page.click('#channels button[aria-label="Contrast for ECAD"]')
        assert levels(page) == (0, 255, 1)
        page.click('#gateFocus')
        page.click('#focusContrast')
        assert levels(page) == (18, 165, 1.65)
        gray = panes(page)
        assert gray[0]['color'] == 0 and gray[0]['light'] > 100
        page.click('#contrastAuto')
        page.locator('#contrastAuto:enabled').wait_for()
        black, white, gamma = levels(page)
        assert 0 <= black < white <= 255 and gamma == 1
        auto = panes(page)
        assert auto[0]['color'] == 0 and all(a != b for a, b in zip(gray, auto))
        page.click('#contrastReset')
        assert levels(page) == (0, 255, 1)
        page.click('#endFocus')
        assert panes(page) == start
        page.click(button)
        set_level(page, 'white', 85)
        set_level(page, 'black', 110)
        assert levels(page) == (84, 85, 1)
        page.click('#reset')
        assert panes(page) == start
        page.click(button)
        field = page.locator('#contrastEditor [aria-label="Gamma value"]')
        field.fill('2')
        field.press('Enter')
        page.select_option('#group', label='Myeloid')
        page.select_option('#group', label='Tissue')
        page.click(button)
        assert levels(page) == (0, 255, 2)
        page.click('#resetView')
        assert page.locator('.contrastButton.adjusted').count() == 0
        assert viewer.state()['gates'] == RULES and viewer.get_selection() == [4278]
        assert download(page, '#exportAll') == saved
        assert not errors, errors
        print(story, 'passed black, white, gamma, focus, both views, reset, selection, gates, CSV and Auto', black, white)
        page.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv('CHROMIUM'), args=['--disable-gpu'])
        for filename in ('Exemplar-001-4x.html', 'Exemplar-001.html'):
            test_story(browser, filename)
        browser.close()
