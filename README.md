# Kosay Voice Studio

Free text-to-speech studio by **Kosay Studio**: 20 voices in Arabic, Tunisian, French and English,
presets (cartoon, narrator, robot, studio, radio, hall), pitch/speed/EQ/echo/robot tools, an interactive
waveform, MP3/WAV export and, in the Windows app, personal voices made from your own recording (processed
only on your computer). No ads, no sign-up.

- **Website:** https://kosay-studio.vercel.app/voice (English/French generate in the browser with Piper + onnxruntime-web)
- **Windows app:** [Releases](https://github.com/kosayboujnah-lang/kosay-voice-studio/releases): every voice offline, Windows 10/11 64-bit

## Layout
- `web/`: the interface, shared by the website and the Windows app (`?app=1` uses the local engine)
- `app/`: the engine and local server (Python): `engine.py`, `voices.py`, `felfoul.py`, `server.py`, `desktop.py` (native WebView2 window via pywebview)
- `build/`: `installer.iss` (Inno Setup, per-user install), `Launcher.cs` (the `Kosay Voice Studio.exe` launcher), `selftest.py`,
  `assemble.py` + `components.json` (every upstream file with its official URL and SHA-256)

Voice models, the Python runtime and FFmpeg are not in this repo. The `build-windows` workflow downloads them from
their official sources, checks their hashes, runs the self-test and builds the installer. See [CODE_SIGNING.md](CODE_SIGNING.md).

## Updates
From 2.2.0 the app has a "Check for updates" button. It downloads `update-manifest.json` from the latest release,
verifies its Ed25519 signature (the public key is in `app/updater.py`; the private key never leaves Kosay Studio's
offline storage), then downloads only the files whose SHA-256 changed (`KosayVoiceStudio-Update-<v>.zip`; unchanged
voice models are never downloaded again). The old files are kept in a backup: any failure restores them, and
"Return to the previous version" undoes the last update. User data (`%LOCALAPPDATA%\Kosay Voice Studio`) is never
touched. Users of 2.1.0 use the small `KosayVoiceStudio-Update-<v>.exe` from the website. Release files are made by
`build/make_update.py`; `update-test` checks the full path (install the old version, update, verify) on GitHub.

`voxcpm-test` runs VoxCPM2 (Apache-2.0, ggml-org GGUF) on a CPU-only runner to design character voices; it is not in
the app yet (unsigned llama.cpp binaries are blocked by Smart App Control, and it needs ~4.4 s per second of audio).

## Licence
Kosay Voice Studio: Copyright (C) 2026 Kosay Studio, released under the [GNU GPL v3](LICENSE).
Bundled components keep their own licences, listed in `build/LICENSES.txt`. Piper models: LJ Speech, John, Kristin (public domain); Joe, Kathleen (CC0);
SIWIS, MLS, ClArTTS (CC BY 4.0); UPMC (CC BY-SA 4.0). Tiny-Voca (Apache 2.0). Piper/espeak-ng, Praat and
FFmpeg are GPL-3.0. OpenVoice V2 (MIT) gives personal voices their tone. All voices are synthetic.
