# Process F5-TTS lines (warm storyteller EQ / muffled "behind the door" voice), place them on the
# timeline, rebuild subtitles from the real line timings, and mix with the score (ducked).
import json, subprocess, wave, numpy as np, re
SR=44100; D=90
L=json.load(open('lines.json',encoding='utf-8'))
FX={'narr':"highpass=f=60,equalizer=f=140:t=q:w=1.2:g=3,equalizer=f=3200:t=q:w=1.5:g=2,acompressor=threshold=-22dB:ratio=3:attack=5:release=90,aecho=0.8:0.4:35|65:0.12|0.08",
    'shout':"highpass=f=80,equalizer=f=2500:t=q:w=1.5:g=3,acompressor=threshold=-20dB:ratio=4,volume=1.15",
    'door':"highpass=f=200,lowpass=f=1800,aecho=0.8:0.5:60|130:0.25|0.18,volume=1.0"}
TRIM="silenceremove=start_periods=1:start_threshold=-45dB,areverse,silenceremove=start_periods=1:start_threshold=-45dB,areverse"
def rd(p):
    w=wave.open(p);return np.frombuffer(w.readframes(w.getnframes()),'<i2').astype(float)/32768
vo=np.zeros(SR*D);prev=0;subs=[]
for l in L:
    out=f"vo/line_{l['id']}.wav"
    subprocess.run(['ffmpeg','-v','error','-y','-i',f"vo/raw_{l['id']}.wav",'-af',TRIM+','+FX[l['kind']]+(f",atempo={l['tempo']}" if l.get('tempo') else '')+f',aresample={SR}','-ac','1',out],check=True)
    x=rd(out);x=x/np.max(np.abs(x))*.9;d=len(x)/SR
    st=max(l['at'],prev+0.15)
    if st-l['at']>0.5: print('WARN pushed',l['id'],round(st-l['at'],2))
    i=int(st*SR);vo[i:i+len(x)]+=x[:len(vo)-i];prev=st+d
    subs.append((round(st,2),round(st+d,2),l['text']))
    print(l['id'],f'{st:5.1f}-{st+d:5.1f}',l['text'])
m=rd('music.wav');m=np.pad(m,(0,max(0,len(vo)-len(m))))[:len(vo)]
act=np.convolve((np.abs(vo)>0.02).astype(float),np.ones(SR//4)/(SR//4),'same')
mix=vo*1.0+m*(0.6-0.38*np.clip(act*3,0,1))
mix=mix/np.max(np.abs(mix))*.92
w=wave.open('mix_vo.wav','wb');w.setnchannels(1);w.setsampwidth(2);w.setframerate(SR);w.writeframes((mix*32767).astype('<i2').tobytes());w.close()
# subtitles: split on spaces, highlight key words
KEY={'ตีสาม','ว่างเปล่า','เจ็ดวัน','ซอมบี้ระบาด','วิ่ง','ไม่เคยหยุด','ดวงตาแดงคู่หนึ่ง','ก่อนวิกฤตมา','เงินสำรองฉุกเฉิน','ตอนต่อไป','ซื้อเกมใหม่','ไม่มีใครขายให้หรอก','สามวันก่อน','ตีสามอีกครั้ง','ต่างจังหวัด'}
def chunks(t):
    out=[]
    for p in t.split(' '):
        out.append(('*' if any(k in p for k in KEY) else '')+p)
    return '|'.join(out)
js='const SUB=[\n'+',\n'.join(f" [{a},{b},'{chunks(t)}']" for a,b,t in subs)+',\n];'
s=open('scene.html',encoding='utf-8').read()
s=re.sub(r'const SUB=\[.*?\n\];',js,s,flags=re.S)
open('scene.html','w',encoding='utf-8').write(s)
