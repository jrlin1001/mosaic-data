/* Run with node tests/join.js. */
'use strict';
const assert=require('node:assert/strict');
const {readFileSync}=require('node:fs');
const {join}=require('node:path');
const {runInThisContext}=require('node:vm');
const read=(dir,name)=>readFileSync(join(__dirname,'..',dir,name),'utf8');
const code=['data','gate-math','gates','embedding','join'].map(k=>read('src',k+'.js')).join('\n');
const {measurements,csvRows,GateData:G,DataJoin:J,Embedding:E}=runInThisContext(
  '(()=>{'+code+'\nreturn {measurements,csvRows,GateData,DataJoin,Embedding}})()');

const base=G.source(measurements('CellID,CD3,X_centroid,Y_centroid\n9,10,17,23\n2,20,24,18\n7,30,15,16'));
const table=G.derive(base,[{marker:'CD3',threshold:15}]);
const previous=csvRows(base,base.index.keys());
const parse=text=>J.parse(text,'extra.csv',base);
const csv='\uFEFFslideName,Cell_ID,UMAP_1,UMAP_2,Cell type,Cd.3,cd-3_p,@group/gates,Unused\r\n'+
  'A,2,0,NaN,"Cell, type",0,0,0,x\r\n'+
  'A,9,-1.25,2.5e-2,"Two ""words""",0,0,0,y\r\n'+
  'A,12,11,a,extra,0,0,0,z\r\n'+
  'B,2,50,30,other slide,0,0,0,x';
const file=parse(csv);
assert.deepEqual(file.slides,['A','B']);
assert.equal(file.key,'Cell_ID');
assert.throws(()=>J.preview(file,base,table,file.key,''),/slide/);
const preview=J.preview(file,base,table,file.key,'A');
assert.deepEqual(preview.fields.filter(c=>c.blocked).map(c=>c.column),['Cd.3','cd-3_p','@group/gates']);
for(const k of [[],['Cd.3'],['cd-3_p'],['@group/gates'],['CellID'],['bad']]){
  assert.throws(()=>J.attach(preview,new Set(k)),/new columns/)
}
const columns=['UMAP_1','UMAP_2','Cell type'];
const result=J.attach(preview,new Set(columns)),merged=result.base;
assert.deepEqual(result.columns,columns);
assert.deepEqual([result.matched,result.missing,result.extra],[2,1,1]);
assert.deepEqual(merged.cols,[...base.cols,...columns]);
assert.deepEqual(merged.numeric,[...base.numeric,'UMAP_1','UMAP_2']);
assert.deepEqual(merged.ranges.get('UMAP_1'),[-1.25,0]);
assert.deepEqual(merged.ranges.get('UMAP_2'),[.025,.025]);
assert.deepEqual(merged.rows.map(r=>[r.CellID,r.UMAP_1,r.UMAP_2,r['Cell type']]),[
  [9,-1.25,.025,'Two "words"'],[2,0,null,'Cell, type'],[7,null,null,null]
]);
assert.equal(merged.index.get(9),merged.rows[0]);
assert.equal(merged.index.get(9)[merged.xi],17);
assert.equal(merged.index.get(9)[merged.yi],23);
assert(merged.xy);
assert(!base.ranges.has('UMAP_1')&&!base.cols.includes('UMAP_1')&&!('UMAP_1' in base.rows[0]));
assert.equal(csvRows(base,base.index.keys()),previous);
const restored=G.derive(G.source(merged),table.defs);
assert.deepEqual(restored.gateCounts,table.gateCounts);
assert.deepEqual(restored.rows.map(r=>r.CD3p),[0,1,1]);
const copy=measurements(csvRows(restored,restored.index.keys()));
assert.deepEqual(copy.cols,restored.cols);
assert.deepEqual(copy.rows.map(r=>r['Cell type']),['Two "words"','Cell, type','']);
const other=J.attach(J.preview(file,base,table,file.key,'B'),new Set(['UMAP_1']));
assert.equal(other.matched,1);
assert.equal(other.base.index.get(2).UMAP_1,50);

assert.deepEqual(E.pairs(merged.numeric),{umap:['UMAP_1','UMAP_2'],tsne:null});
assert.deepEqual(E.pairs(['UMAP1','tSNE2']),{umap:null,tsne:null});
assert.deepEqual(E.pairs(['tSNE1','X_tsne_1','t-SNE2']),{umap:null,tsne:null});
for(const columns of [['tSNE1','tSNE2'],['X_tsne_0','X_tsne_1'],['t-SNE X','t-SNE Y']]){
  assert.deepEqual(E.pairs([...merged.numeric,...columns]),{umap:['UMAP_1','UMAP_2'],tsne:columns});
  assert.equal(E.annotation(merged,[...columns,'UMAP_1','UMAP_2']),undefined);
  assert.equal(E.annotation(merged,[...columns,'Cell type']),'Cell type')
}

const single=text=>J.preview(parse(text),base,table,'CellID','');
for(const bad of ['CellID,A','CellID,,B\n2,1,3','CellID,C-d3,cd_3\n1,1,1',
  'CellID,A\n2,9,3','CellID,A\n1,"unterminated','slideName,CellID,A\n,2,3'])assert.throws(()=>parse(bad));
for(const id of ['','0','NaN','bad','-1','1.1','4294967296','0x2','1e400']){
  assert.throws(()=>single('CellID,v\n'+id+',0'),/integer/)
}
assert.throws(()=>single('CellID,v\n02,10\n2,11'),/Duplicate/);
assert.throws(()=>J.attach(single('CellID,v\n5,0'),new Set(['v'])),/No cell IDs/);
const labels=single('CellID,Label\n2,Epithelial');
assert.equal(J.attach(labels,new Set(['Label'])).base.index.get(2).Label,'Epithelial');
const slideBase=G.source(measurements('CellID,slideName,CD3\n2,A,5'));
assert.throws(()=>J.preview(file,slideBase,slideBase,file.key,'B'),/slideName/);
assert.equal(J.preview(file,slideBase,slideBase,file.key,'A').matched,1);

const padded=G.source(measurements('CellID,slideName,CD3\n2,001,5'));
const multi=parse('CellID,slideName,V\n2,1,999\n2,001,40');
assert.equal(padded.index.get(2).slideName,'001');
assert.throws(()=>J.preview(multi,padded,padded,multi.key,'1'),/slideName/);
const exact=J.attach(J.preview(multi,padded,padded,multi.key,'001'),new Set(['V']));
assert.equal(exact.base.index.get(2).V,40);
assert.equal(measurements(csvRows(exact.base,[2])).index.get(2).slideName,'001');

const custom=G.source(measurements('labelIndex,CD45\n4294967295,55','labelIndex'));
const tsv=J.parse('Label_Index\tCD45p\tStatus\n4294967295\t1\tok','source.tsv',custom);
assert.equal(tsv.key,'Label_Index');
const max=G.source(J.attach(J.preview(tsv,custom,custom,tsv.key,''),new Set(['CD45p','Status'])).base);
assert.equal(max.index.get(4294967295).Status,'ok');
assert.equal(max.gateCounts.CD45p.positive,1);
const manual=parse('My key,A\n2,1');
assert.equal(manual.key,'');
assert.equal(J.preview(manual,base,table,'My key','').matched,1);
console.log('Passed local data joining, slide isolation, ID validation, gate protection and CSV round trips.');
