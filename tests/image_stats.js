/* Run with node tests/image_stats.js. */
'use strict';
const assert=require('node:assert/strict');
const {readFileSync}=require('node:fs');
const {join}=require('node:path');
const {runInThisContext}=require('node:vm');
const code=readFileSync(join(__dirname,'../src/image-stats.js'),'utf8');
const {summarize,tiles,tissue,pearson,robustScores}=runInThisContext('(()=>{'+code+'\nreturn ImageStats})()');
const close=(a,b)=>assert.ok(Number.isFinite(a)&&Math.abs(a-b)<1e-9,a+' ≈ '+b);

// Include both endpoints and all bin boundaries at the two native bit depths.
for(const bits of [8,16]){
  const levels=2**bits,values=Float64Array.from({length:levels},(_,i)=>levels-1-i);
  const s=summarize(values,bits,null,16);
  assert.equal(s.total,levels);
  assert.equal(s.n,levels);
  assert.equal(s.missing,0);
  assert.equal(s.min,0);
  assert.equal(s.max,levels-1);
  assert.equal(s.zero,1);
  assert.equal(s.ceiling,1);
  assert.deepEqual(s.hist,Array(64).fill(levels/64));
  close(s.mean,(levels-1)/2);
  close(s.sd,Math.sqrt((levels**2-1)/12));
  for(const p of ['01','05','50','95','99'])close(s['p'+p],(levels-1)*Number(p)/100);
  assert.equal(values[0],levels-1);
}

// Only three edges survive in this ROI: 0–0, 0–20, 40–45.
const grid=Float64Array.of(0,0,NaN,40,20,255,1,45);
const roi=Uint8Array.of(1,1,1,1,1,0,0,1);
const area=summarize(grid,8,roi,4);
assert.equal(area.total,6);
assert.equal(area.n,5);
assert.equal(area.missing,1);
assert.equal(area.zero,2);
assert.equal(area.ceiling,0);
assert.equal(area.hist[0],2);
assert.equal(area.hist[11],1);
assert.equal(area.p01,0);
assert.equal(area.p50,20);
close(area.p95,44);
assert.equal(area.edgePairs,3);
close(area.meanGradient,25/3);
assert.equal(summarize([10,10,100,100],8,null,2).meanGradient,45);
const single=summarize([65535],16,null,1);
assert.equal(single.sd,0);
assert.equal(single.ceiling,1);
assert.equal(single.meanGradient,null);
assert.equal(single.p05,65535);
for(const s of [summarize([],8),summarize([NaN,Infinity],8),summarize(grid,8,new Uint8Array(8),4)]){
  assert.equal(s.n,0);
  assert.equal(s.missing,s.total);
  for(const k of ['min','max','mean','sd','p01','p05','p50','p95','p99','meanGradient'])
    assert.equal(s[k],null);
  assert.deepEqual(s.hist,Array(64).fill(0));
}

// Tile boundaries never contribute edges, even on an uneven grid. No pixels
// should vanish when width or height is not divisible by the tile count.
const split=tiles([0,0,90,90,90,10,20,50,50,50,20,30,50,50,50],8,null,5,2);
assert.equal(split.cols,2);
assert.equal(split.rows,2);
assert.deepEqual(split.cells.map(c=>c.n),[2,3,4,6]);
assert.deepEqual(split.cells.map(c=>c.median),[0,90,20,50]);
assert.deepEqual(split.cells.map(c=>c.meanGradient),[0,0,10,0]);
close(split.cells[2].range,19.4);
assert.equal(split.cells[0].zero,2);
const tiny=tiles(grid,8,roi,4);
assert.equal(tiny.cols,4);
assert.equal(tiny.rows,2);
assert.equal(tiny.cells[2].total,1);
assert.equal(tiny.cells[2].n,0);
assert.equal(tiny.cells[2].range,null);
assert.equal(tiny.cells[5].total,0);
assert.equal(tiny.cells[5].median,null);
assert.equal(tiny.cells[5].ceiling,0);
assert.equal(tiny.cells[7].median,45);
assert.equal(tiny.cells[7].meanGradient,null);
assert.deepEqual(tiles([],16,null,1),{cols:0,rows:0,cells:[]});
assert.throws(()=>tiles(grid,8,roi,4,0),RangeError);
const high=Float64Array.of(65535,40002,40001,NaN,65532,65535,0,2);
const before=high.slice(),s=summarize(high,16,roi,4);
assert.deepEqual(tiles(high,16,roi,4,1).cells,[{n:s.n,total:s.total,median:s.p50,
  range:s.p99-s.p01,meanGradient:s.meanGradient,zero:s.zero,ceiling:s.ceiling}]);
assert.deepEqual(high,before);

// Otsu uses native values, not rounded 64-bin display intensities. Invalid
// values do not affect the threshold or enter the resulting mask.
const fg=tissue([0,1,1,2,150,180,255,NaN,Infinity,-1],8);
assert.equal(fg.threshold,2);
assert.deepEqual(fg.mask,Uint8Array.of(0,0,0,0,1,1,1,0,0,0));
assert.deepEqual(tissue([61000,61001,61100,61101],16),
  {threshold:61001,mask:Uint8Array.of(0,0,1,1)});
assert.equal(tissue([0,1,2],8).threshold,0); // tied optima favour lowest
for(const values of [[],[NaN,Infinity,-1],[0,0,0],[500,500,NaN]]){
  assert.deepEqual(tissue(values,16),{threshold:null,mask:new Uint8Array(values.length)});
}

assert.deepEqual(robustScores([2,3,4,8,null]),Array(5).fill(null));
assert.deepEqual(robustScores([1,1,1,1,200]),Array(5).fill(null));
const scores=robustScores([10,11,12,13,50,null]);
close(scores[4],.67448975*38);
assert.equal(scores[5],null);

// Omit non-overlaps pairwise. A flat channel has undefined correlation.
const x=Float64Array.of(0,10,5,NaN,8,4),y=Float64Array.of(10,0,5,90,NaN,4);
const mask=Uint8Array.of(1,1,1,1,1,0);
assert.deepEqual(pearson(x,y,mask),{r:-1,n:3});
assert.deepEqual(pearson(y,x,mask),{r:-1,n:3});
assert.deepEqual(pearson(x,x),{r:1,n:5});
assert.deepEqual(pearson([1,1],[2,3]),{r:null,n:2});
assert.deepEqual(pearson([1,2],[NaN,2]),{r:null,n:1});
assert.deepEqual(pearson([1,NaN],[NaN,2]),{r:null,n:0});
close(pearson([1,2,3],[4,5,4]).r,0);
close(pearson([65533,65534,65535],[65533,65535,65534]).r,.5);
assert.throws(()=>pearson([1,2],[1]),RangeError);
assert.throws(()=>summarize([1,2],8,[1]),RangeError);
assert.throws(()=>summarize([1,2],8,null,3),RangeError);
assert.throws(()=>summarize([256],8),RangeError);
console.log('Image QC statistics, local tiles, Otsu masks and pairwise correlations passed.');
