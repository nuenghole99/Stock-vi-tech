# Temporary voiceover: Thai male via espeak-ng, one line per subtitle, fitted to its time slot.
import re, subprocess, wave, numpy as np, os
TMP='/tmp/claude-0/s/217357457860/scratchpad/vo'
src=open('scene.html',encoding='utf-8').read()
subs=[(float(a),float(b),t.replace('|',' ').replace('*','')) for a,b,t in re.findall(r"\[([\d.]+),([\d.]+),'([^']+)'\]",src.split('const SUB=')[1].split('];')[0])]
SR=44100; D=90; vo=np.zeros(SR*D)
def read(p):
    w=wave.open(p);x=np.frombuffer(w.readframes(w.getnframes()),'<i2').astype(float)/32768;return x
for i,(a,b,text) in enumerate(subs):
    raw=f'{TMP}/l{i}.wav'; fit=f'{TMP}/f{i}.wav'
    subprocess.run(['espeak-ng','-v','th','-s','150','-p','30','-a','180','-w',raw,text.replace('...','')],check=True)
    d=float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',raw]))
    slot=b-a-0.15; tempo=max(1.0,d/slot)
    subprocess.run(['ffmpeg','-v','error','-y','-i',raw,'-af',f'atempo={min(tempo,2.0):.3f},aresample={SR}','-ac','1',fit],check=True)
    x=read(fit); s=int((a+0.05)*SR); vo[s:s+len(x)]+=x[:len(vo)-s]
    print(f'{a:5.1f}-{b:5.1f} dur {d:4.1f}s tempo {tempo:.2f}  {text}')
m=read('music.wav'); m=np.pad(m,(0,max(0,len(vo)-len(m))))[:len(vo)]
env=np.convolve((np.abs(vo)>0.01).astype(float),np.ones(SR//5)/(SR//5),'same')  # duck music under voice
mix=vo*0.95+m*(0.55-0.3*np.clip(env*3,0,1))
mix=mix/np.max(np.abs(mix))*0.9
w=wave.open('mix_espeak.wav','wb');w.setnchannels(1);w.setsampwidth(2);w.setframerate(SR);w.writeframes((mix*32767).astype('<i2').tobytes());w.close()
