"""Render one MP3 sample per voice into static/samples (used by the app and the website)."""
import os, sys
ROOT = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, ROOT); os.chdir(ROOT)
import engine
from voices import VOICES
only = set(sys.argv[1:])
for v in VOICES:
    if only and v.id not in only:
        continue
    audio = engine.generate(engine.parse_request({"text": v.example, "voice": v.id, "style": "felfoul" == v.id and "happy" or "natural"}))
    mp3 = engine.export_audio(engine.wav_bytes(audio), "mp3")
    open(os.path.join("static", "samples", v.id + ".mp3"), "wb").write(mp3 if isinstance(mp3, bytes) else mp3[0])
    print(v.id, "ok")
