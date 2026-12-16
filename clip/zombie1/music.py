# Score + SFX for Zombie EP.1 (90 s)
import numpy as np, wave
import json, os
SR=44100
# optional time-warp (story time -> video time) so music/SFX follow the stretched edit
W=json.load(open('warp.json')) if os.path.exists('warp.json') else {'knots':[[0,0],[90,90]],'vdur':90}
_K=np.array(W['knots'],float)
def S2V(s): return float(np.interp(s,_K[:,0],_K[:,1],right=_K[-1,1]+(s-_K[-1,0])))
D=W['vdur']; N=int(SR*D); out=np.zeros(N); rng=np.random.default_rng(5)
def nf(m): return 440*2**((m-69)/12)
def add(sig,at,gain=1):
    i=int(S2V(at)*SR); j=min(N,i+len(sig))
    if j>i: out[i:j]+=sig[:j-i]*gain
def env(n,a=.5,r=.5):
    tt=np.arange(n)/SR; d=n/SR; return np.minimum(1,tt/a)*np.minimum(1,(d-tt)/r)
def drone(a,b,notes,vol=.07):
    n=int((S2V(b)-S2V(a))*SR); tt=np.arange(n)/SR
    s=sum(np.sin(2*np.pi*nf(m)*tt+np.sin(2*np.pi*.2*tt)) for m in notes); add(s*env(n,1,1)*vol,a)
def heart(a,b,bpm=70):
    hb=np.arange(int(.2*SR))/SR; h=np.sin(2*np.pi*48*hb)*np.exp(-hb*20)*.35; t=a
    while t<b: add(h,t); add(h*.7,t+.22); t+=60/bpm
def kick(at,v=.35): kt=np.arange(int(.25*SR))/SR; add(np.sin(2*np.pi*(55+80*np.exp(-kt*30))*kt)*np.exp(-kt*12)*v,at)
def tone(f,d,dec=6,v=.07): tt=np.arange(int(d*SR))/SR; return np.sin(2*np.pi*f*tt)*np.exp(-tt*dec)*np.minimum(1,tt/.01)*v
def noise(d,lp=30,v=.3,shape='bell'):
    n=int(d*SR); x=np.convolve(rng.standard_normal(n),np.ones(lp)/lp,'same'); tt=np.arange(n)/SR
    e=np.sin(np.pi*tt/d)**2 if shape=='bell' else np.exp(-tt*4); return x*e*v
def knockS(at):
    tt=np.arange(int(.15*SR))/SR; add((np.sin(2*np.pi*120*tt)+noise(.15,8,.6,'exp')[:len(tt)])*np.exp(-tt*35)*.6,at)
def groan(at,d=1.8,f=85):
    tt=np.arange(int(d*SR))/SR; fm=f*(1+.15*np.sin(2*np.pi*3*tt)+.1*np.sin(2*np.pi*.7*tt))
    ph=np.cumsum(2*np.pi*fm/SR); s=(np.sign(np.sin(ph))*.3+np.sin(ph))*np.sin(np.pi*tt/d)**1.5
    s=np.convolve(s,np.ones(12)/12,'same')+noise(d,20,.15); add(s*.22,at)
def pop(at,f=900): tt=np.arange(int(.18*SR))/SR; add(np.sin(2*np.pi*f*(1+.6*np.exp(-tt*30))*tt)*np.exp(-tt*18)*.2,at)
# --- score
drone(0,8,[45,52,56],.06); heart(0,8,64)
drone(8,12,[57,60],.05)
beat=60/110; t=12; k=0; prog=[[60,64,67],[57,60,64],[65,69,72],[67,71,74]]
while t<25:
    ch=prog[(k//4)%4]; add(tone(nf(ch[k%3]+12),beat*.9),t); add(tone(nf(ch[(k+1)%3]+12),beat*.45,8,.05),t+beat/2)
    if k%2==0: add(tone(nf(ch[0]-12),beat*1.8,3,.12),t)
    kick(t,.28); t+=beat; k+=1
drone(25,52,[40,47,51],.07); heart(25,38,72); heart(38,52,60)
t=52; 
while t<59: kick(t,.25); t+=60/80
t=59.3
while t<66.5: kick(t,.45); add(noise(.05,2,.08,'exp'),t+60/300); t+=60/150   # chase drums
drone(59.3,66.5,[41,48,53],.08)
drone(67,79,[57,60,64],.05)
drone(79,86.5,[40,46,52],.08); heart(79,86.5,90)
drone(86.5,90,[45,52,57],.05)
# --- sfx
for k in [1.6,2.1,2.6,81.5,82,82.5]: knockS(k)
add(noise(1.2,4,.9,'exp'),5.8)                  # stinger hit
for s in [8,12,25,38,52,68,79,86.5]: add(noise(.5,30,.22),s-.25)
for i,a in enumerate([26,28.5,30.5,33,35.5]): groan(a,1.6+.3*(i%2),70+i*9)
for a in [56.5,57.4,60,62.5]: groan(a,1.4,95)
add(noise(.4,3,1.0,'exp'),66.4)                 # door slam
tt=np.arange(int(.8*SR))/SR; add(np.sin(2*np.pi*(90+30*np.sin(2*np.pi*6*tt))*tt)*np.sin(np.pi*tt/.8)*.25,45.2)  # stomach growl
add(noise(1.5,3,.8,'exp'),84.0); groan(84.2,2.2,60)
for a in [12.3,14.6,19.3,22.2,23,28.5,32.2,38.6,41.5,42.2,59.6,68.4,73.6,87.6]: pop(a)
out*=np.minimum(1,(D-np.arange(N)/SR)/1.5); out=out/np.max(np.abs(out))*.85
w=wave.open('music.wav','wb');w.setnchannels(1);w.setsampwidth(2);w.setframerate(SR);w.writeframes((out*32767).astype('<i2').tobytes());w.close()
