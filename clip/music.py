# Generates a simple royalty-free backing track + SFX for the clip (60 s).
import numpy as np, wave
SR=44100; D=60; N=SR*D; t=np.arange(N)/SR
out=np.zeros(N)
bpm=100; beat=60/bpm
def note(f): return 440*2**((f-69)/12)
def add(sig,start):
    i=int(start*SR); j=min(N,i+len(sig)); out[i:j]+=sig[:j-i]
# chords: Am F C G (2 bars each = 8 beats)
prog=[[57,60,64],[53,57,60],[48,55,60],[55,59,62]]
L=8*beat
for k in range(int(D/L)+1):
    ch=prog[k%4]; n=int(L*SR); tt=np.arange(n)/SR
    env=np.minimum(1,tt/0.6)*np.minimum(1,(L-tt)/0.6)
    pad=sum(np.sin(2*np.pi*note(m)*tt)+.3*np.sin(2*np.pi*note(m)*2*tt) for m in ch)*env*.035
    bass=np.zeros(n)
    for b in range(8):
        i=int(b*beat*SR); m=int(beat*SR*.9); bt=np.arange(m)/SR
        bass[i:i+m]+=np.sin(2*np.pi*note(ch[0]-12)*bt)*np.exp(-bt*3)*.12
    add(pad+bass,k*L)
# drums
kt=np.arange(int(.35*SR))/SR
kick=np.sin(2*np.pi*(50+90*np.exp(-kt*25))*kt)*np.exp(-kt*9)*.45
rng=np.random.default_rng(1)
ht=np.arange(int(.06*SR))/SR
hat=rng.standard_normal(len(ht))*np.exp(-ht*70)*.05
hat=np.diff(hat,prepend=0)
b=0
while b*beat<D:
    if b*beat>0.9: add(kick,b*beat)
    add(hat,b*beat+beat/2); b+=1
# whoosh at scene changes
def whoosh(at):
    n=int(.5*SR); x=rng.standard_normal(n); tt=np.arange(n)/SR
    y=np.convolve(x,np.ones(30)/30,'same')*np.sin(np.pi*tt/.5)**2*.35; add(y,at-.25)
def pop(at,f=880):
    n=int(.18*SR); tt=np.arange(n)/SR
    y=np.sin(2*np.pi*(f*(1+.6*np.exp(-tt*30)))*tt)*np.exp(-tt*18)*.25; add(y,at)
for s in [6,11,24,33,44,53]: whoosh(s)
for a in [1.3,3.3,4.1,6.4,7.4,15.4,19.4,21.7,24.4,25.4,28.7,29.5,36,40.3,46.4,48.6,53.4,54.2,57.2]: pop(a)
fade=np.minimum(1,(D-t)/1.5); out*=fade
out=out/np.max(np.abs(out))*.8
w=wave.open('music.wav','wb');w.setnchannels(1);w.setsampwidth(2);w.setframerate(SR)
w.writeframes((out*32767).astype('<i2').tobytes());w.close()
