"""Exercise QC roles on real Exemplar-001 regions and their reusable exports."""
import csv
import io
import os

from playwright.sync_api import sync_playwright

from gating_v03 import ORIGINAL, download
from integration import DEMO, Viewer, applied, idle, until
from roi_interop_ui import EXPECTED_IDS, members


def check_regions(browser):
    with Viewer(DEMO/'Exemplar-001-4x-ROIs.html', mask=DEMO/'cell.ome.tif',
                table=DEMO/'quantification.csv', open_browser=False) as viewer:
        page = browser.new_page(viewport={'width': 1450, 'height': 900})
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))
        command = viewer.command(waypoint=1)
        page.goto(viewer.url)
        initial = applied(viewer, command)['dataset']['rois']
        idle(page)
        assert [r['count'] for r in initial] == [406, 221, 451, 513]
        # "Exclusion" is an existing category, not a QC decision.
        assert all(r['qcRole'] == 'annotation' for r in initial)
        assert page.is_hidden('#qcFilter') and page.inner_text('#count') == '10,991'
        page.click('#roiMenu')
        roles = page.locator('#roiList .roiRole')
        roles.nth(0).select_option('include')
        roles.nth(2).select_option('exclude')
        expected = ['include', 'annotation', 'exclude', 'annotation']
        page.locator('#roiList input[type=checkbox]').nth(2).uncheck()
        assert '1,140 distinct' in page.inner_text('#roiNotice')
        assert page.is_visible('#roiRoleHint')
        page.click('#roiDone')
        until(lambda: not viewer.state()['dataset']['rois'][2]['checked'])
        assert [r['qcRole'] for r in viewer.state()['dataset']['rois']] == expected
        assert 'QC Include' in page.inner_text('#roiQc')
        page.click('#qcTab')
        page.click('#qcRule-roi')
        assert page.is_checked('#qcEnable-roi')
        assert page.inner_text('#qcRoiCount') == '1 included · 1 excluded'
        # The unchecked region still excludes the 99 shared cells.
        wanted = EXPECTED_IDS['CD45-rich field'] - EXPECTED_IDS['Mixed interface']
        assert len(wanted) == 307
        page.click('#qc-pass')
        until(lambda: set(viewer.get_selection()) == wanted)
        flags = list(csv.DictReader(io.StringIO(download(page, '#qcCsv').decode('utf-8-sig'))))
        assert len(flags) == 10991
        for column in ('QC_ROI', 'QC_Pass'):
            assert {int(r['CellID']) for r in flags if r[column] == '1'} == wanted
        page.uncheck('#qcEnable-roi')
        assert page.is_disabled('#qcCsv')
        page.check('#qcEnable-roi')
        assert page.inner_text('#qc-pass b') == '307'
        page.select_option('#qcFilter', 'pass')
        assert page.inner_text('#count') == '307'
        # Checking shapes affects comparison and export, independently of QC.
        page.click('#qcManage')
        page.click('#roiAnalyze')
        assert page.inner_text('#count') == '307'
        page.click('#roiMenu')
        roles.nth(2).select_option('include')
        # Both areas now pass. Only the rectangle is among the checked shapes.
        assert page.text_content('#qc-pass b') == '758'
        assert page.text_content('#count') == '406'
        page.check('#roiAll')
        assert page.text_content('#count') == '758'
        roles.nth(2).select_option('exclude')
        assert page.text_content('#count') == '307'
        assert page.locator('#qc-pass b').text_content() == '307'
        assert '1,492 distinct' in page.inner_text('#roiNotice')
        members(page)
        files = {}
        for fmt in ('csv', 'geojson', 'qupath'):
            page.select_option('#roiFormat', fmt)
            files[fmt] = download(page, '#roiSave')
        roles.nth(0).select_option('annotation')
        assert page.text_content('#count') == '1,041'
        roles.nth(2).select_option('annotation')
        page.click('#roiDone')
        assert page.is_hidden('#qcFilter') and page.inner_text('#count') == '1,492'
        page.click('#cellScope')
        assert page.inner_text('#count') == '10,991'
        for fmt, data in files.items():
            page.click('#openFiles')
            page.click('#demoFull')
            idle(page)
            page.click('#roiMenu')
            assert roles.count() == 0
            ext = 'csv' if fmt == 'csv' else 'geojson'
            page.set_input_files('#roiFile', dict(name='areas.'+ext,
                                                  mimeType='text/plain', buffer=data))
            roles.nth(3).wait_for()
            assert roles.evaluate_all('nodes=>nodes.map(n=>n.value)') == expected
            members(page)
            roles.nth(0).select_option('annotation')
            roles.nth(2).select_option('annotation')
            assert page.is_hidden('#roiRoleHint')
            page.click('#roiDone')
        page.close()
        assert not errors, errors
        assert (DEMO/'quantification.csv').read_bytes() == ORIGINAL
        print('QC roles remained separate from checks. All four memberships survived three 4× to native exchanges.')


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv('CHROMIUM'), args=['--disable-gpu'])
        check_regions(browser)
        browser.close()
