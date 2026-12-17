"""Personal voices: a recording the user owns becomes a local voice fingerprint (tone colour).

Everything stays in the user's data folder (KOSAY_DATA_DIR/voices/<id>/): recording.wav (optional, can be deleted on its
own), timbre.npy (256 numbers) and meta.json. Nothing is uploaded anywhere.
"""
import json
import re
import shutil
import wave
from datetime import datetime, timezone
from uuid import uuid4

import clone
import engine

MIN_SECONDS, MAX_SECONDS = 4.0, 60.0


class CloneError(engine.SpeechError):
    pass


def available():
    return clone.available()


def _dir(voice_id):
    if not re.fullmatch(r"[0-9a-f]{32}", voice_id or ""):
        raise CloneError("معرّف الصوت الشخصي غير صالح.")
    folder = engine.CLONES_DIR / voice_id
    if not folder.is_dir():
        raise CloneError("الصوت الشخصي غير موجود.")
    return folder


def list():
    engine.CLONES_DIR.mkdir(parents=True, exist_ok=True)
    out = []
    for meta in sorted(engine.CLONES_DIR.glob("*/meta.json"), key=lambda p: p.stat().st_mtime, reverse=True):
        try:
            data = json.loads(meta.read_text(encoding="utf-8"))
        except ValueError:
            continue
        data["has_recording"] = (meta.parent / "recording.wav").is_file()
        out.append(data)
    return out


def create(name, audio_bytes):
    import numpy as np
    if not available():
        raise CloneError("نموذج استنساخ الصوت غير مثبّت.")
    name = re.sub(r"[\x00-\x1f<>]", "", name).strip()[:40] or "صوتي"
    if not audio_bytes or len(audio_bytes) < 2000:
        raise CloneError("التسجيل فارغ أو قصير جدًا.")
    try:
        samples = clone.decode(bytes(audio_bytes))
    except Exception as error:
        raise CloneError("تعذّرت قراءة ملف الصوت. الصيغ المقبولة: M4A وAAC وAMR و3GP وMP3 وWAV وOGG وOPUS وFLAC.") from error
    # keep the voiced part only
    frame = 512
    rms = np.sqrt(np.convolve(samples ** 2, np.ones(frame) / frame, mode="same"))
    voiced = samples[rms > max(0.01, 0.08 * float(rms.max() or 1))]
    seconds = len(voiced) / clone.SR
    if seconds < MIN_SECONDS:
        raise CloneError(f"نحتاج {MIN_SECONDS:.0f} ثوانٍ من الكلام على الأقل (وجدنا {seconds:.1f}).")
    voiced = voiced[: int(MAX_SECONDS * clone.SR)]
    voice_id = uuid4().hex
    folder = engine.CLONES_DIR / voice_id
    folder.mkdir(parents=True)
    np.save(folder / "timbre.npy", clone.embedding(voiced).astype(np.float32))
    pcm = (np.clip(voiced, -1, 1) * 32767).astype("<i2").tobytes()
    with wave.open(str(folder / "recording.wav"), "wb") as out:
        out.setnchannels(1); out.setsampwidth(2); out.setframerate(clone.SR); out.writeframes(pcm)
    meta = {"id": voice_id, "name": name, "seconds": round(seconds, 1), "created": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    (folder / "meta.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
    return {**meta, "has_recording": True}


def recording(voice_id):
    path = _dir(voice_id) / "recording.wav"
    if not path.is_file():
        raise FileNotFoundError(voice_id)
    return path


def delete(voice_id, part="all"):
    folder = _dir(voice_id)
    if part == "recording":
        (folder / "recording.wav").unlink(missing_ok=True)
    else:
        shutil.rmtree(folder)
    return {"ok": True, "voices": list()}
