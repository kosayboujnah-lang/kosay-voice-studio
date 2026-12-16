"""Tunisian pronunciation and the acoustic settings for Felfoul."""
from functools import lru_cache
from itertools import groupby
from pathlib import Path
import sys


# These are lexical pronunciations for the character, without changing the
# spelling in the interface, history, or API.
PHONES = {
    "فلفول": "f e l f uː l", "تفدليكة": "t f a d l iː k a",
    "أهلا": "ʔ a h l a", "إي": "ʔ iː", "بيك": "b iː k", "بيكم": "b iː k o m",
    "شنوة": "ʃ n u w w a", "شنو": "ʃ n uː", "كيفاش": "k iː f aː ʃ",
    "هوني": "h oː n i", "توا": "t a w w a", "برشا": "b a r ʃ a",
    "جيت": "ʒ iː t", "معانا": "m ʕ aː n a", "نعاونك": "n ʕ aː w n i k",
    "نلعبو": "n i l ʕ b uː", "متاعنا": "m t aː ʕ n a",
    "بلاش": "b l aː ʃ", "زادة": "z aː d a", "يعيشك": "j ʕ a j j ʃ i k",
    "يلا": "j a l l a", "هيّا": "h a j j a", "هيا": "h a j j a",
    "بخ": "b i x x", "واو": "w aː w", "ههه": "h a h a h a", "هههه": "h a h a h a",
    "عسلامة": "ʕ a s l eː m a", "لاباس": "l aː b aː s",
    "نحب": "n ħ i b b", "نجم": "n i ʒ ʒ i m", "نربح": "n i r b a ħ", "علاش": "ʕ l aː ʃ",
    "باش": "b aː ʃ", "خوفتني": "x a w w i f t n i",
    "بالحق": "b i l ħ a q q",
    "حاجة": "ħ aː ʒ a", "حاجات": "ħ aː ʒ aː t", "باهي": "b aː h i",
    "جاية": "ʒ eː j a", "الجاية": "i l ʒ eː j a", "بالخف": "b i l x a f f",
    "يزي": "j i z z i", "ياخي": "j aː x i", "هاو": "h aː w",
    "استنى": "i s t a n n a", "إستنى": "i s t a n n a",
    "خمم": "x a m m i m", "خبيت": "x a b b iː t", "لقيتها": "l q iː t h a",
    "قداش": "q a d d eː ʃ", "صغنون": "sˤ ɣ a n n uː n",
    "هاني": "h aː n i", "شنية": "ʃ n i j j a", "وين": "w iː n",
    "صحيح": "sˤ ħ iː ħ", "صغير": "sˤ ɣ iː r", "نستناو": "n i s t a n n a w",
    "معاك": "m ʕ aː k", "شفتو": "ʃ u f t u", "إمسك": "i m s i k",
}
MARKS = {",", ".", "?", "!", ";", ":", "…"}
PUNCT = {"،": ",", "؟": "?", "؛": ";"}
BOUNDARIES = {"^": "<bos>", "$": "<eos>", " ": "<sp>"}
VOWELS = {"a", "i", "u", "aː", "iː", "uː", "ɑ", "ɑː", "eː", "oː", "e", "o", "ə"}
INTERJECTIONS = {"بخ", "آه", "آآه", "آآآه", "واو", "إي", "ها"}

# F0 and vocal-tract resonances are adjusted independently. This scale is
# fixed across emotions to preserve the sound of the character.
FORMANT_SCALE = 1.18
CONTOUR_SCALE = 0.83
MALE_REFERENCE_HZ = 137.0
SOFT_FINISH = (
    "highpass=f=125,lowshelf=f=310:g=-3,"
    "equalizer=f=3400:t=q:w=0.9:g=-1.7,deesser=i=0.12:m=0.4:f=0.55,"
    "highshelf=f=6700:g=-2.1,acompressor=threshold=0.18:ratio=1.55:attack=10:release=90"
)


def normalize_letters(text):
    return text.translate(str.maketrans({"ڨ": "ق", "گ": "ك", "ڤ": "ف", "پ": "ب"}))


def phoneme_inputs(frontend, part, shaped):
    source_phrases = frontend.split_phrases(part)
    normalized = normalize_letters(part)
    result = frontend.phonemize(normalized, shaped)
    source_words = []
    for ((original, _), diacritics) in zip(source_phrases, shaped):
        original_words, marked_words = original.split(), diacritics.split()
        aligned = len(original_words) == len(marked_words)
        for index, marked in enumerate(marked_words):
            known, _ = frontend.word_phones(marked, index == 0, index == len(marked_words) - 1)
            if known:
                source_words.append(original_words[index] if aligned else marked)

    symbols, stresses = [], []
    for word, entries in groupby(result.phones, key=lambda item: item.word):
        phones = list(entries)
        if word < 0:
            for item in phones:
                symbol = BOUNDARIES.get(item.p, PUNCT.get(item.p, item.p))
                if symbol in MARKS and symbols:
                    if symbols[-1] in MARKS:
                        continue
                    if symbols[-1] == "<sp>":
                        symbols.pop()
                        stresses.pop()
                symbols.append(symbol)
                stresses.append(0)
            continue
        source = frontend.strip_marks(source_words[word]) if word < len(source_words) else ""
        if source in PHONES:
            sounds = PHONES[source].split()
            stress_equivalents = {"o": "u", "oː": "uː", "e": "i", "eː": "iː", "ə": "a"}
            stress = frontend.syllable_stress([stress_equivalents.get(sound, sound) for sound in sounds])
            symbols.extend(sounds)
            stresses.extend(int(index == stress) for index in range(len(sounds)))
        else:
            replacements = {"dʒ": "ʒ"}
            for encoded, decoded in (("ڨ", "q"), ("گ", "k"), ("ڤ", "f"), ("پ", "b")):
                if encoded in source:
                    replacements[decoded] = {"q": "ɡ", "k": "ɡ", "f": "v", "b": "p"}[decoded]
            retained = [item for item in phones if not item.optional]
            symbols.extend(replacements.get(item.p, item.p) for item in retained)
            stresses.extend(item.stress for item in retained)
    return symbols, stresses


def beat(frontend, text, style):
    """Shape short reactions and questions separately from longer lines."""
    phrases = frontend.split_phrases(text)
    if not phrases:
        return 1.0, 0.0, 1.0
    _, punct = phrases[-1]
    first_word = frontend.strip_marks(phrases[0][0].split()[0])
    if style == "surprise" and first_word in INTERJECTIONS:
        return 1.10, 1.0, 1.13
    if punct in ("?", "؟"):
        return 0.96, 0.38, 1.14
    if punct == "!":
        if style == "excited":
            return 1.08, 0.55, 1.09
        if style in ("happy", "bright", "surprise"):
            return 1.02, 0.28, 1.07
    if style == "happy" and len(text.split()) <= 4:
        return 0.98, -0.22, 1.06
    return 1.0, 0.0, 1.0


@lru_cache(maxsize=1)
def praat_backend():
    directory = str(Path(__file__).resolve().parent / "felfoul_runtime")
    sys.path.insert(0, directory)
    try:
        import parselmouth
        return parselmouth
    except ImportError:
        return None
    finally:
        sys.path.remove(directory)


def soften_samples(samples, sample_rate, semitones):
    """Re-center the voiced contour and shorten the tract independently."""
    import numpy as np

    praat = praat_backend()
    if praat is None or len(samples) < sample_rate * 0.085:
        return samples, fallback_filter(sample_rate, semitones)
    try:
        sound = praat.Sound(samples.astype(np.float64), sampling_frequency=sample_rate)
        pitch = sound.to_pitch_ac(time_step=0.01, pitch_floor=78, pitch_ceiling=335)
        voiced = pitch.selected_array["frequency"]
        voiced = voiced[voiced > 0]
        if voiced.size < 4:
            return samples, fallback_filter(sample_rate, semitones)
        median = float(np.median(voiced))
        target = MALE_REFERENCE_HZ * 2 ** (semitones / 12) * (median / MALE_REFERENCE_HZ) ** 0.42
        rendered = praat.praat.call(
            [sound, pitch], "Change gender", FORMANT_SCALE, target, CONTOUR_SCALE, 1.0,
        )
        wave = rendered.values.reshape(-1).astype("<f4")
        if not wave.size or not np.isfinite(wave).all():
            return samples, fallback_filter(sample_rate, semitones)
        return wave, SOFT_FINISH
    except praat.PraatError:
        return samples, fallback_filter(sample_rate, semitones)


def fallback_filter(sample_rate, semitones):
    new_rate = round(sample_rate * FORMANT_SCALE)
    rate_ratio = new_rate / sample_rate
    pitch = 2 ** (semitones / 12) / rate_ratio
    return (
        f"asetrate={new_rate},aresample={sample_rate},"
        f"rubberband=tempo={1 / rate_ratio:.8f}:pitch={pitch:.8f}:formant=preserved:"
        "transients=mixed:detector=soft:smoothing=on:pitchq=quality,"
        + SOFT_FINISH
    )
