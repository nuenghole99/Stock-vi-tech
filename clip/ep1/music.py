# Backing track + SFX for EP.1 (86 s): happy -> storm -> night -> morning -> quirky twist
import numpy as np, wave
SR=44100; D=86; N=SR*D; out=np.zeros(N); rng=np.random.default_rng(3)
def nf(m): return 440*2**((m-69)/12)
def add(sig,at,gain=1):
    i=int(at*SR); j=min(N,i+len(sig));
    if j>i: out[i:j]+=sig[:j-i]*gain
def tone(f,d,shape='sine',decay=4,vol=.1):
    tt=np.arange(int(d*SR))/SR; w=np.sin(2*np.pi*f*tt) if shape=='sine' else np.sign(np.sin(2*np.pi*f*tt))*.5
    return w*np.exp(-tt*decay)*np.minimum(1,tt/.01)*vol
SECT=[(0,26,'happy'),(26,38,'storm'),(38,50,'night'),(50,74,'happy'),(74,81,'quirky'),(81,86,'happy')]
CH={'happy':[[60,64,67],[67,71,74],[69,72,76],[65,69,72]],'storm':[[57,60,64],[53,57,60],[52,56,59],[57,60,64]],
    'night':[[57,60,64],[50,53,57],[52,55,59],[57,60,64]],'quirky':[[60,63,67],[62,65,68]]}
for a,b,mode in SECT:
    bpm={'happy':112,'storm':80,'night':70,'quirky':128}[mode]; beat=60/bpm; t=a; k=0
    while t<b:
        ch=CH[mode][(k//4)%len(CH[mode])]
        if mode in('happy','quirky'):
            # pluck arpeggio + bass + light kick
            add(tone(nf(ch[k%3]+12),beat*.9,'sine',6,.07),t); add(tone(nf(ch[(k+1)%3]+12),beat*.45,'sine',8,.05),t+beat/2)
            if k%2==0: add(tone(nf(ch[0]-12),beat*1.8,'sine',3,.13),t)
            kt=np.arange(int(.25*SR))/SR; add(np.sin(2*np.pi*(55+80*np.exp(-kt*30))*kt)*np.exp(-kt*12)*.3,t)
            if mode=='quirky': add(tone(nf(ch[2]+24),beat*.25,'square',14,.03),t+beat*.75)
        else:
            if k%4==0:
                d=beat*4; tt=np.arange(int(d*SR))/SR; env=np.minimum(1,tt/.8)*np.minimum(1,(d-tt)/.8)
                add(sum(np.sin(2*np.pi*nf(m-12)*tt) for m in ch)*env*.06,t)
            # heartbeat
            hb=np.arange(int(.2*SR))/SR; h=np.sin(2*np.pi*50*hb)*np.exp(-hb*20)*.35; add(h,t); add(h*.7,t+.22)
        t+=beat; k+=1
def noise(d,lp=30,vol=.3,env='bell'):
    n=int(d*SR); x=np.convolve(rng.standard_normal(n),np.ones(lp)/lp,'same'); tt=np.arange(n)/SR
    e=np.sin(np.pi*tt/d)**2 if env=='bell' else np.exp(-tt*3); return x*e*vol
def pop(at,f=900): tt=np.arange(int(.18*SR))/SR; add(np.sin(2*np.pi*f*(1+.6*np.exp(-tt*30))*tt)*np.exp(-tt*18)*.22,at)
for s in [6,16,19.5,23,26,38,50,62,74,81]: add(noise(.5,30,.25),s-.25)
for L in [27,31.2,35]: add(noise(2.5,6,.9,'exp'),L)              # thunder
add(noise(26-28+12+10,80,.12),28)                                   # rain bed (28-38)
for a in [7.6,12.6,16.4,17.8,19.8,21,23.2,30.5,33.5,41.5,44,47,53.3,57.2,58,62.6,67.6,70.5,75,78.2,79.2,82.6]: pop(a)
for i in range(5): pop(45.6+i*.15,1400+i*120)                         # coins
for i in range(6): pop(53+i*.12,1200+i*150)                          # sparkle back to green
tt=np.arange(int(1.2*SR))/SR; add(np.sin(2*np.pi*(700-500*tt)*tt)*np.exp(-tt*2)*.18,56.8)  # sad slide whistle
out*=np.minimum(1,(D-np.arange(N)/SR)/1.5); out=out/np.max(np.abs(out))*.85
w=wave.open('music.wav','wb');w.setnchannels(1);w.setsampwidth(2);w.setframerate(SR);w.writeframes((out*32767).astype('<i2').tobytes());w.close()
