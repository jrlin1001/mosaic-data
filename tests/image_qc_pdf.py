"""Validate direct Image QC PDFs against the report shown in Chromium."""
import base64
from collections import Counter
from hashlib import sha256
import io
import os
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright
from pypdf import PdfReader
import tifffile as tif

from integration import DEMO, Viewer, applied, idle, until
from test_demo_rois import csv_regions


def thumbnails(page):
    """Match the report's PNGs at their native sample size, on black."""
    urls = page.locator('#iqReport img.iqThumb').evaluate_all('imgs => imgs.map(i => i.src)')
    seen = Counter()
    for url in urls:
        raw = base64.b64decode(url.split(',', 1)[1])
        with Image.open(io.BytesIO(raw)) as img:
            img = img.convert('RGBA')
            gray = Image.new('L', img.size)
            gray.paste(img.convert('L'), mask=img.getchannel('A'))
            seen[img.size, sha256(gray.tobytes()).digest()] += 1
    return seen


def export(page, scope, count):
    page.click('#imageQcButton')
    page.select_option('#iqScope', scope)
    page.click('#iqGenerate')
    page.locator('#iqPdf:enabled').wait_for(timeout=90000)
    if scope == 'slide':
        page.click('#iqDisplay')
        page.select_option('#iqWindow', 'p05,p95')
        page.check('#iqLogX')
        page.click('#iqDisplay')
        # Cancel in the same event turn, before any image read can complete.
        page.evaluate("""() => {
            document.getElementById('iqPdf').click()
            document.getElementById('iqCancel').click()
        }""")
        page.locator('#iqPdf:enabled').wait_for()
        assert page.is_hidden('#iqCancel') and page.is_enabled('#iqGenerate')
    # Export from a tab where no thumbnails are visible. All regions must
    # still be present, in the same contrast window as the report on screen.
    page.click('#iqTabs [data-tab="correlation"]')
    assert not page.locator('#iqReport img.iqThumb:visible').count()
    expected = thumbnails(page)
    assert sum(expected.values()) == count
    with page.expect_download(timeout=90000) as event:
        page.click('#iqPdf')
    assert event.value.suggested_filename == 'ImageQC.pdf'
    data = event.value.path().read_bytes()
    assert data.startswith(b'%PDF-') and data.rstrip().endswith(b'%%EOF')
    doc = PdfReader(io.BytesIO(data), strict=True)
    assert not doc.is_encrypted and '/OpenAction' not in doc.root_object
    seen = Counter()
    texts = []
    for p in doc.pages:
        texts.append(' '.join(p.extract_text().split()))
        objects = p['/Resources'].get('/XObject')
        if objects is None:
            continue
        for args, op in p.get_contents().operations:
            if op != b'Do':
                continue
            image = objects.get_object()[args[0]]
            if image.get('/ColorSpace') != '/DeviceGray':
                continue
            assert image['/Subtype'] == '/Image' and image['/BitsPerComponent'] == 8
            size = image['/Width'], image['/Height']
            seen[size, sha256(image.get_data()).digest()] += 1
    assert seen == expected, (sum(seen.values()), sum((expected - seen).values()))
    assert all(texts) and 'Image QC' in texts[0]
    assert page.is_visible('#imageQc') and len(page.context.pages) == 1
    for key in ('Pdf', 'Html', 'SummaryCsv', 'CorrelationCsv', 'Zip'):
        assert page.is_enabled('#iq'+key)
    page.click('#iqDone')
    return data, texts


def exemplar(browser):
    path = DEMO / 'Exemplar-001-4x-ROIs.html'
    with Viewer(path, mask=DEMO/'cell.ome.tif', table=DEMO/'quantification.csv', open_browser=False) as v:
        p = browser.new_page(viewport={'width': 1366, 'height': 768})
        errors = []
        p.on('pageerror', lambda e: errors.append(str(e)))
        command = v.command(waypoint=0, ids=[2221], channels=['DNA_6'])
        p.goto(v.url)
        before = applied(v, command)
        idle(p)
        data, pages = export(p, 'both', 60)
        text = '\n'.join(pages)
        for label in ['Exemplar-001', 'Whole slide', *csv_regions(), 'DNA cycle consistency',
                      'DNA_6', 'DNA_7', 'DNA_8', 'ECAD', 'CD45', 'Median']:
            assert label in text, label
        assert '492980' in text.replace(',', '')
        assert len(pages) == 16 and 'How to read this report' in pages[0]
        matrices = [t for t in pages if 'Channel correlation' in t]
        assert len(matrices) == 5
        # The whole-slide ECAD/CD45 Pearson coefficient rounds to 0.165.
        assert '0.165' in next(t for t in matrices if 'Whole slide' in t)
        assert all(any(name in t for t in matrices) for name in csv_regions())
        after = v.state()
        for key in ('ids', 'channels', 'waypoint', 'group', 'tableRevision', 'gates'):
            assert before[key] == after[key], key
        assert before['dataset']['rois'] == after['dataset']['rois']
        p.close()
        assert not errors, errors
        print('Verified Exemplar-001 PDF,', len(pages), 'pages, 60 thumbnails and five matrices')
        return data


def wide_panel(browser, path):
    # A literal backslash and an unmatched parenthesis exercise PDF text escaping.
    names = [r'CD3 (A\B'] + [f'M{i:02d}' for i in range(2, 19)]
    pixels = np.random.default_rng(18).integers(0, 65536, (18, 38, 46), dtype=np.uint16)
    tif.imwrite(path, pixels, photometric='minisblack',
                metadata={'axes': 'CYX', 'Channel': {'Name': names}})
    with Viewer(path, open_browser=False) as v:
        p = browser.new_page()
        downloads = []
        p.on('download', lambda d: downloads.append(d.suggested_filename))
        p.goto(v.url)
        until(lambda: v.state()['ready'])
        idle(p)
        _, pages = export(p, 'slide', len(names))
        assert downloads == ['ImageQC.pdf']
        text = '\n'.join(pages)
        assert names[0] in text
        assert 'ln(1 + intensity)' in text and 'P05' in text and 'P95' in text
        matrices = [t for t in pages if 'Channel correlation' in t]
        assert len(matrices) > 1
        assert names[-1] in matrices[-1]
        p.close()
        print('Verified image-only 18-channel PDF with paginated matrix and escaped labels')


if __name__ == '__main__':
    with sync_playwright() as pw, TemporaryDirectory() as folder:
        chromium = pw.chromium.launch(executable_path=os.environ.get('CHROMIUM'), args=['--disable-gpu'])
        example = exemplar(chromium)
        wide_panel(chromium, Path(folder)/'Wide.ome.tif')
        chromium.close()
    if os.environ.get('MOSAIC_QC_PDF_EXAMPLE'):
        Path(os.environ['MOSAIC_QC_PDF_EXAMPLE']).write_bytes(example)
