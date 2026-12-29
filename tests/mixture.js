/* Run with node tests/mixture.js. No external packages are needed. */
'use strict';
const assert=require('node:assert/strict');
const {readFileSync}=require('node:fs');
const {join}=require('node:path');
const {runInThisContext}=require('node:vm');
const load=path=>readFileSync(join(__dirname,'..',path),'utf8');
const {fit}=runInThisContext('(()=>{'+load('src/gate-mixture.js')+'\nreturn GateMixture})()');

function close(x,y,tolerance=1e-8){
  assert.ok(Math.abs(x-y)<tolerance,x+' vs '+y)
}
function check(model){
  const {cut,means,sd,weights,bicGain,separation}=model;
  assert.ok(Number.isFinite(cut),model.reason);
  assert.ok(means[0]<cut&&cut<means[1]);
  assert.ok(bicGain>=10&&separation>=1.5);
  close(weights[0]+weights[1],1);
  // A weighted crossing is generally different from the midpoint.
  const density=i=>weights[i]/sd[i]*Math.exp(-.5*((cut-means[i])/sd[i])**2);
  close(density(0),density(1))
}
function reject(values){
  const result=fit(values);
  assert.ok(result.reason);
  assert.ok(!Object.hasOwn(result,'cut'))
}

let seed=777;
const uniform=()=>((seed=(Math.imul(1664525,seed)+1013904223)>>>0)+.5)/4294967296;
const normal=(n,m,s)=>Array.from({length:n},()=>m+s*Math.sqrt(-2*Math.log(uniform()))*Math.cos(2*Math.PI*uniform()));
const background=normal(3000,4,.5),signal=normal(1000,7,.8);
const mixture=Object.freeze([...background,...signal]);
const model=fit(mixture);
check(model);
close(model.weights[0],.75,.03);
close(model.means[0],4,.05);
close(model.means[1],7,.1);
close(model.sd[0],.5,.05);
close(model.sd[1],.8,.08);
assert.deepEqual(model,fit([...mixture,NaN,Infinity,null,-Infinity].reverse()));
const rescaled=fit(Float64Array.from(mixture,x=>x*100+10));
check(rescaled);
close(rescaled.cut,100*model.cut+10,.01);
reject(mixture.slice(0,39));
reject(Array(500).fill(1));
reject(Array.from({length:500},(_,i)=>i%2)); // zero within-component spread
reject(background);
reject([...background,...normal(1000,4.2,.4)]);
reject([...background,...normal(40,10,.4)]); // below the minority mass guard
check(fit([...background,...normal(250,7,.2)]));

// Original Exemplar-001 columns. Natural log removes nonpositive values
// from the model only. Count positive cells on the complete raw table.
const [header,...rows]=load('demo/quantification.csv').trim().split(/\r?\n/).map(r=>r.split(','));
const column=marker=>rows.map(r=>Number(r[header.indexOf(marker)]));
assert.equal(rows.length,10991);
for(const [marker,n,cut,positive] of [
  ['CD45',10991,6.281135,7223],['ECAD',10976,7.250834,6400],['CD16',10967,6.174395,5724]
]){
  const raw=column(marker),result=fit(raw.map(Math.log));
  check(result);
  assert.equal(result.n,n);
  close(result.cut,cut,1e-5);
  assert.equal(raw.filter(x=>x>=Math.exp(result.cut)).length,positive);
  console.log('Exemplar-001',marker,'Gaussian mixture, ln cutoff',result.cut,'positive',positive)
}
reject(column('CD11B').map(Math.log));
console.log('Passed weighted Gaussian crossings, stability, weak fits and Exemplar-001 checks.');
