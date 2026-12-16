# Kosay Voice Studio

Free text-to-speech studio by **Kosay Studio**: 20 voices in Arabic, Tunisian, French and English,
presets (cartoon, narrator, robot, studio, radio, hall), pitch/speed/EQ/echo/robot tools, an interactive
waveform, and MP3/WAV export. No ads, no sign-up.

- **Website:** https://kosay-studio.vercel.app/voice (English/French generate in the browser with Piper + onnxruntime-web)
- **Windows app:** [Releases](https://github.com/kosayboujnah-lang/kosay-voice-studio/releases): every voice offline, Windows 10/11 64-bit

## Layout
- `web/`: the interface, shared by the website and the Windows app (`?app=1` uses the local engine)
- `app/`: the engine and local server (Python): `engine.py`, `voices.py`, `felfoul.py`, `server.py`, `desktop.py` (native WebView2 window via pywebview)
- `build/`: `installer.iss` (Inno Setup, per-user install), `Launcher.cs` (the `Kosay Voice Studio.exe` launcher), `selftest.py`

Voice models, the Python runtime and FFmpeg are not in this repo; they ship inside the installer.

## Licences
See `build/LICENSES.txt`. Piper models: LJ Speech, John, Kristin (public domain); Joe, Kathleen (CC0);
SIWIS, MLS, ClArTTS (CC BY 4.0); UPMC (CC BY-SA 4.0). Tiny-Voca (Apache 2.0). Piper/espeak-ng, Praat and
FFmpeg are GPL-3.0. All voices are synthetic.
