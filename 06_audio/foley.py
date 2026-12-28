"""MERIDIAN. Rebuild the four effects stems and print at 48 kHz in a directory of your choice.
No microphone, sample library or network. Time marks use picture frames, one-based.
"""
from pathlib import Path
import argparse, wave, math, json
import numpy as np
from scipy.signal import butter, sosfilt, lfilter
R=48000
N=R*15
t=np.arange(N)/R
f=1+t*24
tau=2*np.pi
random=np.random.default_rng(211601)
stems={k:np.zeros((N,2),dtype=np.float64) for k in ('motor','gravel','air','flask')}
def rms(a):return float(np.sqrt(np.mean(a*a)))
def level(a):return a/max(1.e-9,rms(a))
def bp(a,l,h):return sosfilt(butter(2,(l,h),btype='bandpass',fs=R,output='sos'),a)
def noise(n,l,h):return level(bp(random.standard_normal(n),l,h))
def drift(n,k):
    x=np.arange(0,n+k,k)
    return np.interp(np.arange(n),x,random.uniform(-1,1,len(x)))
def automation(points,d=f):
    a,b=zip(*points)
    return np.interp(d,a,b)
def put(bus,sample,p=0.,gain=1.,start=0):
    ix=slice(start,min(N,start+len(sample)))
    a=np.clip(p,-1,1)
    for i in (0,1):
        v=sample*gain*np.sqrt(.5+(i-.5)*a)
        stems[bus][ix,i]+=v[:ix.stop-start]
def sync(fr,secs):
    at=round((fr-1)*R/24)
    return at,np.arange(round(secs*R))/R
def peak(x,start,tail):return (1-np.exp(-x/start))*np.exp(-x/tail)
def roll(x,k=4):return np.sin(np.pi*x/(x[-1]+1/R))**k
def hit(bus,fr,p,power,body=147.,duration=.21,felt=.4):
    at,x=sync(fr,duration)
    a=noise(len(x),105,720)
    b=noise(len(x),1840,6210)
    thump=np.sin(tau*body*x*(1-.47*x/duration)+1.09)*peak(x,.0019,duration*.19)
    snap=peak(x,.0005,.0053)*(felt*a+.24*b)
    put(bus,thump+snap,p,power,at)
def chatter(bus,fr,p,gain):
    for k,dt in enumerate((0,.39,1.06,2.38)):
        at,x=sync(fr+dt,.077)
        h=peak(x,.00061,.009/(1+.2*k))
        y=.36*noise(len(x),1550,5530)
        for hz,a in ((667,.41),(771,.55),(1798,.22),(3159,.17),(4406,.094)):
            y+=a*np.sin(tau*hz*x*random.uniform(.962,1.056))
        put(bus,y*h,p,gain/(1+k*.39),at)
def swish(bus,fr,p,q,duration,lo,hi,gain):
    at,x=sync(fr,duration)
    a=noise(len(x),lo,hi)
    b=noise(len(x),lo*.58,hi*.48)
    u=x/duration
    put(bus,((1-u)*a+u*b)*roll(x,2.6),p+(q-p)*u,gain,at)
def slosh(fr,p,gain):
    at,x=sync(fr,.405)
    put('flask',noise(len(x),185,1144)*peak(x,.022,.076),p,gain*.76,at)
    for k in range(26):
        start=at+round((.013+(.258*random.random()**2))*R)
        freq=random.uniform(362,1750)
        x=np.arange(round(.084*R))/R
        d=peak(x,.0008,.004+.011*random.random())
        grain=np.sin(tau*freq*x*(1+random.uniform(.9,6.8)*x))
        put('flask',d*grain,p,gain*random.uniform(.12,.44),start)
def engines():
    # Slightly different four-stroke cycles. Negative pressure tail, body resonance and transmission.
    perspective=automation([(1,.24),(27,.64),(63,1.1),(82,1.4),(87,.54),(113,.47),(163,.48),
        (178,.82),(194,.9),(202,.43),(214,.34),(223,.39),(236,.73),(261,.8),(268,.45),
        (286,.46),(308,.56),(326,1.12),(342,1.02),(355,.71),(361,.42)])
    for side in (-1,1):
        rates=[(1,73),(34,94),(49,100),(57,83),(84,91),(116,84),(162,89),(196,87),(222,86),
               (252,92),(285,86),(310,84),(324,101),(329,86),(343,106),(358,97)]
        rpm=automation(rates,f-4*side)*(1+.058*side)
        rpm*=1+.019*drift(N,2045)+.007*drift(N,201)+.037*drift(N,10010)
        cycles=np.floor(np.cumsum(rpm/R))
        impulse=np.zeros(N)
        starts=np.flatnonzero(np.diff(cycles)>0)
        vals=np.array([1.,.75,.928,.81])[np.arange(len(starts))%4]
        impulse[starts]=vals*random.uniform(.55,1.22,len(starts))
        motor=level(bp(impulse,40,289))
        intake=level(bp(impulse,266,878))
        vibration=level(bp(impulse,26,110))
        tremor=np.abs(motor)
        breath=noise(N,105,493)
        fan=noise(N,300,1194)
        rattle=noise(N,880,2984)
        mix=motor*.68+.26*intake+.29*vibration+.18*rattle*(.35+.37*tremor)+.48*breath+.18*fan
        pan=side*automation([(1,.49),(65,.6),(89,.18),(166,.22),(177,.56),(256,.63),(282,.15),(310,.18),(360,.6)])
        field=automation([(1,1-.15*side),(85,1-.41*side),(167,1-.32*side),(188,1.),(246,1.),
                           (269,1+.41*side),(320,1+.39*side),(356,1+.21*side)])
        motor=level(bp(np.tanh(mix*.668),38,3200))
        put('motor',motor,pan,perspective*field*(1+.115*drift(N,1910))*.091)
        # Tread rumble, isolated grains, larger kicks aligned with keyed suspension.
        put('gravel',noise(N,450,3230),side*.66,perspective*.016*(1+.39*drift(N,1487)))
        for i in range(197):
            start=int(random.uniform(0,N-2))
            x=np.arange(int(random.uniform(80,1150)))/R
            p=side*random.uniform(.35,.86)
            put('gravel',noise(len(x),1235,7273)*peak(x,.00033,x[-1]*.26),p,
                random.uniform(.016,.09)*perspective[start],start)
        for cut in (47,95,263,324):
            fr=cut+(4 if side>0 else 0)
            hit('gravel',fr-.2,.69*side,.335,93,.172)
            hit('gravel',fr+1.8,.47*side,.157,133,.14)
            chatter('gravel',fr+.5,side*.69,.094)

def desert():
    field=automation([(1,.39),(77,1.),(90,.44),(159,.59),(177,.94),(206,.42),(222,.36),
                      (240,.77),(258,.76),(270,.38),(315,.59),(331,1.1),(360,.53)])
    for side in (-1,1):
        breath=noise(N,105,495)*.51+noise(N,505,1777)*.28+noise(N,2140,5208)*.11
        gain=.045*field*(1+.46*drift(N,8254)+.124*drift(N,649))
        put('air',breath,side*.77,gain)
    for f0,p,d in [(7,-.85,.78),(57,.74,.49),(129,-.76,.96),(184,.84,.42),(251,-.64,.51),(318,.24,.86),(342,.75,.44)]:
        swish('air',f0,p*.12,p,d,265,2895,.035)
def canteen():
    # Fabric / glove. A short dry click and air path follow the leading hand.
    for fr,p,q,sec in [(73,-.36,-.15,.37),(100,-.26,-.18,.64),(130,-.15,-.05,.36),
            (136,-.1,-.14,.27),(159,-.1,-.23,.63),(185,-.61,-.69,.4),(195,-.66,-.45,.3),
            (223,.51,.66,.27),(228,.65,.47,.32),(251,.53,.61,.44),(278,.44,.22,.55),
            (296,.23,.25,.28),(311,.25,.4,.61)]:
        swish('flask',fr,p,q,sec,625,3540,.037)
    for fr,p,g in [(104,-.25,.081),(119,-.21,.064),(142,-.19,.083),(197,-.61,.063),
                    (202,-.55,.132),(220,.47,.226),(225,.59,.09),(237,.49,.067),
                    (267,.365,.044),(292,.28,.112),(313,.34,.068)]:
        chatter('flask',fr,p,g*1.25)
    for fr,p,g in [(111,-.21,.075),(139,-.13,.077),(174,-.54,.052),(197,-.62,.067),
                 (220.52,.52,.116),(235,.58,.073),(282,.35,.081),(296,.24,.086),(320,.46,.069)]:
        slosh(fr,p,g*(1.72 if 194<fr<233 else 2.55))
    hit('flask',201.84,-.51,.241,284,.113,.24)
    swish('flask',200.8,-.65,.61,.847,282,2716,.079)
    swish('flask',206.3,-.52,.49,.421,1005,5020,.046)
    # Stopped by the glove at the exact start of frame 220.
    hit('flask',220,.521,.719,173.,.183,.332)
    hit('flask',220.39,.56,.214,302.,.115,.24)
    hit('flask',225.08,.62,.123,184.,.136)
    hit('flask',294,.24,.131,246.,.12)
    # Hollow double wall with a quicker metal tick above the body of the sound.
    for start,p,weight in [(117,-.25,.39),(142,-.18,.46),(202.1,-.52,.65),(220.34,.53,1.),(294,.24,.43)]:
        at,x=sync(start,.232)
        shell=np.zeros_like(x)
        for frequency,gain,decay in [(492.,.127,.041),(1269.,.153,.046),(2299.,.094,.026),(5076.,.032,.031)]:
            shell+=gain*np.sin(tau*x*frequency*(1+.014*np.exp(-x*94)))*peak(x,.0013,decay)
        put('flask',shell,p,weight,at)
def printmix(dest):
    dest.mkdir(exist_ok=True,parents=True)
    env=automation([(1,0.),(3.9,1.),(352,1.),(360.98,0.)])
    names=list(stems)
    for k in names:
        a=stems[k]
        # Keep each stem independently usable. No bus limiter or normalization after summing.
        for c in range(2):a[:,c]=bp(a[:,c],33,15700)*env
    mix=sum(stems.values())
    gain=.757/max(np.abs(mix).max(),max(abs(v).max() for v in stems.values()))
    stems['print']=mix
    for name,a in stems.items():
        out=dest/(name+'.wav')
        y=a*gain
        with wave.open(str(out),'wb')as w:
            w.setparams((2,2,R,N,'NONE','not compressed'))
            w.writeframes(np.rint(32767*y).astype('<i2').tobytes())
        print('FOLEY',name,'peak',round(float(np.abs(y).max()),6),'rms',round(rms(y),6))
if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--dest',type=Path,required=True)
    args=cli.parse_args()
    engines();desert();canteen();printmix(args.dest)
