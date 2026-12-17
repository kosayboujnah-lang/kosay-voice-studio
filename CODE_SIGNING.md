# Code signing policy

Kosay Voice Studio is free, open-source software (GPL-3.0) by **Kosay Studio**.

Free code signing provided by [SignPath.io](https://signpath.io), certificate by [SignPath Foundation](https://signpath.org).

## What is signed
Built only by the [`build-windows`](.github/workflows/build-windows.yml) GitHub Actions workflow from this
repository, in two signing requests:
1. `app-binaries`: `Kosay Voice Studio.exe`, the program's own launcher, before it is packaged;
2. `installers`: the full installer `KosayVoiceStudio-Setup-<version>.exe` and the small update installer
   `KosayVoiceStudio-Update-<version>.exe`.

The installers make no uninstaller program: Windows "Apps" runs `uninstall.py` with the bundled Python, which is
signed by the Python Software Foundation. Upstream components (Python, FFmpeg, ONNX Runtime, voice models) are
downloaded from their official sources and checked against the SHA-256 in [`build/components.json`](build/components.json);
they are never signed with this project's certificate. Nothing built on a personal computer is signed.
SignPath artifact configurations: [`build/signpath/`](build/signpath).

## Team roles
- Committers and reviewers: [Kosay Studio](https://github.com/kosayboujnah-lang)
- Approvers: [Kosay Studio](https://github.com/kosayboujnah-lang)

Every signing request is approved manually by an approver. All project members with these roles use
multi-factor authentication on GitHub and SignPath.

## Privacy policy
This program will not transfer any information to other networked systems unless specifically requested by the
user or the person installing or operating it. The app runs a server bound to `127.0.0.1` for its own window only.
Voice recordings used to create personal voices are processed and stored only on the user's computer and can be
deleted from the app at any time. The app contacts GitHub only when the user presses
"Check for updates", to download the signed update list and the changed files.
