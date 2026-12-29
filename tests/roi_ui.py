"""Select real Exemplar-001 centroids through the full and 4x tissue views."""
import csv
import io
import math
import os

from playwright.sync_api import sync_playwright

from gating_v03 import ROWS, RULES, download
from integration import DEMO, Viewer, applied, idle, until


def project_rows(page, box, angle, corners):
    # Use only source pixels, the requested viewport and actual click offsets.
    # No viewer coordinate or polygon helpers enter this expected selection.
    left, top, w, h = box
    width, height = page.locator('#field').evaluate('c=>[c.clientWidth,c.clientHeight]')
    c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    scale = min(width/(abs(c)*w+abs(s)*h), height/(abs(s)*w+abs(c)*h))
    (x0, y0), (x1, y1) = corners[0], corners[2]
    inside = {}
    for row in ROWS:
        x = float(row['X_centroid']) + .5 - (left + w/2)
        y = float(row['Y_centroid']) + .5 - (top + h/2)
        if (x0 <= width/2 + scale*(x*c - y*s) <= x1 and
                y0 <= height/2 + scale*(x*s + y*c) <= y1):
            inside[int(row['CellID'])] = float(row['CD45'])
    mm2 = (x1-x0)*(y1-y0)*(.65/scale/1000)**2
    return inside, mm2


def check_story(browser, name):
    with Viewer(DEMO/name, mask=DEMO/'cell.ome.tif', nuclei=DEMO/'nuclei.ome.tif',
                table=DEMO/'quantification.csv', open_browser=False) as viewer:
        page = browser.new_page(viewport={'width': 1440, 'height': 900})
        errors = []
        page.on('pageerror', lambda exc: errors.append(str(exc)))
        setup = viewer.command(gates=RULES, colorBy='CD45', waypoint=0, group='Tissue')
        page.goto(viewer.url)
        applied(viewer, setup)
        idle(page)
        page.evaluate("""()=>{window.roiClicks=[];document.addEventListener('click',e=>{
          if(e.target.id==='field')window.roiClicks.push([e.offsetX,e.offsetY])
        },true)}""")
        for waypoint, angle in [(0, 0), (3, -32)]:
            box = [720, 1120, 740, 600]
            applied(viewer, viewer.command(waypoint=waypoint, viewport=box, colorBy='CD45'))
            idle(page)
            field = page.locator('#field').bounding_box()
            x, y = field['x'] + field['width']/2, field['y'] + field['height']/2
            page.click('#roiButton')
            page.mouse.click(x, y)
            page.click('#roiUndo')
            assert page.is_disabled('#roiUndo') and page.is_disabled('#roiFinish')
            page.evaluate('window.roiClicks=[]')
            for dx, dy in [(-80, -75), (80, -75), (80, 75)]:
                page.mouse.click(x+dx, y+dy)
            if waypoint:
                page.mouse.dblclick(x-80, y+75)
            else:
                page.mouse.click(x-80, y+75)
                page.keyboard.press('Enter')
            page.locator('#roiSummary').wait_for()
            corners = page.evaluate('window.roiClicks')
            inside, mm2 = project_rows(page, box, angle, corners)
            ids = set(inside)
            assert len(ids) > 50
            until(lambda: set(viewer.get_selection()) == ids)
            assert f'{len(ids):,} cells' in page.inner_text('#roiSelect')
            area, density = page.inner_text('#roiArea').replace(',', '').split(' · ')
            assert math.isclose(float(area.split()[0]), mm2, rel_tol=.001)
            assert math.isclose(float(density.split()[0]), len(ids)/mm2, rel_tol=.001)
            mean = float(page.inner_text('#roiValue').split(' · ')[1].replace(',', ''))
            assert math.isclose(mean, sum(inside.values())/len(ids), rel_tol=.001)
            applied(viewer, viewer.command(colorBy='CD45p', mask='nucleus'))
            fraction = sum(v >= 1500 for v in inside.values())/len(ids)
            assert page.inner_text('#roiValue') == f'CD45p · {100*fraction:.1f}% positive'
            data = csv.DictReader(io.StringIO(download(page, '#export').decode('utf-8-sig')))
            assert {int(r['CellID']) for r in data} == ids
            page.click('#plus')
            page.click('#raw')
            assert page.is_hidden('#roiSummary')
            page.click('#raw')
            page.click('#roiButton')
            # An intersecting draft has no valid density. Cancel must keep the old outline.
            for dx, dy in [(-60, -55), (60, 55), (-60, 55), (60, -55)]:
                page.mouse.click(x+dx, y+dy)
            page.click('#roiFinish')
            assert page.is_visible('#roiEdit')
            page.keyboard.press('Escape')
            assert page.is_visible('#roiSummary') and set(viewer.get_selection()) == ids
            applied(viewer, viewer.select([1]))
            assert 1 not in ids
            page.click('#roiSelect', modifiers=['Shift'])
            until(lambda: set(viewer.get_selection()) == ids | {1})
            page.click('#roiSelect')
            until(lambda: set(viewer.get_selection()) == ids)
            page.click('#roiClear')
            assert page.is_hidden('#roiPanel')
            assert viewer.state()['gates'] == RULES
            print(name, angle, 'degrees, ROI', len(ids), 'centroids, calibrated area, selection and CSV verified')
        assert not errors, errors
        page.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv('CHROMIUM'), args=['--disable-gpu'])
        for filename in ['Exemplar-001-4x.html', 'Exemplar-001.html']:
            check_story(browser, filename)
        browser.close()
