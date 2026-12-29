"""Exercise the Compare workspace against independently read Exemplar-001 rows."""
import math
import os

from playwright.sync_api import sync_playwright

from gating_v03 import ORIGINAL, ROWS, RULES, download
from integration import DEMO, Viewer, applied, idle, until
from linked_umap_ui import EMBED, brush, rows


def check(browser, story):
    with Viewer(DEMO/story, mask=DEMO/'cell.ome.tif', table=DEMO/'quantification.csv',
                open_browser=False) as viewer:
        p = browser.new_page(viewport={'width': 1510, 'height': 920})
        errors = []
        p.on('pageerror', lambda error: errors.append(str(error)))
        pending = viewer.command(gates=RULES, group='Tissue', waypoint=0, viewport=[720, 1120, 900, 740])
        p.goto(viewer.url)
        applied(viewer, pending)
        idle(p)
        p.click('#compareTab')
        assert p.input_value('#cmpGroup') == 'gate:CD45p'
        assert p.is_visible('#overviewFrame') and p.is_hidden('#plotPanel')
        assert p.is_disabled('#cmpAnnotate')
        p.click('#umapTab')
        p.click('#joinExample')
        p.click('#joinApply')
        p.click('#compareTab')
        assert p.input_value('#cmpGroup') == 'field:Cluster'
        assert p.locator('#cmpMatrix .cmp-row').count() == 8
        assert p.is_visible('#overviewPanel #plot') and p.is_hidden('#overviewFrame')
        p.select_option('#cmpScope', '+CD45pECADp')
        p.click('#cmpMatrix [data-key="v:Group 8"] [data-marker=ECAD]')
        both = {int(r['CellID']) for r in ROWS if float(r['CD45']) >= 1500 and float(r['ECAD']) >= 1500}
        target = {i for i in both if EMBED[i][2] == 'Group 8'}
        assert len(both) == 510 and len(target) == 229
        until(lambda: set(viewer.get_selection()) == target)
        assert '229 measured vs 281 measured' in p.get_attribute('#cmpHist', 'aria-label')
        assert p.locator('#cmpRank button').count() == 9
        assert p.locator('#cmpRank button').first.get_attribute('data-marker') == 'ECAD'
        stats = rows(download(p, '#cmpSummaryCsv'))
        row = next(r for r in stats if r['Population'] == 'Group 8' and r['Marker'] == 'ECAD')
        assert math.isclose(float(row['KS_D']), .7177423114578315)
        assert math.isclose(float(row['A_value']), 3119.5042735042734)
        assert math.isclose(float(row['B_value']), 1822.8969465648854)
        assert row['A_n'] == '229' and row['B_n'] == '281' and row['Shared'] == '0'
        p.click('#cmpB')
        until(lambda: set(viewer.get_selection()) == both-target)
        p.click('#cmpA')
        until(lambda: set(viewer.get_selection()) == target)
        p.click('#cmpRank button[data-marker=FOXP3]')
        assert p.inner_text('#cmpMarker') == 'FOXP3'
        assert p.locator('#cmpMatrix .a .current').get_attribute('data-marker') == 'FOXP3'
        before = p.locator('#cmpHist').evaluate('c=>c.toDataURL()')
        p.click('#cmpFit')
        assert p.inner_text('#cmpFit') == 'Full'
        assert before != p.locator('#cmpHist').evaluate('c=>c.toDataURL()')
        p.click('#cmpPin')
        assert 'Group 8' in p.inner_text('#cmpB')
        p.select_option('#cmpGroup', 'gate:CD45p')
        assert p.inner_text('#cmpShared') == '229 shared'
        p.click('#cmpPin')
        p.select_option('#cmpGroup', 'field:Cluster')
        p.select_option('#cmpScope', 'all')
        p.click('#cmpCapture')
        assert '229 in scope' == p.inner_text('#cmpSize')
        p.select_option('#cmpScope', 'all')
        idle(p)
        n = brush(p, viewer)
        p.click('#cmpCapture')
        assert p.inner_text('#cmpSize') == f'{n:,} in scope'
        p.locator('.cmp-row').first.locator('button').first.click()
        assert p.inner_text('#cmpSize') == f'{n:,} in scope'
        p.select_option('#cmpScope', 'all')
        p.click('#cmpAnnotate')
        for key in ('Group 1', 'Group 8'):
            p.fill(f'#annotationRows input[data-cluster="{key}"]', 'Review')
        exported = rows(download(p, '#annotationExport'))
        merged = {k for k, (_, _, g) in EMBED.items() if g in ('Group 1', 'Group 8')}
        assert len(exported) == 10991 and len(merged) == 3526
        assert {int(r['CellID']) for r in exported if r['ClusterAnnotation'] == 'Review'} == merged
        p.click('#annotationApply')
        assert p.input_value('#cmpGroup') == 'field:ClusterAnnotation'
        assert p.input_value('#umapColor') == p.input_value('#color') == 'ClusterAnnotation'
        assert p.locator('#cmpMatrix .cmp-row').count() == 7
        p.click('#cmpMatrix [data-key="v:Review"] button:first-child')
        until(lambda: set(viewer.get_selection()) == merged)
        selected = rows(download(p, '#export'))
        assert len(selected) == len(merged)
        assert all(r['ClusterAnnotation'] == 'Review' and r['Cluster'] == EMBED[int(r['CellID'])][2]
                   for r in selected)
        state = applied(viewer, viewer.command(gates=RULES[:2], colorBy='ClusterAnnotation'))
        assert state['dataset']['clusterAnnotation']['labels'] == 2
        assert 'ClusterAnnotation' in state['dataset']['columns']
        p.select_option('#cmpScope', label='CD45p + ECADp +')
        assert '510 in scope' == p.inner_text('#cmpSize')
        p.click('#cmpAnnotate')
        p.click('#annotationClear')
        assert p.input_value('#cmpGroup') == 'field:Cluster'
        until(lambda: not viewer.state()['dataset']['clusterAnnotation'])
        p.select_option('#cmpScope', 'all')
        p.set_viewport_size({'width': 1140, 'height': 768})
        p.click('#cellScope')
        assert '10,991 in scope' != p.inner_text('#cmpSize')
        p.click('#cellScope')
        assert '10,991 in scope' == p.inner_text('#cmpSize')
        p.click('#gridTab')
        assert p.is_visible('#overviewFrame') and p.is_hidden('#plotPanel')
        p.click('#umapTab')
        assert p.is_visible('#drawer #plot')
        p.click('#compareTab')
        p.click('#joinData')
        p.click('#joinRemove')
        until(lambda: not viewer.state()['dataset']['joined'])
        p.click('#compareTab')
        assert p.is_hidden('#plotPanel') and p.is_visible('#overviewFrame')
        assert p.is_disabled('#cmpAnnotate')
        p.close()
        assert not errors, errors
        assert (DEMO/'quantification.csv').read_bytes() == ORIGINAL
        print(story, 'passed linked Compare, 229 vs 281, KS D, UMAP brushing, labels, gate edits and exports')


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get('CHROMIUM'), args=['--disable-gpu'])
        for name in ('Exemplar-001-4x.html', 'Exemplar-001.html'):
            check(browser, name)
        browser.close()
