"""In-app updates: download only the files that changed, verify them, swap them in, roll back on failure.

Release assets (GitHub Releases, tag v<version>):
  update-manifest.json      every file of the new version with its SHA-256 and size, the changelog, the delta package
  update-manifest.json.sig  Ed25519 signature of the exact manifest bytes (private key kept offline by Kosay Studio)
  KosayVoiceStudio-Update-<version>.zip  the changed small files (code, interface); big models come from their own URL

The installed version is described by manifest.json in the install folder. User data (voices, history, settings) lives
in KOSAY_DATA_DIR and is never touched. Nothing is sent anywhere unless the user presses "check for updates".
"""
import hashlib
import json
import os
import shutil
import urllib.request
import zipfile
from pathlib import Path
from threading import Lock

import ed25519
import engine
from version import VERSION

REPO = "kosayboujnah-lang/kosay-voice-studio"
LATEST = f"https://github.com/{REPO}/releases/latest/download/update-manifest.json"
PUBLIC_KEY = bytes.fromhex("0ee4cd5c6007705a2322827e49db790447571d6561313b0cbb83848e90f8b9e4")
APP = engine.ROOT
WORK = Path(os.environ.get("KOSAY_DATA_DIR", APP / "data")).resolve() / "update"
LOCAL_MANIFEST = APP / "manifest.json"
SKIP = {"manifest.json"}

_lock = Lock()
state = {"phase": "idle", "message": "", "progress": 0.0}


class UpdateError(engine.SpeechError):
    pass


def _version_tuple(text):
    return tuple(int(part) for part in str(text).split(".")[:3])


def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _get(url, dest=None, limit=64 * 1024 * 1024, progress=None):
    request = urllib.request.Request(url, headers={"User-Agent": f"KosayVoiceStudio/{VERSION}"})
    with urllib.request.urlopen(request, timeout=60) as response:
        if dest is None:
            data = response.read(limit + 1)
            if len(data) > limit:
                raise UpdateError("ملف التحديث أكبر من المتوقّع.")
            return data
        total = int(response.headers.get("Content-Length") or 0)
        done = 0
        dest.parent.mkdir(parents=True, exist_ok=True)
        with open(dest, "wb") as out:
            for block in iter(lambda: response.read(1 << 20), b""):
                out.write(block)
                done += len(block)
                if progress and total:
                    progress(done / total)
    return dest


def installed():
    """The installed version and its files. Without manifest.json (older installs), files are hashed on demand."""
    if LOCAL_MANIFEST.is_file():
        try:
            data = json.loads(LOCAL_MANIFEST.read_text(encoding="utf-8"))
            return data.get("version", VERSION), data.get("files", {})
        except ValueError:
            pass
    return VERSION, None


def fetch_manifest(url=LATEST):
    raw = _get(url, limit=8 * 1024 * 1024)
    signature = _get(url + ".sig", limit=1024).strip()
    try:
        signature = bytes.fromhex(signature.decode("ascii"))
    except ValueError as error:
        raise UpdateError("توقيع التحديث غير صالح.") from error
    if not ed25519.verify(PUBLIC_KEY, raw, signature):
        raise UpdateError("توقيع التحديث غير صحيح. لم يُثبَّت شيء.")
    manifest = json.loads(raw)
    if manifest.get("app") != "kosay-voice-studio":
        raise UpdateError("ملف التحديث لا يخصّ هذا التطبيق.")
    return manifest


def plan(manifest):
    """Files to replace or remove, where each new file comes from, and the download size."""
    current_version, local = installed()
    target = manifest["files"]
    changed, missing_source = [], []
    delta = manifest.get("delta") or {}
    in_delta = set(delta.get("files", []))
    sources = manifest.get("sources", {})
    for path, info in target.items():
        if path in SKIP:
            continue
        have = local.get(path, {}).get("sha256") if local is not None else None
        if have is None and local is None:
            file = APP / path
            have = _sha256(file) if file.is_file() and file.stat().st_size == info["size"] else None
        if have != info["sha256"]:
            changed.append(path)
            if path not in in_delta and path not in sources:
                missing_source.append(path)
    removed = sorted(set(local or {}) - set(target) - SKIP) if local is not None else []
    use_delta = any(p in in_delta for p in changed)
    size = (delta.get("size", 0) if use_delta else 0) + sum(target[p]["size"] for p in changed if p not in in_delta)
    return {
        "current": current_version, "latest": manifest["version"],
        "available": _version_tuple(manifest["version"]) > _version_tuple(current_version),
        "changed": changed, "removed": removed, "use_delta": use_delta, "download_size": size,
        "full_installer_required": bool(missing_source),
        "full_installer": manifest.get("full_installer", {}),
        "changelog": manifest.get("changelog", {}),
    }


def check():
    manifest = fetch_manifest()
    result = plan(manifest)
    result.pop("changed"), result.pop("removed")
    return result


def _set(phase, message="", progress=0.0):
    state.update(phase=phase, message=message, progress=round(progress, 3))


def apply(manifest=None, base_url=None):
    """Download, verify and install the update. Any failure restores the previous files."""
    if not _lock.acquire(blocking=False):
        raise UpdateError("تحديث آخر قيد التنفيذ.")
    try:
        manifest = manifest or fetch_manifest()
        steps = plan(manifest)
        if not steps["available"]:
            raise UpdateError("لديك أحدث إصدار.")
        if steps["full_installer_required"]:
            raise UpdateError("هذا الإصدار قديم على التحديث السريع. نزّل المثبّت الكامل من الموقع.")
        base = base_url or f"https://github.com/{REPO}/releases/download/v{manifest['version']}/"
        target = manifest["files"]
        staging = WORK / ("staging-" + manifest["version"])
        shutil.rmtree(staging, ignore_errors=True)
        (staging / "files").mkdir(parents=True)

        if steps["use_delta"]:
            delta = manifest["delta"]
            _set("download", "تنزيل ملفات التحديث…")
            package = _get(base + delta["name"], staging / delta["name"], progress=lambda p: _set("download", "تنزيل ملفات التحديث…", p))
            if _sha256(package) != delta["sha256"]:
                raise UpdateError("ملف التحديث تالف (SHA-256 غير مطابق). لم يُثبَّت شيء.")
            with zipfile.ZipFile(package) as archive:
                names = set(archive.namelist())
                for path in steps["changed"]:
                    if path in names:
                        dest = staging / "files" / path
                        dest.parent.mkdir(parents=True, exist_ok=True)
                        with archive.open(path) as src, open(dest, "wb") as out:
                            shutil.copyfileobj(src, out, 1 << 20)
        for path in steps["changed"]:
            dest = staging / "files" / path
            if not dest.is_file():
                _set("download", f"تنزيل {Path(path).name}…")
                _get(manifest["sources"][path], dest, progress=lambda p: _set("download", f"تنزيل {Path(path).name}…", p))
            if _sha256(dest) != target[path]["sha256"]:
                raise UpdateError(f"الملف {path} غير مطابق (SHA-256). لم يُثبَّت شيء.")

        _set("install", "تثبيت التحديث…")
        _install(staging / "files", steps["changed"], steps["removed"], steps["current"], manifest)
        shutil.rmtree(staging, ignore_errors=True)
        _set("done", "تمّ التحديث. أعد تشغيل التطبيق لتفعيله.", 1.0)
        return {"version": manifest["version"], "restart": True}
    except Exception as error:
        _set("error", str(error))
        raise
    finally:
        _lock.release()


def _swap(files_dir, changed, removed, journal):
    backup = WORK / "backup"
    for path in changed + removed:
        live = APP / path
        if live.exists():
            saved = backup / "files" / path
            saved.parent.mkdir(parents=True, exist_ok=True)
            os.replace(live, saved)
            journal["moved"].append(path)
        if path in changed:
            live.parent.mkdir(parents=True, exist_ok=True)
            os.replace(files_dir / path, live)
            journal["added"].append(path)
        _write_journal(journal)


def _write_journal(journal):
    (WORK / "backup").mkdir(parents=True, exist_ok=True)
    (WORK / "backup" / "journal.json").write_text(json.dumps(journal), encoding="utf-8")


def _install(files_dir, changed, removed, current, manifest):
    backup = WORK / "backup"
    shutil.rmtree(backup, ignore_errors=True)
    (backup / "files").mkdir(parents=True)
    if LOCAL_MANIFEST.is_file():
        shutil.copy2(LOCAL_MANIFEST, backup / "manifest.json")
    journal = {"from": current, "to": manifest["version"], "moved": [], "added": [], "complete": False}
    _write_journal(journal)
    try:
        if os.environ.get("KOSAY_UPDATE_FAIL_AFTER"):  # test hook: simulate a crash half-way
            limit = int(os.environ["KOSAY_UPDATE_FAIL_AFTER"])
            _swap(files_dir, changed[:limit], [], journal)
            raise OSError("simulated failure during install")
        _swap(files_dir, changed, removed, journal)
        for path in changed:
            if _sha256(APP / path) != manifest["files"][path]["sha256"]:
                raise UpdateError(f"تحقّق ما بعد التثبيت فشل: {path}")
        LOCAL_MANIFEST.write_text(json.dumps({"version": manifest["version"], "files": manifest["files"]}), encoding="utf-8")
        journal["complete"] = True
        _write_journal(journal)
    except Exception:
        _restore(journal)
        raise


def _restore(journal):
    backup = WORK / "backup"
    for path in reversed(journal["added"]):
        (APP / path).unlink(missing_ok=True)
    for path in reversed(journal["moved"]):
        live = APP / path
        live.parent.mkdir(parents=True, exist_ok=True)
        os.replace(backup / "files" / path, live)
    if (backup / "manifest.json").is_file():
        shutil.copy2(backup / "manifest.json", LOCAL_MANIFEST)
    else:
        LOCAL_MANIFEST.unlink(missing_ok=True)
    shutil.rmtree(backup, ignore_errors=True)


def rollback_info():
    journal_file = WORK / "backup" / "journal.json"
    if not journal_file.is_file():
        return None
    journal = json.loads(journal_file.read_text(encoding="utf-8"))
    return {"from": journal["to"], "to": journal["from"]} if journal.get("complete") else None


def rollback():
    """Return to the version that was installed before the last update."""
    journal_file = WORK / "backup" / "journal.json"
    if not journal_file.is_file():
        raise UpdateError("لا توجد نسخة سابقة للرجوع إليها.")
    if not _lock.acquire(blocking=False):
        raise UpdateError("تحديث آخر قيد التنفيذ.")
    try:
        journal = json.loads(journal_file.read_text(encoding="utf-8"))
        _restore(journal)
        _set("done", f"رجعنا إلى الإصدار {journal['from']}. أعد تشغيل التطبيق.", 1.0)
        return {"version": journal["from"], "restart": True}
    finally:
        _lock.release()
