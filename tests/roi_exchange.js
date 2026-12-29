/* Geometry exchange in source pixels, including the packaged Viewer reader and writer. */
'use strict';
const assert=require('node:assert/strict');
const {readFileSync}=require('node:fs');
const {join}=require('node:path');
const {runInThisContext}=require('node:vm');
const read=path=>readFileSync(join(__dirname,'..',path+'.js'),'utf8');
const codec=runInThisContext('(()=>{'+read('src/data')+'\n'+read('src/roi-exchange')+'\nreturn RoiExchange})()');
const {parse,stringify}=codec;

// A nonzero crop and 4x downsample catch coordinate-frame and width/height mistakes.
// Exercise the actual story scripts with only their UI and download hosts stubbed.
const viewerScripts=['annotation','measure','roi'].map(f=>read('vendor/mosaic/'+f)).join('\n');
const viaViewer=runInThisContext(`(()=>{
  const $=()=>({}),clamp=(v,lo,hi)=>Math.min(hi,Math.max(v,lo)),stem=()=>'test';
  const requireThat=(valid,why)=>{if(!valid)throw Error(why)};
  const width=700,height=900,frame={x:300,y:500,k:4},ex={PixelsPerMicron:.5},index=0,steps=[{}];
  let marks=[],file;
  function saveFile(blob){file=blob}
  ${viewerScripts}
  return (text,format)=>{
    marks=[];categories=new Map();
    const result=readAreas(text,format==='csv',frame);
    marks=result.added;categories=result.palette;
    exportAreas(format,false,frame);
    return {marks,stats:result.stats,file}
  }
})()`);

const inputs=[
  {type:'box',points:[[550.75,620],[875,975]],name:'Core, "A"',category:'One',color:'#70baff'},
  {type:'ellipse',points:[[900,1300],[1500,1900]],name:'=circle',category:'Two',color:'#335577'},
  {type:'ellipse',points:[[1900,610],[2030.5,910]],name:'Oval',category:'Three',color:'#117744'},
  {type:'polygon',points:[[550,1200],[830,1200],[830,1450],[550,1450]],
    holes:[[[600,1250],[600,1300],[625,1300],[625,1250]]],name:"'界",category:'Four',color:'#ee5922'},
  {type:'point',points:[[811,815]],name:'Reference',category:'Five',color:'#fece01',number:3,
    style:{marker:'star',size:7,weight:1.5,opacity:55,dashed:false,head:false,label:true},note:'One\ntwo'},
  {type:'line',points:[[401,800],[401,810]],name:'Length',category:'Six',color:'#00ffff'},
  {type:'polyline',points:[[940,711],[944,714],[950,714]],name:'Trace',category:'Seven',color:'#ff22ee'}
].map(m=>({waypoint:1,layer:'Study α',author:'Reviewer',holes:[],...m}));
const original=JSON.stringify(inputs);
const almost=(a,b)=>assert.ok(Math.abs(a-b)<1e-7,a+' differs from '+b);
function sameGeometry(expected,actual){
  assert.equal(actual.length,expected.length);
  expected.forEach((m,i)=>{
    const n=actual[i];
    for(const key of ['name','category','color','waypoint','author','layer','type','note','number'])
      assert.equal(n[key],m[key],key+' for '+m.name);
    assert.equal(n.holes.length,m.holes.length);
    [m.points,...m.holes].forEach((ring,j)=>{
      const other=[n.points,...n.holes][j];
      assert.equal(other.length,ring.length);
      ring.forEach(([x,y],k)=>{almost(x,other[k][0]);almost(y,other[k][1])})
    });
    if(m.style)assert.deepEqual(n.style,m.style)
  })
}
async function exchange(){
  for(const format of ['csv','geojson','qupath']){
    const text=stringify(inputs,format,.5);
    const result=parse('\ufeff'+text,format);
    assert.equal(result.skipped,0);
    sameGeometry(inputs,result.items);
    const {marks,stats,file}=viaViewer(text,format);
    assert.equal(marks.length,inputs.length);
    assert.deepEqual(stats,{skipped:0,outside:0,partial:0});
    almost(marks[0].x,(550.75-300)/(900*4));
    almost(marks[0].y,(620-500)/(900*4));
    assert.equal(marks[3].holes.length,1);
    sameGeometry(inputs,parse(await file.text(),format).items);
    const extra={...inputs[0],waypoint:3,waypoints:[3,7],
      omero:{roi:'368',shape:'109',kind:'rectangle',description:'left, lower',c:0,stroke:'#70baff',opacity:.9}};
    assert.deepEqual(parse(stringify([extra],format),format).items,[extra]);
    assert.equal(viaViewer(stringify([extra],format),format).marks.length,1);
    // QC is an explicit Mosaic Data extension. Older viewers can still
    // display every outline, and an annotation named Exclude stays neutral.
    const assigned=inputs.map((m,i)=>i===0?{...m,qcRole:'include'}:i===3?{...m,qcRole:'exclude'}:m);
    const tagged=stringify(assigned,format,.5),reopened=parse(tagged,format).items;
    sameGeometry(inputs,reopened);
    assert.deepEqual(reopened.map(m=>m.qcRole),assigned.map(m=>m.qcRole));
    assert.equal(viaViewer(tagged,format).marks.length,inputs.length);
    const neutral=parse(stringify([{...extra,category:'Exclude',layer:'Include',qcRole:'annotation'}],format),format).items[0];
    assert.equal(neutral.qcRole,undefined);
    assert.equal(parse(stringify([{...inputs[4],qcRole:'exclude'}],format),format).items[0].qcRole,undefined);
    if(format==='csv'){
      assert.ok(tagged.split('\r\n')[0].endsWith(',qc_role'));
      assert.ok(!text.split('\r\n')[0].includes('qc_role'));
      assert.throws(()=>parse(tagged.replace(',include\r\n',',exclude\r\n'),'csv'),/one QC role/);
    }else assert.equal(JSON.parse(tagged).features[3].properties.qcRole,'exclude');
    if(format==='csv')assert.ok(text.includes(',"\'=circle",'));
    else{
      const {features}=JSON.parse(text);
      const poly=features[3].geometry.coordinates;
      assert.equal(poly.length,2);
      for(const ring of poly)assert.deepEqual(ring[0],ring.at(-1));
      assert.equal(features[6].properties.length_px,11);
      assert.equal(features[6].properties.length_um,5.5);
      if(format==='qupath'){
        assert.equal(features[1].geometry.isEllipse,true);
        assert.equal(features[1].properties.objectType,'annotation');
        assert.deepEqual(features[1].properties.classification,{name:'Two',color:[51,85,119]})
      }
    }
  }
  assert.equal(JSON.stringify(inputs),original);
}

// Viewer CSV can contain shuffled rows and quoted, multiline labels.
const csv='roi_id,waypoint,shape,name,category,color,ring,vertex,x,y\r\n'+
  ['0,1,22120,37108','0,0,21120,36108'].map(row=>'1,2,Circle,"Phase, A",Practice,#00BB88,'+row).join('\r\n');
assert.deepEqual(parse(csv,'csv').items,[{type:'ellipse',points:[[21120,36108],[22120,37108]],
  waypoint:2,holes:[],name:'Phase, A',category:'Practice',layer:'General',author:'',color:'#00bb88'}]);
const polygon=[[[1,1],[6,1],[6,6],[1,6],[1,1]]];
const feature=(type,coordinates,properties={})=>({type:'Feature',geometry:{type,coordinates},properties});
assert.throws(()=>parse(JSON.stringify(feature('Polygon',polygon,{qcRole:'unexpected'})),'geojson'),/QC role/);
const many=[
  feature('MultiPolygon',[polygon,polygon],{objectType:'annotation',classification:{name:'A',colorRGB:-65536}}),
  feature('Polygon',polygon,{objectType:'cell'}),
  feature('Point',[1,2],{object_type:'detection'}),
  {type:'Polygon',coordinates:polygon,plane:{z:2}},
  feature('MultiPoint',[[1,2],[3,4]],{name:'Start',color:[51,255,170]}),
  feature('MultiLineString',[[[1,2],[3,4]],[[1,2],[3,4],[4,2]]])
];
const parsed=parse(JSON.stringify(many),'geojson');
assert.equal(parsed.skipped,3);
assert.deepEqual(parsed.items.map(m=>m.type),['polygon','polygon','point','point','line','polyline']);
assert.equal(parsed.items[0].color,'#ff0000');
assert.equal(parsed.items[1].category,'A');
assert.equal(parsed.items[2].color,'#33ffaa');
for(const bad of ['CellID,ROI_1\n1,1','roi_id,x,y\n1,23,','id,x,x,y\n1,2,3,4',
  'id,x,y\n1,NaN,2',csv.replace('0,1,22120','0,0,22120'),csv.replace('0,1,22120','4,1,22120'),
  csv.replace('22120','21120'),csv.replace('0,0,21120','0,0,1e100')])
  assert.throws(()=>parse(bad,'csv'));
for(const bad of ['{','{"type":"Polygon","coordinates":[[[0,0],[1,1],[2,2],[0,0]]]}',
  '{"type":"Point","coordinates":["1",2]}','{"type":"LineString","coordinates":[[0,1],[0,1]]}'])
  assert.throws(()=>parse(bad,'geojson'));
assert.throws(()=>parse(JSON.stringify(feature('MultiPoint',Array(10001).fill([1,2]))),'geojson'),/10,000/);
assert.throws(()=>parse(' '.repeat(20*1024*1024+1),'csv'),/MiB/);
exchange().then(()=>console.log('Passed ROI CSV, GeoJSON and QuPath exchanges with the packaged Viewer.'))
  .catch(error=>{console.error(error);process.exitCode=1});
