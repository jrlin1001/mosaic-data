"""Check both built-in gate demos against independently read measurements."""
import csv
import math
import os
from pathlib import Path
import time
from playwright.sync_api import sync_playwright
from gates_browser import SAMPLE, fixtures, expected, check_selection, headers
from gating_v03 import check_cut, log_cut
from integration import DEMO, Viewer, applied, until, idle


def check_preview(browser):
    table = DEMO / 'quantification.csv'
    with table.open(encoding='utf-8-sig', newline='') as f:
        expected_ids = {int(r['CellID']) for r in csv.DictReader(f) if float(r['CD45']) >= 1500}
    assert len(expected_ids) == 2198
    errors = []
    # Explicit paths stay ungated, even when they are the same four demo files.
    with Viewer(DEMO/'Exemplar-001-4x.html', mask=DEMO/'cell.ome.tif', nuclei=DEMO/'nuclei.ome.tif',
                table=table, open_browser=False) as v:
        p = browser.new_page(viewport={'width': 1440, 'height': 900})
        p.on('pageerror', lambda e: errors.append(str(e)))
        p.goto(v.url)
        until(lambda: v.state()['ready'], 45)
        assert not v.state()['gates'] and 'demoGate' not in v._request('config')
        for index in range(2):
            p.click('#openFiles')
            p.click('#demoLow')
            until(lambda: v.state()['dataset']['demoGate'], 45)
            idle(p)
            st = v.state()
            ds = st['dataset']
            assert not ds['synthetic'] and ds['rows'] == 10991
            assert (ds['width'],ds['height']) == (628,785) and ds['maskSize'] == [2511,3139]
            assert ds['scale'] == [4,4] and st['group'] == 'Tissue'
            assert st['gates'] == [dict(marker='CD45', threshold=1500)] and st['colorBy'] == 'CD45p'
            assert ds['gateCounts']['CD45p'] == dict(positive=2198,negative=8793,missing=0)
            assert p.is_visible('#gates') and p.input_value('#marker') == 'CD45'
            assert p.input_value('#gateScale') == 'ln' and p.is_editable('#cut')
            check_cut(p, 1500)
            if index == 0:
                p.click('#positive')
                until(lambda: len(v.get_selection()) == len(expected_ids))
                assert set(v.get_selection()) == expected_ids
                p.select_option('#group', label='Myeloid')
                until(lambda: v.state()['group'] == 'Myeloid')
                assert 'CD45p' not in headers(p) and set(v.get_selection()) == expected_ids
                p.select_option('#group', label='Lymphocytes')
                p.select_option('#marker', 'CD45')
                p.fill('#cut', log_cut(2000))
                p.click('#saveGate')
                until(lambda: v.state()['dataset']['gateCounts']['CD45p']['positive'] == 927)
                assert not v.state()['dataset']['demoGate']
            else:
                # A reload returns to the explicit paths supplied at launch.
                p.reload()
                p.locator('#gateTab').wait_for(state='visible')
                until(lambda: not v.state()['dataset']['demoGate'], 30)
                assert not v.state()['gates']
                p.click('#openFiles')
                p.click('#demoLow')
                until(lambda: v.state()['dataset']['demoGate'], 45)
                st = applied(v, v.update_table([dict(CellID=1,CD45=1600)]))
                assert not st['gates'] and not st['dataset']['binaryColumns']
        p.close()
    assert not errors, errors
    print('Passed 4× CD45p demo, linked selections, threshold edits and custom table isolation')


def check_ui(browser):
    rows, _ = fixtures()
    browser_errors = []
    with Viewer(SAMPLE / 'story.html', mask=SAMPLE / 'cell.tif', nuclei=SAMPLE / 'nuclei.tif',
                table=SAMPLE / 'cells.csv', open_browser=False) as v:
        p = browser.new_page(viewport={'width': 1340, 'height': 835})
        p.set_default_timeout(9000)
        p.on('pageerror', lambda exc: browser_errors.append(str(exc)))
        p.goto(v.url)
        until(lambda: v.state()['ready'])
        idle(p)
        assert p.is_visible('#gates') and p.input_value('#gateScale')=='ln'
        check_cut(p, 0.5)
        assert p.input_value('#marker')=='CD3' and p.input_value('#color')=='CD3p'
        assert p.inner_text('#positive b')=='164' and p.inner_text('#negative b')=='491'
        assert '1 missing' in p.inner_text('#gateHint')
        # Only CellID 1 equals 0.5. Editing the comparison must not shift the
        # saved boundary to exp(the rounded number displayed in the field).
        p.select_option('#gateOp','>')
        assert p.inner_text('#positive b')=='163'
        p.select_option('#gateOp','>=')
        assert p.inner_text('#positive b')=='164' and p.is_enabled('#positive')
        assert v.state()['gates']==[dict(marker='CD3',threshold=0.5)]
        assert [p.input_value(s) for s in ('#xCol','#yCol')]==['CD3','CD8']
        p.click('#positive')
        until(lambda:len(v.get_selection())==164)
        check_selection(v,expected(rows,0.5),1)
        p.click('#clear')
        for invalid in ('', '1500', '-1000'):  # Empty, exp overflow and underflow.
            p.fill('#cut', invalid)
            assert p.is_disabled('#saveGate') and p.is_disabled('#positive')
        p.fill('#cut', log_cut(0.75))
        assert p.is_disabled('#positive') and p.inner_text('#positive b')=='116'
        assert v.state()['gates'][0]['threshold']==0.5
        p.click('#saveGate')
        until(lambda:v.state()['gates'][0]['threshold']==0.75)
        p.click('#negative')
        until(lambda:len(v.get_selection())==539)
        check_selection(v,expected(rows,0.75),0)
        p.click('#clear')
        p.select_option('#marker','CD8')
        p.fill('#cut', log_cut(0.5))
        p.click('#saveGate')
        until(lambda:len(v.state()['gates'])==2)
        p.select_option('#color','@group/gates')
        until(lambda:v.state()['colorBy']=='@group/gates')
        assert {'CD3p','CD8p'}<=set(p.locator('#categories span').all_text_contents())
        with p.expect_download() as download:
            p.click('#exportAll')
        with download.value.path().open(encoding='utf-8-sig',newline='') as stream:
            data=list(csv.DictReader(stream))
        assert len(data)==len(rows)
        for row in data:
            src=rows[int(row['CellID'])]
            for marker,cut in [('CD3',0.75),('CD8',0.5)]:
                want='' if not src[marker] else str(int(float(src[marker])>=cut))
                assert row[marker+'p']==want
        print('Passed editor thresholds, positive and negative choices, multi-gate overlay and all-row export')
        p.click('#gridTab')
        assert {'CD3p','CD8p'}<=headers(p)
        p.click('button[aria-label="Toggle CD3"]')
        assert not {'CD3','CD3p'} & headers(p)
        assert 'CD3' in p.locator('#marker option').evaluate_all('(a)=>a.map(e=>e.value)')
        p.click('#linkGroup')
        assert {'CD3','CD3p','PanCK','Phenotype'}<=headers(p)
        p.click('#linkGroup')
        p.select_option('#waypoint',label='Epithelial ring')
        until(lambda:v.state()['group']=='Epithelium')
        assert {'PanCK','CD68','Ki67'}<=headers(p) and 'CD3' not in headers(p)
        assert p.input_value('#xCol')=='CD3' and p.input_value('#marker')=='CD8'
        p.select_option('#waypoint',label='Synthetic T cells')
        assert 'CD3p' in headers(p) and 'CD8p' in headers(p)
        p.click('#gateTab')
        p.select_option('#marker','CD3')
        check_cut(p, 0.75)
        p.select_option('#gateScale','raw')
        check_cut(p, 0.75)
        box=p.locator('#hist').bounding_box()
        p.mouse.move(box['x']+box['width']*.75,box['y']+12)
        p.mouse.down()
        p.mouse.move(box['x']+box['width']*.25,box['y']+18,steps=4)
        p.mouse.up()
        assert abs(math.exp(float(p.input_value('#cut')))-.25)<.01
        p.click('#removeGate')
        until(lambda:len(v.state()['gates'])==1)
        assert 'CD3p' not in headers(p) and 'CD3' in headers(p) and 'CD8p' in headers(p)
        print('Passed channel visibility, linking, waypoint changes, histogram drag and independent gate removal')
        p.select_option('#color','@group/intensity')
        until(lambda:v.state()['colorBy']=='@group/intensity')
        # Let a resize report become due before the first state sync. It must
        # not overwrite our saved CD8 gate with the initial CD3 demo.
        def slow_sync(route):
            time.sleep(0.25)
            route.continue_()

        p.route('**/changes?after=0', slow_sync, times=1)
        p.reload()
        p.locator('#gates').wait_for(state='visible')
        until(lambda:p.input_value('#color')=='@group/intensity')
        assert v.state()['gates']==[dict(marker='CD8',threshold=0.5)]
        assert 'CD8p' in headers(p) and 'CD3p' not in headers(p)
        # Imported marker calls and a source with a different case or delimiter.
        st=applied(v,v.update_table([dict(CellID=i,cd_3=val,CD3p=call,CD8=i/5) for i,val,call in
                                     [(1,.1,1),(2,.9,0),(3,.4,'')]]))
        assert 'cd_3' in st['dataset']['groupColumns'] and 'CD3p' in headers(p)
        p.select_option('#marker','cd_3')
        assert p.is_disabled('#cut') and p.is_hidden('#removeGate')
        p.click('#positive')
        until(lambda:v.get_selection()==[1])
        p.click('#negative')
        until(lambda:v.get_selection()==[2])
        print('Passed reload, normalized names and protected imported gates')
        p.close()
    assert not browser_errors,browser_errors


if __name__=='__main__':
    with sync_playwright() as playwright:
        path=os.getenv('CHROMIUM') or ('/tmp/chromium' if Path('/tmp/chromium').exists() else None)
        browser=playwright.chromium.launch(executable_path=path,args=['--no-sandbox','--disable-gpu'])
        try:
            check_ui(browser)
            check_preview(browser)
        finally:
            browser.close()
