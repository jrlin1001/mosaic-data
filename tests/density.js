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
// Inspect the vector paths in story coordinates without requiring a browser.
globalThis.Path2D=class {
  paths=[];
  moveTo(x,y){this.paths.push({points:[[x,y]],closed:false})}
  lineTo(x,y){this.paths.at(-1).points.push([x,y])}
  quadraticCurveTo(x,y,u,v){this.lineTo(x,y);this.lineTo(u,v)}
  closePath(){this.paths.at(-1).closed=true}
};
const field=(values,w,h,levels=[.5])=>Density.contours(values,w,h,w*10,h*20,levels).paths;
for(const empty of [[0,0,0,0],[3,3,3,3],[1,NaN,0,0],[1,Infinity,0,0]]){
  assert.deepEqual(field(empty,2,2),[])
}
// An anisotropic ramp crosses each requested level once. Relative density
// positions must stay fixed when scaling the signal or adding detail.
assert.equal(Density.contours([0,1,0,1],2,2,20,40).paths.length,10);
assert.deepEqual(Density.contourLevels(5),[.12,.27,.46,.68,.88]);
for(const n of [5,10,15,20]){
  const levels=Density.contourLevels(n);
  assert.equal(levels.length,n);
  assert.ok(levels.every((f,i)=>f>0&&f<1&&(!i||f>levels[i-1])));
  assert.ok(Density.contourLevels(5).every(f=>levels.includes(f)));
  const ramp=field([0,9,0,9],2,2,levels);
  assert.equal(ramp.length,n);
  for(const [i,f] of levels.entries()){
    const {points,closed}=ramp[i];
    assert.equal(closed,false);
    assert.deepEqual(points.map(p=>p[1]),[10,30]);
    for(const [x] of points)near(x,5+10*f)
  }
}
const island=field([0,0,0,0,1,0,0,0,0],3,3);
assert.equal(island.length,1);
assert.ok(island[0].closed);
assert.deepEqual(island[0].points[0],island[0].points.at(-1));
for(const [x,y] of island[0].points)assert.ok(x>=10&&x<=20&&y>=20&&y<=40);
// Resolve ambiguous saddles without crossing strokes. The top edge's
// second endpoint switches sides as the bilinear saddle crosses the level.
const branch=v=>field(v,2,2).map(p=>p.points[1][0]);
assert.deepEqual(branch([1,0,0,1]),[5,10]);
assert.deepEqual(branch([0,1,1,0]),[15,10]);
assert.equal(branch([1,.1,.1,1])[0],15);
assert.equal(branch([1,0,0,.9])[0],5);
const plateau=field([0,.5,1,0,.5,1,0,.5,1],3,3);
assert.equal(plateau.length,1);
for(const [x] of plateau[0].points)near(x,15);
const widths=[];
const ctx={globalAlpha:.7,save(){},restore(){},stroke(path){
  assert.equal(path,island);widths.push(this.lineWidth)
}};
Density.stroke(ctx,island,1);
Density.stroke(ctx,island,4);
assert.equal(ctx.globalAlpha,.7);
assert.ok(widths[0]>widths[1]);
for(const i of [0,1])near(widths[i],widths[i+2]*4);
console.log('Passed Jet scatter density and spatial contour checks.');
