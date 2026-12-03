"""Transcribe a narration recording with timestamps (faster-whisper). Usage: python demo/transcribe.py <audio>"""
import json
import sys
from pathlib import Path

from faster_whisper import WhisperModel

audio = sys.argv[1]
import wave, numpy as np
with wave.open(audio) as w:
    pcm = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768
model = WhisperModel("small", device="cpu", compute_type="int8")
segs, info = model.transcribe(pcm, beam_size=5, vad_filter=True)
out = []
for s in segs:
    out.append({"start": round(s.start, 2), "end": round(s.end, 2), "text": s.text.strip()})
    print(f"[{s.start:6.1f}-{s.end:6.1f}] {s.text.strip()}", flush=True)
Path(audio).with_suffix(".segments.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print("language:", info.language)
