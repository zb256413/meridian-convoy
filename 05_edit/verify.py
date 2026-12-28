"""File health, delivery-to-source conformity and sample-accurate audio checks.
Run from a regular Python 3.11+ installation with FFmpeg and ffprobe on PATH.
"""
from pathlib import Path
import sys
sys.dont_write_bytecode=True
from assembly import *
from fractions import Fraction
import io, zlib, wave, tempfile, math, re
def png(path):
    b=path.read_bytes()
    assert b.startswith(b'\x89PNG\r\n\x1a\n')
    blocks=[];offset=8
    while offset<len(b):
        n=int.from_bytes(b[offset:offset+4],'big')
        item=b[offset+4:offset+n+8]
        assert len(item)==n+4 and zlib.crc32(item)==int.from_bytes(b[offset+n+8:offset+n+12],'big')
        tag=item[:4]
        assert tag in (b'IHDR',b'IDAT',b'IEND',b'gAMA',b'sRGB',b'cHRM',b'pHYs')
        if tag==b'IDAT':blocks.append(item[4:])
        if tag==b'IHDR':assert item[4:]==bytes.fromhex('00000780000003301002000000')
        offset+=n+12
    assert offset==len(b) and tag==b'IEND' and b[12:16]==b'IHDR'
    pixels=b''.join(blocks)
    assert len(zlib.decompress(pixels))==816*(1+1920*6)
    return hashlib.sha256(b).hexdigest(),hashlib.sha256(pixels).hexdigest()
def verify_sources():
    D=ROOT/'04_render'
    report=json.loads((D/'render.json').read_text(encoding='utf-8'))
    assert report['profile']['project_sha256']==filehash(ROOT/'01_project/meridian.blend')
    paths=inputs(1,360)
    assert sorted(D.rglob('*.png'))==paths
    assert list(report['frames'])==['%04d'%i for i in range(1,361)]
    values=set();total=0
    for k,path in enumerate(paths,1):
        line=report['frames']['%04d'%k]
        assert path==D/line['path'] and line['frame']==k and line['shot']==path.parent.name
        assert line['camera']==next(row['camera']for row in shots() if row['id']==line['shot'])
        h,p=png(path)
        assert h==line['sha256'] and p==line['idat_sha256'] and p not in values
        values.add(p)
        total+=path.stat().st_size
    print('PNG16',len(values),'unique compressed payloads',total,'bytes',flush=True)
def stereo(name):
    with wave.open(str(ROOT/'06_audio'/(name+'.wav')),'rb') as fp:
        assert tuple(fp.getparams()[:5])==(2,2,48000,720000,'NONE')
        v=array('h');v.frombytes(fp.readframes(720000))
        if sys.byteorder!='little':v.byteswap()
        return v
def mix():
    stems=[stereo(k)for k in ['motor','gravel','air','flask']]
    printed=stereo('print')
    delta=max(abs(p-a-b-c-d)for p,a,b,c,d in zip(printed,*stems))
    assert delta<=3 and max(map(abs,printed))<32500
    print('PRINT',len(printed)//2,'stereo sample pairs, maximum PCM sum error',delta,flush=True)
    return printed
def sim(video,files,w,h):
    chain=('[0:v]scale=%s:%s:in_range=full:out_range=tv:out_color_matrix=bt709:flags=lanczos+accurate_rnd+full_chroma_int,format=yuv420p,settb=1/24,setpts=N[a];'
      '[1:v]settb=1/24,setpts=N[b];[a][b]ssim=stats_file=-:shortest=1[test]')%(w,h)
    cmd=ff('-f','image2pipe','-framerate','24','-vcodec','png','-i','pipe:0','-threads','2','-i',video,
        '-filter_complex_threads','3','-filter_complex',chain,'-map','[test]','-f','null','-')
    with tempfile.TemporaryFile() as fp:
        with sp.Popen(cmd,stdin=sp.PIPE,stdout=fp)as worker:
            for p in files:worker.stdin.write(p.read_bytes())
            worker.stdin.close()
            assert worker.wait()==0
        fp.seek(0)
        scores=[float(a) for a in re.findall(rb'All:([\d.]+)',fp.read())]
    assert len(scores)==len(files)
    return scores
def verify_video(p,a,b,w,h,mixdata):
    count=b+1-a
    streams=json.loads(sp.check_output(['ffprobe','-v','error','-of','json','-show_streams','-count_frames',str(p)]))['streams']
    assert len(streams)==2
    picture,sound=streams
    assert picture['codec_name']=='h264' and picture['pix_fmt']=='yuv420p' and picture['width']==w and picture['height']==h
    assert (picture['color_range'],picture['color_space'],picture['color_primaries'],picture['color_transfer'])==('tv','bt709','bt709','iec61966-2-1')
    assert picture['r_frame_rate']==picture['avg_frame_rate']=='24/1' and picture['nb_read_frames']==str(count)
    assert sound['codec_name']=='aac' and sound['channels']==2 and sound['sample_rate']=='48000'
    for stream in streams:
        assert stream['start_pts']==0 and stream['duration_ts']*Fraction(stream['time_base'])==Fraction(count,24)
    timestamps=json.loads(sp.check_output(['ffprobe','-v','error','-of','json','-select_streams','v:0','-show_frames','-show_entries','frame=pts,key_frame',str(p)]))['frames']
    assert [j['pts']*Fraction(picture['time_base'])for j in timestamps]==[Fraction(i,24)for i in range(count)]
    if count==360:assert all(timestamps[k]['key_frame'] for k in (0,84,174,264))
    payload=sp.check_output(ff('-i',p,'-an','-f','framehash','-hash','sha256','pipe:1'))
    hashes=[line.split(b',')[-1].strip() for line in payload.splitlines()if line and not line.startswith(b'#')]
    assert len(hashes)==len(set(hashes))==count
    audio=sp.check_output(ff('-i',p,'-vn','-f','s16le','pipe:1'))
    v=array('h');v.frombytes(audio)
    if sys.byteorder!='little':v.byteswap()
    base=mixdata[(a-1)*4000:b*4000]
    assert len(base)<=len(v)<len(base)+2048
    v=v[:len(base)]
    dot=sum(x*y for x,y in zip(base,v))
    corr=dot/math.sqrt(sum(x*x for x in base)*sum(y*y for y in v))
    scores=sim(p,inputs(a,b),w,h)
    avg=sum(scores)/count
    print('CONFORM',p.name,'range',a,b,'decoded_unique',len(set(hashes)),'ssim_mean',round(avg,6),
        'ssim_min',min(scores),'at',a+scores.index(min(scores)),'pcm_corr',round(corr,5),flush=True)
    assert corr>.94 and avg>(.97 if w==1920 else .91) and min(scores)>(.91 if w==1920 else .82)
def verify_repeat():
    p=ROOT/'08_preview'
    checks=json.loads((p/'repeat.json').read_text(encoding='utf-8'))
    assert len(checks)==4
    for j,item in zip(shots(),checks):
        assert item['frame']==int(j['recheck']) and item['shot']==j['id']
        assert item['source_sha256']==filehash(source(j['id'],int(j['recheck'])))
        assert (item['equal_pixels'] or item['psnr_db']>42)
        for part in ('compare','contact'):
            assert (p/(j['id']+'-'+part+'.jpg')).stat().st_size>10000
    print('RECHECK log',[i['frame']for i in checks], 'same pixel counts',sum(i['equal_pixels']for i in checks))
def main():
    if not __debug__:raise RuntimeError('Run Python without -O.')
    verify_sources()
    m=mix()
    verify_video(ROOT/'07_output/meridian.mp4',1,360,1920,816,m)
    for j in shots():
        verify_video(ROOT/'08_preview'/(j['id']+'.mp4'),int(j['first']),int(j['last_incl']),960,408,m)
    verify_repeat()
    print('MERIDIAN MEDIA PASS')
if __name__=='__main__':main()
