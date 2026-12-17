---
license: apache-2.0
language:
  - ar
  - apc
  - ajp
  - en
  - fr
pipeline_tag: text-to-speech
library_name: pytorch
tags:
  - levantine-arabic
  - syrian-arabic
  - lebanese-arabic
  - jordanian-arabic
  - palestinian-arabic
  - arabic
  - english
  - french
  - code-switching
  - text-to-speech
  - tts
  - tiny-voca
  - tiny-voca-neural
  - neural-vocoder
  - multi-speaker
  - cpu
  - trained-from-scratch
---

# tiny-voca-neural-levantine-code-switching

A **5.73M-parameter** text-to-speech model for **Levantine Arabic** (a mix of Syrian, Lebanese, Jordanian and Palestinian) **with English
or French words mixed in**, the way people in the Levant talk about work, technology and daily life ("الـ meeting تبع الـ team بكرا على Zoom",
"شكراً كتير، merci beaucoup"). Two voices, **female** (`lv_female`) and **male** (`lv_male`). It uses the **tiny-voca-neural** architecture:
the tiny-voca acoustic model with a small **neural sound generator** in place of the source-filter synthesizer. Trained from scratch, with no
pretrained weights, on 73 h of synthetic speech (two synthetic voices) after alignment checks. The speech and the texts were generated with closed-source models; the training data is not published for now. About **88× real time on one CPU thread**.

[Demo](https://huggingface.co/spaces/oddadmix/tiny-voca-neural-levantine-code-switching) · Same architecture for other dialects:
[oddadmix/tiny-voca-neural-saudi-code-switching](https://huggingface.co/oddadmix/tiny-voca-neural-saudi-code-switching),
[oddadmix/tiny-voca-neural-moroccan-code-switching](https://huggingface.co/oddadmix/tiny-voca-neural-moroccan-code-switching)

> **Based on [tiny-voca](https://huggingface.co/n4ze3m/tiny-voca) by Muhammed Nazeem ([@n4ze3m](https://huggingface.co/n4ze3m)).**
> The acoustic model and training code ([github.com/n4ze3m/tiny-voca](https://github.com/n4ze3m/tiny-voca)) are tiny-voca's, Apache-2.0.
> No tiny-voca weights were reused.

## Samples

| Text | female | male |
|---|---|---|
| أهلين! الـ order تبعك تأكّد، ورح توصلك رسالة على WhatsApp فيها الـ tracking number. | [▶](samples/lv_female_1.wav) | [▶](samples/lv_male_1.wav) |
| الـ meeting تبع الـ team بكرا الساعة عشرة على Zoom، فلا تنسى تراجع الـ slides قبله. | [▶](samples/lv_female_2.wav) | [▶](samples/lv_male_2.wav) |
| درّبنا الـ model على GPU واحد، والنتايج على الـ validation set كانت كتير منيحة. | [▶](samples/lv_female_3.wav) | [▶](samples/lv_male_3.wav) |
| صباح الخير يا جماعة، الطقس اليوم شوي شوب، وبالليل رح تنزل الحرارة ويصير في هوا خفيف. | [▶](samples/lv_female_4.wav) | [▶](samples/lv_male_4.wav) |
| شكراً كتير، merci beaucoup، ورح نشوفك la semaine prochaine. | [▶](samples/lv_female_5.wav) | [▶](samples/lv_male_5.wav) |

## Input

- Levantine Arabic in Arabic script, with or without vowel marks.
- **English** words in Latin script, with the Arabic article written as `الـ` (`الـ meeting`, `بالـ email`).
- **French** words in Latin script with French articles and accents (`la semaine prochaine`, `l'équipe`, `un rendez-vous`).
  A sentence is read with French when any of its Latin words is recognisably French (an accent, an elision like `l'` or `d'`, or a French
  function word such as `la`, `le`, `les`, `de`, `pour`); otherwise its Latin words are read as English.
- Numbers are read in Arabic, except inside Latin names (`iPhone 15`).

## Front end

- **Levantine runs:** vowelled by [CATT](https://github.com/abjadai/catt) (Apache-2.0, ONNX), then Arabic pronunciation rules with a
  Levantine layer: no case endings, ق read as a glottal stop in everyday words (kept as q in formal words), ج as ʒ, ث / ذ / ظ as s / z / zˤ,
  final ة as e (a after gutturals and emphatics), the -o and -ak / -ik suffixes, and a lexicon of about 200 frequent Levantine words
  (شو، هيك، كتير، هلق، منيح، بدي ...).
- **English runs:** [dizione](https://github.com/n4ze3m/dizione) (Apache-2.0), the tiny-voca English phonemizer.
- **French runs:** [eSpeak NG](https://github.com/espeak-ng/espeak-ng) French, read through the `espeakng-loader` wheel with the bundled
  `espeak-ng-data/` (GPL-3.0, `LICENSE.espeak-ng`), plus `fr_lexicon.jsonl`, the exact phonemes of every French run in the training data.
- One 100-symbol inventory: Arabic phonemes (with e, o, zˤ) plus the English and French ones.

## Evaluation

Speech from the model was transcribed with [Jais-ASR](https://huggingface.co/IFM/Jais-ASR) (Syrian dialect setting, code-switching mode so
English and French words come back in Latin script) and compared with the text. The held-out texts were never seen in training.
"Source-filter" is the same acoustic model with the original tiny-voca synthesizer; "recordings" is the training-voice audio of the same
texts, transcribed the same way. **Phone error** compares transcript and text after both are turned into phonemes. **Latin words heard** is
the share of the text's Latin-script words that the transcript contains.

| | voice | word error | source-filter | recordings | phone error | source-filter | recordings | Latin words heard | source-filter | recordings |
|---|---|---|---|---|---|---|---|---|---|---|
| test (50 per voice) | male | **17.9%** | 15.3% | 14.7% | **0.112** | 0.101 | 0.097 | **63.3%** | 68.2% | 68.6% |
| test (50 per voice) | female | **14.4%** | 14.5% | 13.5% | **0.084** | 0.086 | 0.089 | **69.7%** | 67.8% | 69.5% |
| validation (50 per voice) | male | **19.0%** | 18.7% | 17.9% | **0.107** | 0.110 | 0.105 | **58.0%** | 59.0% | 58.7% |
| validation (50 per voice) | female | **14.7%** | 14.3% | 16.7% | **0.083** | 0.081 | 0.085 | **57.1%** | 59.0% | 52.5% |

By kind of text (validation + test together):

| text | voice | clips | word error | source-filter | recordings |
|---|---|---|---|---|---|
| Levantine + English | male | 54 | **17.0%** | 15.8% | 14.7% |
| Levantine + English | female | 56 | **13.9%** | 13.5% | 14.1% |
| Levantine + French | male | 24 | **30.0%** | 27.7% | 28.3% |
| Levantine + French | female | 22 | **22.3%** | 23.4% | 25.4% |
| Levantine only | male | 22 | **9.4%** | 8.4% | 7.0% |
| Levantine only | female | 22 | **8.6%** | 7.8% | 7.2% |

10 new sentences written for the evaluation (two of them with French): male: word error 20.4% (source-filter 17.0%); female: word error 17.0% (source-filter 19.8%).

Jais-ASR is weaker on French than on English, so French sentences score worse for the recordings too. Compare the model with the
recordings column.

## Files

- `tiny-voca-neural-levantine-code-switching.pt`: the checkpoint (weights, config, front-end fingerprint, duration calibration, generator config, per-voice output level).
- `code/tiny_voca_neural.py`: the neural generator and the loader. `code/tiny_voca/`: tiny-voca inference code and the Levantine + English +
  French front end. `code/dizione/`, `phonemizer/`: the English phonemizer and its data.
- `espeak-ng-data/`, `LICENSE.espeak-ng`: eSpeak NG French/English data (GPL-3.0). `fr_lexicon.jsonl`: French phonemes from training.
- `samples/`: the texts above in both voices (`texts.txt`).
- `onnx/model.onnx` (27.5 MB), `onnx/model.json`: the whole model as one ONNX graph (phoneme ids in, 24 kHz audio out; the neural
  generator's inverse STFT is inside the graph) and its metadata (voices, symbols, front-end fingerprint, output levels).
  `code/tiny_voca_neural_onnx.py` runs it with onnxruntime and no PyTorch; `code/tiny_voca_neural_export.py` made it.

## Use

```bash
hf download oddadmix/tiny-voca-neural-levantine-code-switching --local-dir tiny-voca-neural-levantine-code-switching && cd tiny-voca-neural-levantine-code-switching
pip install torch numpy soundfile catt-tashkeel==1.0.2 espeakng-loader==0.2.4
```

```python
import os, sys, soundfile as sf
os.environ["DIZIONE_DATA"] = "phonemizer"   # before importing
sys.path.insert(0, "code")
import tiny_voca_neural as tvn

model = tvn.load("tiny-voca-neural-levantine-code-switching.pt")
audio = tvn.speak(model, "الـ meeting تبع الـ team بكرا على Zoom، فلا تنسى تراجع الـ slides.", "lv_female")  # or "lv_male"
sf.write("out.wav", audio, 24000)
```

`tvn.speak` reads text of any length sentence by sentence, takes `speed` (1.0 = normal) and applies the voice's output level
(male × 1.34, female × 1.0, so both voices come out equally loud). The silence after each sentence is capped at 0.5 s
between sentences and 0.3 s at the end. Pitch shifting is not supported by the neural generator.

### ONNX (no PyTorch)

```bash
pip install onnxruntime numpy soundfile catt-tashkeel==1.0.2 espeakng-loader==0.2.4
```

```python
import os, sys, soundfile as sf
os.environ["DIZIONE_DATA"] = "phonemizer"   # before importing
sys.path.insert(0, "code")
import tiny_voca_neural_onnx as tvo

tts = tvo.load("onnx/model.onnx")
audio = tvo.speak(tts, "الـ meeting تبع الـ team بكرا على Zoom، فلا تنسى تراجع الـ slides.", "lv_male")  # or "lv_female"
sf.write("out.wav", audio, 24000)
```

`tvo.speak` reads text the same way as `tvn.speak` (sentence split, silence caps, output level, `speed`). The audio matches the
PyTorch checkpoint up to float rounding (87-106 dB signal-to-difference on the sample texts, same lengths); about 120× real time
on one CPU thread. The graph takes `tokens`, `stress` (int64 `[1, N]`, from `tiny_voca.text.phonemize`), `voice` (int64 `[1]`,
index into `voices` in `model.json`), `speed` and `pitch_range` (float32 `[1]`) and returns `audio` (float32 `[1, samples]`) and
`durations` (frames of 256 samples per token). One call speaks one sentence of up to 512 phonemes.

## Limitations

- "Levantine" here is a mix of Syrian, Lebanese, Jordanian and Palestinian forms; the voices do not keep to one city's accent.
- The Levantine pronunciation rules sit on top of an MSA diacritizer; rarer dialect words can get a wrong vowel.
- A French loanword with no French marker in an otherwise unmarked sentence (`الـ dossier`) is read as English.
- English and French are spoken with a Levantine accent, as in the training voices; long all-English or all-French sentences are outside
  what it was trained on.
- Pauses inside a sentence run long: on the validation set 1.15× the recordings for the male voice and 1.15× for the female voice.
- All voices are synthetic; please tell listeners when audio they hear was generated.

## License

Apache-2.0 for the model and code. The bundled eSpeak NG data in `espeak-ng-data/` is GPL-3.0 (`LICENSE.espeak-ng`).
