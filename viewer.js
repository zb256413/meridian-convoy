'use strict';
const shots=[
 ['S01',1,84,'合流','两车合流。镜头从上方下沉，落在橙车前侧。','避震声在两辆车经过同一路面时错开。',42],
 ['S02',85,174,'招呼','耳廓狐把壶举到窗边，轻轻晃了一下。','收紧景别，让红色壶盖和抛出前下沉的手腕都留在画面内。',116],
 ['S03',175,264,'传递','两扇车窗同时入画，水壶飞过车道中央。','连续拍完离手、旋转、接住与卸力，随后跟住蓝车乘客。',211],
 ['S04',265,360,'致意','浣熊抬壶致谢。镜头后退升高，重新看到整支车队。','保持橙车在左、蓝车在右，收尾时变为蓝车领行。',305]
];
const by=id=>document.getElementById(id), video=by('video'), still=by('still'), range=by('frame');
const fill=(n,l=3)=>String(n).padStart(l,'0');
const shot=n=>shots.find(s=>s[1]<=n && n<=s[2]);
const src=n=>'04_render/'+shot(n)[0]+'/MR_'+fill(n,4)+'.png';
const clamp=x=>Math.max(1,Math.min(360,Math.round(x)));
let now=1, inspecting=false, selected=0, generation=0;
function showFrame(x){
 now=clamp(x);let s=shot(now);
 by('num').textContent=fill(now);by('shot').textContent=s[0];range.value=now;by('link').href=src(now);
 by('caption').textContent=s[0]+'　'+s[4];
 for(const b of document.querySelectorAll('[data-frame]'))b.classList.toggle('on',+b.dataset.frame===now);
}
function report(note=''){by('error').hidden=!note;by('error').textContent=note;}
function exact(on){
 inspecting=on;still.hidden=!on;generation++;
 by('pixel').textContent=on?'返回影片':'显示原帧';by('pixel').setAttribute('aria-pressed',String(on));
 if(!on){still.removeAttribute('src');return;}
 video.pause();const token=generation;still.hidden=true;
 const frame=new Image(),path=src(now);
 frame.onload=()=>{if(token===generation){still.src=path;still.hidden=false;report();}};
 frame.onerror=()=>{if(token===generation){exact(false);report('原帧没有加载，请确认已解压整个目录。');}};
 frame.src=path;
}
function seek(n){
 video.pause();showFrame(n);
 if(Number.isFinite(video.duration))video.currentTime=(now-1+.18)/24;
 if(inspecting)exact(true);
}
function timeclock(time){showFrame(Math.floor(time*24+.0001)+1);}
function follow(){
 if('requestVideoFrameCallback' in video){
  function receive(t,meta){if(!video.paused&&!inspecting)timeclock(meta.mediaTime);video.requestVideoFrameCallback(receive);}
  video.requestVideoFrameCallback(receive);
 }else video.addEventListener('timeupdate',()=>{if(!video.paused)timeclock(video.currentTime);});
}
video.addEventListener('loadedmetadata',()=>{if(now>1)video.currentTime=(now-1+.18)/24;});
video.addEventListener('play',()=>{if(inspecting)exact(false);by('play').textContent='Ⅱ 暂停';report();});
video.addEventListener('pause',()=>{by('play').textContent='▶ 播放';if(!inspecting)timeclock(video.currentTime);});
video.addEventListener('seeked',()=>{if(!inspecting)timeclock(video.currentTime);});
video.addEventListener('ended',()=>showFrame(360));
video.addEventListener('error',()=>report('浏览器无法播放时，可下载 MP4 或直接查看 PNG 原帧。'));
function toggle(){
 if(video.paused){
  if(inspecting)exact(false);
  if(video.ended||now===360)seek(1);
  video.play().catch(()=>report('请用影片自带的控件播放。'));
 }else video.pause();
}
by('play').onclick=toggle;
by('pixel').onclick=()=>exact(!inspecting);
by('prev').onclick=()=>seek(now-1);
by('next').onclick=()=>seek(now+1);
range.oninput=e=>seek(Number(range.value));
for(const button of document.querySelectorAll('[data-frame]'))button.onclick=()=>seek(Number(button.dataset.frame));
document.addEventListener('keydown',e=>{
 if(e.altKey||e.ctrlKey||e.metaKey||e.target.closest('input,button,a,summary,video'))return;
 if(e.code==='ArrowLeft'||e.code==='ArrowRight'){e.preventDefault();seek(now+(e.code==='ArrowRight'?1:-1));}
 if(e.code==='Space'){e.preventDefault();toggle();}
});
function make(tag,into,text){
 const el=document.createElement(tag);if(text!==undefined)el.textContent=text;into.appendChild(el);return el;
}
[202,207,211,216,220].forEach((n,i)=>{
 let a=make('a',by('keys'));a.href=src(n);a.target='_blank';a.rel='noopener';
 let crop=make('div',a),img=make('img',crop);img.src='08_preview/transfer.jpg';img.alt='';img.style.transform='translateX('+(-20*i)+'%)';
 let caption=make('span',a);
 make('b',caption,'F'+n).className='mono';
 make('b',caption,['离手','上升','顶点','下降','接住'][i]);
});
shots.forEach(([s,a,b,title],i)=>{
 const button=make('button',by('tabs'));button.onclick=()=>tab(i);
 const label=make('small',button,s);make('i',label,' / ');make('em',label,fill(a)+'–'+fill(b));make('span',button,title);
});
function tab(i){
 selected=i;
 [...by('tabs').children].forEach((el,n)=>{el.classList.toggle('on',n===i);el.setAttribute('aria-pressed',String(i===n));});
 const [id,start,end,title,desc,detail,check]=shots[i];
 const base='08_preview/'+id;
 by('contacts').src=base+'-contact.jpg';by('contacts').alt=title+'的首、中、尾三帧';
 by('pair').src=base+'-compare.jpg';by('cmptext').textContent='F'+fill(check)+'　左侧为交付帧，右侧为重新打开工程后独立渲染的同帧。并排图仅供目测，数值对比在缩小前完成。';
 by('notes').replaceChildren();
 [start,Math.floor((start+end)/2),end].forEach((n,j)=>{
  const a=make('a',by('notes'),['首','中','尾'][j]+'帧　F'+fill(n)+' ↗');
  a.href=src(n);a.target='_blank';a.rel='noopener';
 });
 by('role').textContent=desc;by('idea').textContent=detail;
 by('daily').href=base+'.mp4';
}
by('locate').onclick=()=>{seek(shots[selected][1]);document.querySelector('.screen').scrollIntoView({block:'center'});};
showFrame(1);tab(0);follow();
