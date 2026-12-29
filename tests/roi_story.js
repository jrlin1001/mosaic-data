/* Run with node tests/roi_story.js. No files are changed and no embedded
   scripts from the story are executed. */
'use strict';
const assert=require('node:assert/strict');
const {readFileSync}=require('node:fs');
const {join}=require('node:path');
const {runInThisContext}=require('node:vm');
const read=path=>readFileSync(join(__dirname,'..',path),'utf8');
const code=['data','roi-exchange','roi-story','sources'].map(k=>read('src/'+k+'.js')).join('\n');
const {RoiStory,MosaicSources}=runInThisContext(
  '(()=>{'+code+'\nreturn {RoiStory,MosaicSources:globalThis.MosaicSources}})()');

// Use the packaged Mosaic writer to serialize marks in the real waypoint
// format. Only its data functions run here. Stub the toolbar event targets.
const writer=['annotation','measure','roi'].map(k=>read('vendor/mosaic/'+k+'.js')).join('\n');
const waypoint=runInThisContext(`(marks=>{
  const $=()=>({}),clone=structuredClone,clamp=(n,a,b)=>Math.max(a,Math.min(n,b));
  ${writer}
  categories.set('Review','#abc123');
  return areaFields()
})`);
const annotations=[
  {type:'box',x:.125,y:.25,u:.375,v:.5,name:'Box',category:'Immune'},
  {type:'ellipse',x:.4,y:.3,u:.7,v:.9,name:'Oval'},
  {type:'polygon',points:[[.2,.2],[.7,.2],[.7,.7],[.2,.7]],
    holes:[[[.25,.25],[.3,.25],[.3,.3]]],name:'Field',layer:'A',author:'Reviewer',category:'Review'},
  {type:'point',points:[[.5,.25]],name:'Mark',number:4,marker:'star',ink:'#77aa99',note:'Check'},
  {type:'line',points:[[.1,.1],[.2,.2]],name:'Axis',weight:1.5,dashed:true},
  {type:'polyline',points:[[.1,.1],[.2,.2],[.1,.3]],name:'Boundary',head:true}
];
const saved=waypoint(annotations);
const exhibit={MosaicDownsample:4,MosaicRegion:{x:12,y:26,w:640,h:800},
  MosaicCategories:[{name:'Review',color:'#abc123'}],
  Stories:[{Waypoints:[saved,{...saved,MosaicFlipH:true,MosaicFlipV:true,MosaicRotation:-32}]}]};
const original=JSON.stringify(exhibit);
const report=RoiStory.read(exhibit,200);
assert.equal(JSON.stringify(exhibit),original);
assert.equal(report.skipped,0);
assert.equal(report.duplicates,6);
assert.deepEqual(report.items.map(m=>m.type),annotations.map(m=>m.type));
for(const item of report.items){
  assert.equal(item.waypoint,1);
  assert.deepEqual(item.waypoints,[1,2])
}
const [box,oval,polygon,point,line,polyline]=report.items;
assert.deepEqual(box.points,[[25,50],[75,100]]);
assert.equal(box.color,'#70baff');
assert.deepEqual(oval.points,[[80,60],[140,180]]);
assert.deepEqual(polygon.points,[[40,40],[140,40],[140,140],[40,140]]);
assert.deepEqual(polygon.holes,[[[50,50],[60,50],[60,60]]]);
assert.deepEqual([polygon.name,polygon.category,polygon.layer,polygon.author,polygon.color],
  ['Field','Review','A','Reviewer','#abc123']);
assert.deepEqual([point.number,point.note,point.style.marker,point.color],[4,'Check','star','#77aa99']);
assert.equal(line.style.dashed,true);
assert.equal(line.style.weight,1.5);
assert.equal(polyline.style.head,true);
const order=['point','polygon','line','ellipse','polyline','box'];
const ordered=RoiStory.read({FirstViewport:{...saved,MosaicMarkOrder:order}},200);
assert.deepEqual(ordered.items.map(m=>m.type),order);

// Slideport creates one copy for each included channel group, even when two
// independent OMERO shapes have exactly the same coordinates and label.
const omero={roi:'12',shape:'32',kind:'rectangle',label:'Area A',description:'Review',
  stroke:'#123456',alpha:.5,fill:'#6700aa',opacity:.2,width:2,start:false,end:false,
  z:0,t:null,c:null,originalCategory:'Review'};
const area={x:.125,y:.25,width:.25,height:.5};
const meta={name:'Section',layer:'OMERO',author:'',category:'Review',omero};
const view={Overlays:[area,area],MosaicRegionInfo:{box:[meta,{...meta,omero:{...omero,shape:'33'}}]},
  MosaicPaths:[{type:'point',points:[[.1,.2]],marker:'dot',size:4,opacity:50,weight:2,
    category:'Review',layer:'OMERO',name:'Section',omero:{...omero,shape:'34',kind:'point'}}]};
const edit=structuredClone(view);
edit.MosaicRegionInfo.box[1].name='Revised';
const slideport=RoiStory.read({...exhibit,SlideportVersion:'1.3',OMEROImageID:101,
  Stories:[{Waypoints:[view,view,edit]}]},200);
assert.equal(slideport.skipped,0);
assert.equal(slideport.duplicates,5);
assert.deepEqual(slideport.items.map(r=>r.omero.shape),['32','33','34','33']);
assert.deepEqual(slideport.items[0].omero,{...omero,image:'101'});
assert.equal(slideport.items[0].color,'#123456');
assert.equal(slideport.items[3].name,'Revised');
assert.deepEqual(slideport.items[1].waypoints,[1,2]);
assert.deepEqual(slideport.items[2].waypoints,[1,2,3]);

const legacy=RoiStory.read({Stories:[{Waypoints:[
  {Overlay:{x:-100,y:-100,width:1,height:1}},
  {Overlay:area,Arrows:[{MosaicVector:{kind:'line',vertices:[[.2,.2],[.3,.3]],end:true}},
    {MosaicVector:{kind:'label'}},{Point:[.1,.1]}]}
]}]},100);
assert.deepEqual(legacy.items.map(r=>r.type),['box','line']);
assert.equal(legacy.items[1].style.head,true);
assert.equal(legacy.skipped,2);
const invalid=RoiStory.read({FirstViewport:{Overlays:[null,area,area],MosaicEllipses:[{}],
  MosaicPolygons:[[[1,1],[1,2],[1,3]],[[1,1],[1,2],[2,1]]],
  MosaicRegionInfo:{polygon:[null,{holes:[[[1,2]]]}]},
  MosaicPaths:[{type:'point',points:[[8,NaN]]},{type:'line',points:[[1,1],[1,1]]},null]
}},100);
assert.equal(invalid.items.length,2);
assert.equal(invalid.duplicates,0);
assert.equal(invalid.skipped,7);

async function image(){
  // Replace only the JSON header of the actual 4× demo in memory. The source
  // reader must expose ROI positions without applying the factor twice.
  const html=read('demo/Exemplar-001-4x.html');
  const tag='<script id="payload" type="application/json">';
  const start=html.indexOf(tag)+tag.length,end=html.indexOf('</script>',start);
  const data=JSON.parse(html.slice(start,end)),ex=data.exhibit;
  ex.MosaicCategories=exhibit.MosaicCategories;
  ex.Stories=[{Waypoints:[{...saved,Group:ex.Groups[0].Name,MosaicRotation:-32,MosaicFlipV:true}]}];
  const file=new Blob([html.slice(0,start),JSON.stringify(data),html.slice(end)]);
  const source=await MosaicSources.open(file);
  assert.equal(source.height,785);
  assert.equal(source.downsample,4);
  assert.equal(source.storyRois.items.length,6);
  assert.deepEqual(source.storyRois.items[0].points,[[98.125,196.25],[294.375,392.5]]);
  assert.equal(source.storyRois.items[2].color,'#abc123');
  console.log('Passed Mosaic waypoint serialization, Slideport identities, legacy marks and embedded Exemplar-001 ROIs.')
}
image().catch(e=>{console.error(e);process.exitCode=1});
