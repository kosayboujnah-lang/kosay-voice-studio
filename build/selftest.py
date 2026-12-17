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
# v2.2: updater pieces load, Ed25519 matches RFC 8032 test 1, every phone format decodes
import updater, ed25519, subprocess, tempfile
sk = bytes.fromhex("9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60")
assert ed25519.public_key(sk).hex() == "d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a"
assert ed25519.verify(ed25519.public_key(sk), b"", ed25519.sign(sk, b""))
print("updater", updater.VERSION, "installed", updater.installed()[0])
ff = os.environ["KOSAY_FFMPEG"]
for ext, opts in [("m4a", "-c:a aac"), ("aac", "-c:a aac"), ("amr", "-ar 8000 -ac 1 -c:a libopencore_amrnb -b:a 12.2k"),
                  ("3gp", "-ar 8000 -ac 1 -c:a libopencore_amrnb -b:a 12.2k"), ("mp3", "-c:a libmp3lame"), ("ogg", "-c:a libvorbis"),
                  ("flac", "-c:a flac"), ("wav", "-c:a pcm_s16le")]:
    f = os.path.join(tempfile.gettempdir(), "kvs-fmt." + ext)
    subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "sine=f=220:d=5", *opts.split(), f], check=True)
    assert 4.5 < len(clone.decode(open(f, "rb").read())) / clone.SR < 5.5, ext
    os.remove(f)
print("phone formats OK")
print("ALL OK")
