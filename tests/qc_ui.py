"""Exercise the packaged QC tab against full-resolution, independently checked cell IDs."""
import csv
import io
import math
import os
from statistics import median

from playwright.sync_api import sync_playwright

from gating_v03 import ORIGINAL, ROWS, RULES, download
from integration import DEMO, Viewer, applied, idle, until

DATA = {int(row['CellID']): row for row in ROWS}
ZERO = {i for i, r in DATA.items() if float(r['DNA_7']) == 0}


def limits(page, lo, hi):
    for key, value in [('Lo', lo), ('Hi', hi)]:
        box = page.locator('#qc'+key)
        box.fill(str(value))
        box.press('Tab')


def check_csv(page, rejected, missing, rule):
    data = download(page, '#qcCsv').decode('utf-8-sig')
    rows = list(csv.DictReader(io.StringIO(data)))
    assert [int(r['CellID']) for r in rows] == list(DATA)
    for row in rows:
        i = int(row['CellID'])
        expected = 'Fail' if i in rejected else 'Review' if i in missing else 'Pass'
        assert row['QC_Status'] == expected, (i, row, expected)
        assert row['QC_Pass'] == row['QC_'+rule] == str(int(expected == 'Pass'))
        assert bool(row['QC_Reason']) == (expected != 'Pass')
        assert row['QC_ROI'] == ''
    return rows


def test_slide(browser, story, extended):
    errors = []
    with Viewer(DEMO/story, mask=DEMO/'cell.ome.tif', table=DEMO/'quantification.csv', open_browser=False) as v:
        p = browser.new_page(viewport={'width': 1460, 'height': 890})
        p.on('pageerror', lambda exc: errors.append(str(exc)))
        command = v.command(gates=RULES[:2])
        p.goto(v.url)
        assert applied(v, command)['dataset']['qc'] is None
        idle(p)
        p.click('#qcTab')
        assert p.is_hidden('#qcFilter') and p.is_disabled('#qcCsv')
        p.check('#qcEnable-cycle')
        # The QC status selector must leave Cell ID search available on a laptop.
        p.set_viewport_size({'width': 1366, 'height': 768})
        assert p.is_visible('#search')
        assert p.locator('#tabs').evaluate('bar=>bar.scrollWidth<=bar.clientWidth+1')
        assert p.input_value('#qcColumn') == 'DNA_6'
        assert p.input_value('#qcTarget') == '*'
        assert p.inner_text('#qc-pass b') == '10,795'
        assert p.inner_text('#qc-review b') == '15'
        assert p.inner_text('#qc-fail b') == '181'
        assert '24 missing' in p.inner_text('#qcMissing')
        p.click('#qcMissing')
        until(lambda: set(v.get_selection()) == ZERO)
        assert len(ZERO) == 24
        p.click('#qcFit')
        assert p.inner_text('#qcFit') == 'Full'
        p.click('#qcFit')
        p.uncheck('#qcPaint')
        p.check('#qcPaint')
        # Compute the rejection set from raw values independently of app QC.
        fail = set()
        for target in ['DNA_7', 'DNA_8']:
            ratios = {i: math.log(float(r['DNA_6']) / float(r[target]))
                      for i, r in DATA.items() if float(r[target]) > 0}
            center = median(ratios.values())
            fail.update(i for i, value in ratios.items() if abs(value - center) > .1696)
        assert len(fail) == 181 and len(fail & ZERO) == 9
        calls = check_csv(p, fail, ZERO, 'Cycle')
        assert all('DNA_7 zero' in r['QC_Reason'] for r in calls if int(r['CellID']) in ZERO)
        p.select_option('#qcTarget', 'DNA_7')
        limits(p, -10, 10)
        assert p.inner_text('#qc-review b') == '24'
        p.select_option('#qcFilter', 'review')
        assert p.inner_text('#count') == '24'
        p.click('#gateTab')
        p.select_option('#marker', 'CD45')
        assert p.inner_text('#positive b') == str(sum(float(DATA[i]['CD45']) >= 1500 for i in ZERO))
        assert len(list(csv.DictReader(io.StringIO(download(p, '#exportAll').decode())))) == len(DATA)
        p.click('#qcTab')
        p.uncheck('#qcEnable-cycle')
        assert p.is_hidden('#qcFilter') and p.inner_text('#count') == '10,991'
        p.check('#qcEnable-area')
        assert p.input_value('#qcColumn') == 'Area'
        box = p.locator('#qcHist').bounding_box()
        p.mouse.move(box['x']+box['width']*.18, box['y']+20)
        p.mouse.down()
        p.mouse.move(box['x']+box['width']*.26, box['y']+25)
        p.mouse.up()
        limits(p, 100, 250)
        area = {i for i, r in DATA.items() if not 100 <= float(r['Area']) <= 250}
        check_csv(p, area, set(), 'Area')
        p.uncheck('#qcEnable-area')
        p.check('#qcEnable-dna')
        p.select_option('#qcColumn', 'DNA_7')
        limits(p, 7, 9)
        dna = {i for i, r in DATA.items() if i not in ZERO and not 7 <= math.log(float(r['DNA_7'])) <= 9}
        check_csv(p, dna, ZERO, 'DNA')
        p.check('#qcEnable-area')
        n = len(DATA) - len(area | dna | ZERO)
        p.select_option('#qcFilter', 'pass')
        assert p.inner_text('#count') == f'{n:,}'
        p.click('#cellScope')
        until(lambda: int(p.inner_text('#count').replace(',', '')) < n)
        p.click('#cellScope')
        assert p.inner_text('#count') == f'{n:,}'
        if extended:
            p.click('#umapTab')
            p.click('#joinExample')
            p.click('#joinApply')
            until(lambda: p.inner_text('#umapInfo').startswith(f'{n:,} plotted'))
            p.click('#compareTab')
            assert p.inner_text('#cmpSize').startswith(f'{n:,} in scope')
            p.click('#resetView')
            assert p.input_value('#qcFilter') == 'all'
            p.click('#openFiles')
            p.click('#demoSynthetic')
            idle(p)
            until(lambda: v.state()['dataset']['synthetic'])
            assert p.is_hidden('#qcFilter') and not v.state()['dataset']['qc']
        p.close()
    assert not errors, errors
    assert (DEMO/'quantification.csv').read_bytes() == ORIGINAL
    print(story, 'verified per-cell flags, 24 missing signals, area, DNA, cycle ratios and analysis filters.')


if __name__ == '__main__':
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.environ.get('CHROMIUM'), args=['--disable-gpu'])
        test_slide(b, 'Exemplar-001-4x.html', True)
        test_slide(b, 'Exemplar-001.html', False)
        b.close()
