"""Exercise the packaged UI, local server and Python client together in Chromium."""
from pathlib import Path
import json,os,sys,tempfile,time,csv,math
import numpy as np
from PIL import Image
import tifffile as tif
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'python'))
from mosaicdata import Viewer
DEMO=ROOT/'demo'
def until(check,seconds=15):
    deadline=time.monotonic()+seconds
    while time.monotonic()<deadline:
        result=check()
        if result:return result
        time.sleep(.06)
    raise AssertionError('Timed out waiting for the requested state')

def applied(client,cmd):
    until(lambda:client.state()['applied']==cmd['revision'])
    st=client.state()
    assert st['ready'] and not st['error'],st
    return st

def idle(page):
    page.wait_for_timeout(120)
    page.locator('#busy').wait_for(state='hidden',timeout=60000)

def check_exemplar(browser,small,errors):
    file=DEMO/('Exemplar-001-4x.html' if small else 'Exemplar-001.html')
    mask=tif.imread(DEMO/'cell.ome.tif')
    nuclei=tif.imread(DEMO/'nuclei.ome.tif')
    assert (mask[nuclei!=0]==nuclei[nuclei!=0]).all()
    with (DEMO/'quantification.csv').open() as f:
        data={int(a['CellID']):a for a in csv.DictReader(f)}
    assert len(data)==10991
    assert sorted(data)==list(np.unique(mask)[1:])
    yy,xx=np.where(mask);labels=mask[yy,xx]
    counts=np.bincount(labels)[1:]
    np.testing.assert_array_equal(counts,[int(data[i]['Area']) for i in sorted(data)])
    for label,coord in [('X_centroid',xx),('Y_centroid',yy)]:
        np.testing.assert_allclose(np.bincount(labels,weights=coord)[1:]/counts,[float(data[i][label]) for i in sorted(data)])
    with Viewer(file,mask=DEMO/'cell.ome.tif',nuclei=DEMO/'nuclei.ome.tif',
                table=DEMO/'quantification.csv',open_browser=False) as v:
        pending=v.command(colorBy='CD45',mode='fill',opacity=1,ids=[2221])
        page=browser.new_page(viewport={'width':1440,'height':900})
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.on('request',lambda r:errors.append(r.url) if not r.url.startswith((v.url,'data:','blob:')) else None)
        page.goto(v.url);st=applied(v,pending);idle(page)
        scale=4 if small else 1
        assert st['dataset']['scale']==[scale,scale] and st['dataset']['rows']==len(data)
        assert st['ids']==[2221] and st['colorBy']=='CD45'
        assert page.locator('#body [data-cell="2221"]').get_attribute('aria-selected')=='true'
        print(file.name,'verified full table, IDs and mask dimensions')
        # Independent hit-test positions derived from slide coordinates.
        # Send an identical full-resolution viewport to both story variants.
        for waypoint,angle in [(0,0),(3,-32)]:
            applied(v,v.command(waypoint=waypoint,ids=[],colorBy='',mode='fill',opacity=1,mask='cell'))
            idle(page)
            box=page.locator('#field').bounding_box()
            factor=3139/(math.ceil(3139/scale)*scale)
            zoom=box['width']*factor/(625 if waypoint==0 else 600)
            hits=0
            for id in [2221,2191,2278,2184,2249,2200,2244,2219,2220,2299,2222,2226]:
                row=data[id]
                x,y=[round(float(row[a])) for a in ('X_centroid','Y_centroid')]
                if mask[y,x]!=id:continue
                dx,dy=x+.5-956/factor,y+.5-1264/factor
                a=math.radians(angle)
                px=box['width']/2+zoom*(dx*math.cos(a)-dy*math.sin(a))
                py=box['height']/2+zoom*(dx*math.sin(a)+dy*math.cos(a))
                if not 50<px<box['width']-40 or not 80<py<box['height']-50:continue
                # Sample the rendered overlay before selecting.
                pixel=page.evaluate('''([x,y])=>Array.from(document.getElementById("field").getContext("2d").getImageData(Math.floor(x),Math.floor(y),1,1).data)''',[px,py])
                if max(abs(x-y) for x,y in zip(pixel,[190,255,239]))>3:
                    continue
                page.mouse.click(box['x']+round(px),box['y']+round(py))
                until(lambda:v.get_selection()==[id],seconds=5)
                hits+=1
                if hits==5:break
            assert hits>=4,hits
            print('  rotation',angle,'matched',hits,'display pixels and exact clicks')
        # A script can send an identical full-mask crop to either story.
        applied(v,v.command(waypoint=0,viewport=[896,1204,120,120],ids=[2221]))
        idle(page)
        box=page.locator('#field').bounding_box()
        x,y,w,h=v.state()['viewport']
        np.testing.assert_allclose([x+w/2,y+h/2,min(w,h)],[956,1264,120],atol=1e-4)
        assert v.get_selection()==[2221]
        # Crossing client / browser boundary, including sparse table updates.
        with Viewer.attach(v.url) as other:
            st=applied(v,other.command(waypoint=0,ids=[2221,2191],mask='nucleus',colorBy='ECAD',channels=['DNA_6','ECAD'],mode='both',opacity=.63))
            assert st['mask']=='nucleus' and st['ids']==[2221,2191]
            page.click('#only')
            with page.expect_download() as dl:page.click('#export')
            with open(dl.value.path()) as f:assert {int(r['CellID']) for r in csv.DictReader(f)}=={2191,2221}
            page.click('#clear');until(lambda:other.get_selection()==[])
            page.click('#plotTab');page.wait_for_timeout(160)
            plot=page.locator('#plot').bounding_box()
            page.mouse.move(plot['x']+46,plot['y']+10);page.mouse.down()
            page.mouse.move(plot['x']+plot['width']*.55,plot['y']+plot['height']*.80,steps=4);page.mouse.up()
            until(lambda: 0<len(v.get_selection())<len(data))
            print('  gated',len(v.get_selection()),'rows, selected CSV verified')
            page.click('#gridTab');page.click('#clear');page.fill('#search','2221');page.press('#search','Enter')
            until(lambda:other.get_selection()==[2221])
            other.update_table([dict(CellID=2221,Phenotype='T cell, α',X_centroid=956,Y_centroid=1264)])
            st=applied(v,other.color_by('Phenotype'))
            assert st['dataset']['rows']==1 and st['ids']==[2221] and 'T cell' in page.inner_text('#categories')
            until(lambda:v.state()['dataset']['unmatchedLabelsObserved']>0)
            assert 'warn' in page.locator('#alignment').get_attribute('class')
        if small:
            # Independent crop and edge cases, including a mask with uint32 max.
            with tempfile.TemporaryDirectory() as tmp:
                tmp=Path(tmp)
                wide=tmp/'wide.png';Image.new('RGB',(128,64),(12,47,85)).save(wide)
                a=np.zeros((500,500),np.uint32);a[238:262,238:262]=4294967295
                tif.imwrite(tmp/'mask.tif',a)
                (tmp/'t.csv').write_text('CellID,group,X_centroid,Y_centroid\n4294967295,"<script>unsafe</script>",250,250\n')
                page.click('#openFiles')
                for id,path in [('storyFile',wide),('maskFile',tmp/'mask.tif'),('tableFile',tmp/'t.csv')]:
                    page.set_input_files('#'+id,path)
                page.click('#openNow');page.locator('#loadError').filter(has_text='aspect').wait_for()
                page.fill('#bounds','50 150 400 200');page.click('#openNow')
                until(lambda:v.state()['dataset'].get('title')=='wide')
                idle(page)
                box=page.locator('#field').bounding_box()
                page.mouse.click(box['x']+box['width']/2,box['y']+box['height']/2)
                until(lambda:v.get_selection()==[4294967295])
                assert v.state()['dataset']['bounds']==[50,150,400,200]
                assert page.locator('#body script').count()==0
                print('  blocked mismatch and verified manual crop, uint32 max, safe labels')
        page.close()

def geometry(page):
    out=page.evaluate('''() => {
      const results=[];
      for(const [im,mask,b,expected] of [
        [{width:628,height:785,region:[0,0,2511,3139],downsample:4},{width:2511,height:3139},null,[4,4]],
        [{width:409,height:231},{width:1635,height:925},null,[1635/409,925/231]],
        [{width:1250,height:675},{width:4000,height:4000},[100,300,2500,1350],[2,2]],
        [{width:400,height:100,region:[0,0,391,95],downsample:null},{width:400,height:100},null,[1,1]],
        [{width:103,height:98,region:[404,223,411,389],downsample:4},{width:1900,height:2100},null,[4,4]]
      ]){
        const m=registration(im,mask,b);
        if(m.kx!==expected[0]||m.ky!==expected[1])throw Error('Unexpected scale');
        for(const [x,y] of [[m.x,m.y],[m.x+m.w-1,m.y+m.h-1],[m.x+9,m.y+10]]){
          const [a,c]=m.mask(...m.image(x+.5,y+.5));if(Math.floor(a)!==x||Math.floor(c)!==y)throw Error('Roundtrip');
        }
        results.push(m.source)
      }
      const bad=[
        ()=>registration({width:600,height:400,region:[100,500,600,400]}, {width:1200,height:800},null),
        ()=>registration({width:40,height:40}, {width:100,height:100},[55,50,60,20]),
        ()=>measurements('CellID,x\\n1,0\\n1,1'),
        ()=>measurements('CellID,x\\n0,2'),
        ()=>measurements('CellID,x\\n4294967296,2')
      ];
      for(const check of bad){let rejected=false;try{check()}catch(e){rejected=true}if(!rejected)throw Error('Unsafe geometry or invalid cell ID accepted')}
      return results
    }''')
    print('verified corner and interior transforms',out)

def main():
    errors=[]
    with sync_playwright() as p:
        path=os.environ.get('CHROMIUM') or ('/tmp/chromium' if Path('/tmp/chromium').exists() else None)
        browser=p.chromium.launch(executable_path=path,args=['--no-sandbox','--disable-gpu'])
        pg=browser.new_page();pg.add_script_tag(path=str(ROOT/'src/data.js'));geometry(pg);pg.close()
        for small in (False,True):check_exemplar(browser,small,errors)
        browser.close()
    assert not errors,errors
    print('PASSED integrated UI / geometry / client checks')
if __name__=='__main__':main()
