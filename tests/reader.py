"""Browser validation for mask decoding. Run with Python, NumPy, tifffile, imagecodecs, Pillow and Playwright."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image
import tifffile as tif
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


def browser_page(p):
    local = '/tmp/chromium' if Path('/tmp/chromium').exists() else None
    browser = p.chromium.launch(executable_path=os.getenv('CHROMIUM', local), args=['--no-sandbox'])
    page = browser.new_page()
    page.set_content('<input id="file" type="file">')
    for src in ['vendor/mosaic/codecs.js', 'src/mask-reader.js', 'src/sources.js']:
        page.add_script_tag(path=str(ROOT / src))
    return page


def test_reader(page, tmp):
    def verify(name, a, *, page_no=0, subifd=-1, adapter=False):
        path = tmp/name
        page.set_input_files('#file', str(path))
        result = page.evaluate('''async ({page,subifd,adapter}) => {
          const f = document.querySelector('#file').files[0];
          const blob = !adapter ? f : {size:f.size, name:f.name,
            slice:(a,b)=>({arrayBuffer:()=>f.slice(a,b).arrayBuffer()})};
          const m = await MosaicMasks.open(blob, {page,subifd});
          const {width:w,height:h} = m;
          const chunks = await Promise.all([[0,0,w,h,1],[13,9,w-21,h-12,5],[1,0,w-1,h,43],[w-1,h-1,1,1,1]]
            .map(async args=>Array.from(await m.read(...args))));
          return {w,h,chunks};
        }''', dict(page=page_no, subifd=subifd, adapter=adapter))
        assert a.shape == (result['h'],result['w'])
        for actual, expected in zip(result['chunks'], (a,a[9:-3:5,13:-8:5],a[::43,1::43],a[-1:,-1:])):
            np.testing.assert_array_equal(actual, expected.flatten(), err_msg=name)
        print('passed', name, page_no, subifd)

    rng = np.random.default_rng(7)
    a = rng.integers(0,2**32,(103,139),dtype=np.uint32)
    a[0,0:3] = [0,2**31+17,2**32-1]
    for i,(dtype,compression,layout,predictor,big,order) in enumerate([
         ('u4',None,dict(rowsperstrip=8),False,True,'>'),
         ('u4','deflate',dict(tile=(32,48)),True,False,'>'),
         ('u4','lzw',dict(tile=(48,64)),True,True,'<'),
         ('u2','packbits',dict(rowsperstrip=13),False,False,'>'),
         ('u2','lzw',dict(rowsperstrip=100),True,False,'>'),
         ('u1','lzw',dict(tile=(64,64)),False,False,'<'),
         ('u1','deflate',dict(rowsperstrip=13),True,True,'<')]):
        name = f'case{i}.tif'
        values = a.astype(dtype)
        tif.imwrite(tmp/name, values,compression=compression, predictor=predictor, bigtiff=big, byteorder=order, **layout)
        verify(name,values,adapter=(i%2==1))

    with tif.TiffWriter(tmp/'multi.tif', bigtiff=True) as f:
        f.write(a,subifds=1)
        f.write(a[::2,::2], subfiletype=1)
        f.write(a[::-1])
    verify('multi.tif',a[::-1],page_no=1)
    verify('multi.tif',a[::2,::2],subifd=0)
    for dtype in ['u1','u2','bool']:
        arr = a.astype(dtype) if dtype!='bool' else (a%2==0)
        name = f'labels-{dtype}.png'
        Image.fromarray(arr).save(tmp/name)
        verify(name,arr)

    for name,values in [('negative.tif',np.array([[-1]],'i4')),('float.tif',a.astype('f4'))]:
        tif.imwrite(tmp/name,values)
        page.set_input_files('#file',str(tmp/name))
        assert page.evaluate('''async () => {try {
          await (await MosaicMasks.open(document.querySelector('#file').files[0])).read(0,0,1,1);
          return false;
        } catch(e) { return /negative label|Floating-point/.test(e.message); }}''')


    # A synthetic sparse source checks addressing beyond 4 GiB without
    # allocating a multi-gigabyte fixture or relying on a network service.
    name = 'high-offset.tif'
    tif.imwrite(tmp/name,a,bigtiff=True,byteorder='<',rowsperstrip=a.shape[0])
    with tif.TiffFile(tmp/name) as f:
        tag=f.pages[0].tags['StripOffsets']
        original=tag.value[0]
        offset=tag.valueoffset
    page.set_input_files('#file',str(tmp/name))
    result = page.evaluate('''async ({offset,original})=>{
        const data=await document.querySelector('#file').files[0].arrayBuffer();
        const high=2**32;
        new DataView(data).setBigUint64(offset,BigInt(high+original),true);
        const file={size:high+data.byteLength,slice:(a,b)=>({
          arrayBuffer:async()=>a>=high?data.slice(a-high,b-high):data.slice(a,b)
        })};
        const raster=await MosaicMasks.open(file);
        const labels=await raster.read(0,0,3,1);
        try {await raster.read(0,0,raster.width+1,1);return false;} catch(e) {}
        return Array.from(labels);
      }''',dict(offset=offset,original=original))
    assert result==a[0,:3].tolist()
    print('passed BigTIFF offset above 4 GiB and out-of-bounds rejection')

    if (ROOT/'demo'/'cell.ome.tif').is_file():
        file = ROOT/'demo'/'cell.ome.tif'
        page.set_input_files('#file',str(file))
        crop = page.evaluate('''async () => Array.from(await (await MosaicMasks.open(document.querySelector('#file').files[0]))
            .read(576,1024,768,480,7))''')
        np.testing.assert_array_equal(crop,tif.imread(file)[1024:1504:7,576:1344:7].flatten())
        print('passed full-resolution Exemplar cell crop')


if __name__=='__main__':
    with sync_playwright() as p, TemporaryDirectory() as tmp:
        browser = browser_page(p)
        test_reader(browser, Path(tmp))
        browser.context.browser.close()
