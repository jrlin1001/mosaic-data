'use strict';
const assert=require('node:assert/strict');
const {readFileSync}=require('node:fs');
const {join}=require('node:path');
const {runInThisContext}=require('node:vm');
const read=path=>readFileSync(join(__dirname,'..',path),'utf8');
const code=['data','roi-exchange','roi-geometry'].map(k=>read('src/'+k+'.js')).join('\n');
const {RoiGeometry:G,RoiExchange:E,registration,measurements}=runInThisContext(
  '(()=>{'+code+'\nreturn {RoiGeometry,RoiExchange,registration,measurements}})()');
const table=measurements(read('demo/quantification.csv'));
const raster={width:2511,height:3139};
const whole=registration(raster,raster);
const preview=registration({width:628,height:785,downsample:4},raster);
const crop=registration({width:500,height:500},raster,[50,800,2000,2000]);
const set=regions=>new Set(regions.flatMap(r=>r.ids));
const base=E.parse(read('demo/Exemplar-001-rois.csv'),'csv').items;
const regions=(items,g)=>items.map(item=>G.register({...item,original:item},table,g));
const gold=regions(base,whole);
assert.deepEqual(gold.map(r=>r.ids.length),[406,221,451,513]);
assert.equal(set(gold).size,1492);
for(const frame of [whole,preview,crop]){
  const shapes=regions(base,frame);
  assert.deepEqual(shapes.map(r=>new Set(r.ids)),gold.map(r=>new Set(r.ids)));
  for(const [i,shape] of shapes.entries()){
    assert.ok(Math.abs(shape.area*frame.kx*frame.ky-gold[i].area)<1e-6);
    assert.deepEqual(G.mapShape(shape,frame.mask),{points:base[i].points,holes:base[i].holes})
  }
  for(const fmt of ['csv','geojson','qupath']){
    const out=shapes.map(r=>({...r,...G.mapShape(r,frame.mask)}));
    const parsed=E.parse(E.stringify(out,fmt),fmt);
    assert.deepEqual(regions(parsed.items,whole).map(r=>new Set(r.ids)),gold.map(r=>new Set(r.ids)))
  }
}
const a=regions(base,preview)[0],story={...a,original:null};
const tiny=registration({width:628,height:785},raster,[0,0,16,16]);
G.register(a,table,tiny);G.register(story,table,tiny);
assert.ok(a.outside&&!a.ids.length&&!story.outside&&!story.ids.length);
G.register(a,table,preview);G.register(story,table,preview);
assert.deepEqual(new Set(a.ids),new Set(story.ids));
const ring=base[3];
assert.equal(regions([{...ring,holes:[]}],whole)[0].ids.length,620);
const sample=measurements('CellID,X_centroid,Y_centroid\n1,2,2\n2,1,1\n3,0,0\n4,4,2\n5,,1');
const shape=(type,points,holes=[])=>G.register({type,points,holes,name:'test'},sample,whole);
assert.deepEqual(shape('ellipse',[[.5,.5],[4.5,4.5]]).ids,[1,2,4]);
assert.deepEqual(shape('box',[[.5,.5],[4.5,4.5]]).ids,[1,2,3,4]);
assert.deepEqual(shape('polygon',[[0,0],[5,0],[5,5],[0,5]],[[[1,1],[3,1],[3,3],[1,3]]]).ids,[3,4]);
assert.deepEqual(shape('point',[[2.5,2.5]]).ids,[]);
assert.equal(shape('line',[[2,2],[5,5]]).area,null);
assert.throws(()=>shape('polygon',[[0,0],[2,2],[3,0],[0,3]]));
assert.equal(shape('box',[[-10,-10],[1,1]]).partial,true);
console.log('Passed full, padded 4× and cropped Exemplar-001 ROI membership, holes and source-pixel exchange.');
