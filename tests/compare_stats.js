/* Run with node tests/compare_stats.js. */
'use strict';
const assert=require('node:assert/strict');
const {readFileSync}=require('node:fs');
const {join}=require('node:path');
const {runInThisContext}=require('node:vm');
const read=(dir,name)=>readFileSync(join(__dirname,'..',dir,name),'utf8');
const code=['data','gate-math','gates','compare-stats'].map(k=>read('src',k+'.js')).join('\n');
const {measurements,GateData:G,CompareStats:C}=runInThisContext(
  '(()=>{'+code+'\nreturn {measurements,GateData,CompareStats}})()');
const close=(x,y)=>assert.ok(Math.abs(x-y)<1e-10,x+' vs '+y);
const sum=row=>row.reduce((a,b)=>a+b,0);
const table=G.source(measurements(
  'CellID,CD3,CD3p,CD8,Constant\n1,-4,false,1,7\n2,-1,true,,7\n3,,true,NA,7\n4,1,NA,2,7\n5,1000,false,NaN,7'));
const a=[1,2,3,4,4,999],b=[2,3,4,5]; // overlap, duplicate and unmatched IDs
assert.deepEqual(C.summary(table,a,'CD3'),{value:-1,n:3});
assert.deepEqual(C.summary(table,[1,2],'CD3'),{value:-2.5,n:2});
assert.deepEqual(C.summary(table,[2,3,5],'CD8'),{value:null,n:0});
assert.deepEqual(C.summary(table,[],'CD3'),{value:null,n:0});
assert.deepEqual(C.summary(table,a,'CD3p'),{value:200/3,n:3});
const derived=G.derive(table,[{marker:'CD8',threshold:2}]);
assert.deepEqual(C.summary(derived,a,'CD8p'),{value:50,n:2});
assert.deepEqual(C.compare(derived,a,b,['CD8p','CD3p','CD3','Constant']),[
  {key:'CD8p',d:.5,nA:2,nB:1,medianA:50,medianB:100},
  {key:'CD3',d:1/3,nA:3,nB:3,medianA:-1,medianB:1},
  {key:'CD3p',d:0,nA:3,nB:3,medianA:200/3,medianB:200/3},
  {key:'Constant',d:0,nA:4,nB:4,medianA:7,medianB:7}
]);
assert.equal(C.compare(table,[1],[5],['CD3'])[0].d,1);
assert.deepEqual(C.compare(table,[],b,['CD8'])[0],{key:'CD8',d:null,nA:0,nB:1,medianA:null,medianB:2});
assert.deepEqual(C.compare(table,[1,2],[2,3],['CD8','CD3']).map(r=>r.d),[.5,null]);
assert.equal(C.compare(table,[2,3],[2,3],['CD3p'])[0].d,0);
assert.equal(C.histogram(table,[],[3],'CD3',true),null);
const binary=C.histogram(derived,a,b,'CD8p',false);
assert.deepEqual(binary.series.map(row=>[...row]),[[50,50],[0,100]]);
const full=C.histogram(table,a,[4],'CD3',false),fit=C.histogram(table,a,[4],'CD3',true);
close(full.lo,-Math.log(5));
close(full.hi,Math.log(1001));
assert.ok(fit.hi<full.hi&&fit.hi>=Math.log(2));
assert.equal(fit.nA,3);
assert.equal(fit.nB,1);
for(const h of [full,fit,C.histogram(table,a,b,'Constant',true)]){
  assert.ok(h.lo<h.hi);
  for(const row of h.series)close(sum(row),100)
}
const oneSided=C.histogram(table,[2,3],[4,5],'CD8',true);
assert.equal(sum(oneSided.series[0]),0);
assert.equal(sum(oneSided.series[1]),100);

// Replicate the preview's CD45+ ECAD+ comparison using IDs from the bundled UMAP.
const sample=G.source(measurements(read('demo','quantification.csv')));
const map=measurements(read('demo','Exemplar-001-umap.csv'));
const eight=[],others=[];
for(const row of sample.rows){
  if(row.CD45>=1500&&row.ECAD>=1500){
    (map.index.get(row.CellID).Cluster==='Group 8'?eight:others).push(row.CellID)
  }
}
assert.deepEqual([eight.length,others.length],[229,281]);
const markers=['CD45','ECAD','CD11B','CD16','CD57','ELANE','SMA','FOXP3','NCAM'];
const ranked=C.compare(sample,eight,others,markers);
assert.deepEqual(ranked.map(r=>r.key),['ECAD','SMA','FOXP3','NCAM','ELANE','CD16','CD57','CD11B','CD45']);
close(ranked[0].medianA,3119.5042735042734);
close(ranked[0].medianB,1822.8969465648854);
close(ranked[0].d,.7177423114578315);
close(ranked[1].d,.4891917512315654);
close(ranked[2].d,.4412966790470714);
for(const {key,d} of ranked){
  // Independent count of both empirical CDFs at every observed marker value.
  const vals=ids=>ids.map(id=>sample.index.get(id)[key]),x=vals(eight),y=vals(others);
  const fraction=(group,v)=>group.filter(t=>t<=v).length/group.length;
  close(d,Math.max(...[...x,...y].map(v=>Math.abs(fraction(x,v)-fraction(y,v)))))
}
console.log('Passed overlapping and empty groups, missing values, binary calls, histogram normalization and Exemplar-001 KS ranking.');
