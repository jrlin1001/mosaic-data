/* Shared 2D scatter rendering. Inputs are normalized plot coordinates after
   applying each axis transform. Cell IDs, gates and picking stay upstream. */
'use strict';
const Density=(()=>{
  const unit=x=>Math.max(0,Math.min(1,x));
  const stops=[[66,107,255],[0,204,255],[25,237,128],[255,239,48],[255,132,32],[255,48,37]];
  const jet=Array.from({length:256},(_,i)=>{
    const z=i*(stops.length-1)/255,k=Math.min(stops.length-2,Math.floor(z));
    return stops[k].map((v,j)=>Math.round(v+(stops[k+1][j]-v)*(z-k)))
  });

  // A fixed square grid keeps density independent of panel shape and DPI.
  // Deposit each point bilinearly. Padding prevents opposite edges wrapping.
  function estimate(n,xAt,yAt){
    const bins=128,stride=bins+5,counts=new Float64Array(stride*stride);
    for(let i=0;i<n;i++){
      const u=xAt(i),v=yAt(i);
      if(!Number.isFinite(u)||!Number.isFinite(v))continue;
      const x=unit(u)*bins,y=unit(v)*bins;
      const col=Math.min(bins-1,Math.floor(x)),row=Math.min(bins-1,Math.floor(y));
      const p=col+2+(row+2)*stride,a=x-col,b=y-row;
      counts[p]+=(1-a)*(1-b);counts[p+1]+=a*(1-b);
      counts[p+stride]+=(1-a)*b;counts[p+stride+1]+=a*b
    }
    // Separable binomial smoothing. Use a peak weight of one so an isolated
    // dot stays blue, even on a sparse plot. Log compression reveals subpeaks.
    function smooth(src,dst,s){
      for(let y=2;y<stride-2;y++)for(let x=2;x<stride-2;x++){
        const i=x+y*stride;
        dst[i]=src[i]+(4*(src[i-s]+src[i+s])+src[i-2*s]+src[i+2*s])/6
      }
    }
    const temp=new Float64Array(counts.length);
    smooth(counts,temp,1);smooth(temp,counts,stride);
    let peak=4;
    for(const d of counts)peak=Math.max(peak,d);
    const scale=Math.log1p((peak-1)/6);
    return (u,v)=>{
      const x=unit(u)*bins,y=unit(v)*bins;
      const col=Math.floor(x),row=Math.floor(y);
      const p=col+2+(row+2)*stride,a=x-col,b=y-row;
      const d=(1-b)*((1-a)*counts[p]+a*counts[p+1])+
        b*((1-a)*counts[p+stride]+a*counts[p+stride+1]);
      return Math.log1p(Math.max(0,d-1)/6)/scale
    }
  }

  function render(width,height,n,xAt,yAt,ratio=1){
    const canvas=document.createElement('canvas');
    const w=canvas.width=Math.max(1,Math.round(width*ratio));
    const h=canvas.height=Math.max(1,Math.round(height*ratio));
    const ctx=canvas.getContext('2d'),image=ctx.createImageData(w,h),data=image.data;
    const density=estimate(n,xAt,yAt);
    // Rasterize only real marker footprints. Smoothing colors the points
    // without filling unobserved areas. Coverage is independent of row order.
    const radius=1.5*ratio,edge=(radius+.5)**2;
    for(let i=0;i<n;i++){
      const u=xAt(i),v=yAt(i);
      if(!Number.isFinite(u)||!Number.isFinite(v))continue;
      const x=unit(u)*w-.5,y=unit(v)*h-.5;
      const left=Math.max(0,Math.ceil(x-radius-.5)),right=Math.min(w-1,x+radius+.5);
      const top=Math.max(0,Math.ceil(y-radius-.5)),bottom=Math.min(h-1,y+radius+.5);
      for(let row=top;row<=bottom;row++){
        const span=edge-(row-y)**2;
        for(let col=left;col<=right;col++){
          const k=4*(col+row*w)+3;
          if(data[k]===255)continue;
          const alpha=255*(span-(col-x)**2)/(2*radius);
          if(alpha>data[k])data[k]=alpha
        }
      }
    }
    for(let y=0;y<h;y++)for(let x=0;x<w;x++){
      const p=4*(x+y*w);
      if(!data[p+3])continue;
      const color=jet[Math.round(255*density((x+.5)/w,(y+.5)/h))];
      data[p]=color[0];data[p+1]=color[1];data[p+2]=color[2]
    }
    ctx.putImageData(image,0,0);
    return canvas
  }
  return {render,estimate}
})();
