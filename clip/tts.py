"""สร้างเสียงพากย์ภาษาไทยจาก voiceover.json แล้ววางแต่ละประโยคตรงเวลาเริ่มฉาก -> voice.wav

วิธีใช้:  python3 tts.py <โฟลเดอร์โมเดล>
โมเดล:   Meta MMS-TTS ภาษาไทย (รุ่น ONNX: siridech/mms-tts-tha-onnx บน Hugging Face)
          ต้องมีไฟล์ model.onnx และ vocab.json   |   pip install onnxruntime numpy
หมายเหตุ: โมเดลนี้อนุญาตแบบ CC-BY-NC 4.0 (ห้ามใช้เชิงพาณิชย์)
          อ่านได้แค่ตัวอักษรไทย -> ตัวเลข/อังกฤษให้เขียนเป็นคำอ่าน เช่น "วีไอ", "อีเอ็มเอ"
"""
import json, sys, wave, subprocess
from pathlib import Path
import numpy as np
import onnxruntime as ort

HERE = Path(__file__).parent
model_dir = Path(sys.argv[1])
vocab = json.load(open(model_dir / "vocab.json", encoding="utf-8"))
sess = ort.InferenceSession(str(model_dir / "model.onnx"))
SR = 16000


def speak(text):
    ids = [vocab[c] for c in text.lower() if c in vocab]
    blank = [0] * (2 * len(ids) + 1)          # add_blank แบบ VITS: แทรก pad ระหว่างทุกตัวอักษร
    blank[1::2] = ids
    x = np.array([blank], dtype=np.int64)
    wav = sess.run(["waveform"], {"input_ids": x, "attention_mask": np.ones_like(x)})[0][0]
    return wav / max(1e-6, np.abs(wav).max()) * 0.9


lines = json.load(open(HERE / "voiceover.json", encoding="utf-8"))
tmp = HERE / "vo_tmp"; tmp.mkdir(exist_ok=True)
inputs, filters = [], []
for i, ln in enumerate(lines):
    wav = speak(ln["text"])
    length = len(wav) / SR
    room = ln["end"] - ln["start"] - 0.3
    f = tmp / f"{i}.wav"
    with wave.open(str(f), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((wav * 32767).astype(np.int16).tobytes())
    tempo = max(1.0, min(2.0, length / room)) * ln.get("speed", 1.0)   # ยาวเกินฉาก -> เร่งให้พอดี
    print(f"ฉาก {i+1}: {length:.1f} วิ (ช่องว่าง {room:.1f} วิ) speed x{tempo:.2f}")
    inputs += ["-i", str(f)]
    filters.append(f"[{i}]atempo={tempo:.3f},adelay={int((ln['start']+0.15)*1000)}:all=1[a{i}]")

mix = "".join(f"[a{i}]" for i in range(len(lines)))
filters.append(f"{mix}amix=inputs={len(lines)}:normalize=0,apad[out]")
total = max(l["end"] for l in lines)
subprocess.run(["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", ";".join(filters),
                "-map", "[out]", "-t", str(total), "-ar", "44100", str(HERE / "voice.wav")], check=True)
print("เสร็จแล้ว -> voice.wav")
