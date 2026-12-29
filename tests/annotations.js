/* Run with node tests/annotations.js. */
'use strict';
const assert=require('node:assert/strict');
const {readFileSync}=require('node:fs');
const {join}=require('node:path');
const {runInThisContext}=require('node:vm');
const read=(dir,name)=>readFileSync(join(__dirname,'..',dir,name),'utf8');
const code=['data','gate-math','gates','annotations'].map(k=>read('src',k+'.js')).join('\n');
const {measurements,csvRows,readRows,GateData:G,ClusterLabels:A}=runInThisContext(
  '(()=>{'+code+'\nreturn {measurements,csvRows,readRows,GateData,ClusterLabels}})()');

const original=G.source(measurements(
  'Cluster,CellID,CD45p,CD45,ECAD,Cluster_annotation\n0,9,1,0,5,base\n2,3,1,7,4,original\n,7,0,0,3,missing\n5,25,0,2,6,more'));
const t=G.derive(original,[{marker:'CD45',threshold:4,replace:true},{marker:'ECAD',threshold:4}]);
const previous=csvRows(t,t.index.keys());
assert.deepEqual([...A.groups(t,'Cluster')],[['0',1],['2',1],['5',1]]);
assert.throws(()=>A.groups(t,'CellID'),/cluster column/);
assert.throws(()=>A.groups(t,'Missing'),/cluster column/);
assert.throws(()=>A.groups(measurements('CellID,C\n1,\n2, '),'C'),/no cluster/);
assert.throws(()=>A.groups(measurements('CellID,C\n'+Array.from({length:257},(_,i)=>[i+1,i].join(',')).join('\n')),'C'),/256/);
const column=A.output(t);
assert.equal(column,'ClusterAnnotation2');
const labels=new Map([['0','T cells'],['2','T cells']]);
const plan={source:'Cluster',column,labels};
const annotated=A.decorate(t,plan);
assert.equal(A.decorate(t,null),t);
assert.equal(A.decorate(t,{...plan,source:'unknown'}),t);
assert.throws(()=>A.decorate(t,{...plan,column:'ClusterAnnotation'}),/already in use/);
assert.deepEqual(annotated.rows.map(r=>r[column]),['T cells','T cells',null,'5']);
assert.deepEqual([...A.groups(annotated,column)],[['T cells',2],['5',1]]);
assert.deepEqual(annotated.rows.map(r=>r.Cluster),[0,2,null,5]);
assert.deepEqual(annotated.cols,[...original.cols,column,'ECADp']);
assert.deepEqual(annotated.numeric,t.numeric);
assert(!annotated.numeric.includes(column)&&!annotated.ranges.has(column));
assert.equal(annotated.index.get(9),annotated.rows[0]);
assert.equal(annotated.index.get(3).Cluster_annotation,'original');
assert.equal(annotated.index.get(9).CD45p,0);
assert.equal(annotated.index.get(9).ECADp,1);
assert.equal(csvRows(t,t.index.keys()),previous);
assert(!t.cols.includes(column)&&!(column in t.rows[0]));
const saved=measurements(csvRows(annotated,annotated.index.keys()));
assert.equal(saved.sourceKeyIndex,1);
assert.equal(saved.cols.at(-1),'ECADp');
assert.equal(saved.index.get(9)[column],'T cells');

const difficult=measurements('CellID,Group\n2,"A, B"\n3,=formula\n4,__proto__\n5,');
const text={source:'Group',column:'ClusterAnnotation',labels:new Map([['A, B','T, "naïve"'],['__proto__','=SUM(A1:A2)']])};
assert.deepEqual(readRows(A.csv(difficult,text),','),[
  ['CellID','Group','ClusterAnnotation'],['2','A, B','T, "naïve"'],['3',"'=formula","'=formula"],
  ['4','__proto__',"'=SUM(A1:A2)"],['5','','']
]);

const demo=measurements(read('demo','Exemplar-001-umap.csv'));
const groups=A.groups(demo,'Cluster');
assert.equal(groups.size,8);
assert.equal(groups.get('Group 8'),1170);
const demoPlan={...plan,source:'Cluster',column:'ClusterAnnotation',labels:new Map([['Group 8','A'],['Group 1','A']])};
const copy=measurements(A.csv(demo,demoPlan));
assert.equal(copy.rows.length,10991);
assert.equal(A.groups(copy,demoPlan.column).get('A'),3526);
for(const r of copy.rows)assert.equal(demo.index.get(r.CellID).Cluster,r.Cluster);
console.log('Passed cluster annotation, missing labels, merged groups, protected columns, gate order and Exemplar-001 export.');
