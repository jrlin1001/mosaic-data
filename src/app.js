(()=>{
'use strict';
const $=id=>document.getElementById(id), put=(id,t)=>$(id).textContent=t;
const iconPaths={
 info:'M12 3a9 9 0 1 1 0 18 9 9 0 1 1 0-18ZM12 11v5m0-9v.6',
 terminal:'M4 6l6 6-6 6m9 0h7',
 minus:'M5 12h14',plus:'M5 12h14M12 5v14',
 fit:'M3 9V4h5m8 0h5v5M8 20H3v-5m18 0v5h-5M8 9h8v6H8z',
 full:'M4 9V4h5m6 0h5v5M9 20H4v-5m16 0v5h-5',
 layers:'M2 7l10 5 10-5-10-5ZM2 12l10 5 10-5M2 17l10 5 10-5',
 table:'M3 4h18v16H3zM3 9h18M3 15h18M10 9v11',
 plot:'M3 3v18h18M8 15h.1m2.9-6h.1m3.9 4h.1m.9-8h.1M20 9h.1M11 17h.1M6 12h.1',
 search:'M10 3a7 7 0 1 1 0 14 7 7 0 1 1 0-14Zm5 12 6 6',
 download:'M12 3v12m-5-5 5 5 5-5M4 16v4h16v-4',
 down:'M5 9l7 7 7-7',tune:'M3 6h3m5 0h10M3 18h10m5 0h3M6 4h5v4H6zM13 16h5v4h-5z',
 reset:'M4 11a8 8 0 1 1 1 6M4 5v6h6',
 cross:'M12 4a8 8 0 1 1 0 16 8 8 0 1 1 0-16ZM12 1v5m0 12v5M1 12h5m12 0h5M11 12h2',
 pointer:'M4 3l16 9-7 1-3 7Z',close:'M6 6l12 12M6 18 18 6',
 eye:'M2 12S6 5 12 5s10 7 10 7-4 7-10 7S2 12 2 12ZM15 12a3 3 0 1 1-6 0 3 3 0 0 1 6 0Z',
 hide:'M3 3l18 18M10 5q7-1 12 7l-3 4M6 7l-4 5q6 9 14 6'
};
const icon=k=>'<svg viewBox="0 0 24 24" aria-hidden="true" '+(k==='plot'?'style="stroke-width:2.45"':'')+'><path d="'+iconPaths[k]+'"/></svg>';
for(const el of document.querySelectorAll('[data-icon]')){
 el.insertAdjacentHTML('afterbegin',icon(el.dataset.icon));
 if(el.title)el.setAttribute('aria-label',el.title);
}
const fmt=(n,d=0)=>n.toLocaleString('en-US',{maximumFractionDigits:d,minimumFractionDigits:d});
const setOn=(el,on)=>el.setAttribute('aria-pressed',String(on));
const slider=el=>el.style.setProperty('--p',el.value/el.max*100+'%');
const field=$('field'),ctx=field.getContext('2d',{alpha:false}),plot=$('plot'),pc=plot.getContext('2d');
let selected=new Set(),mask='cell',visible=true,raw=false,only=false,scatter=false,sort='',order=1;
let z=1,cx=0,cy=0,angle=0,fx=1,fy=1,drag=null,brush=null,points=[],plotFrame=0,frame=0,activeRows=[],screenW=0,screenH=0;
let image,g,overlay,channels=[],mix=[],rasters={},table=measurements(null),palette=paletteFor(table,''),cfg={};
let revision=0,loading=false,stopped=false,lastError='',lastMissing='',toastTimer,reportTimer,clickCount=0,hoverCount=0;
const missing=new Set(), one=()=>selected.size===1?table.index.get(selected.values().next().value):null;
const valueAt=(row,k)=>row?.[k], idOf=r=>r[table.key], hasPoint=r=>table.xy&&Number.isFinite(r?.[table.xi])&&Number.isFinite(r?.[table.yi]);
const pos=r=>g.image(r[table.xi]+.5,r[table.yi]+.5);
function toast(msg,ms=5000){
  clearTimeout(toastTimer);put('toast',msg);$('toast').hidden=!msg;
  if(msg&&ms)toastTimer=setTimeout(()=>$('toast').hidden=true,ms)
}
function warn(e){lastError=e.message||String(e);toast(lastError,8000);reportSoon()}
function uiTag(tag,text,cl){
  const el=document.createElement(tag);if(text!=null)el.textContent=text;if(cl)el.className=cl;return el
}
function show(id,title){
  for(const k of ['choose','info','clients','help'])$(k).hidden=k!==id;
  put('dlgTitle',title);if(!$('notes').open)$('notes').showModal();$('notes').scrollTop=0;
}
$('close').onclick=()=>$('notes').close();
$('about').onclick=()=>show('help','Mosaic Data · 0.1.0');
$('api').onclick=()=>{
  show('clients','Universal API · v1');
  put('examples','MATLAB\nv = mosaicData.attach("URL");\nv.colorBy("CD45");\nids = v.getSelection();\n\nPython\nv = Viewer.attach("URL")\nv.color_by("CD45")\nids = v.get_selection()\n\nR\nv <- mosaicData(url = "URL")\nv$colorBy("CD45")\nids <- v$getSelection()');
  put('selPreview','Selection · '+(selected.size?[...selected].slice(0,16).join(', ')+(selected.size>16?' …':''):'No cells selected'))
};
$('copyURL').onclick=async()=>{
  try{await navigator.clipboard.writeText(location.href);put('copyURL','Copied');setTimeout(()=>put('copyURL','Copy session URL'),1800)}
  catch{put('selPreview','Copy the URL from your browser address bar.')}
};
async function request(path,data){
  const r=await fetch(path,data===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
  if(!r.ok)throw Error((await r.json()).error||'Session request failed.');
  return r
}
const json=async(path,data)=>(await request(path,data)).json();
$('shutdown').onclick=async()=>{
  stopped=true;await json('close',{}).catch(()=>{});$('notes').close();
  document.body.replaceChildren(uiTag('p','Session ended. You can close this tab.'));document.body.style.padding='30px';
};
async function fileFor(file,url){
  const {name,size}=file;
  if(size<16*1024**2||/\.(?:png|jpe?g|csv|tsv|txt)$/i.test(name)){
    return new File([await (await request(url)).blob()],name);
  }
  // Align small HTTP reads to 512 KiB pages and reuse nearby tile data.
  const cache=new Map(),unit=524288;
  async function fetchBytes(a,b){
    const r=await fetch(url,{headers:{Range:'bytes='+a+'-'+(b-1)}});
    if(r.status!==206)throw Error('Could not read '+name+'. Check that the file is still available.');
    return r.arrayBuffer()
  }
  async function range(a,b){
    if(b<=a)return new ArrayBuffer(0);
    if(b-a>unit*2)return fetchBytes(a,b);
    const parts=[];
    for(let i=Math.floor(a/unit)*unit;i<b;i+=unit){
      if(!cache.has(i)){
        if(cache.size>=40)cache.delete(cache.keys().next().value);
        cache.set(i,fetchBytes(i,Math.min(i+unit,size)).catch(e=>{cache.delete(i);throw e}))
      }
      const raw=await cache.get(i);parts.push(raw.slice(Math.max(0,a-i),Math.min(b-i,unit)))
    }
    return parts.length===1?parts[0]:new Blob(parts).arrayBuffer()
  }
  return {name,size,url,arrayBuffer:()=>range(0,size),slice:(a=0,b=size)=>({
    arrayBuffer:()=>range(a,Math.min(size,b)),text:async()=>new TextDecoder().decode(await range(a,Math.min(size,b)))
  })};
}
async function configured(group='file'){
  const c=await json(group==='file'?'config':group+'/config'),local={};
  await Promise.all(Object.entries(c.inputs).map(async ([k,v])=>{
    if(k==='table')invariant(v.size<=256*1024**2,'Reduce the measurement table to 256 MiB or less.');
    local[k]=await fileFor(v,group+'/'+k)
  }));
  return {...c,...local}
}
function boundsInput(id){
  const s=$(id).value.trim();
  return s?s.split(/[\s,]+/).map(Number):null
}
$('openFiles').onclick=()=>{show('choose','Open local files');put('loadError','')};
$('openNow').onclick=()=>load(async()=>{
  const files={};
  for(const k of ['story','mask','nuclei','table'])files[k]=$(k+'File').files[0];
  invariant(files.story,'Choose the local story or image first.');
  return {...files,idColumn:$('keyField').value.trim(),bounds:boundsInput('bounds')}
});
$('demoFull').onclick=()=>load(()=>configured('full'));
$('demoLow').onclick=()=>load(()=>configured('low'));
async function load(provider,initial=false){
  if(loading)return;loading=true;clearTimeout(reportTimer);
  $('busy').hidden=false;put('busy','Opening dataset…');put('loadError','');
  $('openNow').disabled=$('demoFull').disabled=$('demoLow').disabled=true;
  try{
    const c=await provider();
    invariant(!c.table||c.table.size<=256*1024**2,'Reduce the measurement table to 256 MiB or less.');
    const [im,cell,nucleus,t]=await Promise.all([MosaicSources.open(c.story),
      c.mask?MosaicMasks.open(c.mask):null,c.nuclei?MosaicMasks.open(c.nuclei):null,
      c.table?c.table.text().then(text=>measurements(text,c.idColumn,c.table.name)):measurements(null)]);
    invariant(!cell||!nucleus||(cell.width===nucleus.width&&cell.height===nucleus.height),'Both label masks must use the same source dimensions.');
    const map=registration(im,cell||nucleus,c.bounds);
    image=im;cfg=c;rasters={cell,nucleus};g=map;table=t;mask=cell?'cell':nucleus?'nucleus':'cell';
    selected.clear();clickCount++;hoverCount++;raw=false;visible=true;only=false;scatter=false;lastError='';lastMissing='';
    put('file',image.title);$('file').title=c.story.name;document.title=image.title+' · Mosaic Data';
    $('search').value='';$('other').replaceChildren();$('extra').open=false;
    $('mode').value=cell||nucleus?'outline':'center';
    $('alpha').value=cell||nucleus?42:90;
    $('notes').close();toast('');setOn($('raw'),false);setOn($('visible'),true);
    $('waypoint').replaceChildren(...image.waypoints.map((w,i)=>new Option(w.name,i)));
    $('storyPanel').hidden=!image.waypoints.length;
    $('group').replaceChildren(...image.groups.map((a,i)=>new Option(a.name,i)));
    $('group').hidden=image.groups.length<=1;
    $('maskPanel').hidden=!cell&&!nucleus&&!t.xy;
    $('cell').disabled=!cell;$('nucleus').disabled=!nucleus;
    document.querySelector('.seg').hidden=!cell&&!nucleus;
    $('drawer').hidden=!table.rows.length&&!cell&&!nucleus;
    changeMask(mask);visit(image.start||0);
    setTable(t,c.colorBy||'');panel(false);
    if(!t.rows.length)togglePanel(false);
    if(c.colorBy&&!t.cols.includes(c.colorBy)){
      lastError='Unknown table column '+c.colorBy;toast(lastError,9000)
    }
    resize();syncAlignment();
    if(g.source.startsWith('Inferred'))toast('Assuming both images show the same full field. Check alignment in the header.',7500);
    if(!t.rows.length&&overlay)toast('Click a label to select its ID. Add a table in Files for measurements.');
    if(!overlay&&t.rows.length&&!t.xy)toast('No label mask or centroid coordinates. Only the table and plot can be linked.');
  }catch(e){
    if(!image||$('notes').open){show('choose','Open local files');put('loadError',e.message)}
    lastError=e.message;if(image)toast(lastError,9000)
  }finally{
    loading=false;$('busy').hidden=true;
    $('openNow').disabled=$('demoFull').disabled=$('demoLow').disabled=false;
    redraw();if(!initial)reportSoon()
  }
}
function syncAlignment(){
  put('alignment',Math.abs(g.kx-g.ky)<.012?+g.kx.toFixed(3)+'× · '+image.width+' × '+image.height:'Custom alignment');
  if(missing.size)put('alignment','⚠ '+$('alignment').textContent);
  $('alignment').classList.toggle('warn',missing.size>0||g.source.startsWith('Inferred'));
  $('alignment').title=(missing.size?'Unmatched labels detected · ':'')+g.source+' · Click to check alignment or enter crop coordinates'
}
$('alignment').onclick=()=>{
  if(!image)return $('openFiles').click();
  show('info','Resolution and registration');
  const m=rasters[mask];
  put('dimensions',image.format+' · '+image.width+' × '+image.height+' px'+(m?'  /  '+m.format+' labels · '+m.width+' × '+m.height+' px · '+m.bits+' bit':'  /  No label mask'));
  put('geometry',g.source+' · X scale '+(+g.kx.toFixed(5))+' · Y scale '+(+g.ky.toFixed(5))+'. Full-mask bounds ['+g.bounds.join(', ')+'].');
  put('warnings',missing.size?'Observed '+missing.size+' labels without measurement rows in sampled tiles. Examples include '+[...missing].slice(0,8).join(', ')+'.':'');
  $('reframe').value=cfg.bounds?.join(', ')||'';put('alignError','')
};
$('applyBounds').onclick=()=>{
  try{
    const b=boundsInput('reframe');g=registration(image,rasters[mask],b);cfg.bounds=b;missing.clear();
    syncAlignment();$('notes').close();refresh();redraw()
  }catch(e){put('alignError',e.message)}
};
function changeMask(k){
  mask=k;overlay?.destroy();overlay=rasters[k]?new LabelOverlay(rasters[k],redraw,warn):null;
  missing.clear();syncAlignment();setOn($('cell'),k==='cell');setOn($('nucleus'),k==='nucleus');
  for(const o of $('mode').options)o.disabled=o.value==='center'?!table.xy:!overlay
}
function channelUI(){
  $('channels').replaceChildren();$('other').replaceChildren();
  channels=image.channels.map((c,i)=>({...c,...mix[i]}));
  channels.forEach((c,i)=>{
    const el=uiTag('div',null,'ch'),eye=uiTag('button',null,'eye');
    const color=uiTag('input'),label=uiTag('span',c.name),gain=uiTag('input'),out=uiTag('output');
    el.append(eye,color,label,gain,out);label.title=c.name;eye.title='Toggle '+c.name;eye.setAttribute('aria-label',eye.title);
    color.type='color';color.title='Color of '+c.name;color.disabled=c.rgb;gain.type='range';gain.min=0;gain.max=200;
    gain.setAttribute('aria-label',c.name+' gain');
    const update=()=>{
      el.classList.toggle('off',!c.on);setOn(eye,c.on);eye.innerHTML=icon(c.on?'eye':'hide');
      color.value=c.color;el.style.setProperty('--c',c.color);gain.value=c.gain;slider(gain);out.textContent=Math.round(c.gain)+'%';
      mix[i]={on:c.on,gain:c.gain,color:c.color}
    };
    eye.onclick=()=>{c.on=!c.on;update();inspect();redraw();reportSoon()};
    gain.oninput=()=>{c.gain=+gain.value;c.on=true;update();redraw();reportSoon()};
    color.oninput=()=>{c.color=color.value;update();inspect();redraw()};
    $(c.on||channels.length<=4?'channels':'other').append(el);update()
  });
  $('extra').hidden=!$('other').children.length;$('extra').querySelector('summary').textContent='Other channels ('+$('other').children.length+')';
}
$('group').onchange=()=>{mix=structuredClone(image.groups[+$('group').value].mix);channelUI();inspect();redraw();reportSoon()};
$('reset').onclick=()=>$('group').onchange();
$('waypoint').onchange=()=>visit(+$('waypoint').value);
function visit(i){
  const way=image.waypoints[i];
  invariant(way||(!image.waypoints.length&&!i),'Unknown waypoint.');
  $('waypoint').value=String(i);$('group').value=String(way?.group||0);
  put('desc',way?.description||'');$('desc').hidden=!way?.description;
  mix=structuredClone(way?.mix||image.groups[0].mix);channelUI();
  angle=(way?.angle||0)*Math.PI/180;fx=way?.flipH?-1:1;fy=way?.flipV?-1:1;
  inspect();
  if(way&&!way.fit){cx=way.x;cy=way.y;z=way.scale*screenW}else fit();
  redraw();reportSoon()
}
function setTable(t,preferred=''){
  table=t;sort=t.key;order=1;only=false;missing.clear();syncAlignment();$('search').value='';
  $('color').replaceChildren(new Option('Single color',''),...t.cols.map(k=>new Option(k===t.key?'Cell ID':k,k)));
  $('color').value=t.cols.includes(preferred)?preferred:'';
  for(const [id,marker] of [['xCol','ECAD'],['yCol','CD45']]){
    $(id).replaceChildren(...t.numeric.map(k=>new Option(k,k)));
    $(id).value=t.numeric.includes(marker)?marker:t.numeric[id==='xCol'?0:1]||t.numeric[0]||''
  }
  $('plotTab').disabled=t.numeric.length<2;
  if($('plotTab').disabled&&scatter)panel(false);
  $('mode').querySelector('[value="center"]').disabled=!t.xy;
  if(!t.xy&&$('mode').value==='center'&&overlay)$('mode').value='outline';
  $('maskPanel').hidden=!overlay&&!t.xy;
  if(t.rows.length)$('drawer').hidden=false;
  changeColor();renderGrid();refresh()
}
function changeColor(){
  palette=paletteFor(table,$('color').value);
  $('gradient').hidden=!palette.scale;
  if(palette.scale){put('lo',fmt(palette.scale[0],2));put('hi',fmt(palette.scale[1],2))}
  inspect();
  $('categories').replaceChildren();$('categories').hidden=!palette.categories.size;
  for(const [k,v] of [...palette.categories].slice(0,16)){
    const label=uiTag('span',k),dot=uiTag('i',null,'key');dot.style.setProperty('--c',v);label.prepend(dot);$('categories').append(label)
  }
  if(palette.categories.size>16)$('categories').append(uiTag('span','+'+(palette.categories.size-16)+' more'));
  refreshLayer()
}
function refreshLayer(){
  slider($('alpha'));put('opacity',$('alpha').value+'%');overlay?.invalidate();redraw();reportSoon()
}
function showMasks(){
  if(!visible)$('visible').click();if(raw)$('raw').click();refreshLayer()
}
for(const k of ['cell','nucleus'])$(k).onclick=()=>{changeMask(k);showMasks();inspect()};
$('color').oninput=()=>{changeColor();showMasks()};
$('mode').oninput=$('alpha').oninput=showMasks;
$('visible').onclick=()=>{visible=!visible;setOn($('visible'),visible);if(raw)$('raw').click();refreshLayer()};
$('raw').onclick=()=>{raw=!raw;setOn($('raw'),raw);redraw();reportSoon()};
$('expand').onclick=()=>setOn($('expand'),document.body.classList.toggle('max'));
// Camera operates in unrotated story pixels. Use the inverse of the exact
// display matrix when resolving pointer hits and reporting a viewport.
function transform(){
  return new DOMMatrix().translate(screenW/2,screenH/2).scale(fx,fy).rotate(angle*180/Math.PI).scale(z).translate(-cx,-cy)
}
function pointAt(x,y){const p=transform().inverse().transformPoint({x,y});return [p.x,p.y]}
function limits(){
  const c=Math.abs(Math.cos(angle)),s=Math.abs(Math.sin(angle));
  const w=(c*screenW+s*screenH)/z,h=(s*screenW+c*screenH)/z;
  const x=Math.max(0,cx-w/2),y=Math.max(0,cy-h/2);
  return {x,y,w:Math.min(image.width,cx+w/2)-x,h:Math.min(image.height,cy+h/2)-y,scale:z}
}
function viewport(){
  const a=limits(),[x,y]=g.mask(a.x,a.y);
  return [x,y,Math.min(g.x+g.w-x,a.w*g.kx),Math.min(g.y+g.h-y,a.h*g.ky)]
}
function scaleFor(w,h){
  const c=Math.abs(Math.cos(angle)),s=Math.abs(Math.sin(angle));
  return Math.min(screenW/(c*w+s*h),screenH/(s*w+c*h))
}
function fit(){if(!image)return;cx=image.width/2;cy=image.height/2;z=scaleFor(image.width,image.height);redraw();reportSoon()}
function constrain(){
  cx=clamp(cx,0,image.width);cy=clamp(cy,0,image.height);
  const min=scaleFor(image.width,image.height);
  z=clamp(z,min*.7,Math.max(32,16*g.kx,min*3))
}
function zoom(n,x=screenW/2,y=screenH/2){
  if(!image)return;
  const [u,v]=pointAt(x,y);z*=n;constrain();
  const [a,b]=pointAt(x,y);cx+=u-a;cy+=v-b;constrain();redraw();reportSoon()
}
function frameBounds([x,y,w,h]){
  invariant(g.contains(x+w/2,y+h/2),'The requested region is outside this story.');
  [cx,cy]=g.image(x+w/2,y+h/2);z=scaleFor(w/g.kx,h/g.ky);constrain();redraw();reportSoon()
}
function locate(ids){
  let left=Infinity,right=-Infinity,top=Infinity,bottom=-Infinity;
  for(const id of ids){
    const r=table.index.get(id);if(!hasPoint(r))continue;
    const x=r[table.xi]+.5,y=r[table.yi]+.5;
    if(!g.contains(x,y))continue;
    left=Math.min(left,x);right=Math.max(right,x);top=Math.min(top,y);bottom=Math.max(bottom,y)
  }
  invariant(isFinite(left),'No matching centroids inside this image.');
  const margin=Math.max(62,.10*Math.max(right-left,bottom-top));
  frameBounds([left-margin,top-margin,right-left+2*margin,bottom-top+2*margin])
}
function redraw(){if(!frame)frame=requestAnimationFrame(paint)}
function paint(){
  frame=0;if(!image||!screenW||!screenH||stopped)return;
  constrain();const view=limits(),matrix=transform(),dpr=field.width/screenW;
  ctx.setTransform(1,0,0,1,0,0);ctx.fillStyle='#05060a';ctx.fillRect(0,0,field.width,field.height);
  ctx.setTransform(new DOMMatrix().scale(dpr).multiply(matrix));
  const result=image.draw(ctx,{...view,scale:view.scale*dpr},mix,redraw);
  if(result.missing&&lastMissing!==image.lastError){lastMissing=image.lastError;warn(Error(image.lastError||'Missing source tiles.'))}
  const mode=$('mode').value;
  let pending=result.waiting;
  if(!raw){
    const before=missing.size;
    if(overlay)pending+=overlay.draw(ctx,view,g,{mode,visible,opacity:+$('alpha').value/100,palette,matched:table.index,missing,selected});
    if(missing.size!==before){
      if(!before){
        syncAlignment();
        toast('Some labels have no measurement row. Check the resolution button for details.',6500)
      }
      reportSoon()
    }
    if(mode==='center'&&table.xy&&(visible||selected.size)){
      ctx.save();
      for(const row of table.rows){
        if(!hasPoint(row))continue;
        const id=idOf(row),pick=selected.has(id);if(!visible&&!pick)continue;
        const [x,y]=pos(row);if(x<view.x||x>view.x+view.w||y<view.y||y>view.y+view.h)continue;
        ctx.globalAlpha=pick?1:+$('alpha').value/100;
        ctx.fillStyle=pick?'#ffe176':palette.color(id);
        ctx.beginPath();ctx.arc(x,y,(pick?4:2.1)/z,0,Math.PI*2);ctx.fill()
      }
      ctx.restore()
    }
  }
  $('busy').hidden=!pending&&!loading;
  if(!loading)put('busy',pending?'Loading tiles · '+pending:'');
  const b=$('bubble'),r=one();b.hidden=true;
  if(!raw&&hasPoint(r)){
    const [u,v]=pos(r),{x,y}=matrix.transformPoint({x:u,y:v}),offset=clamp(Math.sqrt((+r.Area||125)/Math.PI)*z/g.kx*.85+4,8,65);
    if(x>0&&x+offset+115<screenW&&y>offset+35&&y<screenH){
      b.hidden=false;b.textContent='Cell '+idOf(r);b.style.left=x+offset+'px';b.style.top=y-offset-23+'px'
    }
  }
  put('fit',+(z*100).toFixed(z<.1?2:0)+'%');
  const unit=image.mpp||1,target=92*unit/z,power=10**Math.floor(Math.log10(target));
  const dist=power*(target/power>=5?5:target/power>=2?2:1);
  $('scale').firstElementChild.textContent=+dist.toPrecision(4)+(image.mpp?' µm':' px');
  $('scale').lastElementChild.style.width=dist*z/unit+'px'
}
function resize(){
  const prev=image&&screenW?scaleFor(image.width,image.height):null,ratio=Math.min(2,devicePixelRatio||1);
  screenW=Math.max(1,field.clientWidth);screenH=Math.max(1,field.clientHeight);
  field.width=Math.round(screenW*ratio);field.height=Math.round(screenH*ratio);
  if(image&&prev){z*=scaleFor(image.width,image.height)/prev;redraw();reportSoon()}
}
async function hit(x,y){
  if(!image)return {};
  const [u,v]=pointAt(x,y),[a,b]=g.mask(u,v);
  if(!g.contains(a,b))return {};
  if($('mode').value==='center'&&table.xy){
    let id=0,best=6/z;
    for(const r of table.rows){
      if(!hasPoint(r))continue;
      const [rx,ry]=pos(r),d=Math.hypot(rx-u,ry-v);if(d<best){id=idOf(r);best=d}
    }
    return {x:Math.floor(a),y:Math.floor(b),id}
  }
  return {x:Math.floor(a),y:Math.floor(b),id:overlay?await overlay.labelAt(a,b):0}
}
field.onwheel=e=>{e.preventDefault();zoom(Math.exp(clamp(-e.deltaY*.002,-.4,.4)),e.offsetX,e.offsetY)};
field.onpointerdown=e=>{
  if(e.button||!image)return;field.setPointerCapture(e.pointerId);
  drag={x:e.offsetX,y:e.offsetY,cx,cy,inverse:transform().inverse()};field.style.cursor='grabbing'
};
let hoverTimer;
field.onpointermove=e=>{
  if(!image)return;
  const x=e.offsetX,y=e.offsetY,num=++hoverCount;
  clearTimeout(hoverTimer);
  if(drag){
    const a=drag.inverse.transformPoint({x,y}),b=drag.inverse.transformPoint(drag);
    cx=drag.cx+b.x-a.x;cy=drag.cy+b.y-a.y;constrain();redraw();$('cursor').hidden=true;return
  }
  hoverTimer=setTimeout(async()=>{
    try{
      const r=await hit(x,y);if(num!==hoverCount)return;
      $('cursor').hidden=r.x==null;
      put('cursor',(r.id?'Cell '+r.id+'  ·  ':'')+'X '+r.x+'   Y '+r.y)
    }catch(e){warn(e)}
  },38)
};
field.onpointerup=async e=>{
  const prior=drag;drag=null;field.style.cursor='crosshair';
  if(prior&&Math.hypot(e.offsetX-prior.x,e.offsetY-prior.y)<4){
    const num=++clickCount;
    try{const {id}=await hit(e.offsetX,e.offsetY);if(num===clickCount&&(id||!e.shiftKey))choose(id,e.shiftKey,false)}catch(err){warn(err)}
  }else reportSoon()
};
field.onlostpointercapture=field.onpointercancel=()=>{drag=null;field.style.cursor='crosshair'};
field.onpointerleave=()=>{hoverCount++;$('cursor').hidden=true};
$('plus').onclick=()=>zoom(1.25);$('minus').onclick=()=>zoom(.8);$('fit').onclick=fit;
$('home').onclick=()=>{if(image)visit(+$('waypoint').value||0)};
function inspect(){
  const n=selected.size,r=one(),area=$('selection');
  $('clear').disabled=$('export').disabled=$('only').disabled=!n;
  put('only',fmt(n)+' selected');setOn($('only'),only);area.replaceChildren();
  if(!n){area.append(uiTag('p','Click a cell to see its measurements. Shift-click to add labels.'));return}
  const list=[...selected].map(id=>table.index.get(id)).filter(Boolean);
  const fieldMean=k=>{
    let count=0,sum=0;for(const v of list)if(Number.isFinite(v[k])){sum+=v[k];count++}
    return count?sum/count:null
  };
  const head=uiTag('div',null,'line');head.append(uiTag('h3',n===1?'Cell '+selected.values().next().value:fmt(n)+' cells'));
  if(table.xy&&list.length){
    const btn=uiTag('button',r?'Center':'Fit selection');btn.id='locate';btn.onclick=()=>{try{locate(selected)}catch(e){toast(e.message)}};head.append(btn)
  }
  area.append(head);
  if(n!==list.length)area.append(uiTag('p',fmt(n-list.length)+' selected IDs have no table row.'));
  if(!list.length)return;
  const meta=[];
  if(hasPoint(r))meta.push('X '+fmt(r[table.xi],1)+'  Y '+fmt(r[table.yi],1));
  if(fieldMean('Area')!=null)meta.push((r?'':'Mean ')+fmt(fieldMean('Area'),r?0:1)+' px²');
  area.append(uiTag('div',meta.join('  ·  '),'meta'));
  const byName=new Map(channels.filter(c=>c.on).map(c=>[normal(c.name),c.color]));
  const names=table.numeric.filter(k=>![table.xi,table.yi,'Area'].includes(k));
  const show=[...new Set([$('color').value,...names.filter(k=>byName.has(normal(k))),...names])].filter(k=>k&&k!==table.key).slice(0,5);
  for(const k of show){
    const bar=uiTag('div',null,'measure'),track=uiTag('div'),a=uiTag('i'),v=fieldMean(k);
    bar.style.setProperty('--c',byName.get(normal(k))||'#bba6ff');
    const [min,max]=table.ranges.get(k)||[0,1];
    a.style.width=100*clamp((v-Math.min(0,min))/(max-Math.min(0,min)||1),0,1)+'%';
    track.append(a);bar.append(uiTag('span',k),track,uiTag('b',v!=null?fmt(v,1):(r?.[k]||'—')));bar.title=k+' · '+(v??r?.[k]??'');area.append(bar)
  }
  area.append(uiTag('small',n>1?'Means of matched rows':'Measurements from the active table'))
}
// Render only a window of the table. One ordered ID set links all three views.
let previous=-1,prevEnd=-1;
function renderGrid(){
  const q=$('search').value.trim();
  activeRows=table.rows.filter(r=>(!only||selected.has(idOf(r)))&&String(idOf(r)).includes(q));
  activeRows.sort((a,b)=>order*(typeof a[sort]==='string'?a[sort].localeCompare(b[sort]):a[sort]-b[sort]));
  put('count',fmt(activeRows.length));$('noResults').hidden=!!activeRows.length;
  put('noResults',table.rows.length?'No matching cells.':'No table loaded. Select a label and use CSV to export its ID.');
  $('head').replaceChildren();
  for(const k of table.cols){
    const th=uiTag('th'),btn=uiTag('button',k+(sort===k?(order===1?' ↑':' ↓'):''));
    th.scope='col';th.setAttribute('aria-sort',sort===k?(order===1?'ascending':'descending'):'none');
    btn.title=k;btn.onclick=()=>{order=sort===k?-order:1;sort=k;$('sheet').scrollTop=0;renderGrid()};
    const channel=channels.find(c=>normal(c.name)===normal(k));
    if(channel){const dot=uiTag('i',null,'key');dot.style.setProperty('--c',channel.color);btn.prepend(dot)}
    th.append(btn);$('head').append(th)
  }
  drawRows(true);schedulePlot()
}
function drawRows(force){
  const sheet=$('sheet'),offset=Math.floor(sheet.scrollTop/29),from=Math.min(activeRows.length,Math.max(0,offset-12));
  const end=Math.min(activeRows.length,offset+Math.ceil(sheet.clientHeight/29)+14);
  if(!force&&previous===from&&prevEnd===end)return;
  previous=from;prevEnd=end;
  const list=document.createDocumentFragment();
  function space(n){
    if(n<1)return;const tr=uiTag('tr',null,'space'),td=uiTag('td');
    td.colSpan=table.cols.length;td.style.height=n*29+'px';tr.append(td);list.append(tr)
  }
  space(from);
  for(let i=from;i<end;i++){
    const r=activeRows[i],tr=uiTag('tr'),id=idOf(r);
    tr.dataset.cell=id;tr.tabIndex=0;tr.setAttribute('aria-selected',selected.has(id));
    for(const k of table.cols){
      const v=r[k],td=uiTag('td',typeof v==='number'&&k!==table.key?fmt(v,Number.isInteger(v)?0:2):v??'—');
      if(k===table.key)td.prepend(uiTag('i'));
      td.title=String(v??'');tr.append(td)
    }
    list.append(tr)
  }
  space(activeRows.length-end);$('body').replaceChildren(list)
}
$('sheet').onscroll=()=>drawRows(false);
function refresh(scrollID){
  if(!selected.size)only=false;
  if(scrollID&&!String(scrollID).includes($('search').value.trim()))$('search').value='';
  if(only||activeRows.length!==table.rows.length||$('search').value)renderGrid();
  if(scrollID&&!scatter){
    const i=activeRows.findIndex(r=>idOf(r)===scrollID);
    if(i>=0)$('sheet').scrollTop=Math.max(0,29*(i-Math.max(0,Math.floor(($('sheet').clientHeight/29-2)/2))))
  }
  inspect();drawRows(true);refreshLayer();schedulePlot()
}
function choose(id,add,center){
  if(!add)selected.clear();if(id&&raw)$('raw').click();
  if(id){
    if(add&&selected.has(id))selected.delete(id);else selected.add(id);
    if(center&&!add&&table.xy)try{locate([id])}catch(e){toast(e.message)}
  }
  refresh(center?0:id)
}
$('body').onclick=e=>{const tr=e.target.closest('[data-cell]');if(tr)choose(+tr.dataset.cell,e.shiftKey,true)};
$('body').onkeydown=e=>{if(e.key==='Enter')choose(+e.target.closest('tr').dataset.cell,e.shiftKey,true)};
$('search').oninput=()=>{$('sheet').scrollTop=0;renderGrid()};
$('search').onkeydown=e=>{if(e.key==='Enter'&&activeRows.length)choose(idOf(activeRows.find(a=>idOf(a)===+$('search').value)||activeRows[0]),false,true)};
$('only').onclick=()=>{only=!only;setOn($('only'),only);$('search').value='';$('sheet').scrollTop=0;renderGrid()};
$('clear').onclick=()=>{selected.clear();only=false;$('search').value='';renderGrid();refresh()};
$('export').onclick=()=>{
  const csv=csvRows(table,selected);
  const a=uiTag('a');a.download='Mosaic-Data-selection.csv';
  a.href=URL.createObjectURL(new Blob([csv],{type:'text/csv;charset=utf-8'}));a.click();setTimeout(()=>URL.revokeObjectURL(a.href),10000)
};
const frac=(r,k)=>{const [lo,hi]=table.ranges.get(k);return (r[k]-lo)/(hi-lo||1)};
function togglePanel(open){$('drawer').classList.toggle('shut',!open);$('collapse').setAttribute('aria-expanded',open)}
$('collapse').onclick=()=>togglePanel($('drawer').classList.contains('shut'));
function panel(showPlot){
 scatter=showPlot;togglePanel(true);
 $('sheet').hidden=scatter;$('plotPanel').hidden=!scatter;
 for(const id of ['plotTab','gridTab']){const on=(id==='plotTab')===scatter;$(id).classList.toggle('active',on);setOn($(id),on)}
 if(scatter)schedulePlot();else refresh(one()?idOf(one()):null)
}
$('gridTab').onclick=()=>panel(false);$('plotTab').onclick=()=>panel(true);
function schedulePlot(){
 cancelAnimationFrame(plotFrame);
 if(scatter)plotFrame=requestAnimationFrame(drawPlot)
}
function drawPlot(){
 const W=plot.clientWidth,H=plot.clientHeight,ratio=window.devicePixelRatio||1;
 if(!W||!H||!scatter||table.numeric.length<2)return;
 plot.width=Math.round(W*ratio);plot.height=Math.round(H*ratio);pc.scale(ratio,ratio);
 const k=$('xCol').value,l=$('yCol').value,px=f=>47+f*(W-72),py=f=>H-23-f*(H-36);
 pc.font='10px Interface, sans-serif';pc.fillStyle='#b7becf';pc.strokeStyle='#303643';
 for(let i=0;i<=4;i++){
  const t=i/4,x=px(t),y=py(t);
  pc.beginPath();pc.moveTo(x,py(0));pc.lineTo(x,py(1));pc.moveTo(px(0),y);pc.lineTo(px(1),y);pc.stroke();
  pc.textAlign='center';pc.fillText(fmt(table.ranges.get(k)[0]*(1-t)+table.ranges.get(k)[1]*t),x,H-6);
  pc.textAlign='right';pc.fillText(fmt(table.ranges.get(l)[0]*(1-t)+table.ranges.get(l)[1]*t),px(0)-7,y+3)
 }
 points=activeRows.filter(r=>Number.isFinite(r[k])&&Number.isFinite(r[l])).map(r=>({x:px(frac(r,k)),y:py(frac(r,l)),id:idOf(r)}));
 for(const active of [false,true]){
  pc.fillStyle=active?'#ffe688':'#69dec897';
  for(const p of points)if(selected.has(p.id)===active){pc.beginPath();pc.arc(p.x,p.y,active?3.6:1.85,0,Math.PI*2);pc.fill()}
 }
 if(brush){
  const box=[brush.a,brush.b,brush.x-brush.a,brush.y-brush.b];pc.fillStyle='#ffea7d22';pc.fillRect(...box);pc.strokeStyle='#ffe688';pc.strokeRect(...box)
 }
}
plot.onpointerdown=e=>{plot.setPointerCapture(e.pointerId);brush={a:e.offsetX,b:e.offsetY,x:e.offsetX,y:e.offsetY}};
plot.onpointermove=e=>{if(brush){brush.x=e.offsetX;brush.y=e.offsetY;schedulePlot()}};
plot.onpointerup=e=>{
 if(!brush)return;
 const {a,b}=brush,x=e.offsetX,y=e.offsetY;brush=null;
 if(Math.hypot(x-a,y-b)<4){
  const d=p=>Math.hypot(x-p.x,y-p.y),p=points.filter(p=>d(p)<9).sort((p,q)=>d(p)-d(q))[0];
  if(p)return choose(p.id,e.shiftKey,true)
 }
 if(!e.shiftKey)selected.clear();if(raw)$('raw').click();
 for(const p of points)if((p.x-a)*(p.x-x)<=0&&(p.y-b)*(p.y-y)<=0)selected.add(p.id);
 refresh()
};
plot.onpointercancel=()=>{brush=null;schedulePlot()};
document.onkeydown=e=>{
 if($('notes').open||/INPUT|SELECT|TEXTAREA/.test(e.target.tagName)||e.ctrlKey||e.metaKey||e.altKey)return;
 const id=({f:'expand',m:'raw','+':'plus','=':'plus','-':'minus','0':'fit',escape:document.body.classList.contains('max')?'expand':'clear'})[e.key.toLowerCase()];
 if(id){e.preventDefault();$(id).click()}
};
$('xCol').onchange=$('yCol').onchange=schedulePlot;
function stateReport(){
  const view={ids:[...selected],colorBy:$('color').value||'',mode:$('mode').value,mask,opacity:+$('alpha').value/100,
    visible,imageOnly:raw,channels:mix.flatMap((c,i)=>c.on?[image.channels[i].name]:[])};
  if(image){view.viewport=viewport();if(image.waypoints.length)view.waypoint=+$('waypoint').value}
  const dataset=image?{title:image.title,width:image.width,height:image.height,mpp:image.mpp,
    maskSize:overlay?[overlay.reader.width,overlay.reader.height]:null,bounds:g.bounds,
    scale:[g.kx,g.ky],alignment:g.source,rows:table.rows.length,idColumn:table.key,columns:table.cols,
    channelNames:image.channels.map(c=>c.name),maskNames:Object.keys(rasters).filter(k=>rasters[k]),
    waypoints:image.waypoints.map(w=>w.name),unmatchedLabelsObserved:missing.size}:{};
  return {seen:revision,view,dataset,ready:!!image,error:lastError}
}
let sending=Promise.resolve(),applying=false;
function report(){
  if(stopped||loading)return;
  const payload=stateReport();
  sending=sending.then(()=>json('report',payload)).catch(()=>{});
  return sending
}
function reportSoon(){
  clearTimeout(reportTimer);if(!loading&&!applying&&!stopped)reportTimer=setTimeout(report,100)
}
async function apply(cmd){
  if(!image)throw Error('Open a dataset first.');
  if(cmd.tableRevision){
    const text=await (await request('updated')).text();
    const t=measurements(text,cfg.idColumn);
    setTable(t,$('color').value)
  }
  if(cmd.waypoint!=null)visit(cmd.waypoint);
  if(cmd.channels){
    const names=new Set(cmd.channels);
    for(const k of names)invariant(image.channels.some(c=>c.name===k),'Unknown channel '+k);
    mix.forEach((c,i)=>c.on=names.has(image.channels[i].name));channelUI()
  }
  if(cmd.mask){
    invariant(rasters[cmd.mask],'The '+cmd.mask+' mask is unavailable.');changeMask(cmd.mask)
  }
  if(cmd.mode){
    invariant(cmd.mode==='center'?table.xy:overlay,'This mode needs '+(cmd.mode==='center'?'centroid columns.':'a mask.'));
    $('mode').value=cmd.mode
  }
  if(cmd.opacity!=null)$('alpha').value=Math.round(cmd.opacity*100);
  if(cmd.colorBy!=null){
    invariant(!cmd.colorBy||table.cols.includes(cmd.colorBy),'Unknown table column '+cmd.colorBy);
    $('color').value=cmd.colorBy;changeColor()
  }
  if(cmd.ids){selected=new Set(cmd.ids);only=false;$('search').value='';clickCount++}
  if(cmd.imageOnly!=null)raw=cmd.imageOnly;else if(cmd.ids||cmd.colorBy||cmd.mask)raw=false;
  if(cmd.visible!=null)visible=cmd.visible;
  setOn($('visible'),visible);setOn($('raw'),raw);
  refresh(cmd.ids?.[0]);
  if(cmd.viewport)frameBounds(cmd.viewport);
  if(cmd.zoomTo?.length)locate(cmd.zoomTo);
  constrain()
}
async function sync(initial=false){
  if(stopped)return;
  try{
    if(loading)return;
    const changes=await json('changes?after='+revision);
    if(loading)return;
    if(initial||changes.revision!==revision){
      clearTimeout(reportTimer);applying=true;revision=changes.revision;
      try{
        if(Object.keys(changes.command).length){
          lastError='';await apply(changes.command)
        }else if(initial&&image){
          const state=await json('state');
          if(state.ready&&state.dataset?.title===image.title){
            const cmd={ids:state.ids,colorBy:state.colorBy,tableRevision:state.tableRevision};
            for(const k of ['opacity','visible','imageOnly','channels','waypoint','viewport'])if(state[k]!=null)cmd[k]=state[k];
            if(overlay)cmd.mask=state.mask;
            if(overlay||table.xy)cmd.mode=state.mode;
            await apply(cmd)
          }
        }
      }catch(e){warn(e)}
      finally{applying=false;await report()}
    }
  }catch(e){
    if(!stopped)toast('The local session is unavailable. Check the launcher.',3000)
  }finally{if(!stopped)setTimeout(()=>sync(),document.hidden?1250:270)}
}
async function main(){
  resize();new ResizeObserver(resize).observe(field);
  new ResizeObserver(schedulePlot).observe(plot);
  new ResizeObserver(()=>drawRows(true)).observe($('sheet'));
  await load(()=>configured(),true);
  await sync(true);
}
main().catch(warn)
})();
