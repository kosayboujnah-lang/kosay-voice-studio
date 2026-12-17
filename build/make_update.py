"""Release tool: build the update files for a new version.

python build/make_update.py <stage> <version> --previous <dir of manifest-*.json> --key <ed25519-private.key>
                            --changelog <changelog.json> --out <dir>

Writes:
  <stage>/manifest.json                       the installed-files list shipped inside the installers
  <out>/update-manifest.json (+ .sig)         signed list of every file, delta package and changelog
  <out>/KosayVoiceStudio-Update-<v>.zip       files that changed since any earlier release (no unchanged models)
  <out>/patch/                                the same files, for the small "Update" installer (update.iss)
  <out>/manifest-<v>.json                     kept for the next release's comparison
The private key never leaves the machine that signs; only the signature is published.
"""
import argparse, hashlib, json, os, shutil, sys, zipfile
from datetime import date
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "app"))
import ed25519  # noqa: E402

GH = "https://github.com/kosayboujnah-lang/kosay-voice-studio/releases/download"


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def scan(stage):
    files = {}
    for root, dirs, names in os.walk(stage):
        dirs[:] = [d for d in dirs if d != "__pycache__"]
        for name in names:
            path = Path(root) / name
            rel = path.relative_to(stage).as_posix()
            if rel != "manifest.json":
                files[rel] = {"sha256": sha256(path), "size": path.stat().st_size}
    return files


def sign(manifest_path, key_path):
    raw = manifest_path.read_bytes()
    secret = bytes.fromhex(key_path.read_text().strip())
    signature = ed25519.sign(secret, raw)
    assert ed25519.verify(ed25519.public_key(secret), raw, signature)
    Path(str(manifest_path) + ".sig").write_text(signature.hex() + "\n")
    print("signed", manifest_path.name, "with public key", ed25519.public_key(secret).hex())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", nargs="?"); ap.add_argument("version", nargs="?")
    ap.add_argument("--previous"); ap.add_argument("--key")
    ap.add_argument("--changelog"); ap.add_argument("--out")
    ap.add_argument("--sign", metavar="UPDATE_MANIFEST", help="only sign an update-manifest.json built without --key")
    args = ap.parse_args()
    if args.sign:
        if not args.key:
            sys.exit("--sign needs --key")
        return sign(Path(args.sign), Path(args.key))
    if not (args.stage and args.version and args.previous and args.changelog and args.out):
        ap.error("stage, version, --previous, --changelog and --out are required")
    stage, out = Path(args.stage).resolve(), Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)

    files = scan(stage)
    (stage / "manifest.json").write_text(json.dumps({"version": args.version, "files": files}), encoding="utf-8")
    (out / f"manifest-{args.version}.json").write_text(json.dumps({"version": args.version, "files": files}), encoding="utf-8")

    previous = [json.loads(p.read_text()) for p in sorted(Path(args.previous).glob("manifest-*.json"))
                if p.stem != f"manifest-{args.version}"]
    if not previous:
        sys.exit("no previous manifest: a delta needs at least one earlier release")
    changed = sorted(p for p in files if any(m["files"].get(p, {}).get("sha256") != files[p]["sha256"] for m in previous))
    latest_previous = max(previous, key=lambda m: tuple(map(int, m["version"].split("."))))
    since_last = [p for p in changed if latest_previous["files"].get(p, {}).get("sha256") != files[p]["sha256"]]

    # big upstream files are fetched from their own release URL instead of the delta package
    components = json.loads((REPO / "build" / "components.json").read_text())
    sources = {c["path"]: c["url"] for c in components["files"] if c["path"] in files and files[c["path"]]["sha256"] == c["sha256"]}
    in_delta = [p for p in changed if p not in sources]

    name = f"KosayVoiceStudio-Update-{args.version}.zip"
    package = out / name
    with zipfile.ZipFile(package, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for rel in in_delta:
            archive.write(stage / rel, rel)

    patch = out / "patch"
    shutil.rmtree(patch, ignore_errors=True)
    for rel in since_last + ["manifest.json"]:
        dest = patch / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(stage / rel, dest)

    manifest = {
        "app": "kosay-voice-studio", "version": args.version, "released": date.today().isoformat(),
        "changelog": json.loads(Path(args.changelog).read_text(encoding="utf-8")),
        "files": files,
        "delta": {"name": name, "sha256": sha256(package), "size": package.stat().st_size, "files": in_delta},
        "sources": sources,
        "full_installer": {"name": f"KosayVoiceStudio-Setup-{args.version}.exe",
                           "url": f"{GH}/v{args.version}/KosayVoiceStudio-Setup-{args.version}.exe"},
    }
    raw = json.dumps(manifest, ensure_ascii=False, indent=1).encode("utf-8")
    (out / "update-manifest.json").write_bytes(raw)
    if args.key:
        sign(out / "update-manifest.json", Path(args.key))
    else:
        print("update-manifest.json is NOT signed yet: run make_update.py --sign <it> --key <private key> before publishing")
    print(f"{len(files)} files; changed since any earlier release: {len(changed)} "
          f"({len(in_delta)} in {name}, {package.stat().st_size // 1024} KB; {len(changed) - len(in_delta)} by URL); "
          f"patch installer files: {len(since_last)}")


if __name__ == "__main__":
    main()
