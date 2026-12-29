"""Test the interactive gates and both CSV routes with real Exemplar-001 data.

Every write targets a temporary copy or Chromium's origin-private filesystem.
Only the OS directory chooser is substituted in the browser-file test.
"""
import csv
import io
import json
import math
import os
from pathlib import Path
import tempfile

from playwright.sync_api import sync_playwright
from integration import Viewer, DEMO, idle, until, applied

ORIGINAL = (DEMO / 'quantification.csv').read_bytes()
ROWS = list(csv.DictReader(io.StringIO(ORIGINAL.decode('utf-8-sig'))))
X, Y, BOTH = 'CD45p', 'ECADp', 'CD45pECADp'
RULES = [dict(marker='CD45', threshold=1500), dict(marker='ECAD', threshold=1500),
         dict(pair=['CD45', 'ECAD'])]


def log_cut(raw):
    """Enter the natural log of a measurement without rounding it for display."""
    return str(math.log(raw))


def check_cut(page, raw, selector='#cut'):
    value = float(page.input_value(selector))
    assert math.isclose(value, math.log(raw), abs_tol=1e-6), (selector, value, raw)


def verify(data, threshold=1500, pair=True):
    reader = csv.DictReader(io.StringIO(data.decode('utf-8-sig')))
    assert len(set(reader.fieldnames)) == len(reader.fieldnames)
    assert set(reader.fieldnames) == set(ROWS[0]) | ({X, Y, BOTH} if pair else {X})
    for old, row in zip(ROWS, reader, strict=True):
        x, y = float(old['CD45']) >= threshold, float(old['ECAD']) >= 1500
        assert row.pop(X) == str(int(x))
        if pair:
            assert row.pop(Y) == str(int(y))
            assert row.pop(BOTH) == str(int(x and y))
        assert old == row


def download(p, button):
    with p.expect_download() as event:
        p.click(button)
    return event.value.path().read_bytes()


def gate_button(p, output, action):
    p.locator(f'#gmBody [data-gate="{output}"]').get_by_role('button', name=action, exact=True).click()


def workbench(p, v, full):
    idle(p)
    until(lambda: v.state()['ready'])
    ds = v.state()['dataset']
    assert ds['maskSize'] == [2511, 3139] and ds['rows'] == 10991
    assert ds['scale'] == ([1, 1] if full else [4, 4])
    p.click('#gateTab')
    p.select_option('#marker', 'CD45')
    p.select_option('#gateScale', 'cycif')
    p.click('#gateAuto')
    assert 0 < float(p.input_value('#cut')) < 10
    assert not v.state()['gates']
    p.select_option('#gateScale', 'raw')
    p.select_option('#gateOp', '>=')
    # The plot can be linear while the editor and gate manager use ln.
    p.fill('#cut', log_cut(1500))
    p.click('#saveGate')
    until(lambda: v.state()['gates'] == RULES[:1])
    p.click('#gate2D')
    p.select_option('#markerY', 'ECAD')
    p.fill('#cutY', log_cut(1500))
    p.check('#gateLock')
    assert p.is_disabled('#cut') and p.is_disabled('#marker')
    rect = p.locator('#gateScatter').bounding_box()
    p.mouse.move(rect['x']+rect['width']*.53, rect['y']+rect['height']*.27)
    p.mouse.down()
    p.mouse.move(rect['x']+rect['width']*.48, rect['y']+rect['height']*.55, steps=4)
    p.mouse.up()
    check_cut(p, 1500)
    assert not math.isclose(float(p.input_value('#cutY')), math.log(1500), abs_tol=1e-6)
    p.uncheck('#gateLock')
    p.fill('#cutY', log_cut(1500))
    p.click('#gateWrite')
    assert p.is_disabled('#confirmWrite')
    p.click('#cancelSave')
    for q, count in [('PP', 510), ('PN', 1688), ('NP', 5397), ('NN', 3396)]:
        expected = {int(r['CellID']) for r in ROWS if
                    (float(r['CD45']) >= 1500) == (q[0]=='P') and
                    (float(r['ECAD']) >= 1500) == (q[1]=='P')}
        assert len(expected) == count == int(p.inner_text('#q'+q+' b').replace(',', ''))
        p.click('#q'+q)
        until(lambda: set(v.get_selection()) == expected)
    p.click('#clear')
    assert not p.is_checked('#gatePair')
    p.check('#gatePair')  # Deliberately exercise legacy AND rules and replacement.
    p.click('#saveGate')
    until(lambda: v.state()['gates'] == RULES)
    assert v.state()['dataset']['gateCounts'][BOTH] == dict(positive=510, negative=10481, missing=0)
    assert BOTH in v.state()['dataset']['groupColumns']
    for mode in ['intensity','density','gates']:
        p.click('[data-view="'+mode+'"]')
        idle(p)
        assert p.is_visible('#gateLegend')
    p.click('#nucleus')
    idle(p)
    p.click('#cell')
    idle(p)
    print('Verified all four selections, two masks and three overlay modes', ds['scale'])


def manage(p, v):
    p.click('#gateManage')
    for output in (X, Y):
        rule = p.locator(f'#gmBody [data-gate="{output}"] td').nth(1).inner_text()
        assert 'ln(x) ≥ 7.313' in rule and '1500' not in rule
    gate_button(p, X, 'Approve')
    gate_button(p, X, 'Lock')
    assert p.is_disabled('#cut')
    doc = download(p, '#gmJson')
    assert json.loads(doc) == dict(version=1,gates=RULES,locks=['CD45'],approved=['CD45'])
    wide = download(p, '#gmCsv')
    header, row = list(csv.reader(io.StringIO(wide.decode())))
    assert header == ['slideName', 'CD45', 'ECAD']
    assert len(row) == len(header) and all(math.isclose(float(v), math.log(1500)) for v in row[1:])
    gate_button(p, X, 'Unlock')
    gate_button(p, X, 'Remove')
    until(lambda: v.state()['gates'] == RULES[1:2])
    p.click('#gmUndo')
    until(lambda: v.state()['gates'] == RULES)
    p.click('#gmRedo')
    until(lambda: v.state()['gates'] == RULES[1:2])
    p.set_input_files('#gmFile', dict(name='gates.json', mimeType='application/json', buffer=doc))
    until(lambda: v.state()['gates'] == RULES)
    assert p.is_disabled('#cut')
    gate_button(p, X, 'Unlock')
    # The wide file contains only single-marker gates. Reimport it with
    # the default units and confirm the same measurement-space cutoffs.
    p.set_input_files('#gmFile', dict(name='gateTable.csv', mimeType='text/csv', buffer=wide))
    p.locator('#gmLoadPanel').wait_for(state='visible')
    assert p.input_value('#gmUnits') == 'ln'
    p.click('#gmImport')
    until(lambda: v.state()['gates'] == RULES[:2])
    p.click('#gmUndo')
    until(lambda: v.state()['gates'] == RULES)
    p.set_input_files('#gmFile', dict(name='gateTable.csv', mimeType='text/csv',
                                     buffer=b'slideName,CD45,ECAD\na,1,2\nb,2000,1500\n'))
    p.select_option('#gmSlide', label='b')
    p.select_option('#gmUnits', 'raw')
    p.click('#gmImport')
    until(lambda: v.state()['gates'] == [dict(marker='CD45',threshold=2000),RULES[1]])
    p.click('#gmUndo')
    until(lambda: v.state()['gates'] == RULES)
    p.click('#gmRedo')
    until(lambda: v.state()['gates'] == [dict(marker='CD45',threshold=2000),RULES[1]])
    p.set_input_files('#gmFile', DEMO / 'Exemplar-001.gates.json')
    until(lambda: v.state()['gates'] == RULES)
    gate_button(p, BOTH, 'Edit')
    assert p.is_visible('#gateScatter') and p.inner_text('#qPP b') == '510'
    print('Verified review, locks, removal, undo/redo and both gate formats')


def save(p):
    p.click('#gateWrite')
    assert p.is_enabled('#confirmWrite'), p.inner_text('#saveCsvDialog')
    p.click('#confirmWrite')
    until(lambda: not p.is_visible('#saveCsvDialog') or p.inner_text('#writeError'))
    assert not p.is_visible('#saveCsvDialog'),p.inner_text('#saveCsvDialog')


def direct(p, v, path):
    assert path.read_bytes() == ORIGINAL
    save(p)
    first = path.read_bytes()
    verify(first)
    assert [b.read_bytes() for b in path.parent.glob('*.bak')] == [ORIGINAL]
    p.fill('#cut', log_cut(2000))
    p.click('#saveGate')
    until(lambda: v.state()['dataset']['gateCounts'][X]['positive'] == 927)
    save(p)
    assert {b.read_bytes() for b in path.parent.glob('*.bak')} == {ORIGINAL,first}
    verify(path.read_bytes(),2000)
    p.reload()
    idle(p)
    until(lambda: v.state()['ready'] and not v.state()['gates'])
    p.click('#gateTab')
    p.select_option('#marker','CD45')
    assert p.is_disabled('#cut')
    p.click('#manageGates')
    gate_button(p, X, 'Allow replacement')
    gate_button(p, BOTH, 'Allow replacement')
    gate_button(p, BOTH, 'Set')
    p.check('#gatePair')
    p.fill('#cut', log_cut(1500))
    p.click('#saveGate')
    until(lambda: v.state()['dataset']['gateCounts'][X]['positive'] == 2198)
    save(p)
    verify(path.read_bytes())
    changed = path.read_bytes()+b'\n'
    path.write_bytes(changed)
    p.click('#gateWrite')
    p.click('#confirmWrite')
    until(lambda: 'changed' in p.inner_text('#writeError'))
    assert path.read_bytes() == changed
    print('Verified same-file update, 3 backups, protected columns, re-open and conflict refusal')


def browser_file(p, v, path):
    p.click('#openFiles')
    p.set_input_files('#storyFile',DEMO/'Exemplar-001-4x.html')
    p.set_input_files('#maskFile',DEMO/'cell.ome.tif')
    p.set_input_files('#tableFile',path)
    p.click('#openNow')
    until(lambda: v.state()['dataset'].get('browserFile'))
    idle(p)
    p.evaluate("""async () => {
      const root = await navigator.storage.getDirectory();
      const file = document.querySelector('#tableFile').files[0];
      const target = await root.getFileHandle(file.name,{create:true});
      const w = await target.createWritable();
      await w.write(file);await w.close();
      window.showDirectoryPicker=async()=>root;
    }""")
    p.click('#gateTab')
    p.select_option('#marker','CD45')
    p.fill('#cut', log_cut(1500))
    p.click('#saveGate')
    save(p)
    files=p.evaluate("""async () => {
      const root = await navigator.storage.getDirectory(), result={};
      for await (const [k,h] of root.entries())result[k]=await (await h.getFile()).text();
      return result
    }""")
    verify(files.pop(path.name).encode(),pair=False)
    assert len(files)==1 and next(iter(files)).endswith('.bak')
    assert next(iter(files.values())).encode()==ORIGINAL and path.read_bytes()==ORIGINAL
    print('Verified browser-file update and sibling backup using Chromium storage')


def main():
    errors=[]
    with sync_playwright() as pw:
        b=pw.chromium.launch(executable_path=os.getenv('CHROMIUM'),args=['--disable-gpu'])
        for full in [False,True]:
            with tempfile.TemporaryDirectory() as folder:
                path=Path(folder)/'Slide α.csv'
                path.write_bytes(ORIGINAL)
                story=DEMO/('Exemplar-001.html' if full else 'Exemplar-001-4x.html')
                with Viewer(story,mask=DEMO/'cell.ome.tif',nuclei=DEMO/'nuclei.ome.tif',table=path,open_browser=False) as v:
                    p=b.new_page(viewport={'width':1366,'height':768})
                    p.on('pageerror',lambda e:errors.append(str(e)))
                    p.set_default_timeout(20000)
                    p.goto(v.url)
                    workbench(p,v,full)
                    if not full:
                        manage(p,v)
                        direct(p,v,path)
                    else:
                        applied(v,v.command(gates=RULES,selectGate=BOTH))
                        assert len(v.get_selection())==510
                        browser_file(p,v,path)
                    p.close()
                    assert not errors,errors
        b.close()
    print('Passed Mosaic Data 0.3 interactive checks')


if __name__=='__main__':
    main()
