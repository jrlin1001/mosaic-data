"""Check sidebar resizing and overview navigation with both Exemplar-001 stories."""
import math
import os

from playwright.sync_api import sync_playwright
from integration import DEMO, Viewer, applied, idle, until
from gating_v03 import RULES
from focus_ui import counts, focus, pixels


def width(page, selector):
    return page.locator(selector).bounding_box()['width']


def navigate(page, viewer, u, v, drag=False):
    """Target a fraction of the full, unrotated image, including any letterboxing."""
    page.locator('#overview[aria-busy="false"]').wait_for(state='visible')
    rect = page.locator('#overview').bounding_box()
    state = viewer.state()
    data = state['dataset']
    w, h = data['width'], data['height']
    k = min(rect['width'] / w, rect['height'] / h)
    cx = rect['x'] + rect['width'] / 2
    cy = rect['y'] + rect['height'] / 2
    x, y = cx + (u - .5) * w * k, cy + (v - .5) * h * k
    if drag:
        page.mouse.move(cx, cy)
        page.mouse.down()
        page.mouse.move(x, y, steps=6)
        page.mouse.up()
    else:
        page.mouse.click(x, y)
    # Compare against the independently reported full-resolution mask coordinates.
    scale = data['scale'][0]
    target = u * w * scale, v * h * scale

    def reached():
        left, top, vw, vh = viewer.state()['viewport']
        return math.dist((left + vw/2, top + vh/2), target) < 2 * scale / k

    until(reached)
    idle(page)


def test_story(browser, small):
    errors = []
    story = DEMO / ('Exemplar-001-4x.html' if small else 'Exemplar-001.html')
    with Viewer(story, mask=DEMO/'cell.ome.tif', nuclei=DEMO/'nuclei.ome.tif',
                table=DEMO/'quantification.csv', open_browser=False) as viewer:
        page = browser.new_page(viewport={'width':1366, 'height':768},
                                device_scale_factor=1.5 if small else 1)
        page.on('pageerror', lambda error: errors.append(str(error)))
        setup = viewer.command(gates=RULES, group='Tissue', waypoint=0, mask='nucleus',
                               mode='both', viewport=[896, 1204, 120, 120])
        page.goto(viewer.url)
        original = applied(viewer, setup)
        idle(page)
        # Shortcut letters entered in the cell search must stay in the input.
        page.click('#search')
        page.keyboard.type('bv')
        assert page.input_value('#search') == 'bv'
        page.fill('#search', '')
        assert page.get_attribute('#toggleSidebar', 'aria-expanded') == 'true'
        assert page.get_attribute('#splitView', 'aria-pressed') == 'false'
        assert page.is_visible('aside') and page.is_hidden('#overview')
        page.click('#gateTab')
        page.select_option('#marker', 'CD45')
        field, hist = width(page, '#field'), width(page, '#hist')
        page.click('#toggleSidebar')
        page.locator('aside').wait_for(state='hidden')
        assert page.get_attribute('#toggleSidebar', 'aria-expanded') == 'false'
        assert width(page, '#field') > field + 150
        assert width(page, '#hist') > hist + 150
        assert page.input_value('#cut') == '1500'
        page.keyboard.press('b')
        page.locator('aside').wait_for(state='visible')
        page.click('#gate2D')
        page.select_option('#markerY', 'ECAD')
        page.click('#qPP')
        until(lambda: len(viewer.get_selection()) == 510)
        ids = viewer.get_selection()
        page.keyboard.press('g')
        page.keyboard.press('m')
        focus(page, viewer, 'ECAD')
        chart = width(page, '#gateScatter')
        page.click('#splitView')
        page.locator('#overview').wait_for(state='visible')
        assert page.get_attribute('#splitView', 'aria-pressed') == 'true'
        assert width(page, '#overview') < width(page, '#field') < field
        assert abs(width(page, '#gateScatter') - chart) < 1
        # Grayscale detail retains the multichannel context in the overview.
        focus(page, viewer, 'ECAD')
        page.locator('#overview[aria-busy="false"]').wait_for(state='visible')
        assert pixels(page, '#overview')['color'] > 1000
        navigate(page, viewer, .5, .5)
        center = pixels(page, '#overview')
        navigate(page, viewer, .39, .41, drag=True)
        assert pixels(page, '#overview') != center
        current = viewer.state()['viewport']
        page.mouse.wheel(0, -110)
        until(lambda: viewer.state()['viewport'][2] < .9 * current[2])
        # Resize the overview while preserving the plot area and the target marker.
        initial = width(page, '#overview')
        page.press('#divider', 'ArrowRight')
        until(lambda: width(page, '#overview') > initial + 10)
        page.press('#divider', 'Enter')
        until(lambda: abs(width(page, '#overview') - initial) < 1)
        assert page.input_value('#markerY') == 'ECAD'
        assert abs(width(page, '#gateScatter') - chart) < 1
        page.keyboard.press('b')
        page.locator('aside').wait_for(state='hidden')
        assert width(page, '#gateScatter') > chart + 150
        page.set_viewport_size({'width':1024, 'height':768})
        idle(page)
        assert page.is_visible('#overview') and page.is_visible('#gateScatter')
        assert page.is_checked('#gateLock') and page.input_value('#cutY') == '1500'
        assert counts(page) == (3396, 1688, 5397, 510)
        assert viewer.get_selection() == ids
        page.keyboard.press('m')
        # Waypoint 3 rotates the main image by -32 degrees.
        applied(viewer, viewer.command(waypoint=3, group='Tissue', viewport=[896, 1204, 120, 120]))
        idle(page)
        navigate(page, viewer, .58, .56)
        page.keyboard.press('v')
        page.locator('#overview').wait_for(state='hidden')
        assert page.get_attribute('#splitView', 'aria-pressed') == 'false'
        state = viewer.state()
        assert state['gates'] == RULES and state['ids'] == ids
        until(lambda: not viewer.state()['dataset']['splitView'])
        assert not viewer.state()['dataset']['sidebarVisible']
        assert state['channels'] == original['channels'] and state['mask'] == 'nucleus'
        assert not errors, errors
        page.close()
        print(story.name, 'passed sidebar, overview navigation, rotation, focus and gate preservation')


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv('CHROMIUM'), args=['--disable-gpu'])
        for low_res in (True, False):
            test_story(browser, low_res)
        browser.close()
