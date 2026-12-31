"""Independent checks of Image QC pixel grids across source types."""
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright
import tifffile as tif

from reader import browser_page


def verify(page, path, expected, bits, kind, *, factor=1, step=7, original=False):
    page.set_input_files('#file', str(path))
    result = page.evaluate("""async ({step,original})=>{
        const f=document.querySelector('#file').files[0],s=await MosaicSources.open(f);
        // Viewer-only contrast and visibility must never affect QC.
        s.channels.forEach(c=>Object.assign(c,{on:false,gain:0,levels:{black:7,white:8,gamma:2}}));
        const grid={x:3,y:5,w:s.width-4,h:s.height-7,step,original};
        const ctrl=new AbortController();
        const pending=s.qc.read(0,grid,ctrl.signal);
        ctrl.abort();
        if(await pending.then(()=>true,e=>e.name!=='AbortError'))throw Error('Cancellation failed');
        const planes=[];
        for (const [i,ch] of s.qc.channels.entries()) {
          const values=await s.qc.read(i,grid);
          if(!(values instanceof Float64Array))throw Error('Expected Float64Array');
          planes.push({...ch,factor:values.factor,values:Array.from(values)});
        }
        return {planes,w:s.width,h:s.height};
    }""", dict(step=step, original=original))
    assert len(result['planes']) == len(expected)
    for actual, pixels in zip(result['planes'], expected):
        assert (actual['bits'], actual['kind'], actual['factor']) == (bits, kind, factor)
        yy = np.arange(5, result['h']-2, step) // factor
        xx = np.arange(3, result['w']-1, step) // factor
        np.testing.assert_array_equal(actual['values'], pixels[np.ix_(yy, xx)].ravel(), err_msg=path.name)
    print('passed', path.name, kind, bits, 'level spacing', factor, flush=True)


def check(page, tmp):
    yy, xx = np.indices((103, 2057))
    raw = ((3*xx + 501*yy) % 65536).astype('u2')
    tif.imwrite(tmp/'strip.tif', raw, byteorder='>', photometric='miniswhite', rowsperstrip=11)
    verify(page, tmp/'strip.tif', [raw], 16, 'raw')
    # Force multiple 2 MiB bands in a single strip.
    full = np.tile(raw, (6, 1))
    tif.imwrite(tmp/'bands.tif', full)
    verify(page, tmp/'bands.tif', [full], 16, 'raw', step=13)

    stack = np.stack([raw, 65535-raw])
    coarse = stack[:, ::2, ::2] // 2
    path = tmp/'pyramid.ome.tif'
    with tif.TiffWriter(path, ome=True, bigtiff=True) as out:
        out.write(stack, subifds=1, photometric='minisblack', tile=(16, 16),
                  compression='deflate', metadata={'axes': 'CYX'})
        out.write(coarse, subfiletype=1, photometric='minisblack', tile=(32, 32))
    verify(page, path, coarse, 16, 'raw', factor=2)
    verify(page, path, stack, 16, 'raw', original=True)

    # Only channel one has an overview. Both channels must use the same
    # plane spacing to make pixel-by-pixel correlations comparable.
    path = tmp/'mixed.tif'
    with tif.TiffWriter(path) as out:
        out.write(stack[0], subifds=1, tile=(16, 16))
        out.write(coarse[0], subfiletype=1, tile=(32, 32))
        out.write(stack[1], tile=(64, 64))
    verify(page, path, stack, 16, 'raw')

    # Sparse TIFF block 0 is unknown. The label reader's conventional zero
    # fill is still appropriate for masks, but would bias measured means.
    mono = raw[:, :100].astype('u1')
    path = tmp/'sparse.tif'
    tif.imwrite(path, mono, byteorder='<', tile=(32, 32))
    with tif.TiffFile(path) as f:
        with path.open('r+b') as w:
            for key in ('TileOffsets', 'TileByteCounts'):
                tag = f.pages[0].tags[key]
                w.seek(tag.valueoffset)
                w.write(bytes(tag.valuebytecount // tag.count))
    sparse = mono.astype(float)
    sparse[:32, :32] = np.nan
    verify(page, path, [sparse], 8, 'raw')

    rgba = np.stack([raw, raw//2, raw*2, np.where((xx+yy)%4, 65535, 0).astype('u2')], axis=2)
    tiny = (rgba >> 8).astype('u1')

    def components(arr):
        planes = np.moveaxis(arr[:, :, :3].astype(float), -1, 0)
        planes[:, arr[:, :, 3] == 0] = np.nan
        return planes

    for name, arr, bits in [('rgb.tif', rgba, 16), ('rgb.png', tiny, 8)]:
        path = tmp/name
        if bits == 16:
            tif.imwrite(path, arr, tile=(64, 128), photometric='rgb', extrasamples=['unassalpha'])
        else:
            Image.fromarray(arr).save(path)
        verify(page, path, components(arr), bits, 'rgb')

    # A rendered story group preserves RGB, transparency, and a missing tile.
    story = dict(Images=[dict(Path='tiles', Width=192, Height=64, TileSize=64)],
                 Groups=[dict(Name='Pathology', Path='rgb')])
    expected = np.full((3, 64, 192), np.nan)
    with ZipFile(tmp/'story.zip', 'w') as z:
        z.writestr('exhibit.json', json.dumps(story))
        for tx in (0, 2):
            tile = io.BytesIO()
            sl = slice(64*tx, 64*(tx+1))
            Image.fromarray(tiny[:64, sl]).save(tile, 'PNG')
            z.writestr(f'tiles/rgb/0_{tx}_0.png', tile.getvalue())
            expected[:, :, sl] = components(tiny[:64, sl])
    verify(page, tmp/'story.zip', expected, 8, 'rgb')


if __name__ == '__main__':
    with sync_playwright() as p, TemporaryDirectory() as tmp:
        browser = browser_page(p)
        check(browser, Path(tmp))
        browser.context.browser.close()
