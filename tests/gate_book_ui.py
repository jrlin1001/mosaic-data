"""Exercise the browser's XLSX reader and writer using synthetic workbooks."""
import base64
import io
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET
from zipfile import ZipFile, ZIP_DEFLATED

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
NS = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'
REL = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
SHEET = 'xl/worksheets/sheet2.xml'


def fixture(path, cell='<v>1.23</v>', header='Gating', mode='Internal', target='/' + SHEET):
    # Put Gating second. Use a nonsequential relationship ID, absolute path,
    # rich shared strings, a gap in the slide rows and formatted blank cells.
    with ZipFile(path, 'w', ZIP_DEFLATED) as z:
        z.writestr('xl/workbook.xml', f'''<workbook xmlns="{NS}" xmlns:r="{REL}">
          <sheets><sheet name="Notes" sheetId="1" r:id="rId1"/>
          <sheet name="{header}" sheetId="2" r:id="rId5"/></sheets></workbook>''')
        z.writestr('xl/_rels/workbook.xml.rels', f'''<Relationships
          xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
          <Relationship Id="rId1" Type="{REL}/worksheet" Target="worksheets/sheet1.xml"/>
          <Relationship Id="rId5" Type="{REL}/worksheet" TargetMode="{mode}" Target="{target}"/></Relationships>''')
        z.writestr('xl/sharedStrings.xml', f'''<sst xmlns="{NS}">
          <si><t>slideName</t></si><si><r><t>CD</t></r><r><t>3</t></r></si>
          <si><t>A &amp; B</t></si><si><t>CD45</t></si></sst>''')
        z.writestr('xl/worksheets/sheet1.xml', f'''<worksheet xmlns="{NS}"><sheetData>
          <row r="1"><c r="A1"><f>1+2</f><v>3</v></c></row></sheetData></worksheet>''')
        z.writestr(SHEET, f'''<worksheet xmlns="{NS}"><dimension ref="A1:C4"/><sheetData>
          <row r="1"><c r="A1" t="s"><v>0</v></c><c r="B1" t="s"><v>1</v></c>
          <c r="C1" t="s"><v>3</v></c></row>
          <row r="2"><c r="A2" t="s"><v>2</v></c><c r="B2" s="2">{cell}</c><c r="C2" s="1" t="s"/></row>
          <row r="3"/>
          <row r="4"><c r="A4" t="inlineStr"><is><t>002</t></is></c>
          <c r="C4"><v>-1.4e-3</v></c></row></sheetData></worksheet>''')


def write(page, rows, fresh=False):
    result = page.evaluate('''async ({rows, fresh}) => {
      const blob = await GateBook.write(rows, fresh ? null : window.book);
      const again = await GateBook.read(blob);
      return [again.rows, btoa(String.fromCharCode(...new Uint8Array(await blob.arrayBuffer())))];
    }''', {'rows': rows, 'fresh': fresh})
    assert result[0] == rows
    return ZipFile(io.BytesIO(base64.b64decode(result[1])))


def run(page, tmp):
    page.set_content('<input type="file">')
    for script in ['sources.js', 'gate-book.js']:
        page.add_script_tag(path=str(ROOT / 'src' / script))
    requests = []
    page.on('request', lambda r: requests.append(r.url))
    page.route('**/*', lambda route: route.abort())
    path = tmp / 'gates.xlsx'
    fixture(path)
    page.set_input_files('input', str(path))
    rows = page.evaluate('''async () => {
      window.book = await GateBook.read(document.querySelector('input').files[0]);
      return book.rows;
    }''')
    assert rows == [['slideName', 'CD3', 'CD45'], ['A & B', 1.23, ''], ['002', '', -0.0014]]
    with ZipFile(path) as src, write(page, rows) as out:
        assert all(src.read(k) == out.read(k) for k in src.namelist())
    rows[1][1:] = [0, -1.23456789012345]
    rows[2][1:] = [3.5, '']
    rows[0].append('α<test>')
    rows[1].append(2.5)
    rows[2].append('')
    rows.append(['=literal', 1, '', 2.5])
    with ZipFile(path) as src, write(page, rows) as out:
        assert out.testzip() is None
        assert set(src.namelist()) == set(out.namelist())
        assert all(src.read(k) == out.read(k) for k in src.namelist() if k != SHEET)
        doc = ET.fromstring(out.read(SHEET))
        assert doc.find('{*}dimension').get('ref') == 'A1:D5'
        assert doc.find('.//{*}c[@r="B2"]').get('s') == '2'
        assert doc.find('.//{*}c[@r="B2"]/{*}v').text == '0'
        assert doc.find('.//{*}c[@r="C2"]').get('s') == '1'
        assert doc.find('.//{*}c[@r="B4"]/{*}v').text == '3.5'
        assert doc.find('.//{*}c[@r="C4"]/{*}v') is None
        assert doc.find('.//{*}c[@r="A5"]/{*}is/{*}t').text == '=literal'
        assert doc.find('.//{*}f') is None

    # A new workbook should include the correct Excel package parts and
    # address columns beyond Z, without any template or third-party library.
    wide = [['slideName'] + [f'M{i}' for i in range(28)], ['S1'] + list(range(28))]
    with write(page, wide, fresh=True) as out:
        assert out.testzip() is None
        assert {'[Content_Types].xml', '_rels/.rels', 'xl/_rels/workbook.xml.rels'} <= set(out.namelist())
        doc = ET.fromstring(out.read('xl/worksheets/sheet1.xml'))
        assert doc.find('.//{*}c[@r="AC2"]/{*}v').text == '27'

    def rejected(reason):
        page.set_input_files('input', str(path))
        error = page.evaluate('''async () => {
          try { await GateBook.read(document.querySelector('input').files[0]); }
          catch (e) { return e.message; }
        }''')
        assert error and reason in error, error

    for options, reason in [
        ({'header': 'Other'}, 'Gating sheet'),
        ({'target': 'worksheets/missing.xml'}, 'Incomplete XLSX'),
        ({'mode': 'External', 'target': 'https://example.invalid/sheet.xml'}, 'local Gating'),
        ({'cell': '<f>1+1</f><v>2</v>'}, 'formulas'),
        ({'cell': '<v>Infinity</v>'}, 'numeric cutoff'),
        ({'cell': '<v>text</v>'}, 'numeric cutoff'),
    ]:
        fixture(path, **options)
        rejected(reason)
    fixture(path)
    with ZipFile(path, 'a') as z:
        z.writestr('xl/vbaProject.bin', b'dummy')
    rejected('macro-free')
    fixture(path)
    with ZipFile(path, 'a') as z:
        z.writestr('xl/metadata.xml', b'original')
    path.write_bytes(path.read_bytes().replace(b'original', b'modified'))
    rejected('Damaged ZIP entry')
    path.write_bytes(path.read_bytes()[:-1])
    rejected('complete single-volume')
    assert not requests
    print('passed XLSX gate table creation, preservation, edits, sparse cells and invalid inputs')


if __name__ == '__main__':
    with sync_playwright() as pw, TemporaryDirectory() as folder:
        local = '/tmp/chromium' if Path('/tmp/chromium').exists() else None
        browser = pw.chromium.launch(executable_path=os.getenv('CHROMIUM', local))
        run(browser.new_page(), Path(folder))
        browser.close()
