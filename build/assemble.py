"""Assemble the Windows build folder (stage/) from this repo plus pinned, hash-checked upstream downloads.

Usage: python build/assemble.py <stage-dir> [--cache <dir>]
Every large file is downloaded from its official source (build/components.json) and must match its SHA-256,
so the installer built on GitHub Actions contains exactly what was tested.
"""
import hashlib, json, shutil, subprocess, sys, urllib.request, zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
APP_FILES = ["engine.py", "server.py", "desktop.py", "voices.py", "felfoul.py", "clone.py", "clones.py",
             "updater.py", "ed25519.py", "version.py", "uninstall.py"]


# Console tools and 32-bit DLLs installed by pip that the app never runs: removed so the package holds no
# unsigned program it does not need (Smart App Control). The selftest checks the app still works without them.
UNUSED = ["runtime/bin", "webview_lib/bin", "webview_lib/clr_loader/ffi/dlls/x86",
          "webview_lib/webview/lib/WebBrowserInterop.x86.dll"]


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def fetch(url, dest, cache):
    dest.parent.mkdir(parents=True, exist_ok=True)
    cached = cache / hashlib.sha1(url.encode()).hexdigest() if cache else None
    if cached and cached.is_file():
        shutil.copyfile(cached, dest); return
    print("download", url, flush=True)
    req = urllib.request.Request(url, headers={"User-Agent": "kvs-build"})
    with urllib.request.urlopen(req, timeout=600) as r, open(dest, "wb") as out:
        shutil.copyfileobj(r, out, 1 << 20)
    if cached:
        cache.mkdir(parents=True, exist_ok=True); shutil.copyfile(dest, cached)


def check(path, expected):
    got = sha256(path)
    if got != expected:
        sys.exit(f"SHA-256 mismatch for {path}: {got} != {expected}")


def main():
    stage = Path(sys.argv[1]).resolve()
    cache = Path(sys.argv[sys.argv.index("--cache") + 1]).resolve() if "--cache" in sys.argv else None
    spec = json.loads((REPO / "build" / "components.json").read_text())
    stage.mkdir(parents=True, exist_ok=True)
    tmp = stage.parent / "_downloads"; tmp.mkdir(exist_ok=True)

    for item in spec["files"]:
        dest = stage / item["path"]
        if not (dest.is_file() and sha256(dest) == item["sha256"]):
            fetch(item["url"], dest, cache)
        check(dest, item["sha256"])

    for arc in spec["archives"]:
        z = tmp / (arc["name"] + ".zip"); fetch(arc["url"], z, cache)
        with zipfile.ZipFile(z) as zf:
            if "extract_to" in arc:
                zf.extractall(stage / arc["extract_to"])
            for name, target in arc.get("find", {}).items():
                member = next(m for m in zf.namelist() if m.endswith("/bin/" + name))
                (stage / target).parent.mkdir(parents=True, exist_ok=True)
                (stage / target).write_bytes(zf.read(member))
        for rel, expected in arc["check"].items():
            check(stage / (arc.get("extract_to", "") and arc["extract_to"] + "/" + rel or rel), expected)

    if sys.version_info[:2] != (3, 13) or sys.maxsize < 2**32:
        sys.exit("Run with 64-bit Python 3.13 (same as the bundled runtime).")
    for folder, pkgs in spec["pip"].items():
        subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "--no-deps",
                        "--target", str(stage / folder), *pkgs], check=True)

    for name in APP_FILES:
        shutil.copy2(REPO / "app" / name, stage / name)
    for folder in ("openvoice", "static"):
        shutil.copytree(REPO / "app" / folder, stage / folder, dirs_exist_ok=True)
    shutil.copy2(REPO / "app" / "models" / "felfoul" / "timbre.npy", stage / "models" / "felfoul" / "timbre.npy")
    shutil.copytree(REPO / "web", stage / "web", dirs_exist_ok=True)
    shutil.copytree(REPO / "build" / "vendor", stage, dirs_exist_ok=True)
    shutil.copy2(REPO / "build" / "LICENSES.txt", stage / "LICENSES.txt")
    shutil.copy2(REPO / "LICENSE", stage / "LICENSE.txt")
    for rel in UNUSED:
        target = stage / rel
        if target.is_dir():
            shutil.rmtree(target)
        elif target.exists():
            target.unlink()
    for junk in stage.rglob("__pycache__"):
        shutil.rmtree(junk, ignore_errors=True)
    shutil.rmtree(tmp, ignore_errors=True)
    print("stage ready:", stage)


if __name__ == "__main__":
    main()
