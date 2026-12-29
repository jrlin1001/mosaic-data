"""Check Scatter zoom, pan and brush mapping on the packaged Exemplar-001 stories."""
import os
import re

from playwright.sync_api import sync_playwright

from focus_ui import pixels
from gating_v03 import RULES
from integration import DEMO, Viewer, applied, idle, until


def check_story(browser, story):
    with Viewer(DEMO/story, mask=DEMO/'cell.ome.tif', table=DEMO/'quantification.csv',
                open_browser=False) as viewer:
        page = browser.new_page(viewport={'width': 1536, 'height': 828}, device_scale_factor=1.5)
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)))
        # Capture the actual location of the selected cell, in CSS pixels.
        page.add_init_script("""
          const originalArc = CanvasRenderingContext2D.prototype.arc;
          CanvasRenderingContext2D.prototype.arc = function(x,y,r,...args) {
            if(this.canvas.id === 'plot' && r === 3.6) window.selectedPoint = [x,y];
            return originalArc.call(this,x,y,r,...args)
          }
        """)
        cmd = viewer.command(gates=RULES, ids=[4278], group='Myeloid')
        page.goto(viewer.url)
        applied(viewer, cmd)
        page.click('#plotTab')
        page.select_option('#xCol', 'ECAD')
        page.select_option('#yCol', 'CD45')
        page.select_option('#plotScale', 'ln')
        idle(page)

        rect = page.locator('#plot').bounding_box()
        left, top = rect['x'], rect['y']

        def wheel(x, y, amount=-150):
            page.mouse.move(left+x, top+y)
            page.mouse.wheel(0, amount)
            idle(page)

        def drag(x, y, dx, dy, button='left'):
            page.mouse.move(left+x, top+y)
            page.mouse.down(button=button)
            page.mouse.move(left+x+dx, top+y+dy, steps=4)
            page.mouse.up(button=button)
            idle(page)

        def position():
            return page.evaluate('window.selectedPoint')

        def same_position(x, y):
            u, v = position()
            assert abs(x-u) < 1 and abs(y-v) < 1, (x,y,u,v)

        def count():
            return int(re.match('[0-9,]+', page.inner_text('#plotTools small'))[0].replace(',',''))

        original = pixels(page, '#plot')
        assert count() == 10976
        x, y = position()
        assert page.is_disabled('#plotPan') and page.is_disabled('#plotReset')
        wheel(x,y)
        assert not page.is_disabled('#plotPan') and 0 < count() < 10976
        same_position(x,y)
        zoomed = pixels(page, '#plot')
        assert original != zoomed
        page.click('#plotPan')
        drag(x,y,-25,12)
        same_position(x-25,y+12)
        page.click('#plotPan')
        drag(x-25,y+12,25,-12,'right')
        same_position(x,y)
        assert viewer.get_selection() == [4278]
        # Double-click away from 4278 must leave both selection and camera alone.
        before = viewer.state()['viewport']
        page.mouse.dblclick(left+100,top+100)
        page.wait_for_timeout(400)
        assert viewer.get_selection() == [4278] and viewer.state()['viewport'] == before
        assert pixels(page, '#plot') == original

        # Scroll on each axis separately. Only the corresponding coordinate moves.
        wheel(x-28,rect['height']-8)
        u,v = position()
        assert u > x+4 and abs(v-y)<.01, (x,y,u,v)
        wheel(20,y-20)
        u2,v2 = position()
        assert abs(u2-u)<.01 and v2>v+3
        before_swap = pixels(page, '#plot')
        page.click('#swapPlot')
        page.click('#swapPlot')
        assert pixels(page, '#plot') == before_swap
        page.click('#plotReset')
        assert pixels(page, '#plot') == original

        page.click('#plotPlus')
        idle(page)
        visible = count()
        assert 0 < visible < 10976
        # Brush only the visible points. Points beyond the axis limits stay out.
        drag(44, 6, rect['width']-64, rect['height']-20)
        until(lambda: len(viewer.get_selection()) == visible)
        page.select_option('#plotScale', 'raw')
        idle(page)
        assert page.is_disabled('#plotReset')
        page.click('#plotPlus')
        page.click('#resetView')
        idle(page)
        assert page.is_disabled('#plotReset')
        assert viewer.state()['gates'] == RULES and len(viewer.get_selection()) == visible
        assert not errors, errors
        page.close()
        print(story,'passed Scatter zoom, axis zoom, pan, reset and brush of',visible,'visible points')


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv('CHROMIUM'), args=['--disable-gpu'])
        for name in ('Exemplar-001-4x.html', 'Exemplar-001.html'):
            check_story(browser, name)
        browser.close()
