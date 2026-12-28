"""Read local stories and real image files in Chromium. Same dependencies as reader.py."""
import base64
import io
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import zipfile

import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright
import tifffile as tif

from reader import ROOT, browser_page


def inspect(page,file,adapter=False,scale=1):
    page.set_input_files('#file',str(file))
    result = page.evaluate('''async ({adapter,scale}) => {
      const f=document.querySelector('#file').files[0];
      let total=0;
      const file=!adapter?f:{name:f.name,size:f.size,slice:(a,b)=>({arrayBuffer:()=>{
        total+=b-a; return f.slice(a,b).arrayBuffer();
      }})};
      const source=await MosaicSources.open(file);
      const {width,height,format,mpp,channels,groups,waypoints,region,downsample}=source;
      const canvas=document.createElement('canvas');
      canvas.width=Math.ceil(width*scale);canvas.height=Math.ceil(height*scale);
      const ctx=canvas.getContext('2d');
      ctx.scale(scale,scale);
      const view={x:0,y:0,w:width,h:height,scale};
      async function render(mix){
        for(let i=0;i<300;i++){
          const {waiting,missing}=source.draw(ctx,view,mix,()=>{});
          if (missing) throw Error(source.lastError);
          if (!waiting) return;
          await new Promise(r=>setTimeout(r,12));
        }
        throw Error('Timed out');
      }
      await render(channels);
      const sample=()=>Array.from(ctx.getImageData(canvas.width>>1,canvas.height>>1,1,1).data);
      const pixel=sample();
      const pixels=ctx.getImageData(0,0,canvas.width,canvas.height).data;
      let sum=0;
      for(let i=0;i<pixels.length;i+=4)sum+=pixels[i]+pixels[i+1]+pixels[i+2];
      await render(channels.map(c=>({...c,on:false})));
      if(sample().slice(0,3).some(v=>v!==0))throw Error('Hidden channel visible');
      return {pixel,width,height,mpp,format,channels,groups,waypoints,region,downsample,sum,total};
    }''',dict(adapter=adapter,scale=scale))
    print('passed',file.name,result['format'],result['width'],result['height'],result['pixel'],result['total'],flush=True)
    assert result['sum']>0
    return result


def check_split(page,file,scale):
    """Alternate visible tile requests as the interactive viewer does."""
    page.set_input_files('#file',str(file))
    reads=page.evaluate('''async scale => {
      const f=document.querySelector('#file').files[0];
      let reads=0;
      const source=await MosaicSources.open({
        name:f.name,size:f.size,slice:(a,b)=>({arrayBuffer:()=>{
          reads++;return f.slice(a,b).arrayBuffer();
        }})
      });
      const before=reads;
      const W=source.width,H=source.height;
      function pane(w,h,k,draw){
        const c=Object.assign(document.createElement('canvas'),
          {width:Math.ceil(w*k),height:Math.ceil(h*k)});
        const ctx=c.getContext('2d');
        ctx.scale(k,k);
        const view={x:0,y:0,w,h,scale:k};
        return {
          paint:color=>{
            const mix=source.channels.map((ch,i)=>({...ch,on:i===0,color}));
            const result=draw(ctx,view,mix,()=>{});
            if(result.missing)throw Error(source.lastError||source.overviewError);
            return result.waiting;
          },
          sample:()=>ctx.getImageData(c.width>>1,c.height>>1,1,1).data
        };
      }
      const main=pane(Math.min(W,530),Math.min(H,530),1,source.draw);
      const whole=pane(W,H,scale,source.drawOverview);
      for(const color of ['#ff0000','#00ff00']){
        for(let n=0;n<600;n++){
          const a=main.paint('#ffffff'),b=whole.paint(color);
          if(color==='#00ff00'&&a)throw Error('Overview evicted detail tiles');
          if(!a&&!b)break;
          if(n===599)throw Error('Split views did not finish');
          await new Promise(resolve=>setTimeout(resolve,10));
        }
        const [r,g,b]=main.sample(),[x,y,z]=whole.sample();
        if(!r||r!==g||r!==b)throw Error('Detail is not grayscale');
        if(z||(color==='#ff0000'?(!x||y):(!y||x)))throw Error('Overview mix was lost');
      }
      const end=reads;
      if(whole.paint('#00ff00')||main.paint('#ffffff')||end!==reads)
        throw Error('Stable split view reloaded');
      return end-before;
    }''',scale)
    print('passed simultaneous grayscale detail and color overview',file.name,reads,'reads')
    return reads


def check_sources(page,tmp):
    im = Image.new('L',(41,33),210)
    stream = io.BytesIO()
    im.save(stream,format='PNG')
    tile = stream.getvalue()
    key='data/A/0_0_0.png'
    doc=dict(Title='Mosaic Δ',PixelsPerMicron=2, Images=[dict(Path='data',Width=41,Height=33,TileSize=[64,64])],
             Channels=[dict(Name='DNA',Path='A')],Groups=[dict(Name='Tissue',Channels=['DNA'],Colors=['ff0000'])],
             MosaicRegion=dict(x=37,y=49,w=81,h=65),MosaicDownsample=2,
             Stories=[dict(Waypoints=[dict(Name='Δ test',Group='Tissue',Pan=[.45,.3],Zoom=2.2,
                 MosaicFlipH=True,MosaicRotation=-31),dict(Name='Fit',MosaicFit=True)])])
    with zipfile.ZipFile(tmp/'story.zip','w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('folder/exhibit.json',json.dumps(doc))
        z.writestr('folder/'+key,tile)
        z.writestr('folder/index.html','<script>window.leak=true</script>')
    payload=dict(exhibit=doc,tiles=[[key,len(tile)]],blockSize=31)
    text='<script>window.leak=true</script><script id="payload" type="application/json">'+json.dumps(payload,ensure_ascii=False)+'</script>'
    for i in range(0,len(tile),31):
        text+='<script type="application/octet-stream" class="mosaic-block">data:image/png;base64,'+base64.b64encode(tile[i:i+31]).decode()+'</script>'
    (tmp/'story.html').write_text(text,encoding='utf-8')
    for name in ['story.zip','story.html']:
        r=inspect(page,tmp/name)
        assert r['pixel']==[210,0,0,255] and r['mpp']==.5 and r['region']==[37,49,81,65] and r['downsample']==2
        w=r['waypoints'][0]
        assert w['x']==.45*33 and w['y']==.3*33 and w['flipH'] and w['angle']==-31 and w['scale']==2.2/33
        assert r['waypoints'][1]['fit']
        assert not page.evaluate('!!window.leak')

    # Both panes need the same tile at startup. Recoloring reuses its plane.
    assert check_split(page,tmp/'story.html',1)==1

    # Legacy Minerva packages can expose pre-rendered groups instead of
    # grayscale channels. Their RGB tiles must retain their stored colors.
    rgb=io.BytesIO()
    Image.new('RGB',(41,33),(15,124,148)).save(rgb,format='PNG')
    legacy=dict(Images=doc['Images'],Groups=[dict(Name='Pathology',Path='A')])
    with zipfile.ZipFile(tmp/'legacy.zip','w') as z:
        z.writestr('exhibit.json',json.dumps(legacy))
        z.writestr(key,rgb.getvalue())
    r=inspect(page,tmp/'legacy.zip')
    assert r['pixel']==[15,124,148,255] and r['channels'][0]['rgb']

    def rejects(name,pattern):
        page.set_input_files('#file',str(tmp/name))
        message=page.evaluate('''async ()=>{try{
           await MosaicSources.open(document.querySelector('#file').files[0]);
           return '';
         }catch(e){return e.message;}}''')
        assert pattern in message, (pattern,message)
    linked=dict(exhibit=doc,linked=True)
    (tmp/'linked.html').write_text('<script id="payload" type="application/json">'+json.dumps(linked)+'</script>')
    rejects('linked.html','Linked story HTML')
    with zipfile.ZipFile(tmp/'bad.zip','w') as z:
        z.writestr('exhibit.json',json.dumps(legacy))
        z.writestr('../'+key,rgb.getvalue())
    rejects('bad.zip','relative paths')
    tif.imwrite(tmp/'stack.ome.tif',np.zeros((2,14,15),'u2'),metadata={'axes':'ZYX'})
    rejects('stack.ome.tif','single Z plane')

    for name in ['color.tif','color.jpg','color.png']:
        img=Image.new('RGB',(52,36),(120,48,25))
        img.save(tmp/name)
        assert np.allclose(inspect(page,tmp/name)['pixel'][:3],[120,48,25],atol=2)

    rng=np.random.default_rng(1)
    raw=rng.integers(0,2**16,(2,653,787),dtype='u2')
    with tif.TiffWriter(tmp/'test.ome.tif',ome=True,bigtiff=True) as f:
        f.write(raw,subifds=1,photometric='minisblack',tile=(256,256),compression='deflate',
                metadata={'axes':'CYX','PhysicalSizeX':.65,'PhysicalSizeY':.65,'Channel':{'Name':['DNA','CD45']}})
        f.write(raw[:,::2,::2],subfiletype=1,photometric='minisblack',tile=(128,128),compression='lzw')
    for scale in [1,.5]:
        r=inspect(page,tmp/'test.ome.tif',True,scale)
        assert r['mpp']==.65 and [c['name'] for c in r['channels']]==['DNA','CD45']
        if scale==.5:assert r['total']<(tmp/'test.ome.tif').stat().st_size//2

    check_split(page,tmp/'test.ome.tif',.5)
    # A flat TIFF larger than the overview cache uses sampled levels.
    flat=tmp/'flat.tif'
    tif.imwrite(flat,np.full((2176,3072),127,dtype='u1'),tile=(256,256),compression='deflate')
    check_split(page,flat,1/16)

    # Alternating intensity traverses every 512-pixel display tile boundary.
    # Clamp enough samples to black and white to make the auto window exact.
    yy,xx=np.indices((527,1041))
    gradient=np.clip((3*xx+5*yy)%320-32,0,255).astype('u1')
    fn=tmp/'gradient.tif'
    tif.imwrite(fn,gradient,tile=(128,128),compression='deflate',predictor=True)
    page.set_input_files('#file',str(fn))
    assert page.evaluate('''async () => {
      const s=await MosaicSources.open(document.querySelector('#file').files[0]);
      for(const step of [1,2]){
        const w=Math.ceil(s.width/step),h=Math.ceil(s.height/step);
        const c=Object.assign(document.createElement('canvas'),{width:w,height:h});
        const ctx=c.getContext('2d');ctx.scale(1/step,1/step);
        const view={x:0,y:0,w:s.width,h:s.height,scale:1/step};
        for(let attempt=0;attempt<200;attempt++){
          const stats=s.draw(ctx,view,s.channels,()=>{});
          if(stats.missing)throw Error(s.lastError);
          if(!stats.waiting)break;
          await new Promise(r=>setTimeout(r,10));
        }
        const rgba=ctx.getImageData(0,0,w,h).data;
        for(let y=0;y<Math.floor(s.height/step);y++)for(let x=0;x<Math.floor(s.width/step);x++){
          const expected=Math.min(255,Math.max(0,((x*3+y*5)*step)%320-32));
          if(rgba[(y*w+x)*4]!==expected)throw Error('Mismatch at '+[step,x,y,rgba[(y*w+x)*4],expected]);
        }
      }
      return true;
    }''')
    print('passed pixel-exact TIFF display across tile seams at two zoom levels')

    for path in sorted((ROOT/'demo').glob('*.html')):
        r=inspect(page,path,False,.25)
        assert len(r['channels'])==12 and len(r['groups'])==5 and len(r['waypoints'])==4
    if len(sys.argv)>1:
        real=Path(sys.argv[1])
        r=inspect(page,real,True,.25)
        assert r['total']<real.stat().st_size/3 and len(r['channels'])==12


if __name__=='__main__':
    with sync_playwright() as p, TemporaryDirectory() as tmp:
        page=browser_page(p)
        check_sources(page,Path(tmp))
        page.context.browser.close()
