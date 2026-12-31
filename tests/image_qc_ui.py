"""Check Image QC exports against independently decoded Exemplar and TIFF pixels."""
import base64
import csv
import io
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright
import tifffile as tif

from gating_v03 import ORIGINAL, download
from integration import DEMO, Viewer, applied, idle, until
from test_demo_rois import csv_regions, demo


def report(p, scope, sections, cards):
    p.select_option('#iqScope', scope)
    p.click('#iqGenerate')
    p.locator('#iqHtml:enabled').wait_for(timeout=90000)
    assert p.locator('#iqReport .iqSection').count() == sections
    assert p.locator('#iqReport .iqCard').count() == cards
    assert p.locator('#iqReport .iqCard img.iqThumb').count() == cards
    assert p.locator('#iqReport .iqCard svg.iqHist').count() == cards
    assert p.locator('#iqReport .iqMatrix').count() == sections
    return tuple(list(csv.DictReader(io.StringIO(download(p, button).decode('utf-8-sig'))))
                 for button in ('#iqSummaryCsv', '#iqCorrelationCsv'))


def offline(browser, p, path, cards):
    path.write_bytes(download(p, '#iqHtml'))
    view = browser.new_page(offline=True, java_script_enabled=False)
    view.goto(path.resolve().as_uri())
    assert view.locator('.iqCard:visible').count() == cards
    assert view.locator('img.iqThumb').evaluate_all(
        "imgs => imgs.length && imgs.every(i => i.src.startsWith('data:image/') && i.naturalWidth > 1)")
    assert view.locator('svg.iqHist').count() == cards
    assert view.locator('.iqMatrix').count() == 5
    view.close()
    # The Windows release publishes this verified public demo report.
    if os.environ.get('MOSAIC_QC_EXAMPLE'):
        Path(os.environ['MOSAIC_QC_EXAMPLE']).write_bytes(path.read_bytes())
    with ZipFile(io.BytesIO(download(p, '#iqZip'))) as archive:
        images = [name for name in archive.namelist() if name.lower().endswith('.png')]
        assert len(set(images)) == cards and not archive.testzip()
        for name in images:
            with Image.open(io.BytesIO(archive.read(name))) as image:
                assert image.format == 'PNG' and min(image.size) > 1
                image.verify()


def story_pixels(path):
    """Decode the finest marker and DNA tiles without Mosaic Data."""
    text = path.read_bytes()
    start = text.index(b'{"mosaicSave":')
    data = json.loads(text[start:text.index(b'</script>', start)])
    image = data['exhibit']['Images'][0]
    paths = {c['Path']: c['Name'] for c in data['exhibit']['Channels']
             if c['Name'] in ('CD45', 'ECAD', 'DNA_6', 'DNA_7', 'DNA_8')}
    planes = {name: np.full((image['Height'], image['Width']), -1, np.int16) for name in paths.values()}
    tw, th = image['TileSize']
    blocks = text.split(b'class="mosaic-block">data:image/jpeg;base64,')[1:]
    for (key, size), block in zip(data['tiles'], blocks, strict=True):
        _, channel, tile = key.split('/')
        if channel in paths and tile.startswith('0_'):
            _, x, y = map(int, tile.split('.')[0].split('_'))
            raw = base64.b64decode(block.split(b'</script>', 1)[0])
            assert len(raw) == size
            pixels = np.asarray(Image.open(io.BytesIO(raw)).convert('L'))
            planes[paths[channel]][y*th:(y+1)*th, x*tw:(x+1)*tw] = pixels
    assert all(np.min(values) >= 0 for values in planes.values())
    return planes


def inside_ring(ring, x, y):
    """Winding number, including boundary samples in the footprint."""
    turns = np.zeros(x.shape, dtype=np.int8)
    edge = np.zeros_like(x, dtype=bool)
    for (a, b), (c, d) in zip(ring, ring[1:] + ring[:1]):
        side = (c-a)*(y-b) - (d-b)*(x-a)
        turns += (b <= y) & (y < d) & (side > 0)
        turns -= (d <= y) & (y < b) & (side < 0)
        edge |= (side == 0) & ((x-a)*(x-c) <= 0) & ((y-b)*(y-d) <= 0)
    return (turns != 0) | edge


def sparse_story(path):
    """Leave the right half of channel B missing. True zeroes are in the left half."""
    fields = dict(Title='Sparse', Images=[dict(Path='tiles', Width=64, Height=32, TileSize=32)],
                  Channels=[dict(Name=name, Path=name) for name in 'AB'],
                  Groups=[dict(Name='Fields', Channels=['A', 'B'])])
    with ZipFile(path, 'w') as archive:
        archive.writestr('exhibit.json', json.dumps(fields))
        steps = np.arange(32, dtype=np.uint8)
        for name, tile, pixels in [('A', 0, steps), ('A', 1, steps + 32), ('B', 0, 2*steps)]:
            stream = io.BytesIO()
            Image.fromarray(np.tile(pixels, (32, 1))).save(stream, format='PNG')
            archive.writestr(f'tiles/{name}/0_{tile}_0.png', stream.getvalue())


def measured_pixels(values, area, scale):
    """Apply the demo CSV to pixel centres in the story's unrotated frame."""
    if area is None:
        step = 4 if scale == 1 else 1
        return values[::step, ::step], step
    kind, rings = area
    # The story stores both axes divided by its image height. Reproduce that
    # round-trip for centres falling exactly on diagonal polygon boundaries.
    height = len(values)
    rings = [[(u/scale/height*height, v/scale/height*height) for u, v in ring] for ring in rings]
    a, b = np.min(rings[0], axis=0)
    c, d = np.max(rings[0], axis=0)
    y, x = np.mgrid[int(b):int(np.ceil(d)), int(a):int(np.ceil(c))]
    pixels = values[y, x].astype(float)
    x, y = x + .5, y + .5
    if kind == 'Rectangle':
        mask = (a <= x) & (x <= c) & (b <= y) & (y <= d)
    elif kind == 'Oval':
        mask = ((2*x-a-c)/(c-a))**2 + ((2*y-b-d)/(d-b))**2 <= 1
    else:
        mask = inside_ring(rings[0], x, y)
        for hole in rings[1:]:
            mask &= ~inside_ring(hole, x, y)
    return np.where(mask, pixels, np.nan), 1


def stats(row, grid, bits, step=1):
    grid = grid.astype(float)
    pixels = grid[np.isfinite(grid)]
    edges = np.concatenate([np.abs(np.diff(grid, axis=i)).ravel() for i in (0, 1)])
    p01, p05, median, p95, p99 = np.percentile(pixels, [1, 5, 50, 95, 99])
    expected = dict(Bits=bits, Step=step, Total=pixels.size, Valid=pixels.size, Missing=0,
                    Min=pixels.min(), P01=p01, P05=p05, Median=median, P95=p95, P99=p99,
                    Max=pixels.max(), Range=np.ptp(pixels), P99_P01=p99-p01, Mean=pixels.mean(),
                    SD=pixels.std(), Zero=(pixels == 0).sum(), Ceiling=(pixels == 2**bits-1).sum(),
                    EdgePairs=np.isfinite(edges).sum(), MeanGradient=np.nanmean(edges))
    np.testing.assert_allclose([float(row[key]) for key in expected], list(expected.values()),
                               rtol=1e-9, atol=1e-9, err_msg=str(row))


def foreground(values):
    """Fraction above Otsu's threshold, using cumulative sums of intensities."""
    counts = np.bincount(values.astype(int))
    n = counts.cumsum()[:-1]
    intensity = (counts * np.arange(len(counts))).cumsum()[:-1]
    numerator = (intensity - n*values.mean())**2
    score = numerator / np.maximum(1, n*(len(values)-n))
    return np.mean(values > score.argmax())


def check_cycles(cycles, name, samples, summary):
    ref = samples['DNA_6']
    rows = [c for c in cycles if c['ROI'] == name]
    assert {c['Channel'] for c in rows} == {'DNA_7', 'DNA_8'}
    coverage = foreground(ref)
    for row in rows:
        marker = row['Channel']
        target = samples[marker]
        assert row['Reference'] == 'DNA_6' and int(row['N']) == len(ref)
        assert row['Slide'] == summary[marker]['Slide'] and row['Scope'] == summary[marker]['Scope']
        expected = dict(ReferenceCoverage=coverage, Coverage=foreground(target),
                        CoverageChange=foreground(target)-coverage, Pearson=np.corrcoef(ref, target)[0, 1],
                        ReferenceGradient=float(summary['DNA_6']['MeanGradient']),
                        Gradient=float(summary[marker]['MeanGradient']))
        if np.median(ref):
            expected['MedianRatio'] = np.median(target)/np.median(ref)
        else:
            assert row['MedianRatio'] == ''
        np.testing.assert_allclose([float(row[k]) for k in expected], list(expected.values()), atol=1e-9)


def exemplar(browser, folder, scale):
    path = DEMO/'Exemplar-001-4x-ROIs.html'
    if scale == 1:
        path = folder/'Exemplar-001-ROIs.html'
        path.write_bytes(demo.embed((DEMO/'Exemplar-001.html').read_bytes()))
    planes = story_pixels(path)
    with Viewer(path, mask=DEMO/'cell.ome.tif', table=DEMO/'quantification.csv', open_browser=False) as v:
        p = browser.new_page(viewport={'width': 1440, 'height': 900})
        errors = []
        p.on('pageerror', lambda e: errors.append(str(e)))
        command = v.command(waypoint=0, ids=[2221], channels=['DNA_6'])
        p.goto(v.url)
        before = applied(v, command)
        idle(p)
        assert before['dataset']['scale'] == [scale, scale]
        p.click('#imageQcButton')
        assert p.is_checked('#iqCurrent') and p.input_value('#iqScope') == 'slide'
        rows, pairs = report(p, 'both', 5, 60)
        cycles = list(csv.DictReader(io.StringIO(download(p, '#iqCyclesCsv').decode('utf-8-sig'))))
        assert len(cycles) == 10
        assert len(rows) == 60 and len(pairs) == 5*78
        assert all(r['Slide'] == before['dataset']['title'] for r in rows + pairs)
        assert all(r['Kind'] == 'story' for r in rows)
        for name, area in {'': None, **csv_regions()}.items():
            summary = {r['Channel']: r for r in rows if r['ROI'] == name}
            corr = {(r['ChannelA'], r['ChannelB']): r for r in pairs if r['ROI'] == name}
            assert len(summary) == 12 and len(corr) == 78
            assert all(r['Scope'] == ('roi' if name else 'slide') for r in summary.values())
            samples = {}
            for channel, values in planes.items():
                grid, step = measured_pixels(values, area, scale)
                stats(summary[channel], grid, 8, step)
                samples[channel] = grid[np.isfinite(grid)]
            pair = corr['ECAD', 'CD45']
            assert int(pair['N']) == len(samples['ECAD'])
            expected = np.corrcoef(samples['ECAD'], samples['CD45'])[0, 1]
            np.testing.assert_allclose(float(pair['Pearson']), expected, atol=1e-9)
            check_cycles(cycles, name, samples, summary)
        if scale == 4:
            offline(browser, p, folder/'report.html', 60)
        p.click('#iqDone')
        p.locator('#imageQc').wait_for(state='hidden')
        after = v.state()
        for key in ('ids', 'channels', 'waypoint', 'group', 'tableRevision', 'gates'):
            assert before[key] == after[key], key
        assert after['dataset']['rois'] == before['dataset']['rois']
        assert (DEMO/'quantification.csv').read_bytes() == ORIGINAL
        p.close()
        assert not errors, errors
        print(path.name, 'verified CD45 × ECAD on slide and four ROIs, 60 thumbnails and 390 correlations')


def batch(browser, folder):
    path = folder/'Defects.ome.tif'
    signal = np.linspace(0, 65535, 64*48, dtype=np.uint16).reshape(48, 64)
    signal[:3] = 0
    signal[-4:] = 65535
    channels = dict(Signal=signal, Inverse=65535-signal, Flat=np.full_like(signal, 35000),
                    Dead=np.zeros_like(signal))
    tif.imwrite(path, np.stack(list(channels.values())), photometric='minisblack',
                metadata={'axes': 'CYX', 'Channel': {'Name': list(channels)}})
    extra = folder/'missing.zip'
    sparse_story(extra)
    with Viewer(path, open_browser=False) as v:
        p = browser.new_page(viewport={'width': 1280, 'height': 800})
        errors = []
        p.on('pageerror', lambda e: errors.append(str(e)))
        p.goto(v.url)
        until(lambda: v.state()['ready'])
        idle(p)
        p.click('#imageQcButton')
        p.set_input_files('#iqFiles', extra)
        rows, pairs = report(p, 'slide', 2, 6)
        assert len(rows) == 6 and len(pairs) == 13
        assert {r['Slide'] for r in rows} == {'Defects', 'Sparse'}
        summary = {r['Channel']: r for r in rows}
        for key, image in channels.items():
            assert summary[key]['Kind'] == 'raw'
            stats(summary[key], image, 16)
        for pair in pairs:
            a, b = pair['ChannelA'], pair['ChannelB']
            if pair['Slide'] == 'Defects':
                assert int(pair['N']) == signal.size
                if a in ('Flat', 'Dead') or b in ('Flat', 'Dead'):
                    assert pair['Pearson'] == ''
                else:
                    np.testing.assert_allclose(float(pair['Pearson']), 1 if a == b else -1)
            else:
                assert int(pair['N']) == (1024 if 'B' in (a, b) else 2048)
                np.testing.assert_allclose(float(pair['Pearson']), 1)
        missing = summary['B']
        assert [int(missing[k]) for k in ('Total', 'Valid', 'Missing', 'Zero')] == [2048, 1024, 1024, 32]
        assert float(missing['Mean']) == 31
        p.uncheck('#iqCurrent')
        p.set_input_files('#iqFiles', [extra, path])
        again, _ = report(p, 'slide', 2, 6)
        assert {r['Channel']: r for r in again} == summary
        p.click('#iqDone')
        assert v.state()['dataset']['title'] == 'Defects'
        # Draw a new polygon and generate a pixel-only report with no table.
        p.click('#roiButton')
        box = p.locator('#field').bounding_box()
        for x, y in [(.42, .42), (.56, .42), (.56, .56)]:
            p.mouse.click(box['x']+x*box['width'], box['y']+y*box['height'])
        p.keyboard.press('Enter')
        p.click('#imageQcButton')
        p.click('#iqClear')
        p.check('#iqCurrent')
        roi_rows, _ = report(p, 'rois', 1, 4)
        assert all(r['ROI'] == 'ROI 1' and 0 < int(r['Valid']) < signal.size for r in roi_rows)
        p.click('#iqDone')
        p.close()
        assert not errors, errors
        print('Verified raw 16-bit data, clipping, flat and dead channels, missing tiles and batch mode')


if __name__ == '__main__':
    with sync_playwright() as pw, TemporaryDirectory() as directory:
        chromium = pw.chromium.launch(executable_path=os.environ.get('CHROMIUM'), args=['--disable-gpu'])
        for scale in (4, 1):
            exemplar(chromium, Path(directory), scale)
        batch(chromium, Path(directory))
        chromium.close()
