"""Offline, frame-indexed conform. Python 3.11+ and FFmpeg with libx264.
Master and clips read the same full-resolution source frames, without temp links.
"""
from pathlib import Path
from math import log10
from array import array
import sys, argparse, csv, subprocess as sp, json, hashlib
ROOT=Path(__file__).resolve().parents[1]
FPS=24
SAMPLES=48000//FPS
def filehash(path):
    with path.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
def shots():
    with (ROOT/'shotlist.csv').open(encoding='utf-8-sig',newline='') as fp:
        jobs=list(csv.DictReader(fp))
    assert [j['id']for j in jobs]==['S01','S02','S03','S04']
    flat=[f for c in jobs for f in range(int(c['first']),int(c['last_incl'])+1)]
    assert flat==list(range(1,361))
    return jobs
def source(shot,frame,root=None):
    return (root or ROOT/'04_render')/shot/('MR_%04d.png'%frame)
def inputs(first,last):
    return [source(j['id'],f) for j in shots() for f in range(int(j['first']),int(j['last_incl'])+1) if first<=f<=last]
def ff(*args):
    return ['ffmpeg','-nostdin','-hide_banner','-loglevel','error','-y','-filter_threads','3','-threads','3',*map(str,args)]
def pipe(files,extra):
    cmd=ff('-f','image2pipe','-framerate',FPS,'-vcodec','png','-i','pipe:0',*extra)
    with sp.Popen(cmd,stdin=sp.PIPE) as worker:
        for png in files:worker.stdin.write(png.read_bytes())
        worker.stdin.close()
        if worker.wait():raise RuntimeError('Image sequence processing failed')
def video(dest,first,last,daily=False,stereo=None):
    src=inputs(first,last)
    assert len(src)==last+1-first
    audio=stereo or ROOT/'06_audio/print.wav'
    size='960:408' if daily else '1920:816'
    scale='scale='+size+':in_range=full:out_range=tv:out_color_matrix=bt709:flags=lanczos+accurate_rnd+full_chroma_int,format=yuv420p,setparams=range=limited:color_primaries=bt709:color_trc=13:colorspace=bt709'
    trim='atrim=start_sample=%d:end_sample=%d,asetpts=PTS-STARTPTS'%((first-1)*SAMPLES,last*SAMPLES)
    settings=['-crf','25','-maxrate','1800k','-bufsize','2700k'] if daily else ['-crf','15','-maxrate','10500k','-bufsize','12500k']
    if not daily:settings+=['-force_key_frames','3.5,7.25,11']
    pipe(src,['-i',audio,'-map','0:v:0','-map','1:a:0','-map_metadata','-1','-vf',scale,'-af',trim,
       '-c:v','libx264','-profile:v','high','-preset','medium','-threads','4','-g',24,'-keyint_min',1,*settings,
       '-color_range','tv','-colorspace','bt709','-color_primaries','bt709','-color_trc','iec61966-2-1',
       '-r',FPS,'-fps_mode','cfr','-video_track_timescale','24000','-c:a','aac','-b:a','128k' if daily else '224k',
       '-ar','48000','-ac',2,'-movflags','+faststart',dest])
    print('CONFORM',dest.name,len(src),'frames',dest.stat().st_size,'bytes',flush=True)
def strip(files,width,dest):
    assert files
    vf='scale=%d:%d:flags=lanczos:out_range=full,format=yuvj444p,tile=%dx1'%(width,width*17//40,len(files))
    pipe(files,['-vf',vf,'-frames:v',1,'-q:v',2,'-map_metadata','-1','-update',1,dest])
def sixteen(path):
    raw=sp.check_output(ff('-i',path,'-f','rawvideo','-pix_fmt','rgb48le','pipe:1'))
    assert len(raw)==816*1920*6
    values=array('H');values.frombytes(raw)
    if sys.byteorder!='little':values.byteswap()
    return values
def compare(a,b):
    if a.read_bytes()==b.read_bytes():
        return dict(peak=0,mse=0,psnr_db='infinite',equal_pixels=True,equal_png=True)
    q=0;peak=0
    u=sixteen(a);v=sixteen(b)
    for m,n in zip(u,v):
        diff=abs(m-n)
        if diff>peak:peak=diff
        q+=diff*diff
    mse=q/len(u)
    return dict(peak=peak,mse=round(mse,8),psnr_db=round(10*log10(65535**2/mse),5)if mse else 'infinite',equal_pixels=q==0,equal_png=False)
def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--dest',required=True,type=Path)
    cli.add_argument('--repeat',type=Path,help='Optional new renders for side-by-side checks')
    cli.add_argument('--mix',type=Path)
    opts=cli.parse_args()
    out=opts.dest/'07_output';pre=opts.dest/'08_preview'
    out.mkdir(parents=True,exist_ok=True);pre.mkdir(parents=True,exist_ok=True)
    report=[]
    for j in shots():
        sid=j['id'];a=int(j['first']);b=int(j['last_incl']);mid=(a+b)//2
        assert (b+1-a)==int(j['frames'])
        video(pre/(sid+'.mp4'),a,b,True,opts.mix)
        strip([source(sid,k)for k in (a,mid,b)],640,pre/(sid+'-contact.jpg'))
        print('CONTACT',sid,a,mid,b,flush=True)
        if opts.repeat:
            k=int(j['recheck']);original=source(sid,k);test=source(sid,k,opts.repeat)
            entry=dict(shot=sid,frame=k,source_sha256=filehash(original),repeat_sha256=filehash(test),**compare(original,test))
            strip([original,test],960,pre/(sid+'-compare.jpg'))
            report.append(entry)
            print('COMPARE',json.dumps(entry),flush=True)
    if opts.repeat:
        (pre/'repeat.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    video(out/'meridian.mp4',1,360,False,opts.mix)
    strip([source('S03',k) for k in (202,207,211,216,220)],480,pre/'transfer.jpg')
    strip([source('S03',211)],1440,pre/'cover.jpg')
if __name__=='__main__':main()
