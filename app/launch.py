"""Start the studio window or its local audio API."""
import argparse
import ctypes
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from urllib.error import URLError
from urllib.request import ProxyHandler, Request, build_opener


ROOT = Path(__file__).resolve().parent
DATA = Path(os.environ.get("KOSAY_DATA_DIR", ROOT / "data")).resolve()
NAME = "Kosay Voice Studio"
DEFAULT_PORT = 18765
HTTP = build_opener(ProxyHandler({}))
PYTHON = Path(sys.executable)


def health(endpoint):
    try:
        with HTTP.open(endpoint + "/v1/health", timeout=0.8) as result:
            if result.headers.get_content_type() == "application/json":
                state = json.load(result)
                return state if state.get("name") == NAME else None
    except (OSError, URLError, ValueError):
        return None


def service_up(endpoint, port):
    state = health(endpoint)
    if state:
        return
    DATA.mkdir(parents=True, exist_ok=True)
    pythonw = PYTHON.with_name("pythonw.exe")
    with (DATA / "startup.log").open("w", encoding="utf-8") as log:
        process = subprocess.Popen(
            [str(pythonw), str(ROOT / "launch.py"), "--serve", "--port", str(port)],
            cwd=ROOT, stdin=subprocess.DEVNULL, stdout=log, stderr=log,
            creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP,
        )
    for _ in range(40):
        if health(endpoint):
            return
        if process.poll() is not None:
            # A second launcher can have bound the address in the meantime.
            if health(endpoint):
                return
            break
        time.sleep(0.2)
    raise RuntimeError("تعذّر تشغيل المحرك المحلي. راجع ملف startup.log داخل مجلد data.")


def edge_path():
    for env in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"):
        root = os.environ.get(env)
        if root:
            candidate = Path(root) / "Microsoft" / "Edge" / "Application" / "msedge.exe"
            if candidate.is_file():
                return candidate
    raise RuntimeError("تعذّر العثور على Microsoft Edge لفتح نافذة التطبيق.")


def open_window(endpoint):
    launch = [
        str(edge_path()), f"--app={endpoint}", f"--user-data-dir={DATA / 'window-profile'}",
        "--window-size=1280,840", "--no-first-run", "--no-default-browser-check",
        "--disable-background-networking", "--disable-component-update", "--disable-sync",
        "--disable-crash-reporter", "--disk-cache-size=8388608",
    ]
    subprocess.Popen(launch, cwd=ROOT, stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def folder_dialog(initial):
    import tkinter as tk
    from tkinter.filedialog import askdirectory

    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    try:
        start = initial if Path(initial).is_dir() else str(Path.home() / "Documents")
        path = askdirectory(parent=root, title="Kosay Voice Studio | اختر مجلد الحفظ", initialdir=start, mustexist=True)
        print(json.dumps(path or "", ensure_ascii=True))
    finally:
        root.destroy()


def main():
    parser = argparse.ArgumentParser()
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--serve", action="store_true")
    modes.add_argument("--api", action="store_true")
    modes.add_argument("--stop", action="store_true")
    modes.add_argument("--pick-folder", metavar="PATH")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    args = parser.parse_args()
    if not 1024 <= args.port <= 65535:
        parser.error("port must be between 1024 and 65535")
    if args.pick_folder is not None:
        folder_dialog(args.pick_folder)
        return
    if args.serve:
        from server import serve
        serve(args.port)
        return
    endpoint = f"http://127.0.0.1:{args.port}"
    if args.stop:
        if health(endpoint):
            request = Request(endpoint + "/api/stop", data=b"{}", headers={"Content-Type": "application/json"})
            with HTTP.open(request, timeout=4):
                pass
        return
    try:
        service_up(endpoint, args.port)
        if args.api:
            print(endpoint)
        else:
            open_window(endpoint)
    except (OSError, RuntimeError) as error:
        if args.api:
            print(error, file=sys.stderr)
        else:
            ctypes.windll.user32.MessageBoxW(None, str(error), NAME, 0x10)
        raise SystemExit(1) from error


if __name__ == "__main__":
    main()
