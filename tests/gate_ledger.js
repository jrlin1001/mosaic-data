/* Run with node tests/gate_ledger.js. */
'use strict';
const assert=require('node:assert/strict');
const {readFileSync}=require('node:fs');
const {join}=require('node:path');
const {runInThisContext}=require('node:vm');
const scripts=['data','gate-math','gate-ledger']
  .map(k=>readFileSync(join(__dirname,'..','src',k+'.js'),'utf8')).join('\n');
const {GateLedger:L,GateMath:M,readRows}=runInThisContext(
  '(()=>{'+scripts+'\nreturn {GateLedger,GateMath,readRows}})()');
const grid=[['slideName','CD3','CD8','pERK'],['A','7.23',0,null],['B','NaN',NaN,'-.5']];
const book=L.create(grid);
assert.deepEqual(book.rows,[grid[0],['A',7.23,0,''],['B','','',-.5]]);
assert.deepEqual(book.rule('A','CD8'),{marker:'CD8',threshold:0,scale:'cycif',op:'>'});
assert.equal(M.call(1,book.rule('A','CD8')),0);
assert.equal(book.rule('B','CD3'),null);
assert.equal(book.rule('unknown','CD3'),null);
assert.equal(book.rule('A','unknown'),null);
assert.equal(book.rule('A','slideName'),null);
assert.equal(book.canUndo(),false);
assert.equal(book.undo(),false);
assert.equal(book.redo(),false);
const before=book.csv();
assert.equal(before,'"slideName","CD3","CD8","pERK"\r\n"A","7.23","0",""\r\n"B","","","-0.5"\r\n');
const edits=[{marker:'CD8',threshold:null},{marker:'CD45',scale:'cycif',threshold:0},
  {marker:'CCR7',threshold:1500}];
const live=book.rows;
assert.equal(book.put('A',edits),true);
assert.equal(book.canUndo(),true);
assert.deepEqual(live,[['slideName','CD3','CD8','pERK','CD45','CCR7'],
  ['A',7.23,'','',0,Math.log(1500)],['B','','',-.5,'','']]);
assert.equal(book.put('A',edits),false);
const after=book.csv();
assert.equal(book.undo(),true);
assert.equal(book.csv(),before);
assert.equal(book.canUndo(),false);
assert.equal(book.canRedo(),true);
assert.equal(book.redo(),true);
assert.equal(book.csv(),after);
assert.equal(book.undo(),true);
assert.equal(book.put('A',[{marker:'unknown',threshold:null}]),false);
assert.equal(book.canRedo(),true);
assert.equal(book.put('B',[{marker:'CD3',threshold:1}]),true);
assert.equal(book.canRedo(),false);
assert.equal(book.addSlide(' C, "new" '),'C, "new"');
assert.equal(book.canUndo(),false);
assert.deepEqual(L.create(readRows(book.csv(),',')).rows,book.rows);
assert.equal(grid[1][1],'7.23');
assert.equal(grid[0].length,4);

const fresh=L.create([['slideName']],'ln');
fresh.addSlide('1');
fresh.put('1',[{marker:'CD8',threshold:1}]);
assert.equal(M.call(1,fresh.rule('1','CD8')),1);
const raw=L.create([['slideName','CD3','CD8'],['A','1.5e3','1']],'raw');
assert.equal(raw.units,'ln');
assert.equal(raw.rule('A','CD3').threshold,1500);
assert.equal(raw.rule('A','CD8').threshold,1);
assert.deepEqual(L.create(readRows(raw.csv(),','),'ln').rows,raw.rows);

const first=['slideName','A'];
for(const invalid of [[],[['foo']],[[...first,' A ']],[[...first,'']],[[...first,'slideName']],
  [first,[' ',2]],[first,['a',1],[' a ',2]],[first,['a']],[first,['a',1,2]]]){
  assert.throws(()=>L.create(invalid))
}
for(const bad of [Infinity,-Infinity,710,-800,{},true,'bad','0x40','1z','1e999']){
  assert.throws(()=>L.create([first,['B',bad]]))
}
assert.throws(()=>L.create([first,['B',0]],'raw'));
assert.throws(()=>L.create([first,['B',1]],'other'));
assert.throws(()=>book.addSlide('A'));
assert.throws(()=>book.put('unknown',edits));
const saved=book.csv();
for(const bad of [{marker:'A',threshold:0},{marker:'A',threshold:NaN},{marker:'A',threshold:'1'},
  {marker:'CD45',threshold:2},{pair:['CD3','CD8']},{marker:'',threshold:2},
  {marker:'A',threshold:800,scale:'cycif'}]){
  assert.throws(()=>book.put('A',[...edits,bad]));
  assert.equal(book.csv(),saved);
  assert.equal(book.canUndo(),false)
}
for(let i=1;i<=100;i++)book.put('A',[{marker:'CD3',threshold:i}]);
let undone=0;
while(book.undo())undone++;
assert.equal(undone,80);
assert.equal(book.rule('A','CD3').threshold,Math.log(20));
console.log('Passed slide and marker validation, units, CSV, isolated records and atomic undo/redo.');
