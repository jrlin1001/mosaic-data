"""Check ID-based data attachment and linked embedding on both Exemplar stories."""
import csv
import io
import math
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import sync_playwright

from gating_v03 import ORIGINAL, ROWS, RULES, download
from integration import DEMO, Viewer, applied, idle, until


def rows(content):
    return list(csv.DictReader(io.StringIO(content.decode('utf-8-sig'))))


EMBED = {int(r['CellID']): (float(r['UMAP1']), float(r['UMAP2']), r['Cluster'])
         for r in rows((DEMO / 'Exemplar-001-umap.csv').read_bytes())}
assert len(EMBED) == len(ROWS) == 10991
assert {int(r['CellID']) for r in ROWS} == set(EMBED)
assert all(math.isfinite(x) and math.isfinite(y) and group for x, y, group in EMBED.values())


def project(page):
    # Calculate positions independently from the demo coordinates. Each unit
    # of distance has the same length on screen, even in a narrow pane.
    w, h = page.locator('#plot').evaluate('c=>[c.clientWidth-76,c.clientHeight-36]')
    xs, ys, _ = zip(*EMBED.values())
    scale = min(w/(max(xs)-min(xs)), h/(max(ys)-min(ys))) / 1.07
    mx, my = (max(xs)+min(xs))/2, (max(ys)+min(ys))/2
    return {k: (48+w/2+(x-mx)*scale, 12+h/2-(y-my)*scale)
            for k, (x, y, group) in EMBED.items()}


def brush(page, viewer):
    positions = project(page)
    plot = page.locator('#plot').bounding_box()
    x, y = plot['x']+plot['width']/2, plot['y']+plot['height']/2
    page.evaluate("""()=>{window.corners=[];
      for(const event of ['pointerdown','pointerup'])
        document.querySelector('#plot').addEventListener(event,e=>corners.push([e.offsetX,e.offsetY]),{once:true})
    }""")
    page.mouse.move(x-29, y-35)
    page.mouse.down()
    page.mouse.move(x+24, y+36, steps=3)
    page.mouse.up()
    (x0, y0), (x1, y1) = page.evaluate('window.corners')
    expected = {k for k, (u, v) in positions.items() if x0 <= u <= x1 and y0 <= v <= y1}
    assert 20 < len(expected) < len(EMBED)
    until(lambda: set(viewer.get_selection()) == expected)
    selected = rows(download(page, '#export'))
    assert {int(r['CellID']) for r in selected} == expected
    for r in selected:
        assert (float(r['UMAP1']), float(r['UMAP2']), r['Cluster']) == EMBED[int(r['CellID'])]
    return len(expected)


def demo(browser, story):
    with Viewer(DEMO/story, table=DEMO/'quantification.csv', mask=DEMO/'cell.ome.tif',
                nuclei=DEMO/'nuclei.ome.tif', open_browser=False) as viewer:
        p = browser.new_page(viewport={'width': 1440, 'height': 900})
        errors = []
        p.on('pageerror', lambda exc: errors.append(str(exc)))
        pending = viewer.command(gates=RULES, waypoint=0, group='Tissue', ids=[1520],
                                 viewport=[1034, 1051, 120, 120])
        p.goto(viewer.url)
        before = applied(viewer, pending)
        idle(p)
        assert p.is_visible('#umapTab') and p.inner_text('#umapTab').strip() == 'UMAP / t-SNE'
        p.click('#plotTab')
        p.select_option('#xCol', 'CD16')
        p.click('#umapTab')
        assert 'precomputed' in p.inner_text('#joinHint') and p.is_visible('#joinChoose')
        p.click('#joinExample')
        p.locator('#joinApply:enabled').wait_for()
        assert '10,991 matched' in p.inner_text('#joinInfo')
        p.uncheck('#joinColumns input[value="UMAP2"]')
        assert p.is_disabled('#joinApply') and p.is_visible('#joinMissing')
        p.check('#joinColumns input[value="UMAP2"]')
        p.click('#joinApply')
        p.wait_for_function("document.querySelector('#umapInfo').textContent.includes('10,991')")
        until(lambda: viewer.state()['dataset'].get('joined'))
        state = viewer.state()
        assert state['ids'] == [1520] and state['gates'] == RULES
        assert state['dataset']['gateCounts'] == before['dataset']['gateCounts']
        assert state['dataset']['umap'] == ['UMAP1', 'UMAP2']
        assert state['dataset']['tsne'] is None and p.input_value('#mapKind') == 'umap'
        assert state['colorBy'] == 'Cluster' and p.input_value('#umapColor') == 'Cluster'
        assert p.is_hidden('#plotScale') and p.input_value('#plotScale') == 'raw'
        assert p.get_attribute('#umapTab', 'aria-pressed') == 'true'
        # The center of this viewport hits real label 1520 on both stories.
        idle(p)
        p.click('#toggleInspector')
        p.locator('#field').hover()
        p.locator('#cellInspector[data-id="1520"]').wait_for(state='visible', timeout=6000)
        assert EMBED[1520][2] in p.inner_text('#cellInspector')
        p.locator('#plotHover').wait_for()
        expected = project(p)[1520]
        ring = p.locator('#plotHover').bounding_box()
        box = p.locator('#plot').bounding_box()
        assert all(abs(ring[k] + ring[length]/2 - box[k] - expected[i]) < 2
                   for i, (k, length) in enumerate([('x', 'width'), ('y', 'height')]))
        p.click('#clear')
        p.locator('#field').click()
        until(lambda: viewer.get_selection() == [1520])
        n = brush(p, viewer)
        p.click('#gridTab')
        assert 'UMAP1' in p.inner_text('#head') and 'Cluster' in p.inner_text('#head')
        p.click('#plotTab')
        assert p.input_value('#xCol') == 'CD16' and p.input_value('#plotScale') == 'ln'
        p.click('#umapTab')
        p.select_option('#umapColor', 'CD45')
        assert p.input_value('#color') == 'CD45'
        p.select_option('#color', 'Cluster')
        assert p.input_value('#umapColor') == 'Cluster'
        p.click('#plotPlus')
        p.click('#resetView')
        assert p.input_value('#plotScale') == 'raw' and p.is_disabled('#plotReset')
        applied(viewer, viewer.command(viewport=[720, 1120, 740, 600]))
        idle(p)
        p.click('#roiButton')
        field = p.locator('#field').bounding_box()
        for dx, dy in [(-70, -65), (80, -35), (70, 55), (-80, 65)]:
            p.mouse.click(field['x']+field['width']/2+dx, field['y']+field['height']/2+dy)
        p.keyboard.press('Enter')
        p.locator('#roiSummary').wait_for()
        assert 'Group ' in p.inner_text('#roiValue')
        crop = rows(download(p, '#export'))
        assert len(crop) > 10
        until(lambda: set(viewer.get_selection()) == {int(r['CellID']) for r in crop})
        p.click('#only')
        p.wait_for_function("n=>document.querySelector('#umapInfo').textContent.startsWith(n+' plotted')", arg=len(crop))
        p.click('#only')
        p.click('#joinData')
        merged = rows(download(p, '#joinExport'))
        assert len(merged) == len(ROWS)
        for src, r in zip(ROWS, merged, strict=True):
            assert src['CellID'] == r['CellID'] and float(src['CD45']) == float(r['CD45'])
            assert (float(r['UMAP1']), float(r['UMAP2']), r['Cluster']) == EMBED[int(r['CellID'])]
        p.click('#joinRemove')
        until(lambda: not viewer.state()['dataset']['joined'])
        assert p.is_visible('#umapTab') and p.is_visible('#roiSummary')
        assert p.get_attribute('#umapTab', 'aria-pressed') == 'false'
        assert viewer.state()['dataset']['columns'] == before['dataset']['columns']
        assert len(viewer.get_selection()) == len(crop)
        assert not errors, errors
        p.close()
        print(story, 'passed 10,991 UMAP joins, bidirectional links,', n, 'brushed cells,',
              len(crop), 'ROI cells, color sync, exports, removal and intact gates')


def partial(browser):
    with TemporaryDirectory() as folder:
        path = Path(folder)/'cells.csv'
        path.write_bytes(ORIGINAL)
        with Viewer(DEMO/'Exemplar-001-4x.html', table=path, mask=DEMO/'cell.ome.tif', open_browser=False) as viewer:
            p = browser.new_page(viewport={'width': 1280, 'height': 800})
            errors = []
            p.on('pageerror', lambda exc: errors.append(str(exc)))
            pending = viewer.command(gates=RULES)
            p.goto(viewer.url)
            applied(viewer, pending)
            idle(p)
            p.click('#joinData')
            assert p.is_hidden('#joinExample')
            p.set_input_files('#joinFile', dict(name='subset.csv', mimeType='text/csv', buffer=(
                b'slideName,Label,CD45,CellType,UMAP_1,UMAP_2,Note\n'
                b'B,1,17,wrong,90,91,other\nB,1,18,wrong,92,93,other\n'
                b'A,4,7,C,-6,,empty\nA,2,3,B,1,2,empty\nA,1,7,A,0,-3,empty\n'
                b'A,300000,7,D,1,3,empty\n')))
            p.locator('#joinSlide').wait_for()
            assert p.is_disabled('#joinApply')
            p.select_option('#joinSlide', 'B')
            assert p.is_disabled('#joinApply') and 'Duplicate' in p.inner_text('#joinError')
            p.select_option('#joinSlide', 'A')
            assert p.is_disabled('#joinColumns input[value="CD45"]')
            assert '3 matched · 10,988 unmatched cells · 1 extra' in p.inner_text('#joinInfo')
            p.uncheck('#joinColumns input[value="Note"]')
            p.click('#joinApply')
            p.wait_for_function("document.querySelector('#umapInfo').textContent.startsWith('2 plotted')")
            assert '10,989 missing' in p.inner_text('#umapInfo')
            assert p.input_value('#color') == 'CellType'
            p.keyboard.press('Control+s')
            p.locator('#saveCsvDialog').wait_for()
            assert p.is_disabled('#confirmWrite')
            data = rows(download(p, '#saveCopy'))
            assert len(data) == 10991 and data[0]['CellType'] == 'A' and data[1]['CellType'] == 'B'
            assert data[2]['CellType'] == '' and data[3]['CellType'] == 'C' and 'Note' not in data[0]
            assert float(data[0]['CD45']) == float(ROWS[0]['CD45'])
            # Replacing all measurements must detach old annotations. Recognize
            # zero-based embeddings already included in an API-supplied table.
            applied(viewer, viewer.update_table([dict(CellID=1, X_umap_0=-1, X_umap_1=0),
                                                 dict(CellID=2, X_umap_0=0, X_umap_1=2)]))
            p.click('#umapTab')
            p.wait_for_function("document.querySelector('#umapInfo').textContent.startsWith('2 plotted')")
            assert viewer.state()['dataset']['joined'] is None
            assert p.input_value('#xCol') == 'X_umap_0' and p.input_value('#yCol') == 'X_umap_1'
            # Area drawing is available for image QC even without centroids.
            assert p.is_enabled('#roiButton') and 'Image QC' in p.get_attribute('#roiButton', 'title')
            p.click('#roiMenu')
            assert p.is_disabled('#roiCompareChecked') and p.is_disabled('#roiMembership')
            p.click('#roiDone')
            # Add a second coordinate pair to existing UMAP data. The added pair
            # opens first. Switching must retain IDs, annotation and linear axes.
            p.click('#joinData')
            p.set_input_files('#joinFile', dict(name='tsne.tsv', mimeType='text/tab-separated-values',
                                                buffer=b'CellID\tt-SNE_1\tt-SNE_2\tCluster\n2\t2\t0\tB\n1\t-4\t-9\tA\n'))
            p.click('#joinApply')
            until(lambda: viewer.state()['dataset']['tsne'] == ['t-SNE_1', 't-SNE_2'])
            assert viewer.state()['dataset']['umap'] == ['X_umap_0', 'X_umap_1']
            assert p.input_value('#mapKind') == 'tsne' and p.is_enabled('#mapKind')
            assert p.get_attribute('#plot', 'aria-label').startswith('t-SNE ')
            assert p.input_value('#xCol') == 't-SNE_1' and p.input_value('#yCol') == 't-SNE_2'
            applied(viewer, viewer.command(ids=[1]))
            p.click('#plotPlus')
            p.select_option('#mapKind', 'umap')
            assert p.is_disabled('#plotReset') and p.input_value('#plotScale') == 'raw'
            assert p.input_value('#umapColor') == 'Cluster' and viewer.get_selection() == [1]
            assert p.input_value('#xCol') == 'X_umap_0' and p.input_value('#yCol') == 'X_umap_1'
            p.select_option('#mapKind', 'tsne')
            p.click('#plotTab')
            p.click('#umapTab')
            assert p.input_value('#mapKind') == 'tsne'
            # The t-SNE-only case must never claim UMAP coordinates.
            state = applied(viewer, viewer.update_table([dict(CellID=1, tSNE1=-2, tSNE2=3),
                                                         dict(CellID=2, tSNE1=1, tSNE2=-1)]))
            assert state['dataset']['tsne'] == ['tSNE1', 'tSNE2'] and state['dataset']['umap'] is None
            assert p.get_attribute('#umapTab', 'aria-pressed') == 'false'
            assert p.get_attribute('#gridTab', 'aria-pressed') == 'true'
            p.set_viewport_size({'width': 710, 'height': 920})
            p.click('#umapTab')
            assert p.input_value('#mapKind') == 'tsne' and p.is_visible('#mapKind')
            assert p.input_value('#xCol') == 'tSNE1' and p.input_value('#yCol') == 'tSNE2'
            assert p.get_attribute('#plotNav', 'aria-label') == 't-SNE navigation'
            assert not errors, errors
            p.close()
        assert path.read_bytes() == ORIGINAL and list(path.parent.iterdir()) == [path]
        print('Passed slide isolation, sparse coordinates, collisions, CSV protection and API replacement')


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get('CHROMIUM'), args=['--disable-gpu'])
        partial(browser)
        for name in ('Exemplar-001-4x.html', 'Exemplar-001.html'):
            demo(browser, name)
        browser.close()
