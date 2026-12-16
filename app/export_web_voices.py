"""Write the voice catalogue for the website (kosay-voice-studio/voices.json)."""
import json, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from voices import VOICES
HF = "https://huggingface.co/rhasspy/piper-voices/resolve/main/"
WEB = {  # voices whose Piper model runs in the browser: model path on the official Piper repo
    "english": "en/en_US/ljspeech/medium/en_US-ljspeech-medium", "en_joe": "en/en_US/joe/medium/en_US-joe-medium",
    "en_john": "en/en_US/john/medium/en_US-john-medium", "en_kristin": "en/en_US/kristin/medium/en_US-kristin-medium",
    "en_kathleen": "en/en_US/kathleen/medium/en_US-kathleen-medium", "french": "fr/fr_FR/siwis/medium/fr_FR-siwis-medium",
    "fr_upmc": "fr/fr_FR/upmc/medium/fr_FR-upmc-medium", "fr_mls": "fr/fr_FR/mls/medium/fr_FR-mls-medium",
}
out = []
for v in VOICES:
    d = v.public()
    d["sample"] = f"samples/{v.id}.mp3"
    d["web_model"] = HF + WEB[v.model] + ".onnx" if v.model in WEB else None
    d["speaker"] = v.speaker if v.model in WEB else None
    out.append(d)
json.dump(out, open(sys.argv[1], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(len(out), "voices,", sum(1 for d in out if d["web_model"]), "in-browser")
