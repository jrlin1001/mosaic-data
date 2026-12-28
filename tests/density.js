/* Run with node tests/density.js. No browser or package install required. */
'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {join}=require('node:path');
const {runInThisContext}=require('node:vm');
const read=path=>fs.readFileSync(join(__dirname,'..',path),'utf8');
const {Density,GateMath}=runInThisContext(
  '(()=>{'+read('src/density.js')+'\n'+read('src/gate-math.js')+'\nreturn {Density,GateMath}})()');
const estimate=rows=>Density.estimate(rows.length,i=>rows[i][0],i=>rows[i][1]);
const near=(a,b)=>assert.ok(Math.abs(a-b)<1e-12,[a,b].join(' vs '));
const samples=[[.25,.25],...Array(10).fill([.5,.5]),...Array(60).fill([.75,.75])];
const d=estimate(samples);
near(d(.25,.25),0);
near(d(.75,.75),1);
assert.ok(0<d(.5,.5)&&d(.5,.5)<1);
assert.ok(d(.75+1/128,.75)>0&&d(.75+1/128,.75)<1);
near(d(.75+1/128,.75),d(.75,.75-1/128));
near(estimate([])(.5,.5),0);
const edges=estimate([...Array(12).fill([-1,2]),...[NaN,Infinity,null].map(x=>[x,.5])]);
near(edges(0,1),1);
near(edges(1,1),0);
near(edges(0,0),0);
near(edges(.5,.5),0);

// Canvas data is committed once. Check the rendered pixels, including
// transparency outside the marker footprints and stability under reordering.
globalThis.document={createElement(){
  return {getContext(){return {
    createImageData:(w,h)=>({data:new Uint8ClampedArray(4*w*h)}),
    putImageData:image=>{this.pixels=image.data}
  }}}
}};
const render=(points,w=256,h=256,ratio=1)=>
  Density.render(w,h,points.length,i=>points[i][0],i=>points[i][1],ratio);
const rgb=(image,x,y)=>Array.from(image.pixels.slice(4*(x+y*image.width),4*(x+y*image.width)+4));
const image=render(samples);
assert.deepEqual(image.pixels,render([...samples].reverse()).pixels);
assert.deepEqual(rgb(image,64,64),[66,107,255,255]);
const hot=rgb(image,192,192);
assert.ok(hot[0]>240&&hot[1]<160&&hot[2]<55&&hot[3]===255);
assert.deepEqual(rgb(image,195,192),[0,0,0,0]);
assert.ok(render([[NaN,.1],[.3,Infinity]]).pixels.every(v=>v===0));
const scaled=render(samples,320,180,1.5);
assert.deepEqual([scaled.width,scaled.height],[480,270]);
assert.deepEqual(rgb(scaled,120,67),[66,107,255,255]);

// The same transformed CD45/ECAD cells must have the same local density
// when the two markers swap axes. Check both linear and natural-log views.
const csv=read('demo/quantification.csv').trim().split(/\r?\n/).map(line=>line.split(','));
const header=csv.shift();
for(const scale of ['raw','log1p','ln']){
  function axis(marker){
    const col=header.indexOf(marker),values=csv.map(r=>GateMath.transform(+r[col],scale));
    const valid=values.filter(Number.isFinite);
    let lo=Math.min(...valid),hi=Math.max(...valid);
    const fit=scale==='log1p'&&GateMath.fitRange(values,lo,hi);
    if(fit)({lo,hi}=fit);
    return values.map(v=>(v-lo)/(hi-lo))
  }
  const x=axis('CD45'),y=axis('ECAD');
  const rows=x.map((u,i)=>[u,1-y[i]]).filter(pair=>pair.every(Number.isFinite));
  assert.equal(rows.length,scale==='ln'?10976:10991);
  const xy=estimate(rows),yx=estimate(rows.map(([u,v])=>[1-v,1-u]));
  const levels=new Set();
  for(const [u,v] of rows){
    const value=xy(u,v);
    near(value,yx(1-v,1-u));
    assert.ok(value>=0&&value<=1);
    levels.add(Math.min(9,Math.floor(10*value)))
  }
  assert.equal(levels.size,10);
  console.log('Exemplar-001',scale,rows.length,'points, all ten density bands')
}
console.log('Passed density, Jet colors, overlap, scaling, edges and missing data checks.');
