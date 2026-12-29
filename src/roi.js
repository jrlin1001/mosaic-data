/* Store polygons in story coordinates. Sample the original centroids
   through the same registration used for drawing masks and centering cells. */
'use strict';
function createRoi({el,field,pointAt,get,onSelect,redraw,toast,clearHover,onCompare=()=>{},onChange=()=>{}}){
  const stage=field.parentElement;
  el('toggleInspector').insertAdjacentHTML('beforebegin',`
    <button type="button" id="roiButton" aria-label="Draw a polygon ROI" aria-pressed="false" disabled>
      <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 6l13-2 3 11-9 6-9-5z"/>
        <g fill="currentColor"><circle cx="5" cy="6" r="1.5"/><circle cx="18" cy="4" r="1.5"/>
        <circle cx="21" cy="15" r="1.5"/><circle cx="12" cy="21" r="1.5"/><circle cx="3" cy="16" r="1.5"/></g></svg>
      <span>ROI</span>
    </button>`);
  stage.insertAdjacentHTML('beforeend',`
    <div class="float" id="roiPanel" hidden>
      <div id="roiEdit" hidden>
        <small id="roiHint" role="status"></small>
        <div><button id="roiUndo" title="Undo last vertex (Backspace)">Undo</button>
          <button id="roiFinish" title="Finish ROI (Enter). Hold Shift to add cells.">Finish</button>
          <button id="roiCancel" title="Cancel drawing (Esc)">Cancel</button></div>
      </div>
      <div id="roiSummary" hidden>
        <div><button id="roiSelect" title="Select the cells in this ROI again. Hold Shift to add."></button>
          <button id="roiClear" aria-label="Remove current ROI" title="Remove ROI and keep the current cell selection">×</button></div>
        <small id="roiArea"></small><small id="roiValue"></small>
        <div class="roiTools">
          <button id="roiManage" title="Name, select and export regions"></button>
          <button id="roiCompare" title="Compare checked regions">Compare</button>
        </div>
      </div>
    </div>`);
  const button=el('roiButton'),panel=el('roiPanel');
  const dialog=document.createElement('dialog');
  dialog.id='roiManager';dialog.setAttribute('aria-labelledby','roiTitle');
  dialog.innerHTML=`
    <div class="line heading"><h2 id="roiTitle">Regions of interest</h2><button id="roiDone">Done</button></div>
    <p>Rename a region or click its count to select its cells. Check regions to compare them or select their combined cells.</p>
    <div class="line"><label><input type="checkbox" id="roiAll"> All regions</label>
      <small id="roiCheckedCount"></small></div>
    <div id="roiList"></div>
    <p id="roiNotice" role="status"></p>
    <div class="line roiActions">
      <button id="roiMembership" title="Export one membership column per checked region for all cells">Membership CSV</button>
      <button id="roiUnion">Select union</button>
      <button id="roiCompareChecked" class="primary">Compare</button>
    </div>`;
  document.body.append(dialog);
  const regions=[];
  const list=()=>regions.slice();
  const chosen=()=>regions.filter(r=>r.checked);
  const checked=()=>chosen().map(r=>r.key);
  const union=()=>{
    const ids=new Set();
    for(const region of chosen())for(const id of region.ids)ids.add(id);
    return ids
  };
  let sequence=0,shape=null,draft=null,cursor=null,add=false,registration=null;
  let summaryShape=null,summaryTable=null,summaryColor=null;
  const format=value=>value.toLocaleString('en-US',{maximumSignificantDigits:4});
  const cross=([a,b],[c,d],[x,y])=>(c-a)*(y-b)-(d-b)*(x-a);
  const within=(x,a,b)=>x>=Math.min(a,b)&&x<=Math.max(a,b);
  const onEdge=(p,a,b)=>within(p[0],a[0],b[0])&&within(p[1],a[1],b[1])&&cross(a,b,p)===0;

  function contains(points,x,y){
    let inside=false;
    const point=[x,y];
    for(let i=0,j=points.length-1;i<points.length;j=i++){
      const a=points[j],b=points[i];
      if(onEdge(point,a,b))return true;
      if((a[1]>y)!==(b[1]>y)&&x<a[0]+(y-a[1])*(b[0]-a[0])/(b[1]-a[1]))inside=!inside
    }
    return inside
  }
  function simpleArea(points){
    // Crossed outlines have no single unambiguous area or density.
    const n=points.length;
    let twice=0;
    for(let i=0;i<n;i++){
      const a=points[i],b=points[(i+1)%n];
      twice+=cross(points[0],a,b);
      for(let j=i+2;j<n;j++){
        if(i===0&&j===n-1)continue;
        const c=points[j],d=points[(j+1)%n];
        if(onEdge(a,c,d)||onEdge(b,c,d)||onEdge(c,a,b)||onEdge(d,a,b)||
          cross(a,b,c)*cross(a,b,d)<0&&cross(c,d,a)*cross(c,d,b)<0)return 0
      }
    }
    return Math.abs(twice)/2
  }
  function members(points){
    const {table,g}=get(),ids=[];
    for(const row of table.rows){
      const x=row[table.xi],y=row[table.yi];
      if(Number.isFinite(x)&&Number.isFinite(y)&&g.contains(x+.5,y+.5)&&contains(points,...g.image(x+.5,y+.5)))
        ids.push(row[table.key])
    }
    return ids
  }
  function summarize(){
    const {table,color,image}=get(),{ids,area}=shape;
    panel.style.setProperty('--roi',shape.color);
    el('roiSelect').textContent=shape.name+' · '+ids.length.toLocaleString('en-US')+(ids.length===1?' cell':' cells');
    el('roiSelect').title=shape.name+' · Select cells again. Hold Shift to add.';
    el('roiManage').textContent='ROIs ('+regions.length+')';
    el('roiCompare').disabled=!regions.some(r=>r.checked);
    const mm2=area*(image.mpp/1000)**2;
    el('roiArea').textContent=mm2>0?format(mm2)+' mm² · '+format(ids.length/mm2)+' cells/mm²':format(area)+' px²';
    const value=el('roiValue');
    value.textContent=value.title='';
    if(!ids.length||!color||color===table.key||!table.cols.includes(color))return;
    let n=0,sum=0;
    const binary=table.binary.has(color),numeric=table.ranges.has(color),counts=new Map();
    for(const id of ids){
      const row=table.index.get(id);
      if(!row)continue;
      const v=binary?GateData.status(table,color,row):row[color];
      if(v==null||v==='')continue;
      if(binary||numeric)sum+=v;
      else counts.set(v,(counts.get(v)||0)+1);
      n++
    }
    if(!n)return;
    const label=binary?color+' · '+(100*sum/n).toFixed(1)+'% positive':
      numeric?'Mean '+color+' · '+format(sum/n):'';
    if(label){
      value.textContent=label;value.title=label+' ('+n+' measured cells)'
    }else{
      const groups=[...counts].sort((a,b)=>b[1]-a[1]);
      value.textContent=groups[0][0]+' · '+(100*groups[0][1]/n).toFixed(1)+'%';
      value.title=color+' · '+n+' labeled cells\n'+groups.slice(0,20).map(([k,m])=>k+' · '+m).join('\n')
    }
  }
  function refresh(){
    const {table,raw,color,g}=get();
    if(regions.length&&registration!==g){
      registration=g;
      for(const region of regions)region.ids=members(region.points);
      if(dialog.open)renderList();
      summaryShape=null;redraw(true);onChange()
    }
    if(draft&&(raw||!table.xy)){draft=null;cursor=null}
    button.disabled=!table.xy;
    button.title=!table.xy?'ROI selection needs centroid columns':draft?'Cancel ROI (Esc)':
      'Draw a polygon ROI. Hold Shift to add cells to the selection.';
    button.setAttribute('aria-pressed',String(!!draft));
    panel.hidden=raw||(!shape&&!draft);
    el('roiEdit').hidden=!draft;
    el('roiSummary').hidden=!!draft||!shape;
    if(draft){
      panel.style.removeProperty('--roi');
      el('roiUndo').disabled=!draft.length;
      el('roiFinish').disabled=draft.length<3;
      el('roiHint').textContent=draft.length<3?'Click to place ROI vertices':'Double-click or Enter to finish'
    }else if(shape&&(summaryShape!==shape||summaryTable!==table||summaryColor!==color)){
      summarize();summaryShape=shape;summaryTable=table;summaryColor=color
    }
  }
  function cancel(){
    draft=null;cursor=null;summaryShape=null;refresh();redraw()
  }
  function reset(){
    dialog.close();el('roiList').replaceChildren();regions.length=0;sequence=0;
    shape=registration=summaryShape=summaryTable=null;cancel();redraw(true)
  }
  function undo(){
    draft.pop();cursor=null;refresh();redraw()
  }
  function finish(shift){
    if(!draft||draft.length<3)return;
    const area=simpleArea(draft);
    if(!area){toast('Draw a polygon without crossing edges. Use Undo to move back.');return}
    do{sequence++}while(regions.some(r=>normal(r.name)==='roi'+sequence));
    const name='ROI '+sequence,key='roi-'+sequence,ids=members(draft);
    const color=sequence===1?'#ffe688':categoryColors[(sequence-2)%categoryColors.length];
    registration=get().g;
    shape={key,name,points:draft,area,ids,color,checked:true};
    regions.push(shape);cancel();onSelect(ids,add||shift);redraw(true);onChange()
  }
  el('roiFinish').onclick=e=>finish(e.shiftKey);
  el('roiUndo').onclick=undo;el('roiCancel').onclick=cancel;
  el('roiSelect').onclick=e=>onSelect(shape.ids,e.shiftKey);
  function changed(){
    summaryShape=null;refresh();redraw(true);onChange()
  }
  function remove(region){
    regions.splice(regions.indexOf(region),1);
    if(shape===region)shape=regions.at(-1)||null;
    if(!shape){dialog.close();el('roiList').replaceChildren()}
    changed();
    if(dialog.open)renderList()
  }
  function checkSummary(){
    const n=chosen().length,total=regions.length;
    el('roiAll').checked=n===total;
    el('roiAll').indeterminate=n>0&&n<total;
    el('roiCheckedCount').textContent=n+' of '+total+' checked';
    const distinct=union().size;
    el('roiUnion').disabled=!distinct;
    el('roiCompareChecked').disabled=el('roiMembership').disabled=!n;
    el('roiNotice').textContent=n?distinct.toLocaleString('en-US')+
      ' distinct cells across checked regions. Overlapping cells count once in the union.':'Choose one or more regions.'
  }
  function renderList(){
    el('roiList').replaceChildren();
    for(const r of regions){
      const line=document.createElement('div');
      line.className='roiItem';line.dataset.roi=r.key;line.style.setProperty('--roi',r.color);
      const check=document.createElement('input'),name=document.createElement('input'),
        select=document.createElement('button'),del=document.createElement('button');
      check.type='checkbox';check.checked=r.checked;
      check.onchange=()=>{r.checked=check.checked;changed();checkSummary()};
      name.type='text';name.maxLength=64;name.value=r.name;name.title='Rename region';
      select.textContent=r.ids.length.toLocaleString('en-US')+(r.ids.length===1?' cell':' cells');
      select.title='Select these cells. Hold Shift to add.';
      select.onclick=e=>{shape=r;dialog.close();onSelect(r.ids,e.shiftKey);redraw(true)};
      del.textContent='×';del.title='Remove region and retain the current selection';
      del.onclick=()=>remove(r);
      function label(){
        check.setAttribute('aria-label','Include '+r.name);
        name.setAttribute('aria-label','Name of '+r.name);
        select.setAttribute('aria-label','Select '+r.name);
        del.setAttribute('aria-label','Remove '+r.name)
      }
      name.onchange=()=>{
        const next=name.value.trim();
        if(!next||regions.some(a=>a!==r&&normal(a.name)===normal(next))){
          name.value=r.name;el('roiNotice').textContent='Choose a unique, nonempty region name.';return
        }
        name.value=r.name=next;label();changed();checkSummary()
      };
      name.onkeydown=e=>{if(e.key==='Enter'){e.preventDefault();name.blur()}};
      label();line.append(check,name,select,del);el('roiList').append(line)
    }
    checkSummary()
  }
  el('roiAll').onchange=e=>{
    for(const region of regions)region.checked=e.target.checked;
    changed();renderList()
  };
  el('roiManage').onclick=()=>{renderList();dialog.showModal()};
  el('roiDone').onclick=()=>dialog.close();
  el('roiClear').onclick=()=>remove(shape);
  el('roiUnion').onclick=()=>{dialog.close();onSelect([...union()],false)};
  el('roiCompare').onclick=el('roiCompareChecked').onclick=()=>{dialog.close();onCompare()};
  el('roiMembership').onclick=()=>{
    // One row per cell ID allows the CSV to be joined again, including overlaps.
    const selected=chosen(),sets=selected.map(r=>new Set(r.ids));
    const headers=['CellID',...selected.map(r=>'"ROI_'+r.name.replaceAll('"','""')+'"')];
    const rows=[headers.join(',')];
    for(const id of get().table.index.keys())rows.push([id,...sets.map(ids=>+ids.has(id))].join(','));
    const a=document.createElement('a');
    a.download='Mosaic-Data-ROI-membership.csv';
    a.href=URL.createObjectURL(new Blob([rows.join('\r\n')],{type:'text/csv;charset=utf-8'}));
    a.click();setTimeout(()=>URL.revokeObjectURL(a.href),10000)
  };
  button.onclick=e=>{
    if(draft){cancel();return}
    if(get().raw)el('raw').click();
    clearHover();button.blur();draft=[];add=e.shiftKey;refresh();redraw()
  };
  // Do not let a drawing gesture start a pan or a delayed mask hit test.
  function location(e){
    const [x,y]=pointAt(e.offsetX,e.offsetY),{g}=get();
    return [clamp(x,0,g.w/g.kx),clamp(y,0,g.h/g.ky)]
  }
  for(const type of ['pointerdown','pointermove','pointerup','click','pointerleave']){
    field.addEventListener(type,e=>{
      if(!draft)return;
      e.stopImmediatePropagation();
      if(type==='pointerleave'){cursor=null;redraw();return}
      if(type==='pointermove'){cursor=location(e);redraw();return}
      if(type!=='click'||e.button)return;
      const p=location(e),q=pointAt(e.offsetX+1,e.offsetY),o=pointAt(e.offsetX,e.offsetY);
      const pixel=Math.hypot(q[0]-o[0],q[1]-o[1]);
      const near=(v,r)=>v&&Math.hypot(p[0]-v[0],p[1]-v[1])<=pixel*r;
      if(draft.length>=3&&(near(draft[0],6)||e.detail>=2&&near(draft.at(-1),5))){
        finish(e.shiftKey);return
      }
      if(near(draft.at(-1),1))return;
      if(!draft.length&&e.shiftKey)add=true;
      draft.push(p);cursor=null;refresh();redraw()
    },true)
  }
  document.addEventListener('keydown',e=>{
    if(!draft||e.defaultPrevented||e.ctrlKey||e.metaKey||e.altKey||document.querySelector('dialog[open]'))return;
    if(e.key!=='Escape'&&e.target.closest('input,select,textarea,button,[contenteditable],[role="separator"]'))return;
    if(!['Escape','Enter','Backspace'].includes(e.key))return;
    e.preventDefault();e.stopImmediatePropagation();
    if(e.key==='Escape')cancel();
    else if(e.key==='Enter')finish(e.shiftKey);
    else undo()
  },true);
  function draw(ctx,view,miniature){
    for(const region of regions)if(region!==shape)outline(ctx,view,miniature,region);
    if(shape)outline(ctx,view,miniature,shape);
    if(draft?.length&&!miniature)outline(ctx,view,false,null)
  }
  function outline(ctx,view,miniature,region){
    const editing=!region,points=editing?draft:region.points;
    const unit=1/view.scale;
    ctx.save();
    ctx.lineJoin='round';ctx.lineCap='round';
    ctx.beginPath();ctx.moveTo(...points[0]);
    for(let i=1;i<points.length;i++)ctx.lineTo(...points[i]);
    if(editing&&cursor)ctx.lineTo(...cursor);
    if(!editing)ctx.closePath();
    ctx.strokeStyle='#0b0d18';ctx.lineWidth=unit*(miniature?3:4);ctx.stroke();
    ctx.strokeStyle=region?.color||'#ffe688';
    ctx.lineWidth=unit*(miniature?1.4:region===shape?2.6:2);
    if(region&&!region.checked)ctx.setLineDash([4*unit,3*unit]);
    ctx.stroke();
    if(editing){
      if(points.length>1){
        ctx.beginPath();ctx.moveTo(...(cursor||points.at(-1)));ctx.lineTo(...points[0]);
        ctx.setLineDash([4*unit,4*unit]);ctx.stroke();ctx.setLineDash([])
      }
      ctx.fillStyle='#191b24';
      for(let i=0;i<points.length;i++){
        ctx.beginPath();ctx.arc(...points[i],unit*(i?3:5),0,2*Math.PI);ctx.fill();ctx.stroke()
      }
    }
    ctx.restore()
  }
  return {draw,refresh,cancel,reset,list,checked}
}
