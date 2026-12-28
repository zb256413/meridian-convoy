"""Check the delivered scene itself without importing any generator, web service or add-on."""
from pathlib import Path
import bpy as b, json, math, hashlib, sys
from mathutils import Vector as V
from bpy_extras.object_utils import world_to_camera_view
D=Path(__file__).resolve().parent
dst=D/'meridian.blend'
def report(name,value):
    print('MERIDIAN',name,json.dumps(value,sort_keys=True,ensure_ascii=False),flush=True)
def count_frames(obj):
    act=obj.animation_data.action
    return min(len(curve.keyframe_points) for curve in act.fcurves)
assert b.ops.wm.open_mainfile(filepath=str(dst),load_ui=False,use_scripts=False)=={'FINISHED'}
assert len(b.data.scenes)==1
s=b.context.scene
R=s.render
stats={k:len(getattr(b.data,k))for k in ['objects','meshes','curves','cameras','armatures','actions','materials','collections','images','libraries','texts']}
report('master',[b.app.version_string,hashlib.sha256(dst.read_bytes()).hexdigest()])
report('data',stats)
assert (s.frame_start,s.frame_end,s.frame_step,R.fps,R.fps_base)==(1,360,1,24,1)
assert (s.unit_settings.system,s.unit_settings.scale_length)==('METRIC',1.)
assert (R.resolution_x,R.resolution_y,R.resolution_percentage)==(1920,816,100)
assert (R.image_settings.file_format,R.image_settings.color_mode,R.image_settings.color_depth)==('PNG','RGB','16')
report('destination',R.filepath)
assert R.filepath.replace(chr(92),'/')=='//../04_render/S01/MR_####'
assert s.view_settings.view_transform=='AgX' and R.engine=='CYCLES'
assert s.cycles.samples==96 and s.cycles.adaptive_min_samples==32 and s.cycles.use_denoising
assert R.use_motion_blur and abs(R.motion_blur_shutter-.158)<1.e-5
assert not b.utils.blend_paths() and not stats['libraries'] and not stats['texts']
assert stats['actions']>=41 and stats['armatures']==4 and stats['cameras']==4
assert all(m.users and len(m.polygons)>0 and not m.validate(verbose=False,clean_customdata=False) for m in b.data.meshes)
assert all(not a.is_empty and a.users for a in b.data.actions)
assert all(math.isfinite(v) for a in b.data.actions for c in a.fcurves for pt in c.keyframe_points for v in pt.co)
modifiers=sorted({m.type for o in b.data.objects for m in o.modifiers})
assert not set(modifiers).intersection({'CLOTH','SOFT_BODY','FLUID','DYNAMIC_PAINT','PARTICLE_SYSTEM','OCEAN','MESH_SEQUENCE_CACHE','MESH_CACHE'})
assert not s.rigidbody_world
report('modifiers',modifiers)
marks=sorted((m.frame,m.camera.name[:3],m.camera) for m in s.timeline_markers if m.camera)
assert [(i,n)for i,n,c in marks]==[(1,'S01'),(85,'S02'),(175,'S03'),(265,'S04')]
cast={a:b.data.objects[a+' / Performance']for a in ['A','G1','B','G2']}
report('cast',{a:len(o.pose.bones)for a,o in cast.items()})
for name,o in cast.items():
    assert len(o.pose.bones)==(17 if name.startswith('G')else 27)
    assert count_frames(o)==360
    assert o.parent.name.endswith('  Suspension')
    assert {q.parent_bone for q in o.children if q.parent_type=='BONE'}<=set(o.pose.bones.keys())
    if name in 'AB':assert len([q for q in o.pose.bones if q.name.startswith('Digit ')])==10
bottle=b.data.objects['P  Solar canteen']
assert count_frames(bottle)==360 and bottle['release_frame']==202 and bottle['catch_frame']==220
assert not bottle.parent
vehicles={k:b.data.objects[k+'  Route'] for k in 'AB'}
spin={k:[b.data.objects[k+'  '+axle+' '+side] for axle in ['Front','Aft']for side in ['left','right']]for k in 'AB'}
peak={'roll_delta_m':0.,'grip_delta_m':0.,'socket_delta_m':0.,'reach_delta_m':0.,'flight_delta_m':0.,'spin_delta_rad':0.}
def bound(name,v):peak[name]=max(peak[name],abs(v))
prev={};track={'A':0.,'B':0.}
travel={k:0. for _,k,c in marks}
flask=[];spin_angles=[];margin=1.;shot_frames={k:0 for _,k,c in marks}
for f in range(1,361):
    s.frame_set(f)
    cut,code,cam=max(t for t in marks if t[0]<=f)
    assert s.camera==cam and cam.data.lens>0.
    eye=cam.matrix_world.translation
    shot_frames[code]+=1
    if f!=cut:
        speed=(eye-last).length
        assert .01<speed<2.
        travel[code]+=speed
    last=eye.copy()
    mat=bottle.matrix_world.copy()
    p=mat.translation
    # Conservative silhouette, including hook and the reinforced base. Projection, not occlusion.
    for radius,z in ((.086,.322),(.116,.122),(.116,-.172)):
        for a in (-radius,radius):
            for d in (-radius,radius):
                x,y,depth=world_to_camera_view(s,cam,mat @ V((a,d,z)))
                assert depth>0
                margin=min(margin,x,y,1-x,1-y)
    for k,v in vehicles.items():
        pos=v.matrix_world.translation
        if f>1:
            assert pos.y<prev[k].y
            track[k]+=(pos-prev[k]).length
        prev[k]=pos.copy()
        for o in spin[k]:
            bound('roll_delta_m',o.rotation_euler[0]*v['tyre_radius_m']-track[k])
    for who,rig in cast.items():
        for mount in rig.children:
            if mount.parent_type=='BONE':
                actual=mount.matrix_world.translation
                expected=rig.matrix_world @ rig.pose.bones[mount.parent_bone].head
                bound('socket_delta_m',(actual-expected).length)
        for side in ('.R','.L'):
            bones=rig.pose.bones
            for a,n,L in [('Upper','Fore',.396),('Fore','Hand',.374)]:
                bound('reach_delta_m',(bones[a+side].head-bones[n+side].head).length-L)
    if f<=202 or f>=220:
        k,side,sign=('A','.R',1) if f<=202 else ('B','.L',-1)
        arm=cast[k]
        wrist=arm.matrix_world @ arm.pose.bones['Hand'+side].head
        bound('grip_delta_m',(wrist-mat @ V((-sign*.17742,0,-.071))).length)
    if 202<=f<=220:
        flask.append(p.copy())
        axis=mat.to_3x3() @ V((1,0,0))
        spin_angles.append(math.atan2(axis.y,axis.x))
        bound('spin_delta_rad',math.remainder(spin_angles[-1]-(f-202)*math.tau/18,math.tau))
for k,p in enumerate(flask):
    u=k/18
    reference=flask[0].lerp(flask[-1],u)+V((0,0,4.905*(18/24)**2*u*(1-u)))
    bound('flight_delta_m',(p-reference).length)
report('max_errors',{k:round(v,9) for k,v in peak.items()})
report('vehicle_paths_m',{k:round(v,4) for k,v in track.items()})
report('frames',shot_frames)
report('camera_paths_m',{k:round(v,4)for k,v in travel.items()})
report('flight',dict(seconds=.75,rise_above_chord_m=round(flask[9].z-(flask[0].z+flask[-1].z)/2,6),
    samples=len(flask),turns=1,lateral_m=round(flask[-1].x-flask[0].x,4),whole_film_min_projected_flask_margin=round(margin,6)))
assert max(peak.values())<.0002 and margin>.05
assert list(shot_frames.values())==[84,90,90,96]
assert all(175<d<200 for d in track.values())
print('MERIDIAN PASS',flush=True)
