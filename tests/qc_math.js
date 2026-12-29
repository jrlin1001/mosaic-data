'use strict';
const assert=require('node:assert/strict');
const {readFileSync}=require('node:fs');
const {join}=require('node:path');
const {runInThisContext}=require('node:vm');
const read=path=>readFileSync(join(__dirname,'..',path),'utf8');
const code=['data','qc-math'].map(k=>read('src/'+k+'.js')).join('\n');
const {measurements,QcMath:Q}=runInThisContext('(()=>{'+code+'\nreturn {measurements,QcMath}})()');
const close=(x,y)=>assert.ok(Math.abs(x-y)<1e-10,x+' ≈ '+y);
const example=measurements(read('demo/quantification.csv'));
const unchanged=JSON.stringify(example.rows);
const config=Q.defaults(example);
assert.deepEqual(Q.columns(example).dna,['DNA_6','DNA_7','DNA_8']);
assert.equal(config.dna.column,'DNA_6');
assert.equal(config.area.column,'Area');
assert.equal(config.cycle.reference,'DNA_6');
assert.deepEqual(config.cycle.targets,['DNA_7','DNA_8']);
const initial=Q.evaluate(example,config);
assert.equal(initial.active,false);
assert.equal(initial.pass.size,10991);
assert.equal(initial.flagged.size,0);
assert.equal(initial.status.get(2601),'pass');

// All four cycle 7 channels are zero for the 24 cells along the left edge.
// Fifteen also have zeros in cycle 8. IDs are stable across display sampling.
const zero7=[2601,2930,3067,3130,3207,3324,3403,4496,4518,4779,5331,5452,
  5604,5702,5805,5940,6073,6223,6355,6361,6469,6572,6717,7745];
const zero8=[2601,2930,3067,3207,3324,4518,5331,5604,5702,5805,5940,6073,6223,6361,6717];
for(const id of zero7){
  const row=example.index.get(id);
  assert.ok(row.X_centroid>14&&row.X_centroid<37);
  for(const k of ['DNA_7','CD11B','SMA','CD16'])assert.equal(row[k],0);
  if(zero8.includes(id))for(const k of ['DNA_8','ECAD','FOXP3','NCAM'])assert.equal(row[k],0)
}
const cycle=Q.distribution(example,'cycle',config.cycle);
assert.equal(cycle.missing,24);
assert.equal(cycle.values.length,2*10991-24-15);
assert.ok(cycle.values.every(Number.isFinite));
close(cycle.centers.get('DNA_7'),.566868445686648);
close(cycle.centers.get('DNA_8'),.3604036278315377);
assert.equal(cycle.hi,.1696);
assert.equal(cycle.lo,-cycle.hi);
config.cycle.enabled=true;
const byCycle=Q.evaluate(example,config);
assert.deepEqual([...byCycle.missing.cycle],zero7);
assert.deepEqual([...byCycle.review],zero8);
assert.deepEqual([byCycle.pass.size,byCycle.fail.size,byCycle.flagged.size],[10795,181,196]);
assert.equal(byCycle.counts.cycle,196);
assert.match(byCycle.reasons.get(3130),/DNA_7 zero.*DNA_6\/DNA_8 high/);
assert.match(byCycle.reasons.get(2601),/DNA_7 zero.*DNA_8 zero/);
for(const [targets,expected] of [[['DNA_7'],zero7],[['DNA_8'],zero8],[['DNA_7','DNA_8'],zero7]]){
  const c={...config.cycle,targets,lo:-10,hi:10};
  const result=Q.evaluate(example,{cycle:c});
  assert.deepEqual([...result.review],expected);
  assert.equal(result.fail.size,0);
  assert.equal(result.pass.size,10991-expected.length)
}
config.area.enabled=config.dna.enabled=true;
const combined=Q.evaluate(example,config);
assert.deepEqual(combined.counts,{area:1,dna:1,cycle:196,roi:0});
assert.equal(combined.pass.size,10793);
assert.equal(combined.flagged.size,combined.fail.size+combined.review.size);
assert.equal(JSON.stringify(example.rows),unchanged);

// Annotations, include union, exclusions and missing coordinates. Overlapping
// include areas share one cell and the excluded region overrides both.
const t=measurements('Label,X,Y,Cell_Area,DAPI_10,DAPI_2,Other\n'+
  '7,1,1,30,50,100,6\n4,2,3,40,100,200,3\n9,4,4,10,500,1000,0\n'+
  '3,4,2,8,100,NA,4\n5,1,1,45,120,0,2\n2,,0,35,,-10,2');
t.binary=new Map([['DAPI_2p',{}]]);
t.numeric.push('DAPI_2p');
const modes=Q.columns(t);
assert.deepEqual(modes.area,['Cell_Area']);
assert.deepEqual(modes.dna,['DAPI_2','DAPI_10']);
assert.deepEqual(modes.numeric,['Cell_Area','DAPI_10','DAPI_2','Other']);
const roi=[
  {ids:[3,9],qcRole:'include',name:'A',checked:false},
  {ids:[9,4],qcRole:'include',name:'B'},
  {ids:[9,5],qcRole:'exclude',name:'Fold'},
  {ids:[3,4],qcRole:'annotation',name:'Display only'},
  {ids:[4],qcRole:'exclude',name:'Line',type:'line'}
];
const geo=Q.evaluate(t,Q.defaults(t),roi);
assert.equal(geo.enabled.roi,true);
assert.deepEqual([...geo.pass],[4,3]);
assert.deepEqual([...geo.fail],[7,9,5]);
assert.deepEqual([...geo.review],[2]);
assert.equal(geo.counts.roi,4);
assert.match(geo.reasons.get(9),/Fold/);
assert.match(geo.reasons.get(7),/Outside/);
assert.equal(Q.evaluate(t,{roi:{enabled:false}},roi).pass.size,6);
assert.equal(Q.evaluate(t,{},roi.slice(3)).active,false);
assert.equal(Q.evaluate({...t,xy:false},{},roi).active,false);

// Raw area and ln(DNA) bounds include both endpoints. Invalid readings need
// review before taking logs. Hard failures still preserve the missing reason.
const area={enabled:true,column:'Cell_Area',lo:30,hi:40};
const dna={enabled:true,column:'DAPI_2',lo:Math.log(100),hi:Math.log(200)};
const result=Q.evaluate(t,{area,dna});
assert.deepEqual([...result.pass],[7,4]);
assert.deepEqual([...result.fail],[9,3,5]);
assert.deepEqual([...result.review],[2]);
assert.deepEqual([...result.missing.dna],[3,5,2]);
assert.deepEqual([...result.flags.dna],[9,3,5,2]);
assert.match(result.reasons.get(3),/Cell_Area low.*DAPI_2 missing/);
assert.match(result.reasons.get(5),/DAPI_2 zero/);
assert.match(result.reasons.get(2),/DAPI_2 negative/);
assert.equal(result.status.get(2),'review');
assert.equal(result.status.get(5),'fail');
assert.equal(result.status.get(7),'pass');
assert.deepEqual([...Q.distribution(t,'area',area).values],[8,10,30,35,40,45]);
assert.deepEqual([...Q.distribution(t,'dna',dna).values],[100,200,1000].map(Math.log));
assert.equal(Q.distribution(t,'dna',dna).missing,3);
assert.throws(()=>Q.evaluate(t,{area:{...area,lo:45}}));
assert.throws(()=>Q.evaluate(t,{dna:{...dna,hi:NaN}}));

// Reference and targets are user-selectable. Equal relative exposure at
// different absolute intensities should produce centered ratios near zero.
const same={enabled:true,reference:'DAPI_2',targets:['DAPI_10','DAPI_10','DAPI_2','absent'],lo:0,hi:0};
const normalized=Q.distribution(t,'cycle',same);
assert.equal(normalized.values.length,3);
for(const x of normalized.values)close(x,0);
close(normalized.centers.get('DAPI_10'),Math.log(2));
assert.deepEqual([...Q.evaluate(t,{cycle:same}).pass],[7,4,9]);
const custom={...same,reference:'Other',targets:['Cell_Area']};
assert.equal(Q.distribution(t,'cycle',custom).missing,1);
assert.deepEqual([...Q.evaluate(t,{cycle:custom}).review],[9]);
for(const targets of [[],['absent'],['DAPI_2']]){
  const r=Q.evaluate(t,{cycle:{...same,targets}});
  assert.equal(r.pass.size,6);
  assert.equal(r.active,false)
}
const extreme=measurements('ID,DNA1,DNA2\n1,1e-300,1e300\n2,1e300,1e-300');
const extremes=Q.distribution(extreme,'cycle',Q.defaults(extreme).cycle);
assert.ok(extremes.values.every(Number.isFinite));
assert.equal(extremes.missing,0);
const sparse=measurements('ID,DNA1,DNA2\n4,100,0\n8,0,NA\n2,34,0');
const sparseRule={...Q.defaults(sparse).cycle,enabled:true};
assert.deepEqual([...Q.evaluate(sparse,{cycle:sparseRule}).review],[4,8,2]);
assert.equal(Q.distribution(sparse,'cycle',sparseRule).values.length,0);
const none=measurements(null);
assert.equal(Q.evaluate(none,Q.defaults(none)).active,false);
console.log('Passed QC bounds, missing values, cycle centering, ROI exclusion and all 24 Exemplar-001 edge cells.');
