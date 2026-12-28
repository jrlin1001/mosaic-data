"""Generate two display stories from the same registered MCMICRO Exemplar-001."""
import sys, math, tempfile, shutil, argparse
from pathlib import Path
import tifffile as tif, numpy as np
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'vendor/mosaic'))
import mosaic

def generate(source, out, factor):
    suffix = '' if factor == 1 else '-4x'
    h,w = 3139,2511
    rh,rw = math.ceil(h/factor), math.ceil(w/factor)
    levels = math.ceil(math.log2(max(rw,rh)/512))
    markers = 'DNA_6 ELANE CD57 CD45 DNA_7 CD11B SMA CD16 DNA_8 ECAD FOXP3 NCAM'.split()
    indices = [0,9,3,6,1,2,5,7,10,11,4,8]
    groups = []
    for name, ids in [('Tissue',indices[:4]),('Myeloid',[0,5,1,7]),('Lymphocytes',[0,3,10,2]),('Epithelial',[0,9,11]),('DNA cycles',[0,4,8])]:
        groups.append(dict(Name=name,Channels=[markers[i] for i in ids],Colors=['818cff','40e7bf','ff5282','ffbd54'][:len(ids)]))
    channels = []
    with tempfile.TemporaryDirectory() as tmp, tif.TiffFile(source/'exemplar-001.ome.tif') as tf:
        folder=Path(tmp)
        for i in indices:
            plane=tf.pages[i].asarray()
            assert plane.shape==(h,w)
            if factor>1:
                # Box-average intensity only. Labels are never resized.
                plane=np.pad(plane,[(0,rh*factor-h),(0,rw*factor-w)],mode='edge')
                plane=np.rint(plane.reshape(rh,factor,rw,factor).mean(axis=(1,3))).astype('uint16')
            win=mosaic.create_tiles(plane,folder/'images'/f'c{i}',levels,[15,99.85])
            channels.append(dict(Name=markers[i],Path=f'c{i}',Rendered=False,SourceChannel=i+1,DisplayWindow=win))
        ways=[
            dict(Name='Tissue interface',Group='Tissue',Pan=[956/h,1264/h],Zoom=h/625,Description='Click a cell or choose a row. Switch the outline from cell to nucleus.'),
            dict(Name='All tissue',Group='Tissue',MosaicFit=True,Description='Full TMA field. Zoom to check a specific label.'),
            dict(Name='Immune markers',Group='Lymphocytes',Pan=[1172/h,1430/h],Zoom=h/490,Description='Change the overlay color to CD45.'),
            dict(Name='Rotated field',Group='Myeloid',Pan=[956/h,1264/h],Zoom=h/600,MosaicRotation=-32,Description='Both the label map and the image follow the camera.')]
        d=dict(Title='Exemplar-001'+(' · 4× preview' if factor>1 else ''),PixelsPerMicron=1/(factor*.65),Images=[dict(Name='CyCIF',Path='images',Width=rw,Height=rh,MaxLevel=levels,TileSize=[512,512])],Channels=channels,Groups=groups,Stories=[dict(Name='Exemplar-001',Waypoints=ways)],MosaicRegion=dict(x=0,y=0,w=w,h=h),MosaicDownsample=factor,Credit='MCMICRO Exemplar-001 · Schapiro et al., doi:10.1038/s41592-021-01308-y')
        mosaic.package(d,folder,folder/'story.html')
        shutil.copyfile(folder/'story.html',out/('Exemplar-001'+suffix+'.html'))
        print('Wrote',suffix or 'full',rw,rh,flush=True)
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('source',type=Path)
    args=parser.parse_args()
    out=ROOT/'demo';out.mkdir(exist_ok=True)
    for key in ('cells','nuclei'):
        tif.imwrite(out/(('cell' if key=='cells' else key)+'.ome.tif'),tif.imread(args.source/(key+'.tif')),ome=True,metadata=dict(axes='YX',PhysicalSizeX=.65,PhysicalSizeY=.65),tile=(256,256),compression='deflate',photometric='minisblack')
    shutil.copyfile(args.source/'quant.csv',out/'quantification.csv')
    for k in [4,1]:generate(args.source,out,k)
