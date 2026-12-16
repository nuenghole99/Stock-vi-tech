# Build the narration track from scene-level F5-TTS passages.
# Fixes found in analysis of v1: per-line generation (choppy prosody), clipped word onsets,
# 15 dB loudness jumps between lines, metallic comb echo, too-fast pace with no storyteller pauses,
# and music ducking that pumped. Steps:
#  1. pick the best take of each passage (Whisper accuracy, names heard right)
#  2. split it into lines at word gaps (Whisper word timestamps + energy minimum)
#  3. even loudness, soft fades, warm EQ, small-room convolution reverb (door voice: muffled)
#  4. lay lines out with storyteller pauses; stretch the edit (time warp) where the voice needs room
#  5. write warp.json + subtitles (story time) into scene.html, mix with ducked score
import json, re, subprocess, wave, difflib, os
import numpy as np
from faster_whisper import WhisperModel

SR = 44100
TMP = '/tmp/claude-0/s/217357457860/scratchpad/bv'
os.makedirs(TMP, exist_ok=True)
P = json.load(open('passages.json', encoding='utf-8'))
LINES = {l['id']: l for l in json.load(open('lines.json', encoding='utf-8'))}
norm = lambda s: re.sub(r'[^฀-๿]', '', s.replace('สะเบียง', 'เสบียง'))
spoken = lambda s: norm(s)

def rd(p):
    w = wave.open(p); x = np.frombuffer(w.readframes(w.getnframes()), '<i2').astype(np.float64) / 32768
    return x if w.getnchannels() == 1 else x.reshape(-1, w.getnchannels()).mean(1)
def wr(p, x):
    w = wave.open(p, 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((np.clip(x, -1, 1) * 32767).astype('<i2').tobytes()); w.close()
def ff(src, dst, af):
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', src, '-af', af, '-ac', '1', '-ar', str(SR), dst], check=True)

model = WhisperModel("mobiuslabsgmbh/faster-whisper-large-v3-turbo", device="cpu", compute_type="int8", cpu_threads=4)
def asr(path):
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', path, '-ac', '1', '-ar', '16000', TMP + '/a16.wav'], check=True)
    w = wave.open(TMP + '/a16.wav'); a = np.frombuffer(w.readframes(w.getnframes()), '<i2').astype(np.float32) / 32768
    segs, _ = model.transcribe(a, language='th', beam_size=1, word_timestamps=True)
    words = [w for s in segs for w in s.words]
    return ''.join(w.word for w in words), words

# ---------- 1. choose takes ----------
chosen = {}
for p in P:
    best = None
    for v in 'abc':
        f = f"vo/p_{p['pid']}_{v}.wav"
        if not os.path.exists(f): continue
        hyp, words = asr(f)
        sc = difflib.SequenceMatcher(None, spoken(p['text']), norm(hyp)).ratio()
        for name in ('อาคุง', 'ปู่ชิว'):
            if name in p['text']: sc += 0.1 * (name[:3] in hyp or name.replace('ู่', 'ู') in hyp)
        print(p['pid'], v, round(sc, 2), hyp, flush=True)
        if best is None or sc > best[0]: best = (sc, f, words)
    chosen[p['pid']] = best

# ---------- 2/3. split into lines + process ----------
def ir(rt=0.35, lp=0.25):
    n = int(rt * SR); t = np.arange(n) / SR
    rng = np.random.default_rng(1); h = rng.standard_normal(n) * np.exp(-6.9 * t / rt)
    h = np.convolve(h, np.ones(int(lp * 40)) / int(lp * 40), 'same'); h[0] = 0
    return h / np.sqrt((h ** 2).sum())
IR_ROOM, IR_DOOR = ir(0.35), ir(0.6, 0.6)
def reverb(x, h, wet):
    n = len(x) + len(h) - 1; nf = 1 << (n - 1).bit_length()
    y = np.fft.irfft(np.fft.rfft(x, nf) * np.fft.rfft(h, nf), nf)[:len(x) + len(h)]; x2 = np.pad(x, (0, len(h)))
    y = y[:len(x2)]
    return x2 * (1 - wet) + y * wet
EQ = {'narr': "highpass=f=70,equalizer=f=160:t=q:w=1:g=2,equalizer=f=320:t=q:w=1.5:g=-1.5,equalizer=f=3000:t=q:w=1.4:g=1.5,equalizer=f=6800:t=q:w=2:g=-3",
      'shout': "highpass=f=90,equalizer=f=2500:t=q:w=1.4:g=2,equalizer=f=6800:t=q:w=2:g=-3",
      'door': "highpass=f=220,lowpass=f=1900,equalizer=f=700:t=q:w=1:g=3"}
TARGET = {'narr': -20.0, 'shout': -17.0, 'door': -23.0}   # active-speech RMS dBFS
def level(x, kind):
    e = np.sqrt(np.convolve(x ** 2, np.ones(1024) / 1024, 'same'))
    act = e > e.max() * 0.08
    rms = np.sqrt((x[act] ** 2).mean()) if act.any() else 1e-4
    y = x * 10 ** ((TARGET[kind] - 20 * np.log10(rms)) / 20)
    return np.tanh(y * 1.4) / 1.4   # soft limiter
def edges(x, fin=0.012, fout=0.07):
    a, b = int(fin * SR), int(fout * SR)
    x = x.copy(); x[:a] *= np.linspace(0, 1, a); x[-b:] *= np.linspace(1, 0, b) ** 2; return x
def trim(x, keep_pre=0.06, keep_post=0.12):
    e = np.sqrt(np.convolve(x ** 2, np.ones(441) / 441, 'same')); thr = e.max() * 0.02
    on = np.where(e > thr)[0]
    if not len(on): return x
    a = max(0, on[0] - int(keep_pre * SR)); b = min(len(x), on[-1] + int(keep_post * SR)); return x[a:b]

pieces = []   # (pid, line_id, audio)
for p in P:
    sc, f, words = chosen[p['pid']]
    ff(f, TMP + '/eq.wav', EQ[p['kind']])
    x = rd(TMP + '/eq.wav')
    ids = p['lines']
    cuts = [0]
    if len(ids) > 1:
        # cumulative character targets for each line boundary
        tl = [len(spoken(LINES[i]['text'])) for i in ids]; tot = sum(tl)
        cum = np.cumsum([len(norm(w.word)) for w in words]); hyp_tot = max(1, cum[-1])
        e = np.sqrt(np.convolve(x ** 2, np.ones(441) / 441, 'same'))
        for k in range(len(ids) - 1):
            frac = sum(tl[:k + 1]) / tot
            j = int(np.argmin(np.abs(cum / hyp_tot - frac)))
            j = min(j, len(words) - 2)
            t_mid = (words[j].end + words[j + 1].start) / 2
            lo, hi = int((t_mid - 0.15) * SR), int((t_mid + 0.15) * SR)
            lo, hi = max(lo, 0), min(hi, len(x) - 1)
            cuts.append(lo + int(np.argmin(e[lo:hi])) if hi > lo else int(t_mid * SR))
    cuts.append(len(x))
    for k, i in enumerate(ids):
        seg = trim(x[cuts[k]:cuts[k + 1]])
        seg = level(seg, p['kind'])
        seg = reverb(seg, IR_DOOR, 0.35) if p['kind'] == 'door' else reverb(seg, IR_ROOM, 0.10)
        pieces.append((p['pid'], i, edges(seg)))

# line 25 repeats the mother's voice behind the door (same take as line 02)
pieces.append(('P02b', '25', next(seg for pid, i, seg in pieces if i == '02')))
pieces.sort(key=lambda q: LINES[q[1]]['at'])
# ---------- 4. layout + time warp ----------
GAP_IN = 0.45    # pause between lines inside a passage (storyteller breath)
GAP_MIN = 0.35   # minimum air before a new passage
place = []; v_prev_end = 0; knots = [[0.0, 0.0]]; offset = 0.0; last_pid = None
for pid, i, seg in pieces:
    s_at = LINES[i]['at']
    d = len(seg) / SR
    if pid != last_pid:
        v = max(s_at + offset, v_prev_end + GAP_MIN)
        offset = v - s_at
        knots.append([s_at, v])
    else:
        v = v_prev_end + GAP_IN
    place.append((i, v, d, seg)); v_prev_end = v + d; last_pid = pid
VDUR = round(90 + offset + max(0, v_prev_end - (90 + offset) + 1.0), 2)
knots.append([90.0, VDUR])
# keep knots monotonic in both axes
K = []
for s, v in sorted(knots):
    if K and v < K[-1][1]: v = K[-1][1]
    if K and abs(s - K[-1][0]) < 1e-6: K[-1][1] = max(K[-1][1], v); continue
    K.append([round(s, 3), round(v, 3)])
json.dump({'knots': K, 'vdur': VDUR}, open('warp.json', 'w'))
Ks = np.array(K)
V2S = lambda v: float(np.interp(v, Ks[:, 1], Ks[:, 0]))
print('video duration', VDUR, 'knots', K)

voice = np.zeros(int(VDUR * SR) + SR)
subs = []
for i, v, d, seg in place:
    a = int(v * SR); voice[a:a + len(seg)] += seg[:len(voice) - a]
    subs.append((round(V2S(v), 2), round(V2S(v + d), 2), LINES[i]['text']))
    print(i, f'{v:6.2f}-{v + d:6.2f}', LINES[i]['text'])
voice = voice[:int(VDUR * SR)]

# ---------- 5. subtitles + mix ----------
KEY = ['ตีสาม', 'ว่างเปล่า', 'เจ็ดวัน', 'ซอมบี้ระบาด', 'วิ่ง', 'ไม่เคยหยุด', 'ดวงตาแดง', 'ก่อน', 'เงินสำรองฉุกเฉิน',
       'ตอนต่อไป', 'ซื้อเกมใหม่', 'ไม่มีใครขายให้', 'สามวันก่อน', 'อีกครั้ง', 'ต่างจังหวัด', 'อาคุง', 'ปู่ชิว']
chunks = lambda t: '|'.join(('*' if any(k in p for k in KEY) else '') + p for p in t.split(' '))
js = 'const SUB=[\n' + ',\n'.join(f" [{a},{b},'{chunks(t)}']" for a, b, t in subs) + ',\n];'
s = open('scene.html', encoding='utf-8').read()
s = re.sub(r'const SUB=\[.*?\n\];', js, s, flags=re.S)
s = re.sub(r'/\*WARP\*/.*?/\*ENDWARP\*/', '/*WARP*/const WARP=' + json.dumps({'knots': K, 'vdur': VDUR}) + ';/*ENDWARP*/', s, flags=re.S)
open('scene.html', 'w', encoding='utf-8').write(s)

subprocess.run(['python3', 'music.py'], check=True)
m = rd('music.wav'); m = np.pad(m, (0, max(0, len(voice) - len(m))))[:len(voice)]
# smooth ducking: attack 60 ms, release 450 ms, music -9 dB under the voice
act = (np.abs(voice) > 0.01).astype(float); g = np.zeros_like(act); a_c, r_c = 1 / (0.06 * SR), 1 / (0.45 * SR); y = 0
for k in range(0, len(act), 64):   # block-wise envelope follower
    tgt = act[k:k + 64].max(); y += (tgt - y) * (min(1, 64 * a_c) if tgt > y else min(1, 64 * r_c)); g[k:k + 64] = y
duck = 1 - 0.65 * g
mix = voice + m * 0.62 * duck
mix = np.tanh(mix / np.max(np.abs(mix)) * 1.1) * 0.9
wr('mix_vo.wav', mix)
print('done')
