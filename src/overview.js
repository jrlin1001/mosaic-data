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

  function setWidth(pct){
    const size=Math.max(15,Math.min(40,pct));
    panel.style.flexBasis=size+'%';
    divider.setAttribute('aria-valuenow',Math.round(size))
  }
  divider.onpointerdown=e=>{
    if(e.button||!e.isPrimary)return;
    resizeId=e.pointerId;divider.setPointerCapture(resizeId)
  };
  divider.onpointermove=e=>{
    if(resizeId!==e.pointerId)return;
    const r=el('views').getBoundingClientRect();
    setWidth(100*(e.clientX-r.left)/r.width)
  };
  divider.onpointerup=divider.onpointercancel=divider.onlostpointercapture=e=>{
    if(e.pointerId===resizeId)resizeId=null
  };
  divider.ondblclick=()=>setWidth(23);
  divider.onkeydown=e=>{
    const current=+divider.getAttribute('aria-valuenow');
    const next={ArrowLeft:current-2,ArrowRight:current+2,Home:15,End:40,Enter:23}[e.key];
    if(next===undefined)return;
    e.preventDefault();e.stopPropagation();setWidth(next)
  };
  return {draw,invalidate,visible:()=>!panel.hidden}
}
