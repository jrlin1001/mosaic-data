"""Compare all labeled pixels in the live overlay with independent mask lookups."""
import base64
import csv
import os

import numpy as np
import tifffile
from playwright.sync_api import sync_playwright
from gating_v03 import log_cut
from integration import DEMO, Viewer, applied, idle


def read_classes(page, palette):
    # Read only color indexes for the source extent, with no screenshot or image file.
    encoded = page.locator('#field').evaluate("""(canvas,colors) => {
        const a=canvas.getContext('2d').getImageData(0,0,2511,3139).data
        const numbers=colors.map(rgb=>(rgb[0]<<16)+(rgb[1]<<8)+rgb[2])
        const codes=new Uint8Array(2511*3139)
        for(let i=0; i<codes.length; i++){
            const k=i*4
            const packed=(a[k]<<16)+(a[k+1]<<8)+a[k+2]
            codes[i]=numbers.indexOf(packed)+1
        }
        const chunks=[]
        for(let k=0; k<codes.length; k+=32768)
            chunks.push(String.fromCharCode(...codes.subarray(k,k+32768)))
        return btoa(chunks.join(''))
    }""", palette)
    return np.frombuffer(base64.b64decode(encoded), dtype=np.uint8).reshape((3139, 2511))


def check(browser, story, labels, rows):
    errors = []
    with Viewer(story, mask=DEMO/'cell.ome.tif', nuclei=DEMO/'nuclei.ome.tif',
                table=DEMO/'quantification.csv', open_browser=False) as v:
        p = browser.new_page(viewport=dict(width=3100, height=4100), device_scale_factor=1)
        p.on('pageerror', lambda e: errors.append(str(e)))
        setup = v.command(waypoint=0, ids=[], visible=True, mode='fill', opacity=1,
                          gates=[dict(marker=m, threshold=1500) for m in ('CD45', 'ECAD')])
        p.goto(v.url)
        applied(v, setup)
        idle(p)
        p.click('#gateTab')
        p.select_option('#marker','CD45')
        p.click('#gate2D')
        p.select_option('#markerY','ECAD')
        # Keep the camera at one mask pixel per screen pixel regardless of dock width.
        p.add_style_tag(content='#field{width:2511px;height:3139px}')
        idle(p)
        width, height = p.locator('#field').evaluate('c=>[c.width,c.height]')
        print(story.name, 'canvas', width, height)
        assert width >= 2511 and height >= 3139
        total = 0
        for xcut,ycut in [(1500,1500),(2000,1000)]:
            p.fill('#cut',log_cut(xcut))
            p.fill('#cutY',log_cut(ycut))
            palette=[[97,116,148],[57,217,160],[255,105,133],[255,220,105]]
            codes=np.zeros(len(rows)+1,dtype='uint8')
            for i,row in rows.items():
                codes[i]=1+int(float(row['CD45'])>=xcut)+2*int(float(row['ECAD'])>=ycut)
            for key, mask in labels.items():
                state=applied(v,v.command(mask=key,viewport=[0,0,width,height],ids=[]))
                idle(p)
                assert state['mask']==key
                assert state['viewport'] == [0,0,2511,3139], state['viewport']
                actual = read_classes(p, palette)
                expected = codes[mask]
                bad = (expected != 0) & (actual != expected)
                n = int(np.count_nonzero(expected))
                print(xcut,ycut,key, 'labeled pixels', n, 'differences', np.count_nonzero(bad), 'colors', len(palette))
                assert not bad.any(), np.argwhere(bad)[:5]
                total += n
        p.close()
        assert not errors, errors
        return total


if __name__ == '__main__':
    with (DEMO/'quantification.csv').open(encoding='utf-8-sig', newline='') as f:
        table = {int(r['CellID']): r for r in csv.DictReader(f)}
    masks = {k: tifffile.imread(DEMO/name) for k, name in [('cell','cell.ome.tif'),('nucleus','nuclei.ome.tif')]}
    assert all(set(np.unique(m)) == {0, *table.keys()} for m in masks.values())
    checked = []
    with sync_playwright() as pw:
        for name in ('Exemplar-001.html','Exemplar-001-4x.html'):
            browser = pw.chromium.launch(executable_path=os.getenv('CHROMIUM'), args=['--disable-gpu'])
            try:
                checked.append(check(browser, DEMO/name, masks, table))
            finally:
                browser.close()
    assert checked[0] == checked[1]
    print('PASS', sum(checked), 'labeled pixel checks at one screen pixel per mask pixel.')
