"""Verify temporary links across masks, Scatter and 2D Gates on both Exemplar stories."""
import math
import os

from playwright.sync_api import sync_playwright

from gating_v03 import ROWS, RULES
from integration import DEMO, Viewer, applied, idle


CELL = next(row for row in ROWS if row['CellID'] == '1520')


def center(page, selector):
    rect = page.locator(selector).bounding_box()
    assert rect, selector
    return rect['x']+rect['width']/2, rect['y']+rect['height']/2


def check_story(browser, story):
    with Viewer(DEMO/story, mask=DEMO/'cell.ome.tif', nuclei=DEMO/'nuclei.ome.tif',
                table=DEMO/'quantification.csv', open_browser=False) as viewer:
        page = browser.new_page(viewport={'width':1536,'height':828}, device_scale_factor=1.5)
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)))
        setup = viewer.command(gates=RULES, ids=[4278], group='Myeloid')
        page.goto(viewer.url)
        applied(viewer, setup)
        tip = page.locator('#cellInspector')
        toggle = page.get_by_role('button', name='Floating cell inspector')
        assert toggle.is_visible() and toggle.get_attribute('aria-pressed') == 'false'
        assert toggle.get_attribute('title') == 'Show floating cell inspector'
        page.click('#plotTab')
        page.select_option('#xCol','ECAD')
        page.select_option('#yCol','CD45')

        def hover(x, y):
            page.mouse.move(x, y)
            page.locator('#cellInspector[data-id="1520"]').wait_for(state='visible', timeout=4000)
            assert page.is_visible('#fieldHover') and page.is_visible('#overviewHover')
            box = tip.bounding_box()
            assert box['x'] >= 0 and box['x'] + box['width'] <= 1536
            assert box['y'] >= 0 and box['y'] + box['height'] <= 828
            assert tip.evaluate('el=>getComputedStyle(el).pointerEvents') == 'none'

        def leave():
            page.mouse.move(4,4)
            tip.wait_for(state='hidden')
            # With the card off, its hidden state is no longer a signal that
            # the browser has handled pointerleave on the previous canvas.
            page.locator('.hoverRing:visible').first.wait_for(state='hidden', timeout=4000)
            assert not page.locator('.hoverRing:visible').count()

        # Cell 1520 is isolated in the ECAD/CD45 scatter so even integer
        # pointer positions at different display scales pick the same cell.
        for graph in ('plot','gateScatter'):
            if graph == 'gateScatter':
                page.click('#gateTab')
                page.select_option('#marker', 'CD45')
                page.click('#gate2D')
                page.select_option('#markerY', 'ECAD')
                page.fill('#cutY',str(math.log(1000)))
            # A known full-resolution label near the center even after rotation.
            command = viewer.command(waypoint=0 if graph=='plot' else 3, viewport=[1034,1051,120,120])
            applied(viewer, command)
            idle(page)
            before = viewer.state()
            x,y = center(page, '#field')
            if graph == 'plot':
                # The initial hover must still link all three views before opt-in.
                page.locator('#field').hover()
                page.locator('#plotHover').wait_for(state='visible', timeout=4000)
                assert page.is_visible('#fieldHover') and page.is_visible('#overviewHover')
                assert 'Cell 1520' in page.inner_text('#cursor') and tip.is_hidden()
                leave()
                toggle.click()
                assert toggle.get_attribute('aria-pressed') == 'true'
            hover(x,y)
            ring = '#'+graph+'Hover'
            px,py = center(page, ring)
            text = tip.inner_text()
            assert 'Cell 1520' in text and 'ln(x)' in text, text
            for marker in ('CD45','ECAD'):
                value = float(CELL[marker])
                assert marker in text and str(round(value,3)) in text
                assert str(round(math.log(value),3)) in text
            calls = tip.locator('b').all_inner_texts()
            if graph == 'plot':
                assert calls == ['−','+'], calls
            else:
                assert calls == ['+','+'] and 'Preview' in text, (calls,text)
            leave()
            hover(px,py)
            a,b = center(page, '#fieldHover')
            assert abs(a-x) < 6 and abs(b-y) < 6, (x,y,a,b)
            assert tip.inner_text()==text
            leave()

            # Suppress only the tooltip. Links and tissue readout stay active.
            toggle.click()
            assert toggle.get_attribute('aria-pressed') == 'false'
            # Wait for a stable, hit-testable canvas after clicking the
            # toolbar button. Check the linked position in both directions.
            for source in ('field', graph):
                canvas = page.locator('#'+source)
                if source == 'field':
                    canvas.hover()
                else:
                    rect = canvas.bounding_box()
                    canvas.hover(position={'x': px-rect['x'], 'y': py-rect['y']})
                page.locator(ring).wait_for(state='visible', timeout=4000)
                assert page.is_visible('#fieldHover') and page.is_visible('#overviewHover')
                assert tip.is_hidden()
                a,b = center(page, '#fieldHover')
                assert abs(a-x) < 6 and abs(b-y) < 6, (source,x,y,a,b)
                if source == 'field':
                    assert 'Cell 1520' in page.inner_text('#cursor')
                leave()
            toggle.press('Space')
            assert toggle.get_attribute('aria-pressed') == 'true'
            hover(x,y)
            assert tip.inner_text()==text
            leave()
            assert viewer.state()['viewport'] == before['viewport']
            assert viewer.get_selection() == [4278] and viewer.state()['gates']==RULES
            if graph == 'plot':
                applied(viewer,viewer.command(viewport=[0,0,80,80]))
                idle(page)
                page.mouse.move(px,py)
                tip.wait_for(state='visible')
                assert page.is_hidden('#fieldHover') and page.is_visible('#overviewHover')
                assert 'Outside the detail view' in tip.inner_text()
                leave()
        toggle.click()
        page.click('#gridTab')
        page.click('#resetView')
        assert toggle.is_visible() and toggle.get_attribute('aria-pressed') == 'false'
        page.reload()
        idle(page)
        assert toggle.get_attribute('aria-pressed') == 'false'
        toggle.click()
        page.reload()
        idle(page)
        assert toggle.get_attribute('aria-pressed') == 'true'
        assert toggle.get_attribute('title') == 'Hide floating cell inspector'
        assert not errors, errors
        page.close()
        print(story,'passed linked hover, marker values, gate previews and unchanged selection, inspector toggle and reload')


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv('CHROMIUM'), args=['--disable-gpu'])
        for name in ('Exemplar-001-4x.html', 'Exemplar-001.html'):
            check_story(browser, name)
        browser.close()
