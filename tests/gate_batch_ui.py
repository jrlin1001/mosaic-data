"""Exercise record-only batch gating on temporary Exemplar-001 tables."""
import csv
import io
import math
import os
from pathlib import Path
import tempfile
from xml.etree import ElementTree
from zipfile import ZipFile

from playwright.sync_api import sync_playwright

from gating_v03 import BOTH, ORIGINAL, ROWS, RULES, X, Y, download
from integration import DEMO, Viewer, applied, idle, until


# Deliberately put the reference after the first target. SMA is unselected,
# CD16 will be skipped and Unmatched has no column in the measurement table.
GATES = (b'slideName,ECAD,SMA,CD45,CD16,Unmatched\n'
         b'Sample-A,7.1,6.4,7.3,5.9,8.75\n'
         b'Sample-B,7.11,6.41,7.31,5.91,8.755\n')


def csv_rows(data):
    return list(csv.reader(io.StringIO(data.decode('utf-8-sig'))))


def excel_rows(data):
    """Read the generated numeric and inline string cells independently."""
    with ZipFile(io.BytesIO(data)) as book:
        sheet = ElementTree.fromstring(book.read('xl/worksheets/sheet1.xml'))
    return [[cell.findtext('{*}is/{*}t') if cell.get('t') == 'inlineStr'
             else cell.findtext('{*}v') for cell in row.findall('{*}c')]
            for row in sheet.findall('{*}sheetData/{*}row')]


def check_target(page, marker, cutoff):
    assert page.is_visible('#gateScatter')
    assert page.input_value('#marker') == 'CD45'
    assert page.is_checked('#gateLock') and page.is_disabled('#cut')
    assert float(page.input_value('#cut')) == 7.125
    assert page.input_value('#markerY') == marker
    assert float(page.input_value('#cutY')) == cutoff


def start_batch(page, file, targets, reference):
    page.set_input_files('#gmFile', file)
    page.locator('#gmLoadPanel').wait_for(state='visible')
    page.select_option('#gmSlide', '0')
    page.select_option('#gmUnits', 'cycif')
    page.click('#gmImport')
    page.click('#recClear')
    for marker in targets:
        page.check(f'#recRows tr[data-marker="{marker}"] input[type=checkbox]')
    page.select_option('#recRef', 'CD45')
    assert float(page.input_value('#recRefValue')) == reference
    page.click('#recStart')
    assert page.is_hidden('#manager')


def review(page):
    page.click('#gateManage')
    page.click('#gmRecord')
    assert page.is_hidden('#gmWrite')
    start_batch(page, dict(name='gates.csv', mimeType='text/csv', buffer=GATES),
                ('CD16', 'CD45', 'ECAD'), 7.3)
    assert page.is_visible('#hist')
    assert page.input_value('#marker') == 'CD45'
    assert float(page.input_value('#cut')) == 7.3
    page.fill('#cut', '7.125')
    page.click('#saveGate')
    check_target(page, 'ECAD', 7.1)
    # The reference and target belong to the same review step in both views.
    assert page.inner_text('#gateEdges') == '30 hidden'
    page.click('#gateFull')
    assert page.inner_text('#gateEdges') == ''
    check_target(page, 'ECAD', 7.1)
    page.click('#gateFit')
    assert page.inner_text('#gateEdges') == '30 hidden'
    check_target(page, 'ECAD', 7.1)

    expected = csv_rows(GATES)
    expected[1][3] = '7.125'
    with page.expect_download() as event:
        page.keyboard.press('Control+s')
    assert page.is_hidden('#saveCsvDialog')
    assert csv_rows(event.value.path().read_bytes()) == expected
    page.fill('#cutY', '7.05')
    page.press('#cutY', 'Enter')
    check_target(page, 'CD16', 5.9)
    page.fill('#cutY', '6.25')
    page.click('#recSkip')
    assert page.is_visible('#manager') and page.is_hidden('#gmWrite')

    expected[1][1] = '7.05'
    assert csv_rows(download(page, '#recCsv')) == expected
    workbook = download(page, '#recExcel')
    assert excel_rows(workbook) == expected

    # A previously recorded, unchecked reference should go straight to 2D.
    start_batch(page, dict(name='gates.xlsx', buffer=workbook,
                           mimeType='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'),
                ('CD16',), 7.125)
    check_target(page, 'CD16', 5.9)
    page.fill('#cutY', '6.125')
    page.click('#saveGate')
    expected[1][4] = '6.125'
    assert csv_rows(download(page, '#recCsv')) == expected
    assert excel_rows(download(page, '#recExcel')) == expected
    page.click('#gmApplied')
    assert page.is_visible('#gmWrite')
    page.click('#gmClose')


def apply_and_undo(page, viewer, saved):
    page.click('#gateManage')
    page.click('#gmConfirmSelected')
    rule = dict(marker='CD16', threshold=6.125, scale='cycif', op='>')
    until(lambda: viewer.state()['gates'] == RULES + [rule])
    page.click('#gmClose')
    previous = csv.DictReader(io.StringIO(saved.decode('utf-8-sig')))
    updated = csv.DictReader(io.StringIO(download(page, '#exportAll').decode('utf-8-sig')))
    for old, row in zip(previous, updated, strict=True):
        assert row.pop('CD16p') == str(int(float(old['CD16']) > math.exp(6.125)))
        assert row == old
    page.click('#gateManage')
    page.click('#gmUndo')
    until(lambda: viewer.state()['gates'] == RULES)
    page.click('#gmClose')
    assert download(page, '#exportAll') == saved


def check_story(browser, story):
    with tempfile.TemporaryDirectory() as folder:
        table = Path(folder) / 'Sample-A.csv'
        table.write_bytes(ORIGINAL)
        with Viewer(story, mask=DEMO/'cell.ome.tif', table=table, open_browser=False) as viewer:
            page = browser.new_page(viewport={'width': 1440, 'height': 900})
            errors = []

            def report(error):
                errors.append(str(error))
                print(error.stack, flush=True)

            page.on('pageerror', report)
            pending = viewer.command(gates=RULES, ids=[4278], group='Tissue')
            page.goto(viewer.url)
            before = applied(viewer, pending)['dataset']
            idle(page)
            page.click('#gateTab')
            saved = download(page, '#exportAll')
            exported = csv_rows(saved)
            assert len(exported) == len(ROWS) + 1
            assert set(exported[0]) == set(ROWS[0]) | {X, Y, BOTH}
            review(page)
            assert download(page, '#exportAll') == saved
            state = viewer.state()
            assert state['gates'] == RULES
            for key in ('columns', 'binaryColumns', 'gateCounts', 'written'):
                assert state['dataset'][key] == before[key], key
            apply_and_undo(page, viewer, saved)
            assert not errors, errors
            page.close()
        assert table.read_bytes() == ORIGINAL
        assert list(table.parent.iterdir()) == [table]
        print(story.name, 'passed batch review, locked X, skip, CSV/XLSX, selected apply and undo')


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv('CHROMIUM'), args=['--disable-gpu'])
        for name in ('Exemplar-001-4x.html', 'Exemplar-001.html'):
            check_story(browser, DEMO/name)
        browser.close()
