'use strict';
// A small level-of-detail cache in label coordinates. Tiles carry a 1-pixel
// halo for boundaries. The camera never resamples label values for hit tests.
class LabelOverlay{
  constructor(reader,paint,onError){
    this.reader=reader;this.paint=paint;this.onError=onError;
    this.tiles=new Map();this.epoch=0;this.active=0;this.queue=[];this.dead=false;
  }
  invalidate(){this.epoch++}
  destroy(){this.dead=true;this.queue=[];this.tiles.clear()}
  async labelAt(x,y){
    x=Math.floor(x);y=Math.floor(y);
    if(x<0||y<0||x>=this.reader.width||y>=this.reader.height)return 0;
    return (await this.reader.read(x,y,1,1))[0]
  }
  pump(){
    while(this.active<3&&this.queue.length&&!this.dead){
      const t=this.queue.shift();
      if(this.tiles.has(t.key))continue;
      this.tiles.set(t.key,t);this.active++;
      this.reader.read(t.x0,t.y0,t.x1-t.x0,t.y1-t.y0,t.step).then(ids=>{
        if(!this.dead){t.ids=ids;t.epoch=-1}
      }).catch(err=>{
        if(!this.dead&&!this.failed){this.failed=true;this.onError(err)}
        t.failed=true;
      }).finally(()=>{this.active--;if(!this.dead){this.pump();this.paint()}});
    }
  }
  renderTile(t,settings){
    const {mode,selected,palette,visible,opacity,matched}=settings;
    const {ids,nx,ny,ox,oy,stride}=t;
    const tile=t.canvas||(t.canvas=document.createElement('canvas'));
    tile.width=nx;tile.height=ny;
    const ctx=tile.getContext('2d'),image=ctx.createImageData(nx,ny),out=image.data;
    let last=-1,col,pick;
    for(let y=0;y<ny;y++)for(let x=0;x<nx;x++){
      const i=x+ox+(y+oy)*stride,id=ids[i];if(!id)continue;
      if(id!==last){
        last=id;pick=selected.has(id);
        col=pick?[255,226,101]:palette.bytes(id);
        if(matched&&matched.size&&!matched.has(id))settings.missing.add(id);
      }
      if(!pick&&(!visible||mode==='center'||opacity===0))continue;
      const edge=x+ox===0||x+ox===stride-1||ids[i-1]!==id||ids[i-stride]!==id||!ids[i+1]||!ids[i+stride]||
        (pick&&(ids[i+1]!==id||ids[i+stride]!==id));
      if(!pick&&mode==='outline'&&!edge)continue;
      const j=(y*nx+x)*4;
      out[j]=col[0];out[j+1]=col[1];out[j+2]=col[2];
      out[j+3]=pick?(edge?255:125):opacity*(mode==='both'&&!edge?106:255);
    }
    ctx.putImageData(image,0,0);t.epoch=this.epoch;
  }
  draw(ctx,view,g,settings){
    if(this.dead||(!settings.visible&&!settings.selected.size)||
       (settings.mode==='center'&&!settings.selected.size)){this.queue=[];return 0}
    const {width,height}=this.reader;
    let step=2**Math.max(0,Math.floor(Math.log2(Math.min(g.kx,g.ky)/view.scale)+.16));
    // Limit simultaneous tiles even on 4K displays and extreme rotations.
    while(Math.ceil(view.w*g.kx/(384*step))*Math.ceil(view.h*g.ky/(384*step))>90)step*=2;
    const size=384*step,queue=[],needed=new Set();
    let waiting=0;
    const [a,b]=g.mask(view.x,view.y),[c,d]=g.mask(view.x+view.w,view.y+view.h);
    ctx.save();ctx.scale(1/g.kx,1/g.ky);ctx.translate(-g.x,-g.y);
    ctx.beginPath();ctx.rect(g.x,g.y,g.w,g.h);ctx.clip();ctx.imageSmoothingEnabled=false;
    for(let y=Math.floor(Math.max(g.y,b)/size)*size;y<Math.min(g.y+g.h,d);y+=size)
      for(let x=Math.floor(Math.max(g.x,a)/size)*size;x<Math.min(g.x+g.w,c);x+=size){
        const key=[x,y,step].join(':');needed.add(key);
        const t=this.tiles.get(key);
        if(!t){
          const x0=Math.max(0,x-step),y0=Math.max(0,y-step),x1=Math.min(width,x+size+step),y1=Math.min(height,y+size+step);
          const nx=Math.ceil(Math.min(size,width-x)/step),ny=Math.ceil(Math.min(size,height-y)/step);
          queue.push({key,x0,y0,x1,y1,step,nx,ny,ox:(x-x0)/step,oy:(y-y0)/step,stride:Math.ceil((x1-x0)/step)});
          waiting++;continue;
        }
        if(t.failed)continue;
        if(!t.ids){waiting++;continue}
        this.tiles.delete(key);this.tiles.set(key,t);
        if(t.epoch!==this.epoch)this.renderTile(t,settings);
        ctx.drawImage(t.canvas,x,y,t.nx*step,t.ny*step);
      }
    ctx.restore();
    this.queue=queue;this.pump();
    for(const [key,t] of this.tiles){
      if(this.tiles.size<=100)break;
      if(!needed.has(key)&&(t.ids||t.failed))this.tiles.delete(key);
    }
    return waiting;
  }
}
