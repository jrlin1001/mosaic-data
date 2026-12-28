/* Raw values stay immutable. Each gate is computed against its numeric source
   column, independent of the display gain, camera or current row selection. */
'use strict';
const GateData=(()=>{
  const binaryColors={positive:'#54e4b7',negative:'#617494',unknown:'#988b9c'};
  const composite='@group/gates',intensity='@group/intensity';
  const defined=Number.isFinite;
  function match(cols,name){
    if(cols.includes(name))return name;
    const list=cols.filter(k=>normal(k)===normal(name));
    return list.length===1?list[0]:null
  }
  function markers(base){
    return base.numeric.filter(k=>k!==base.xi&&k!==base.yi&&!base.binary.has(k))
  }
  function source(t,channels){
    // Existing 0/1 or logical columns can be viewed and selected without
    // reconstructing a threshold from an existing classification.
    const binary=new Map(), fields=t.cols.filter(k=>k!==t.key);
    for(const k of fields){
      if(!/p$/i.test(k))continue;
      const name=k.slice(0,-1);
      if(!name||(!match(fields,name)&&!match(channels.map(c=>c.name),name)))continue;
      const values=new Map();
      let ok=true,known=false;
      for(const r of t.rows){
        let v=r[k];
        if(typeof v==='string'){
          const s=v.trim().toLowerCase();
          v=({true:1,false:0,'1':1,'0':0})[s]??(/^(na|nan|null|n\/a)?$/.test(s)?null:NaN);
        }
        if(v!==null&&v!==0&&v!==1){ok=false;break}
        if(v!=null)known=true;
        values.set(r[t.key],v)
      }
      if(ok&&known)binary.set(k,{marker:match(fields,name)||name,values})
    }
    return summarize({...t,binary,defs:[]})
  }
  function allowed(t,marker){
    return markers(t).includes(marker)&&!t.cols.some(c=>normal(c)===normal(marker+'p'))
  }
  function derive(t,defs){
    invariant(Array.isArray(defs),'Expected a list of binary gates.');
    const used=new Set(), added=new Map();
    for(const {marker,threshold} of defs){
      invariant(markers(t).includes(marker),'Choose a numeric source marker. Cannot gate '+marker+'.');
      invariant(defined(threshold),'Enter a finite threshold for '+marker+'.');
      const name=marker+'p';
      invariant(allowed(t,marker),'The source table already contains '+name+'. Its values are protected.');
      invariant(!used.has(normal(name)),'Duplicate gate for '+marker+'.');
      used.add(normal(name));added.set(name,{marker,threshold})
    }
    if(!added.size)return t;
    const rows=[],index=new Map();
    for(const r of t.rows){
      const row=Object.create(r);
      for(const [name,def] of added){
        const v=r[def.marker];
        row[name]=defined(v)?Number(v>=def.threshold):null
      }
      rows.push(row);index.set(row[t.key],row)
    }
    const cols=t.cols.flatMap(k=>added.has(k+'p')?[k,k+'p']:[k]);
    const binary=new Map([...t.binary,...added]),ranges=new Map(t.ranges);
    for(const k of added.keys())ranges.set(k,[0,1]);
    return summarize({...t,cols,rows,index,binary,ranges,numeric:cols.filter(k=>ranges.has(k)),defs:[...added.values()]})
  }
  function status(t,k,r){
    if(!r)return null;
    const gate=t.binary.get(k);
    return gate?.values?gate.values.get(r[t.key]):r[k]
  }
  function stats(t,k){
    const info={positive:0,negative:0,missing:0};
    for(const row of t.rows){
      const val=status(t,k,row);
      info[val===1?'positive':val===0?'negative':'missing']++
    }
    return info
  }
  function summarize(t){
    t.gateCounts=Object.fromEntries([...t.binary.keys()].map(k=>[k,stats(t,k)]));
    return t
  }
  function select(t,text){
    const name=text.replace(/=[01]$/,''),which=text.endsWith('=0')?0:1;
    invariant(t.binary.has(name),'Unknown binary gate '+name+'.');
    return t.rows.filter(row=>status(t,name,row)===which).map(row=>row[t.key])
  }
  function linked(t,channels,order=[]){
    const data=t.cols.filter(k=>k!==t.key),links=[],cols=[],unmatched=[];
    for(const i of new Set([...order,...channels.map((_,i)=>i)])){
      const ch=channels[i];if(!ch?.on)continue;
      const value=match(data,ch.name);
      const gate=match([...t.binary.keys()],(value||ch.name)+'p');
      if(!value&&!gate){unmatched.push(ch.name);continue}
      const keys=[value,gate].filter(Boolean);
      links.push({ch,value,gate});cols.push(...keys)
    }
    return {links,unmatched,cols:[...new Set(cols)]}
  }
  function palette(t,key,links){
    if(t.cols.includes(key)&&!t.binary.has(key))return paletteFor(t,key);
    const categories=new Map(),cache=new Map(),unknown=binaryColors.unknown,negative=binaryColors.negative;
    let bytes;
    if(t.binary.has(key)){
      const positive=links.find(x=>x.gate===key)?.ch.color||binaryColors.positive;
      categories.set('1 · Positive',positive);categories.set('0 · Negative',negative);
      bytes=id=>{
        const v=status(t,key,t.index.get(id));
        const c=v===1?positive:v===0?negative:unknown;
        if(!cache.has(c))cache.set(c,rgb(c));
        return cache.get(c)
      }
    }else if(key===composite||key===intensity){
      const binary=key===composite;
      const layers=[];
      for(const {value,gate,ch} of links){
        const k=binary?gate:value;
        if(!k||layers.some(l=>l.k===k)||(!binary&&!t.ranges.has(k)))continue;
        categories.set(k,ch.color);
        const [lo,hi]=t.ranges.get(k)||[0,1];
        layers.push({k,c:rgb(ch.color),lo,hi})
      }
      const none=rgb(negative),na=rgb(unknown);
      if(binary&&layers.length)categories.set('All negative',negative);
      if(!layers.length)categories.set('No active gates',unknown);
      bytes=id=>{
        if(cache.has(id))return cache.get(id);
        const row=t.index.get(id);if(!row)return na;
        let known=0,sum=0,r=0,g=0,b=0;
        for(const {k,c,lo,hi} of layers){
          const v=binary?status(t,k,row):row[k];
          if(!defined(v))continue;
          const a=binary?v:(hi===lo?0.5:clamp((v-lo)/(hi-lo),0,1));
          r+=c[0]*a;g+=c[1]*a;b+=c[2]*a;known++;sum+=a
        }
        const out=!known?na:binary&&!sum?(known===layers.length?none:na):
          [r,g,b].map(a=>Math.min(255,Math.round(a)));
        cache.set(id,out);return out
      }
    }else return paletteFor(t,key);
    if(t.binary.has(key)||(key===composite&&categories.size>1))categories.set('Missing',unknown);
    return {scale:null,categories,bytes,color:id=>'rgb('+bytes(id).join(',')+')'}
  }
  return {source,derive,allowed,markers,select,stats,status,linked,palette,binaryColors,composite,intensity}
})();

// A pending edit changes the distribution and counts only. Writing a column
// and changing the overlay are explicit so a draft cannot leak into a CSV.
function gateEditor({el,onApply,onSelect,onView}){
  const marker=el('marker'),cut=el('cut'),save=el('saveGate'),hist=el('hist');
  const pos=el('positive'),neg=el('negative'),remove=el('removeGate');
  const fmt=n=>n.toLocaleString('en-US');
  const concise=n=>String(+n.toPrecision(5));
  let table,base,links,values=[],lo=0,hi=1,bins=[],current,imported,output,accent,valid;
  function reset(){
    const k=marker.value;if(!k)return;
    current=table.defs.find(g=>g.marker===k);
    output=current?k+'p':([...base.binary].find(([,def])=>def.marker===k)?.[0]||k+'p');
    imported=base.binary.has(output);
    const link=links.find(l=>l.value===k||l.gate===output);
    accent=link?.ch.color||GateData.binaryColors.positive;
    el('gates').style.setProperty('--pos',accent);
    [lo,hi]=table.ranges.get(k)||[0,1];
    values=table.rows.map(r=>r[k]).filter(Number.isFinite);
    const mid=lo/2+hi/2;
    if(lo===hi){const pad=Math.abs(lo)*.05||.5;lo-=pad;hi+=pad}
    bins=new Uint32Array(70);
    for(const v of values)bins[clamp(Math.floor((v-lo)/(hi-lo)*bins.length),0,bins.length-1)]++;
    cut.disabled=imported||!GateData.allowed(base,k);
    cut.value=imported?'':String(current?.threshold??+mid.toPrecision(6));
    cut.placeholder=imported?'Imported':'';
    remove.hidden=!current;
    el('histMin').textContent=concise(lo);el('histMax').textContent=concise(hi);
    update()
  }
  function draw(){
    const W=hist.clientWidth,H=hist.clientHeight,dpr=Math.min(devicePixelRatio||1,2);
    if(!W||!H||!marker.value)return;
    hist.width=W*dpr;hist.height=H*dpr;
    const c=hist.getContext('2d');c.scale(dpr,dpr);
    const w=W/bins.length,hMax=Math.max(1,...bins);
    const t=cut.valueAsNumber,x=(t-lo)/(hi-lo)*W;
    c.strokeStyle='#303543';c.lineWidth=1;
    for(let i=1;i<5;i++){
      const y=Math.round(H*i/4)-.5;c.beginPath();c.moveTo(0,y);c.lineTo(W,y);c.stroke()
    }
    const paint=(color)=>{
      c.fillStyle=color;
      bins.forEach((count,i)=>{
        if(count){const h=Math.max(1,(H-8)*count/hMax);c.fillRect(w*i,H-h,Math.max(1,w-1),h)}
      })
    };
    paint(GateData.binaryColors.negative);
    if(!valid||cut.disabled)return;
    const edge=clamp(x,0,W);
    c.save();c.beginPath();c.rect(edge,0,W-edge,H);c.clip();
    c.fillStyle=accent+'10';c.fillRect(0,0,W,H);paint(accent);c.restore();
    if(x<0||x>W)return;
    c.fillStyle='#f5eabc';c.fillRect(edge-1,0,2,H);
    c.beginPath();c.moveTo(edge-5,0);c.lineTo(edge+5,0);c.lineTo(edge,7);c.fill()
  }
  function update(){
    const k=marker.value,t=cut.valueAsNumber,conflict=cut.disabled&&!imported;
    valid=Number.isFinite(t);
    const applied=imported||current?.threshold===t;
    const missing=table.rows.length-values.length;
    let p=0,n=0;
    if(imported){const stats=table.gateCounts[output];p=stats.positive;n=stats.negative}
    else if(valid&&!conflict){for(const v of values)v>=t?p++:n++}
    const formula=imported?output+' · Imported':conflict?output+' already exists':output+' = '+k+' ≥ '+(valid?t:'…');
    el('formula').textContent=formula;el('formula').title=formula;
    el('frequency').textContent=p+n?(100*p/(p+n)).toFixed(1)+'% positive':'';
    pos.querySelector('b').textContent=fmt(p);neg.querySelector('b').textContent=fmt(n);
    pos.disabled=!applied||!p;neg.disabled=!applied||!n;
    const excluded=imported?table.rows.length-p-n:missing;
    const hint=conflict?'Protected source column':imported?'Read-only gate':!valid?'Enter a number':
      (applied?'Drag cutoff':'Preview · apply to save');
    el('gateHint').textContent=hint+(excluded?' · '+fmt(excluded)+' missing':'');
    el('gateHint').title=fmt(p+n)+' measured cells · '+fmt(excluded)+' missing';
    save.disabled=conflict||(!imported&&!valid);
    save.textContent=(applied?'Show ':current?'Update ':'Create ')+output;
    save.title=save.textContent;draw()
  }
  function configure(t,src,matched,names,pick){
    base=src;table=t;links=matched;
    const options=names.map(k=>{
      const suffix=table.defs.some(d=>d.marker===k)||[...base.binary.values()].some(d=>d.marker===k)?'  ✓':'';
      return new Option(k+suffix,k)
    });
    marker.replaceChildren(...options);
    if(pick&&names.includes(pick))marker.value=pick;
    if(names.length)reset()
  }
  marker.onchange=reset;cut.oninput=update;
  cut.onkeydown=e=>{if(e.key==='Enter')save.click()};
  save.onclick=()=>{
    if(imported||current?.threshold===cut.valueAsNumber)onView(output);
    else if(valid)onApply(marker.value,cut.valueAsNumber)
  };
  remove.onclick=()=>onApply(marker.value,null);
  pos.onclick=()=>onSelect(output);neg.onclick=()=>onSelect(output+'=0');
  function move(e){
    const x=clamp(e.offsetX/hist.clientWidth,0,1);
    cut.value=String(+(lo*(1-x)+hi*x).toPrecision(6));update()
  }
  hist.onpointerdown=e=>{if(!cut.disabled&&!e.button){hist.setPointerCapture(e.pointerId);move(e)}};
  hist.onpointermove=e=>{if(!cut.disabled&&hist.hasPointerCapture(e.pointerId))move(e)};
  new ResizeObserver(draw).observe(hist);
  return {configure,draw,focus:k=>{marker.value=k;reset()}}
}
