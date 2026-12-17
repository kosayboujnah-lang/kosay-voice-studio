# Code signing policy

Kosay Voice Studio is free, open-source software (GPL-3.0) by **Kosay Studio**.

Free code signing provided by [SignPath.io](https://signpath.io), certificate by [SignPath Foundation](https://signpath.org).

## What is signed
Only the Windows installer `KosayVoiceStudio-Setup-<version>.exe` built from this repository by the
[`build-windows`](.github/workflows/build-windows.yml) GitHub Actions workflow. Every upstream component
(Python, FFmpeg, voice models) is downloaded from its official source and checked against the SHA-256 listed in
[`build/components.json`](build/components.json) before it is packaged. Nothing built on a personal computer is signed.

## Team roles
- Committers and reviewers: [Kosay Studio](https://github.com/kosayboujnah-lang)
- Approvers: [Kosay Studio](https://github.com/kosayboujnah-lang)

Every signing request is approved manually by an approver. All project members with these roles use
multi-factor authentication on GitHub and SignPath.

## Privacy policy
This program will not transfer any information to other networked systems unless specifically requested by the
user or the person installing or operating it. The app runs a server bound to `127.0.0.1` for its own window only.
Voice recordings used to create personal voices are processed and stored only on the user's computer and can be
deleted from the app at any time.
