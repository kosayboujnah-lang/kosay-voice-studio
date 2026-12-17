# Self-test of the staged build with the embedded Python: python\python.exe selftest.py <stage>
import os, sys, time
ROOT = sys.argv[1]; sys.path[:0] = [ROOT, os.path.join(ROOT, "webview_lib")]
os.environ["KOSAY_FFMPEG"] = os.path.join(ROOT, "bin", "ffmpeg.exe")
os.environ["KOSAY_DATA_DIR"] = os.path.join(os.environ["TEMP"], "kvs-selftest")
import engine, server, webview, clr  # noqa
for vid, text in [("adam", "مرحبا بكم."), ("felfoul", "عسلامة!"), ("hakim", "صباح الخير."), ("pierre", "Bonjour."), ("joe", "Hello there.")]:
    t = time.time(); a = engine.generate(engine.parse_request({"text": text, "voice": vid}))
    mp3 = engine.export_audio(engine.wav_bytes(a), "mp3")
    print(vid, round(len(a) / engine.SAMPLE_RATE, 2), "s audio,", len(mp3), "mp3 bytes,", round(time.time() - t, 1), "s")
# v2.1: Felfoul timbre + a personal voice made from generated speech, then deleted
import clone, clones
assert clone.available(), "OpenVoice ONNX missing"
a = engine.generate(engine.parse_request({"text": "هذا تسجيل تجريبي طويل شوية باش نجرّبو الصوت الشخصي في البرنامج. نقرا جمل متنوّعة بهدوء ووضوح، باش البرنامج يعرف نبرة الصوت مليح.", "voice": "hakim"}))
v = clones.create("selftest", engine.wav_bytes(a))
t = time.time(); b = engine.generate(engine.parse_request({"text": "عسلامة!", "voice": "felfoul", "clone": v["id"]}))
print("clone", round(len(b) / engine.SAMPLE_RATE, 2), "s audio,", round(time.time() - t, 1), "s")
clones.delete(v["id"]); assert not clones.list(), "delete failed"
print("ALL OK")
