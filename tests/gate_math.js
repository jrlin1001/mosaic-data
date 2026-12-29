/* Run with node tests/gate_math.js. Only the built-in Node modules are needed. */
'use strict';
const assert=require('node:assert/strict');
const {readFileSync}=require('node:fs');
const {join}=require('node:path');
const {runInThisContext}=require('node:vm');
const load=path=>readFileSync(join(__dirname,'..',path),'utf8');
const scripts=['data.js','gate-math.js','gates.js'].map(k=>load('src/'+k)).join('\n');
const {GateData:G,GateMath:M,measurements,csvRows}=runInThisContext(
  '(()=>{'+scripts+'\nreturn {GateData,GateMath,measurements,csvRows}})()');
const parse=csv=>G.source(measurements(csv));
const close=(x,y)=>assert.ok(Math.abs(x-y)<1e-11*Math.max(1,Math.abs(y)),[x,y].join(' vs '));
for(const v of [-1500,-1,0,.01,1,1500]){
  const u=M.transform(v,'log1p');
  close(u,Math.sign(v)*Math.log(1+Math.abs(v)));
  close(M.inverse(u,'log1p'),v);
  close(M.fromDisplay(u,'log1p'),v)
}
close(M.transform(Math.E-1,'log1p'),1);
close(M.transform(Math.E,'ln'),1);
assert.equal(M.displayScale('log10'),'ln');
for(const threshold of [.5,.75,1,1200,1500,2000,3906.315]){
  const label=M.logCut({threshold});
  assert.equal(label,Math.log(threshold));
  const restored=M.fromLogCut(label);
  assert.equal(restored,threshold);
  assert.equal(M.call(threshold,{threshold:restored}),1);
  assert.equal(M.call(threshold,{threshold:restored,op:'>'}),0)
}
for(const threshold of [-2,-.5,0]){
  const units=M.cutoffUnits('ln',threshold);
  assert.equal(units,'log1p');
  assert.equal(M.fromLogCut(M.logCut({threshold}),units),threshold)
}
assert.equal(M.logCut({threshold:5,scale:'cycif'}),5);
for(const v of [NaN,Infinity,-Infinity,1500,-1000])assert.ok(Number.isNaN(M.fromLogCut(v)));
close(M.transform(Math.E,'log10'),1);
assert.ok(Number.isNaN(M.transform(-1,'log10')));
const span=Math.log(1501);
for(const {label,f} of M.ticks(-span,span,'log1p',7)){
  const x=Number(label);
  close(f,(Math.sign(x)*Math.log1p(Math.abs(x))+span)/(2*span))
}
// Log-axis fitting may compress a sparse tail. Keep the input and full range intact.
const sparse=[0,...Array.from({length:400},(_,i)=>3+i/400),4,NaN];
const before=sparse.slice();
const fit=M.fitRange(sparse,0,4);
assert.equal(fit.count,1);
assert.ok(fit.lo>0&&fit.lo<3&&fit.hi===4);
assert.deepEqual(sparse,before);
assert.equal(M.fitRange([0,1,2,3,4],0,4),null);
assert.equal(M.fitRange([5,5],5,5),null);
const values=(t,k)=>t.rows.map(r=>G.status(t,k,r));
const single={marker:'CD3',threshold:1};
const other={marker:'CD8',threshold:2};
const pair={pair:['CD3','CD8']};
const t=parse('CellID,CD3,CD8,X,Y,Area\n1,1,2,0,1,123\n2,0,4,1,1,2\n3,,1,3,4,6\n4,8,0,2,2,2\n5,2,5,0,0,1\n6,0,,4,4,4');
const rules=[pair,other,single];
const derived=G.derive(t,rules);
assert.deepEqual(derived.defs,rules);
assert.deepEqual(derived.cols,[...t.cols,'CD3pCD8p','CD8p','CD3p']);
const twoSingles=G.derive(t,[other,single]);
assert.deepEqual(twoSingles.cols,[...t.cols,'CD8p','CD3p']);
assert.deepEqual(parse(csvRows(twoSingles,[1,3])).cols,twoSingles.cols);
assert.deepEqual(values(derived,'CD3p'),[1,0,null,1,1,0]);
assert.deepEqual(values(derived,'CD8p'),[1,1,0,0,1,null]);
assert.deepEqual(values(derived,'CD3pCD8p'),[1,0,null,0,1,null]);
assert.equal(M.name(pair),'CD3pCD8p');
assert.deepEqual(derived.gateCounts.CD3pCD8p,{positive:2,negative:2,missing:2});
assert.deepEqual(G.select(derived,'CD3pCD8p'),[1,5]);
assert.deepEqual(G.select(derived,'CD3pCD8p=0'),[2,4]);
assert.ok(!t.cols.includes('CD3p')&&!Object.hasOwn(t.rows[0],'CD3p'));
const channels=['CD3','CD8'].map(name=>({name,on:true}));
assert.ok(G.linked(derived,channels).cols.includes('CD3pCD8p'));
channels[1].on=false;
assert.deepEqual(G.linked(derived,channels).cols,['CD3','CD3p']);
assert.deepEqual(G.compatible(t,rules),rules);
assert.deepEqual(G.compatible(t,[pair,other]),[other]);
assert.deepEqual(G.compatible(t,[{...single,replace:true}]),[single]);
assert.throws(()=>G.derive(t,[pair,single]));
assert.throws(()=>G.derive(t,[{pair:['CD3','CD3']},single]));
assert.throws(()=>G.derive(t,[single,single]));
assert.throws(()=>G.derive(t,[single,other,pair,pair]));
for(const bad of [{op:'<'},{threshold:NaN},{threshold:null},{scale:'log'},{scale:'cycif',op:'>='},
                  {scale:'cycif',threshold:900},{scale:'cycif',threshold:-900},{replace:'yes'}]){
  assert.throws(()=>G.derive(t,[{...single,...bad}]))
}

// CycIF_setgate's > exp(gate) must agree exactly with table, graph and export.
// Offsets shift only the visualization or the automatic density estimate.
const strict={marker:'CD3',scale:'cycif',threshold:0};
for(const d of [strict,{...single,op:'>'}]){
  const a=G.derive(t,[d,other,pair]);
  assert.deepEqual(values(a,'CD3p'),[0,0,null,1,1,0]);
  assert.deepEqual(values(a,'CD3p'),t.rows.map(r=>M.call(r.CD3,d)));
  assert.deepEqual(G.select(a,'CD3pCD8p'),[5])
}
for(const dim of [1,2]){
  for(const scale of ['raw','ln','log10','asinh','cycif']){
    const v=123.45;
    const rule={marker:'CD3',scale,threshold:scale==='cycif'?Math.log(v):v};
    const x=M.transform(v,scale,dim);
    close(M.inverse(x,scale,dim),v);
    close(M.rawCut(rule),v);
    close(M.displayCut(rule,dim),x);
    close(M.fromDisplay(x,scale,dim),rule.threshold);
    if(scale==='cycif')close(x,Math.log(v+(dim===2?5:3)))
  }
}
for(const scale of ['raw','ln','log10','asinh']){
  assert.deepEqual(values(G.derive(t,[{...single,scale}]),'CD3p'),values(derived,'CD3p'))
}
const legacyRules=[{...single,scale:'log10'},other,pair];
const legacy=G.derive(t,legacyRules);
assert.deepEqual(legacy.defs,legacyRules);
assert.deepEqual(legacy.gateCounts,derived.gateCounts);
assert.ok(Number.isNaN(M.transform(0,'ln')));
assert.equal(M.call(null,single),null);
assert.equal(M.call(NaN,single),null);
assert.equal(M.call(0,{...single,threshold:0}),1);

// Reload output with only the cells CSV, then explicitly recalculate each call.
const out=csvRows(derived,derived.index.keys());
const old=parse(out);
assert.deepEqual(old.binary.get('CD3pCD8p').pair,pair.pair);
assert.deepEqual(old.gateCounts,derived.gateCounts);
assert.throws(()=>G.derive(old,[single]));
assert.throws(()=>G.derive(old,[pair]));
const replaced=G.derive(old,[{...pair,replace:true},{...strict,replace:true}]);
assert.deepEqual(replaced.cols,old.cols);
assert.deepEqual(G.select(replaced,'CD3pCD8p'),[5]);
assert.deepEqual(G.select(old,'CD3pCD8p'),[1,5]);
assert.deepEqual(G.compatible(old,replaced.defs),[]);
assert.deepEqual(parse(csvRows(replaced,replaced.index.keys())).gateCounts,replaced.gateCounts);
const imported=parse('CellID,pERK,pERKp,CD8,CD8p\n1,1,true,4,1\n2,8,FALSE,4,1\n3,0,,0,0');
const joined=G.derive(imported,[{pair:['pERK','CD8']}]);
assert.deepEqual(values(joined,'pERKpCD8p'),[1,0,null]);
assert.deepEqual(parse(csvRows(joined,joined.index.keys())).gateCounts,joined.gateCounts);
const mixed=parse('CD3,CellID,CD3p,CD8\n7,1,false,5\n0,2,true,5');
const updated=G.derive(mixed,[other,{...single,replace:true}]);
assert.equal(csvRows(updated,[2]),'"CD3","CellID","CD3p","CD8","CD8p"\r\n"0","2","0","5","1"');
assert.equal(updated.cols[0],'CellID');
assert.deepEqual(updated.cols,[...mixed.cols,'CD8p']);
assert.deepEqual(values(updated,'CD3p'),[1,0]);
assert.deepEqual(G.compatible(mixed,rules),[pair,other]);
assert.deepEqual(G.select(G.derive(mixed,[pair,other]),'CD3pCD8p'),[2]);
const blanks=parse('CellID,CD3,CD3p\n1,0,\n2,5,');
assert.deepEqual(values(G.derive(blanks,[{...single,replace:true}]),'CD3p'),[0,1]);
for(const input of ['CD3p\n1,3,42','cd_3p\n1,3,1','CD3p,CD_3p\n1,3,1,1']){
  const supplied=parse('CellID,CD3,'+input);
  assert.throws(()=>G.derive(supplied,[{...single,replace:true}]))
}
assert.throws(()=>G.derive(parse('CellID,CD3,CD8,CD3pCD8\n1,2,3,4'),rules));
const alias=parse('CellID,CD3,cd_3p,CD8\n1,3,1,3');
assert.ok(!G.canPair(alias,pair.pair));
assert.throws(()=>G.derive(alias,[pair,other]));

// Only suggestion sampling may exclude rows. All table calls remain present.
assert.deepEqual(M.sample(t,'CD3',true),[1,2]);
assert.deepEqual(M.sample(derived,'CD3',true),[1,2]);
assert.deepEqual(M.sample(t,'CD3'),[1,0,8,2,0]);
assert.deepEqual(M.sample(parse('CellID,A,B\n1,-1,-1\n2,-2,3\n3,0,1\n4,1,0'),'A',true),[-1]);
assert.equal(M.suggest([1,1,1]),null);
assert.equal(M.suggest([null,NaN]),null);
const big={rows:Array.from({length:80000},(_,i)=>({CD3:i}))};
const s=M.sample(big,'CD3');
assert.equal(s.length,50000);
assert.equal(new Set(s).size,50000);
assert.deepEqual(s,M.sample(big,'CD3'));

// Real full-cell Exemplar measurements and a fixed threshold shared by both views.
const ex=parse(load('demo/quantification.csv'));
const exDefs=[{marker:'CD45',threshold:1500},{marker:'ECAD',threshold:1500},{pair:['CD45','ECAD']}];
const both=G.derive(ex,exDefs);
assert.equal(both.rows.length,10991);
assert.equal(both.gateCounts.CD45p.positive,2198);
assert.equal(both.gateCounts.ECADp.positive,5907);
assert.equal(both.gateCounts.CD45pECADp.positive,510);
const counts=[0,0,0,0];
for(const r of both.rows)counts[2*r.CD45p+r.ECADp]++;
assert.deepEqual(counts,[3396,5397,1688,510]);
for(const dim of [1,2]){
  const x=M.sample(ex,'CD45',true);
  // Compare the estimation coordinates too, since normalized point positions
  // alone cannot distinguish natural logarithms from base-ten logarithms.
  const auto=M.suggest(x,'log1p',dim);
  const reference=M.suggest(x.map(v=>Math.log(1+v)));
  close(auto.peak,reference.peak);
  close(auto.bandwidth,reference.bandwidth);
  close(auto.threshold,Math.expm1(reference.threshold));
  const a=M.suggest(x,'cycif',dim);
  assert.ok(a.low<a.peak&&a.peak<a.threshold&&a.high>=a.peak);
  assert.ok(a.n>1000&&a.n<=10991);
  close(a.threshold,M.suggest(x.map(v=>Math.log(v+(dim===1?3:5)))).threshold);
  assert.ok(a.threshold>=M.suggest(x,'cycif',dim,.2).threshold);
  console.log('Exemplar-001 CD45, CycIF',dim+'D, suggestion',a.threshold,'on',a.n,'cells')
}
console.log('Passed single, paired, CycIF, missing, replacement, CSV round-trip and Exemplar checks.');

// Relationship Auto keeps X fixed and scores all valid Y splits, including
// zeros off the ln axes. Verify both directions against the original CSV.
function autoPair(data,x,y,options={}){
  return M.suggestPair(data,{x,y,reference:r=>+(r[x]>=1500),...options})
}
for(const [x,y,mode,raw,pos,neg,yes,no] of [
  ['CD45','ECAD','exclusive',1355.6619730611615,2198,8793,628,6077],
  ['CD11B','CD16','coexpress',615.6657525007474,1969,9022,1598,2385]
]){
  const a=autoPair(ex,x,y);
  assert.equal(a.mode,mode);
  assert.deepEqual([a.positive,a.negative,a.yes,a.no,a.n],[pos,neg,yes,no,10991]);
  close(a.threshold,raw);
  close(a.delta,yes/pos-no/neg);
  assert.deepEqual(autoPair({...ex,rows:ex.rows.slice().reverse()},x,y,{mode}),a);
  const cyc=autoPair(ex,x,y,{mode,scale:'cycif'});
  close(cyc.threshold,Math.log(raw));
  const rule={marker:y,threshold:cyc.threshold,scale:'cycif'};
  assert.equal(ex.rows.filter(r=>r[x]>=1500&&M.call(r[y],rule)).length,yes);
  assert.equal(ex.rows.filter(r=>r[x]<1500&&M.call(r[y],rule)).length,no)
}
assert.match(autoPair(ex,'CD45','CD16').reason,/Weak/);
assert.match(autoPair(ex,'CD45','ECAD',{mode:'coexpress'}).reason,/unsupported/);
const groups=Array.from({length:80},(_,i)=>({A:i%2+1,B:i%2?9:0}));
const small={rows:groups,cols:['A','B'],numeric:['A','B']};
const compare=(data,options={})=>autoPair(data,'A','B',{reference:r=>M.call(r.A,{threshold:2}),...options});
const separation=compare(small);
assert.equal(separation.delta,1);
assert.ok(separation.threshold>0&&separation.threshold<9);
assert.equal(compare(small,{reference:r=>M.call(r.A,{threshold:2,op:'>'})}).positive,0);
assert.equal(compare(small,{removeZero:true}).negative,0);
assert.equal(compare(small,{reference:r=>+(r.A===1)}).mode,'exclusive');
assert.deepEqual(compare({rows:[...groups,{A:null,B:0},{A:1,B:NaN},{A:1,B:null}]}),separation);
assert.match(compare({rows:groups.slice(0,39)}).reason,/at least 20/);
assert.match(compare({rows:groups.map(r=>({...r,B:3}))}).reason,/Weak/);
assert.match(compare({rows:groups.map((r,i)=>({...r,B:i%4<2?1:2}))}).reason,/Weak/);
const paired=M.sample(big,'CD3',false,r=>r.CD3%2);
assert.deepEqual(paired,s.map(value=>({value,group:value%2})));
console.log('Passed paired sampling, group support, ties, weak evidence and Exemplar-001 relationship cutoffs.');
