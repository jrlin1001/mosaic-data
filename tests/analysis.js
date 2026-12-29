/* Run with node tests/analysis.js. Compare estimates with actual CSV calls. */
'use strict';
const assert=require('node:assert/strict');
const {readFileSync}=require('node:fs');
const {join}=require('node:path');
const {runInThisContext}=require('node:vm');
const load=file=>readFileSync(join(__dirname,'..',file),'utf8');
const scripts=['data','gate-math','gates','gate-mixture','gate-analysis']
  .map(k=>load('src/'+k+'.js')).join('\n');
const {GateData:G,GateMath:M,GateAnalysis:A,measurements}=runInThisContext(
  '(()=>{'+scripts+'\nreturn {GateData,GateMath,GateAnalysis,measurements}})()');
const close=(actual,expected)=>assert.ok(Math.abs(actual-expected)<1e-9*Math.max(1,Math.abs(expected)),
  actual+' vs '+expected);
const ex=G.source(measurements(load('demo/quantification.csv')));
const reference=r=>M.call(r.CD45,{threshold:1500});
const prepare=(options={})=>A.prepare(ex,{x:'CD45',y:'ECAD',reference,...options});
const base=prepare();
function check(analysis,method,threshold,expected){
  const result=analysis.estimate(method);
  assert.ok(!result.reason,method+' '+result.reason);
  close(result.threshold,threshold);
  assert.deepEqual(analysis.counts(result.threshold),expected);
  return result
}
function refused(analysis,method){
  const result=analysis.estimate(method);
  assert.ok(result.reason,method);
  assert.equal(result.threshold,undefined)
}

// Internally the quadrant order is NN, NP, PN, PP. Count zeros outside the
// ln plot. Only the two single-positive counts trade places on an X/Y swap.
const original=base.counts(1500);
assert.deepEqual(original,[3396,5397,1688,510]);
close(A.odds(original),3396*510/(5397*1688));
assert.equal(A.oddsText(original),'0.190');
const reversed=A.prepare(ex,{x:'ECAD',y:'CD45',reference:r=>+(r.ECAD>=1500)});
assert.deepEqual(reversed.counts(1500),[3396,1688,5397,510]);
assert.equal(A.odds(reversed.counts(1500)),A.odds(original));
for(const [counts,value,text] of [
  [[5,4,2,0],0,'0'],[[1,0,0,4],Infinity,'∞'],[[0,0,0,0],null,'—'],
  [[0,1,0,5],null,'—'],[[2,2,2,2],1,'1.00']
]){
  assert.equal(A.odds(counts),value);
  assert.equal(A.oddsText(counts),text)
}
const detect=check(base,'detect',1355.6619730611615,[2716,6077,1570,628]);
assert.equal(detect.mode,'exclusive');
const myeloid=A.prepare(ex,{x:'CD11B',y:'CD16',reference:r=>+(r.CD11B>=1500)});
check(myeloid,'coexpress',615.6657525007474,[6637,2385,371,1598]);
assert.equal(A.oddsText(myeloid.counts(615.6657525007474)),'11.99');

// The percentile interpolates at (n - 1) q in raw intensity. MAD is
// estimated on ln-positive values. The parent controls only the fit.
const negative=check(base,'negative',4721.672403217213,[8609,184,2176,22]);
assert.equal(negative.n,2198);
assert.equal(negative.group,1);
const other=prepare({negativeGroup:0});
const negativeX=check(other,'negative',5183.481160837647,[8705,88,2185,13]);
assert.equal(negativeX.n,8793);
assert.equal(negativeX.group,0);
const robust=check(prepare({negativeMode:'mad'}),'negative',1867.8500400842815,[4604,4189,1846,352]);
assert.equal(robust.n,2197);
const smaller=prepare({negativeMode:'mad',multiplier:2}).estimate('negative');
close(Math.log(smaller.threshold),7.091532518757876+2*1.4826*.09915257396487309);
refused(prepare({quantile:101}),'negative');
refused(prepare({negativeMode:'mad',multiplier:0}),'negative');
check(prepare({scale:'cycif'}),'negative',Math.log(negative.threshold),[8609,184,2176,22]);

const conditional=check(base,'conditional',1528.4954806731398,[3508,5285,1705,493]);
assert.equal(conditional.n,2197);
assert.deepEqual(other.estimate('conditional'),conditional);
check(base,'peak',1668.36535658716,[4029,4764,1775,423]);
const parent=ex.rows.filter(reference).map(r=>r.ECAD);
const cyc=prepare({scale:'cycif'}).estimate('conditional');
close(cyc.threshold,M.suggest(parent,'cycif',2,.05).threshold);

// The 2D mixture estimates Y across all cells. A 1D fit on that same
// marker must produce the same threshold and total number of positives.
const mixture=base.estimate('mixture');
const single=A.prepare(ex,{x:'ECAD'});
const one=single.estimate('mixture');
assert.equal(mixture.n,10976);
assert.ok(mixture.means[0]<mixture.cut&&mixture.cut<mixture.means[1]);
close(Math.log(mixture.threshold),mixture.cut);
close(one.threshold,mixture.threshold);
assert.deepEqual(base.counts(mixture.threshold),[2966,5827,1625,573]);
assert.deepEqual(single.counts(one.threshold),[4591,6400,0,0]);
const shifted=A.prepare(ex,{x:'CD45',scale:'cycif'}).estimate('mixture');
close(Math.exp(shifted.threshold),Math.exp(shifted.cut)-3);

// Refits are deterministic and must not reorder the sample or change the
// original estimates. Failed fits cannot count as stable agreements.
for(const [method,result] of [['detect',detect],['conditional',conditional],
                              ['negative',negative],['mixture',mixture]]){
  const trial=base.stability(method,result);
  assert.deepEqual(trial,base.stability(method,result));
  assert.ok(trial.repeats>0&&0<=trial.matched&&trial.matched<=trial.fitted&&trial.fitted<=trial.repeats);
  assert.deepEqual(base.estimate(method),result)
}

// Missing calls, identical values on a threshold and small parents.
const rows=Array.from({length:40},(_,i)=>({X:i<20?1:0,Y:1+i%5}));
const synthetic=(data,opts={})=>A.prepare({rows:data},{
  x:'X',y:'Y',reference:r=>r.X,...opts
});
const tied=[...rows,{X:null,Y:5},{X:1,Y:null},{X:1,Y:NaN}];
const median=check(synthetic(tied,{quantile:50}),'negative',3,[8,12,8,12]);
assert.equal(median.n,20);
check(synthetic(tied,{quantile:50,op:'>'}),'negative',3,[12,8,12,8]);
check(synthetic(tied,{quantile:82.5}),'negative',4.675,[16,4,16,4]);
const small=synthetic(tied.slice(1));
for(const method of ['negative','conditional','detect'])refused(small,method);
refused(synthetic(rows.slice(0,39)),'mixture');
refused(synthetic(rows.map(r=>({...r,Y:1}))),'negative');
refused(synthetic(rows.map((r,i)=>({...r,Y:i?1:2})),{negativeMode:'mad'}),'negative');

// A rare reference at the end of a large table must be sampled within
// its own group. Preview counts still include all 60,020 cells.
const rare=synthetic([...Array(60000).fill({X:0,Y:1}),...rows.slice(0,20)],{quantile:50});
assert.equal(check(rare,'negative',3,[60000,0,8,12]).n,20);
console.log('Passed Exemplar-001 reference gates, parent peak, mixture, stability and odds ratios.');
