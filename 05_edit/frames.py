"""Blender 4.5 LTS shot dispatcher. Use --dest for a new output directory."""
from pathlib import Path
import sys,bpy,json,time,hashlib,zlib,struct,argparse
sys.dont_write_bytecode=True
BASE=Path(__file__).resolve().parents[1]
def sha(x):return hashlib.sha256(x).hexdigest()
def proof_png(raw):
    # Strip textual provenance chunks (including Blender paths); copy every IDAT byte untouched.
    magic=b'\x89PNG\r\n\x1a\n'
    assert raw.startswith(magic)
    used=[]
    def items(data):
        i=8
        while i<len(data):
            size=int.from_bytes(data[i:i+4],'big')
            part=data[i:i+size+12]
            assert len(part)==size+12
            assert zlib.crc32(part[4:-4])==int.from_bytes(part[-4:],'big')
            yield part[4:8],part
            i+=size+12
        assert i==len(data)
    for t,v in items(raw):
        if t in [b'iTXt',b'tEXt',b'zTXt',b'eXIf',b'tIME']:continue
        if t==b'oFFs':
            assert v[8:-4]==bytes(9)
            continue
        assert t in (b'IHDR',b'IDAT',b'IEND',b'sRGB',b'gAMA',b'cHRM',b'pHYs'),t
        used.append(v)
    norm=magic+b''.join(used)
    def pixels(data):return b''.join(v[8:-4]for t,v in items(data) if t==b'IDAT')
    assert pixels(raw)==pixels(norm) and len(pixels(norm))>50000
    return norm,sha(pixels(norm))


def main(argv):
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--dest',type=Path,required=True)
    ap.add_argument('--device',choices=['CPU','OPTIX','CUDA','METAL','HIP','ONEAPI'],default='CPU')
    ap.add_argument('--frames',type=int,nargs='+')
    ap.add_argument('--start',type=int,default=1)
    ap.add_argument('--end',type=int,default=360)
    ap.add_argument('--project',type=Path,default=BASE/'01_project/meridian.blend')
    opts=ap.parse_args(argv)
    src=opts.project.resolve(strict=True)
    dest=opts.dest.resolve()
    assert 1<=opts.start<=opts.end<=360
    frames=opts.frames or range(opts.start,opts.end+1)
    assert all(1<=v<=360 for v in frames)
    dest.mkdir(parents=True,exist_ok=True)
    assert bpy.ops.wm.open_mainfile(filepath=str(src),load_ui=False,use_scripts=False)=={'FINISHED'}
    sc=bpy.context.scene
    marks=sorted((m.frame,m.camera.name[:3],m.camera.name) for m in sc.timeline_markers if m.camera)
    assert [m[:2]for m in marks]==[(1,'S01'),(85,'S02'),(175,'S03'),(265,'S04')]
    assert not bpy.utils.blend_paths()
    c=sc.cycles;r=sc.render
    assert r.image_settings.color_depth=='16' and r.image_settings.color_mode=='RGB'
    assert r.image_settings.file_format=='PNG' and r.resolution_percentage==100
    if opts.device!='CPU':
        prefs=bpy.context.preferences.addons['cycles'].preferences
        prefs.compute_device_type=opts.device;prefs.get_devices()
        for device in prefs.devices:device.use=device.type==opts.device
        if not any(x.use for x in prefs.devices):
            raise SystemExit('Requested accelerator unavailable. Pass --device CPU.')
    c.device='CPU' if opts.device=='CPU' else 'GPU'
    r.use_persistent_data=True
    signature=dict(project_sha256=sha(src.read_bytes()),software=bpy.app.version_string,backend=opts.device,
        engine=r.engine,denoise=c.denoiser,samples=c.samples,minimum=c.adaptive_min_samples,
        threshold=round(c.adaptive_threshold,6),shutter=round(r.motion_blur_shutter,6),
        raster=[r.resolution_x,r.resolution_y],view=sc.view_settings.view_transform,look=sc.view_settings.look)
    print('MR profile',signature,flush=True)
    record=dest/'render.json'
    log={'profile':signature,'frames':{}}
    if record.exists():
        log=json.loads(record.read_text(encoding='utf-8'))
        assert log['profile']==signature,'Project or device changed. Render to a new --dest.'
    run_start=time.monotonic()
    for f in frames:
        _,shot,cam=max(v for v in marks if v[0]<=f)
        key='%04d'%f
        out=dest/shot/('MR_'+key+'.png')
        out.parent.mkdir(parents=True,exist_ok=True)
        if out.exists():
            known=log['frames'].get(key,{})
            assert known.get('sha256')==sha(out.read_bytes()),'Unrecognized existing frame '+key
            continue
        sc.frame_set(f)
        assert sc.camera.name==cam
        started=time.monotonic()
        scratch=dest/('_processing_'+key+'.png')
        assert not scratch.exists(),'Move interrupted intermediate out of destination and retry.'
        r.filepath=str(scratch)
        assert bpy.ops.render.render(write_still=True)=={'FINISHED'}
        data,idat=proof_png(scratch.read_bytes())
        assert struct.unpack('>IIBB',data[16:26])==(r.resolution_x,r.resolution_y,16,2)
        entry=dict(frame=f,shot=shot,camera=cam,path=out.relative_to(dest).as_posix(),
                   bytes=len(data),sha256=sha(data),idat_sha256=idat,seconds=round(time.monotonic()-started,3))
        scratch.write_bytes(data)
        log['frames'][key]=entry
        new=record.with_suffix('.new')
        new.write_text(json.dumps(log,indent=2,sort_keys=True)+'\n',encoding='utf-8')
        new.replace(record)
        scratch.replace(out)
        print('MR FRAME',f,shot,len(data),entry['seconds'],round(time.monotonic()-run_start,2),flush=True)
if __name__=='__main__':
    main(sys.argv[sys.argv.index('--')+1:])
