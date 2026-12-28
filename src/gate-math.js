/* Gate thresholds are raw intensities, except CycIF_setgate's natural-log
   threshold. Display transforms never change the underlying data or calls. */
'use strict';
const GateMath=(()=>{
  const finite=Number.isFinite;
  const scales=['raw','ln','log10','asinh','cycif'];
  const offset=dim=>dim===2?5:3;
  const name=d=>d.pair?d.pair.map(m=>m+'p').join(''):d.marker+'p';
  function transform(v,scale='raw',dim=1){
    if(!finite(v))return NaN;
    switch(scale){
      case 'raw':return v;
      case 'ln':return v>0?Math.log(v):NaN;
      case 'log10':return v>0?Math.log10(v):NaN;
      case 'asinh':return Math.asinh(v);
      case 'cycif':return v>-offset(dim)?Math.log(v+offset(dim)):NaN;
      default:return NaN
    }
  }
  function inverse(x,scale='raw',dim=1){
    if(!finite(x))return NaN;
    switch(scale){
      case 'raw':return x;
      case 'ln':return Math.exp(x);
      case 'log10':return 10**x;
      case 'asinh':return Math.sinh(x);
      case 'cycif':return Math.exp(x)-offset(dim);
      default:return NaN
    }
  }
  function rawCut(d){return d.scale==='cycif'?Math.exp(d.threshold):d.threshold}
  function displayCut(d,dim=1){return transform(rawCut(d),d.scale,dim)}
  function fromDisplay(x,scale='raw',dim=1){
    const raw=inverse(x,scale,dim);
    return scale==='cycif'?Math.log(Math.max(Number.EPSILON,raw)):raw
  }
  function call(v,d){
    if(!finite(v)||!finite(d.threshold))return null;
    const cut=rawCut(d);
    if(!finite(cut))return null;
    return Number(d.scale==='cycif'||d.op==='>'?v>cut:v>=cut)
  }

  // A stable sample makes the same table yield the same suggestion. The
  // sample and optional zero filter only affect estimation, never classification.
  const limit=50000;
  // Match prod(values)>0 without overflow or underflow on long panels.
  function positiveProduct(row,columns){
    let positive=true;
    for(const k of columns){
      if(!finite(row[k])||row[k]===0)return false;
      if(row[k]<0)positive=!positive
    }
    return positive
  }
  function sample(table,marker,removeZero=false){
    const samples=[];
    let columns=[];
    if(removeZero){
      // CycIF_removezero uses columns 2 through the third column before
      // AREA, conventionally followed by two coordinates and then AREA.
      const raw=table.cols.filter(k=>!table.binary?.has(k));
      const area=raw.findIndex(k=>/^area$/i.test(k));
      const candidates=area>3?raw.slice(1,area-2):raw.slice(1);
      columns=candidates.filter(k=>table.numeric.includes(k)&&
        ![table.xi,table.yi].includes(k)&&!/^(area|xt|yt)$/i.test(k));
      if(!columns.includes(marker))columns.push(marker)
    }
    let seen=0,seed=0x415953;
    for(const row of table.rows){
      const value=row[marker];
      if(!finite(value)||!positiveProduct(row,columns))continue;
      seen++;
      if(seen<=limit)samples.push(value);
      else {
        seed^=seed<<13;seed^=seed>>>17;seed^=seed<<5;
        const i=Math.floor((seed>>>0)/4294967296*seen);
        if(i<limit)samples[i]=value
      }
    }
    return samples
  }

  function quantile(sorted,q){
    const x=Math.min(sorted.length-1,Math.max(0,sorted.length*q-.5));
    const i=Math.floor(x),f=x-i;
    return f?sorted[i]*(1-f)+sorted[i+1]*f:sorted[i]
  }
  function suggest(values,scale='raw',dim=1,bound=.05){
    if(!finite(bound)||bound<.01||bound>.5)return null;
    const a=Array.from(values,v=>transform(v,scale,dim)).filter(finite).sort((x,y)=>x-y);
    const n=a.length;
    if(n<2||a[0]===a[n-1])return null;
    // Approximate ksdensity with a Gaussian normal-reference bandwidth.
    // Use the sample deviation for tied observations with zero MAD.
    const center=quantile(a,.5);
    let sigma=quantile(a.map(v=>Math.abs(v-center)).sort((x,y)=>x-y),.5)/.6744897501960817;
    if(!sigma){
      const mean=a.reduce((sum,x)=>sum+x/n,0);
      sigma=Math.sqrt(a.reduce((sum,x)=>sum+(x-mean)**2,0)/(n-1))
    }
    const h=sigma*(4/(3*n))**.2;
    if(!(h>0&&finite(h)))return null;
    const count=Math.max(100,Math.floor(n/200)),start=a[0]-3*h,end=a[n-1]+3*h;
    const step=(end-start)/(count-1),xi=i=>start+i*step;
    if(!(step>0&&finite(step)))return null;
    const f=new Float64Array(count);
    let peak=0;
    for(let i=0,first=0;i<count;i++){
      const x=xi(i);
      while(first<n&&a[first]<x-8*h)first++;
      for(let j=first;j<n&&a[j]<=x+8*h;j++){
        const z=(a[j]-x)/h;
        f[i]+=Math.exp(-.5*z*z)
      }
      if(f[i]>f[peak])peak=i
    }
    if(!f[peak])return null;
    // findgate3 reflects the one-based index of the left density crossing
    // about the mode and caps it halfway from that mode to the grid end.
    let left=peak,right=peak;
    const target=bound*f[peak];
    while(left>0&&f[left]>target)left--;
    while(right<count-1&&f[right]>target)right++;
    const index=Math.min(peak+(peak-left+1),Math.floor((peak+count-1)/2));
    // CycIF_setgate uses exp(gate) directly even though the automatic
    // estimate came from the shifted log histogram in the visualization.
    const threshold=scale==='cycif'?xi(index):inverse(xi(index),scale,dim);
    if(!finite(threshold)||!finite(rawCut({scale,threshold})))return null;
    return {threshold,peak:xi(peak),low:xi(Math.max(0,left-1)),
      high:Math.max(xi(right),quantile(a,.99)),n,bandwidth:h}
  }
  return {scales,name,transform,inverse,rawCut,displayCut,fromDisplay,call,sample,suggest}
})();
