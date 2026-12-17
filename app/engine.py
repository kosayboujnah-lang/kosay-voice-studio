"""Local-only synthesis, voice processing and audio encoding."""
from dataclasses import dataclass
from functools import lru_cache
from io import BytesIO
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import unicodedata
import wave

from voices import CATALOG_STYLES, VOICE_BY_ID, Voice

ROOT = Path(__file__).resolve().parent
RUNTIME = Path(os.environ.get("KOSAY_RUNTIME_DIR", ROOT / "runtime")).resolve()
sys.path.insert(0, str(RUNTIME))
SAMPLE_RATE = 24000
TEXT_LIMIT = 2400
TINY_MODEL = ROOT / "models" / "arabic" / "onnx" / "model.onnx"
FELFOUL_MODEL = ROOT / "models" / "felfoul" / "onnx" / "model.onnx"
TASHKEEL_MODELS = ROOT / "catt_tashkeel" / "onnx_models" / "ed_model"
FFMPEG = os.environ.get("KOSAY_FFMPEG") or shutil.which("ffmpeg")
CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

if not FFMPEG:
    installed_paths = ROOT / "system-paths.json"
    if installed_paths.is_file():
        candidate = Path(json.loads(installed_paths.read_text(encoding="utf-8"))["ffmpeg"])
        FFMPEG = str(candidate) if candidate.is_file() else None


class SpeechError(ValueError):
    """An input or setup error suitable for display to the user."""


@dataclass(frozen=True)
class Request:
    text: str
    voice: Voice
    speed: float
    pitch: float
    style: str
    clone: str = ""  # id of a personal voice (local tone colour), optional


def read_number(value, name, minimum, maximum):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise SpeechError(f"{name} يجب أن تكون قيمة رقمية.")
    if not minimum <= value <= maximum:
        raise SpeechError(f"{name} يجب أن تكون بين {minimum} و{maximum}.")
    return float(value)


def parse_request(data):
    text = data.get("text")
    if not isinstance(text, str) or not text.strip():
        raise SpeechError("أدخل نصًا لتوليد الصوت.")
    if len(text) > TEXT_LIMIT:
        raise SpeechError(f"الحد الأقصى {TEXT_LIMIT} حرفًا لكل طلب.")
    text = "".join(ch for ch in text if ch in "\n\t" or not unicodedata.category(ch).startswith("C")).strip()
    if not text:
        raise SpeechError("أدخل حروفًا أو أرقامًا يمكن نطقها.")
    voice_id = data.get("voice", "adam")
    voice = VOICE_BY_ID.get(voice_id) if isinstance(voice_id, str) else None
    if voice is None:
        raise SpeechError("معرّف الشخصية الصوتية غير صالح.")
    style = data.get("style", "natural")
    if not isinstance(style, str) or style not in voice.styles:
        raise SpeechError("هذه النبرة غير متوفرة للصوت المختار.")
    speed = read_number(data.get("speed", 1), "السرعة", 0.65, 1.6)
    pitch = read_number(data.get("pitch", 0), "الطبقة", -6, 6)
    clone = data.get("clone") or ""
    if clone and (not isinstance(clone, str) or not re.fullmatch(r"[0-9a-f]{32}", clone) or not (CLONES_DIR / clone / "timbre.npy").is_file()):
        raise SpeechError("الصوت الشخصي غير موجود. اختره من جديد.")
    return Request(text, voice, speed, pitch, style, clone)


def model_files_ready():
    models = (TINY_MODEL, FELFOUL_MODEL, FELFOUL_MODEL.with_suffix(".json"),
              TASHKEEL_MODELS / "encoder.onnx", TASHKEEL_MODELS / "decoder.onnx")
    piper = tuple(ROOT / "models" / lang / f"voice{ext}"
                  for lang in ("clartts", "french", "english") for ext in (".onnx", ".onnx.json"))
    return all(file.is_file() for file in models + piper) and (RUNTIME / "onnxruntime").is_dir()


def ort_session(model):
    import onnxruntime as ort

    settings = ort.SessionOptions()
    settings.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
    settings.intra_op_num_threads = 2
    settings.inter_op_num_threads = 1
    settings.use_deterministic_compute = True
    return ort.InferenceSession(str(model), settings, providers=["CPUExecutionProvider"])


@lru_cache(maxsize=1)
def arabic_session():
    return ort_session(TINY_MODEL)


@lru_cache(maxsize=1)
def felfoul_session():
    metadata = json.loads(FELFOUL_MODEL.with_suffix(".json").read_text(encoding="utf-8"))
    return ort_session(FELFOUL_MODEL), {symbol: index for index, symbol in enumerate(metadata["symbols"])}


@lru_cache(maxsize=1)
def diacritizer():
    from catt_tashkeel import CATTEncoderDecoder

    return CATTEncoderDecoder(str(TASHKEEL_MODELS / "encoder.onnx"), str(TASHKEEL_MODELS / "decoder.onnx"))


@lru_cache(maxsize=1)
def piper_voice(model):
    from piper_tts import PhonemeType, PiperConfig, PiperVoice

    directory = ROOT / "models" / model
    config = PiperConfig.from_dict(json.loads((directory / "voice.onnx.json").read_text(encoding="utf-8")))
    if config.phoneme_type != PhonemeType.ESPEAK:
        raise SpeechError("صوت Piper يحتاج إلى نمط نطق محلي من نوع eSpeak.")
    return PiperVoice(ort_session(directory / "voice.onnx"), config, download_dir=directory, use_tashkeel=False)


STUDIO_NAMES = {
    r"\bk(o|u)say\s+studio\b": "كُوسَايْ سْتُودْيُو",
    r"\btfadlika\b": "تْفَدْلِيكَة",
    r"\bdurus\s+revision\b": "دُرُوسْ رِيفِيزْيُونْ",
    r"\bfelfoul\b": "فِلْفُولْ",
    r"\bkozi\b": "كُوزِي",
}
TUNISIAN_WORDS = {
    "أهلا": "أَهْلًا", "بيكم": "بِيكُمْ", "بيك": "بِيكْ", "فلفول": "فِلْفُولْ",
    "كوزي": "كُوزِي", "كوساي": "كُوسَايْ", "ستوديو": "سْتُودْيُو", "تفدليكة": "تْفَدْلِيكَة",
    "ريفزيون": "رِيفِيزْيُونْ", "ريفيزيون": "رِيفِيزْيُونْ", "تونس": "تُونِسْ",
    "تعالوا": "تْعَالَوْا", "نوريكم": "نْوَرِّيكُمْ", "متاعنا": "مْتَاعْنَا", "هوني": "هُونِي",
    "نصنعو": "نِصْنَعُو", "شنوة": "شْنُوَّة", "شنو": "شْنُو", "برشا": "بَرْشَا", "بلاش": "بْلَاشْ",
    "توا": "تَوَّا", "يزي": "يِزِّي", "يلا": "يَلَّا", "نلعبو": "نِلْعَبُو", "بعضنا": "بَعْضْنَا",
    "نعاونك": "نْعَاوْنَكْ", "تخافش": "تْخَافْشْ", "صاحبي": "صَاحْبِي",
    "جيت": "جِيتْ", "خاطر": "خَاطِرْ", "باش": "بَاشْ", "شوفوا": "شُوفُوا",
    "العايلة": "الْعَايْلَة", "الكل": "الْكُلّ", "حاجات": "حَاجَاتْ",
    "تابعونا": "تَابْعُونَا", "تفرح": "تْفَرَّحْ", "خوفتني": "خَوَّفْتْنِي", "بخ": "بِخّ",
}
ARABIC_LETTERS = re.compile("[ء-يٱڨ]")


def split_chunks(text, limit):
    """Keep punctuation and line breaks as pause boundaries."""
    for segment in re.split(r"(?<=[.!?؟؛…])\s+|\r?\n+", text):
        line = []
        used = 0
        for word in segment.split():
            if len(word) > limit:
                raise SpeechError("توجد كلمة أطول من الحد المدعوم. قسّمها بمسافات.")
            if line and used + len(word) + 1 > limit:
                yield " ".join(line)
                line, used = [], 0
            line.append(word)
            used += len(word) + 1
        if line:
            yield " ".join(line)


def keep_supplied_marks(source, predicted, af):
    supplied = af.letters(source)
    generated = af.letters(predicted)
    if [letter for letter, _ in supplied] != [letter for letter, _ in generated]:
        return source if any(ch in af.MARKS for ch in source) else predicted
    vowels = set(af.SHORT) | set(af.TANWEEN) | {af.SUKUN}
    merged = []
    for (letter, original), (_, guess) in zip(supplied, generated):
        marks = (guess - vowels) if original & vowels else guess
        ordered = sorted(marks | original, key=unicodedata.combining)
        merged.append(letter + "".join(ordered))
    return "".join(merged)


@lru_cache(maxsize=192)
def shaped_phrase(phrase, tunisian):
    from models.arabic.code import arabic_frontend as af

    original = phrase.split()
    updated = [TUNISIAN_WORDS.get(af.strip_marks(word)) if tunisian else None for word in original]
    if all(updated):
        return " ".join(updated)
    guesses = diacritizer().do_tashkeel(af.strip_marks(phrase), verbose=False).split()
    if len(guesses) != len(original):
        guesses = original
    return " ".join(fixed or keep_supplied_marks(source, guess, af)
                    for source, guess, fixed in zip(original, guesses, updated))


def prepare_arabic(phrase, preserve_dialect_letters=False):
    from models.arabic.code.numbers import expand_numbers

    for pattern, pronunciation in STUDIO_NAMES.items():
        phrase = re.sub(pattern, pronunciation, phrase, flags=re.IGNORECASE)
    phrase = expand_numbers(phrase)
    if not preserve_dialect_letters:
        phrase = phrase.replace("ڨ", "ق").replace("گ", "ك")
    if re.search("[A-Za-z]", phrase):
        raise SpeechError("للعربية، اكتب الكلمات الأجنبية بحروف عربية أو ولّدها بمقطع فرنسي أو إنجليزي مستقل.")
    if not ARABIC_LETTERS.search(phrase):
        raise SpeechError("أدخل نصًا بأحرف عربية أو اختر صوتًا بلغة النص.")
    return phrase


def arabic_chunks(request, speed, shift, expression):
    import numpy as np
    from models.arabic.code import arabic_frontend as af, text as phonetics

    params = {
        "voice": np.array([request.voice.speaker], dtype=np.int64),
        "speed": np.array([speed], dtype=np.float32),
        "pitch_shift": np.array([shift * math.log(2) / 12], dtype=np.float32),
        "pitch_range": np.array([expression], dtype=np.float32),
    }
    tunisian = request.voice.group == "tn"
    for part in split_chunks(prepare_arabic(request.text), 124):
        phrases = af.split_phrases(part)
        shaped = [shaped_phrase(body, tunisian) for body, _ in phrases]
        try:
            phones = phonetics.phonemize(part, shaped)
        except phonetics.NothingToPronounce:
            continue
        if tunisian:
            phones = phonetics.drop(phones, {index for index, optional in enumerate(phones.optional) if optional})
        if len(phones.ids) > 500:
            raise SpeechError("الجملة كثيفة صوتيًا. أضف فواصل أو نقاطًا لتقسيمها.")
        values = {
            **params,
            "tokens": np.array([phones.ids], dtype=np.int64),
            "stress": np.array([phones.stress], dtype=np.int64),
        }
        waveform, _ = arabic_session().run(None, values)
        yield waveform.reshape(-1)


def felfoul_chunks(request, speed, shift, expression):
    import numpy as np
    import felfoul
    from models.arabic.code import arabic_frontend as af

    session, inventory = felfoul_session()
    text = prepare_arabic(request.text, preserve_dialect_letters=True)
    for part in split_chunks(text, 114):
        shaped = [shaped_phrase(felfoul.normalize_letters(body), True) for body, _ in af.split_phrases(part)]
        symbols, stress = felfoul.phoneme_inputs(af, part, shaped)
        if not any(symbol in felfoul.VOWELS for symbol in symbols):
            continue
        if len(symbols) > 500:
            raise SpeechError("الجملة كثيفة صوتيًا. أضف فواصل أو نقاطًا لتقسيمها.")
        pace, lift, variation = felfoul.beat(af, part, request.style)
        values = {
            "tokens": np.array([[inventory.get(symbol, inventory["<unk>"]) for symbol in symbols]], dtype=np.int64),
            "stress": np.array([stress], dtype=np.int64),
            "voice": np.array([request.voice.speaker], dtype=np.int64),
            "speed": np.array([speed * pace], dtype=np.float32),
            "pitch_range": np.array([expression * variation], dtype=np.float32),
        }
        waveform, _ = session.run(None, values)
        samples = waveform.reshape(-1).astype("<f4")
        samples, filtergraph = felfoul.soften_samples(samples, SAMPLE_RATE, shift + lift)
        args = ["-protocol_whitelist", "pipe", "-f", "f32le", "-ar", str(SAMPLE_RATE),
                "-ac", "1", "-i", "pipe:0", "-af", filtergraph, "-f", "f32le", "pipe:1"]
        yield np.frombuffer(ffmpeg(args, samples.tobytes()), dtype="<f4")


def piper_chunks(request, speed):
    from piper_tts import SynthesisConfig

    if request.voice.model == "clartts":
        from models.arabic.code import arabic_frontend as af

        chunks = (
            " ".join(shaped_phrase(body, False) + mark for body, mark in af.split_phrases(part))
            for part in split_chunks(prepare_arabic(request.text), 124)
        )
    elif ARABIC_LETTERS.search(request.text):
        raise SpeechError("اختر صوتًا عربيًا للنص العربي أو افصل المقاطع بلغاتها.")
    elif not any(ch.isalnum() for ch in request.text):
        raise SpeechError("أدخل حروفًا أو أرقامًا يمكن نطقها.")
    else:
        chunks = split_chunks(request.text, 280)
    voice = piper_voice(request.voice.model)
    settings = SynthesisConfig(speaker_id=request.voice.speaker, length_scale=1 / speed, normalize_audio=False)
    for part in chunks:
        for chunk in voice.synthesize(part, syn_config=settings):
            yield chunk.audio_float_array


def ffmpeg(args, audio):
    if not FFMPEG:
        raise SpeechError("يلزم FFmpeg لإتاحة معالجة صوت فلفول وأصوات Piper وتصدير MP3.")
    result = subprocess.run(
        [FFMPEG, "-hide_banner", "-nostdin", "-loglevel", "error", "-threads", "2", *args],
        input=audio, capture_output=True, timeout=100, creationflags=CREATE_NO_WINDOW,
    )
    if result.returncode:
        raise RuntimeError("FFmpeg audio processing failed: " + result.stderr.decode("utf-8", "replace").strip())
    return result.stdout


def assemble(chunks, sample_rate, pause):
    import numpy as np

    gap = np.zeros(int(sample_rate * pause), dtype=np.float32)
    trimmed = []
    for clip in chunks:
        audio = np.array(clip, dtype=np.float32, copy=True).reshape(-1)
        places = np.flatnonzero(np.abs(audio) > 0.003)
        if not places.size:
            continue
        audio = audio[max(0, places[0] - int(sample_rate * 0.02)):places[-1] + int(sample_rate * 0.04) + 1]
        ramp = min(len(audio) // 2, int(sample_rate * 0.008))
        if ramp:
            fade = np.linspace(0, 1, ramp, dtype=np.float32)
            audio[:ramp] *= fade
            audio[-ramp:] *= fade[::-1]
        if trimmed:
            trimmed.append(gap)
        trimmed.append(audio)
    if not trimmed:
        raise SpeechError("لم يولّد النموذج كلامًا لهذا النص.")
    return np.concatenate(trimmed)


# Felfoul's own timbre (v2.1): a voice fingerprint (256 numbers) taken from the character's reference recording.
# The recording itself is private and never shipped; only this fingerprint is.
FELFOUL_TIMBRE = ROOT / "models" / "felfoul" / "timbre.npy"
# Personal voices (cloned locally); the folder is set by server.py inside the user's data directory.
CLONES_DIR = Path(os.environ.get("KOSAY_DATA_DIR", ROOT / "data")).resolve() / "voices"
CLONE_POLISH = "highpass=f=70,lowpass=f=11000,deesser=i=0.3,acompressor=threshold=-20dB:ratio=2:attack=8:release=120"
FELFOUL_POLISH = ("equalizer=f=3200:t=q:w=1.2:g=1.5,highpass=f=80,lowpass=f=11000,deesser=i=0.35,"
                  "acompressor=threshold=-20dB:ratio=2.5:attack=8:release=120")


def with_timbre(audio, timbre_path, polish="", tau=0.3):
    """Give generated speech another voice's tone colour (OpenVoice V2 via ONNX Runtime, CPU only)."""
    import numpy as np
    import clone
    if not clone.available() or not Path(timbre_path).is_file():
        return audio
    se = np.load(timbre_path)
    src = clone.resample(audio, SAMPLE_RATE, clone.SR)
    out = clone.convert(src, se, tau)
    args = ["-protocol_whitelist", "pipe", "-f", "f32le", "-ar", str(clone.SR), "-ac", "1", "-i", "pipe:0"]
    if polish:
        args += ["-af", polish]
    args += ["-ar", str(SAMPLE_RATE), "-f", "f32le", "pipe:1"]
    return np.frombuffer(ffmpeg(args, out.astype("<f4").tobytes()), dtype="<f4").copy()


def generate(request):
    import numpy as np

    _, pace, offset, expression, pause = CATALOG_STYLES[request.style]
    speed = min(1.85, max(0.55, request.speed * request.voice.speed * pace))
    shift = request.pitch + request.voice.pitch + offset
    if request.voice.id == "felfoul":
        chunks = felfoul_chunks(request, speed, shift, request.voice.expression * expression)
        audio = assemble(chunks, SAMPLE_RATE, pause)
        audio = with_timbre(audio, FELFOUL_TIMBRE, FELFOUL_POLISH)
    elif request.voice.model == "arabic":
        chunks = arabic_chunks(request, speed, shift, request.voice.expression * expression)
        audio = assemble(chunks, SAMPLE_RATE, pause)
    else:
        model_rate = piper_voice(request.voice.model).config.sample_rate
        audio = assemble(piper_chunks(request, speed), model_rate, pause)
        args = ["-protocol_whitelist", "pipe", "-f", "f32le", "-ar", str(model_rate), "-ac", "1", "-i", "pipe:0"]
        if abs(shift) > 0.01:
            ratio = 2 ** (shift / 12)
            args += ["-af", f"rubberband=pitch={ratio:.7f}:formant=preserved"]
        args += ["-ar", str(SAMPLE_RATE), "-f", "f32le", "pipe:1"]
        audio = np.frombuffer(ffmpeg(args, audio.astype("<f4").tobytes()), dtype="<f4").copy()
    if request.clone:
        audio = with_timbre(audio, CLONES_DIR / request.clone / "timbre.npy", CLONE_POLISH)
    if not audio.size or not np.isfinite(audio).all():
        raise SpeechError("تعذّر توليد موجة صوتية صالحة لهذا النص.")
    peak = float(np.max(np.abs(audio)))
    if peak < 0.005:
        raise SpeechError("كان الخرج صامتًا. جرّب نصًا يحتوي كلمات.")
    audio *= 0.83 / peak
    return audio


def wav_bytes(audio):
    import numpy as np

    samples = np.rint(audio * 32767).astype("<i2")
    output = BytesIO()
    with wave.open(output, "wb") as file:
        file.setparams((1, 2, SAMPLE_RATE, 0, "NONE", "not compressed"))
        file.writeframes(samples.tobytes())
    return output.getvalue()


def export_audio(wav, fmt):
    if fmt == "wav":
        return wav
    if fmt != "mp3":
        raise SpeechError("صيغة التصدير المتاحة هي WAV أو MP3.")
    return ffmpeg(
        ["-protocol_whitelist", "pipe", "-f", "wav", "-i", "pipe:0", "-map_metadata", "-1",
         "-c:a", "libmp3lame", "-b:a", "128k", "-f", "mp3", "pipe:1"], wav,
    )


def waveform_peaks(audio, size=160):
    import numpy as np

    return [round(float(np.max(np.abs(part))), 3) if part.size else 0
            for part in np.array_split(audio, size)]
