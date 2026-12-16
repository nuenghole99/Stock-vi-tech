#!/usr/bin/env bash
# ทำคลิปทั้งหมดในคำสั่งเดียว:  ./make.sh <โฟลเดอร์โมเดลเสียงไทย>   (ไม่ใส่ = ได้คลิปไม่มีเสียง)
set -e
cd "$(dirname "$0")"
node render.js                                   # 1) เรนเดอร์ภาพ -> out.mp4
if [ -n "$1" ]; then
  python3 tts.py "$1"                            # 2) สร้างเสียงพากย์ -> voice.wav
  rm -rf vo_tmp
  ffmpeg -v error -y -i out.mp4 -i voice.wav -c:v copy -c:a aac -b:a 160k -shortest -movflags +faststart out_voice.mp4
  echo "คลิปพร้อมเสียง -> out_voice.mp4"         # 3) รวมภาพ + เสียง
fi
