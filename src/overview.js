/* A fixed, unrotated whole-image view. Cache the active image and annotation
   layers so only the locator moves when the detail camera changes. */
'use strict';
function createOverview({el,onMove,onZoom,redraw,reportSoon,renderLayers,onClose}){
  const panel=el('overviewPanel'),canvas=el('overview'),divider=el('divider');
  const context=canvas.getContext('2d',{alpha:false});
  const layer=document.createElement('canvas'),bg=layer.getContext('2d',{alpha:false});
  let scene=null,signature='',bounds=null,dragId=null,resizeId=null;

  function status(message,busy=false){
    canvas.setAttribute('aria-busy',String(busy));
    el('overviewStatus').textContent=message;
    el('overviewStatus').hidden=!message
  }
  function invalidate(){signature=''}
  function toggle(){
    panel.hidden=!panel.hidden;
    el('splitView').setAttribute('aria-pressed',String(!panel.hidden));
    if(panel.hidden){dragId=null;resizeId=null;bounds=null;scene=null;signature='';onClose()}
    redraw();reportSoon()
  }
  el('splitView').onclick=toggle;
  new ResizeObserver(redraw).observe(canvas);

  function draw(image,mix,group,inverse,w,h,focused,raw){
    if(panel.hidden||!canvas.clientWidth||!canvas.clientHeight)return;
    const width=canvas.clientWidth,height=canvas.clientHeight;
    const ratio=Math.min(devicePixelRatio||1,2);
    const W=Math.round(width*ratio),H=Math.round(height*ratio);
    const k=Math.min(width/image.width,height/image.height);
    const x=(width-image.width*k)/2,y=(height-image.height*k)/2;
    bounds={x,y,k,image};
    if(el('overviewGroup').textContent!==group)el('overviewGroup').textContent=group;
    const key=JSON.stringify([W,H,width,height,mix,focused,raw]);
    if(image!==scene||key!==signature){
      scene=image;signature=key;
      if(layer.width!==W||layer.height!==H){
        layer.width=canvas.width=W;layer.height=canvas.height=H
      }
      bg.setTransform(1,0,0,1,0,0);
      bg.fillStyle=focused?'#080808':'#05060a';bg.fillRect(0,0,W,H);
      bg.setTransform(k*ratio,0,0,k*ratio,x*ratio,y*ratio);
      const view={x:0,y:0,w:image.width,h:image.height,scale:k};
      bg.save();
      if(focused)bg.filter='grayscale(1)';
      const result=image.drawOverview(bg,{...view,scale:k*ratio},mix,()=>{
        if(scene===image){invalidate();redraw()}
      });
      bg.restore();
      const waiting=result.waiting+renderLayers(bg,view);
      if(result.missing)status(image.overviewError||'Some overview tiles are unavailable.');
      else status(waiting?'Loading overview…':'',!!waiting)
    }
    context.setTransform(1,0,0,1,0,0);
    context.drawImage(layer,0,0);
    // Project all four corners, rather than the bounding box used for tile
    // reads. This preserves the true footprint at rotated/flipped waypoints.
    const path=new Path2D();
    for(const [u,v] of [[0,0],[w,0],[w,h],[0,h]]){
      const p=inverse.transformPoint({x:u,y:v});
      path.lineTo(x+p.x*k,y+p.y*k)
    }
    path.closePath();
    context.save();
    context.setTransform(ratio,0,0,ratio,0,0);
    context.beginPath();context.rect(x,y,image.width*k,image.height*k);context.clip();
    context.lineWidth=4;context.strokeStyle='#060a11b8';context.stroke(path);
    context.lineWidth=1.8;context.strokeStyle='#71f4d4';context.stroke(path);
    context.restore()
  }

  function move(e,clampOutside=false){
    if(!bounds)return false;
    const {x,y,k,image}=bounds,box=canvas.getBoundingClientRect();
    const u=(e.clientX-box.left-x)/k,v=(e.clientY-box.top-y)/k;
    if(!clampOutside&&(u<0||u>image.width||v<0||v>image.height))return false;
    onMove(u,v);
    return true
  }
  canvas.onpointerdown=e=>{
    if(e.button||!e.isPrimary||!move(e))return;
    dragId=e.pointerId;canvas.setPointerCapture(dragId)
  };
  canvas.onpointermove=e=>{if(dragId===e.pointerId)move(e,true)};
  canvas.onpointerup=canvas.onlostpointercapture=canvas.onpointercancel=e=>{
    if(dragId===e.pointerId)dragId=null
  };
  canvas.onwheel=e=>{e.preventDefault();if(move(e))onZoom(e.deltaY)};
  canvas.onkeydown=e=>{
    const step={ArrowUp:[0,-1],ArrowDown:[0,1],ArrowRight:[1,0],ArrowLeft:[-1,0]}[e.key];
    if(!step||!bounds)return;
    e.preventDefault();e.stopPropagation();
    const {width,height}=bounds.image,f=e.shiftKey ? .1 : .02;
    onMove(step[0]*width*f,step[1]*height*f,true)
  };

  // The plot and standalone overview have independent preferred widths.
  // Clamp temporarily on a small display without discarding a wider setting.
  const work=el('work'),horizontal=el('heightDivider');
  let tall=false,plotWidth=38,overviewWidth=23;
  function layout(usePlot){
    tall=usePlot;
    const w=Math.max(1,work.clientWidth);
    const min=tall?Math.max(23,Math.ceil(28200/w)):15;
    const max=tall?Math.min(55,Math.floor(100*(w-439)/w)):40;
    const size=Math.max(min,Math.min(max,tall?plotWidth:overviewWidth));
    work.style.setProperty('--left-width',size+'%');
    panel.style.flexBasis=overviewWidth+'%';
    divider.setAttribute('aria-label',tall?'Plot width':'Overview width');
    divider.title='Drag to resize the '+(tall?'plot':'overview')+'. Double-click to reset.';
    divider.setAttribute('aria-valuemin',min);
    divider.setAttribute('aria-valuemax',max);
    divider.setAttribute('aria-valuenow',Math.round(size))
  }
  function adjust(handle,pct){
    const size=Math.max(+handle.getAttribute('aria-valuemin'),Math.min(+handle.getAttribute('aria-valuemax'),pct));
    if(handle===horizontal){
      work.style.setProperty('--overview-height',size+'%');
      handle.setAttribute('aria-valuenow',Math.round(size))
    }else{
      if(tall)plotWidth=size;else overviewWidth=size;
      layout(tall)
    }
  }
  for(const handle of [divider,horizontal]){
    const height=handle===horizontal,initial=()=>height?36:tall?38:23;
    handle.onpointerdown=e=>{
      if(e.button||!e.isPrimary)return;
      resizeId=e.pointerId;handle.setPointerCapture(resizeId)
    };
    handle.onpointermove=e=>{
      if(resizeId!==e.pointerId)return;
      const r=work.getBoundingClientRect();
      const span=r.bottom-el('tabs').getBoundingClientRect().bottom;
      adjust(handle,height?100*(r.bottom-e.clientY)/span:100*(e.clientX-r.left)/r.width)
    };
    handle.onpointerup=handle.onpointercancel=handle.onlostpointercapture=e=>{
      if(e.pointerId===resizeId)resizeId=null
    };
    handle.ondblclick=()=>adjust(handle,initial());
    handle.onkeydown=e=>{
      const current=+handle.getAttribute('aria-valuenow');
      const step=height?{ArrowUp:2,ArrowDown:-2}:{ArrowLeft:-2,ArrowRight:2};
      const next=e.key in step?current+step[e.key]:{Home:0,End:100,Enter:initial()}[e.key];
      if(next===undefined)return;
      e.preventDefault();e.stopPropagation();adjust(handle,next)
    }
  }
  return {draw,invalidate,layout,visible:()=>!panel.hidden}
}
