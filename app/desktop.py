"""Kosay Voice Studio for Windows: the local engine + the studio UI in a native window (WebView2, no browser)."""
import ctypes
import os
from pathlib import Path
import socket
import sys
import threading

ROOT = Path(__file__).resolve().parent
NAME = "Kosay Voice Studio"
APP_ID = "KosayStudio.KosayVoiceStudio"

# Installed build: user data lives in %LOCALAPPDATA%, FFmpeg ships next to the app.
if (ROOT / "bin" / "ffmpeg.exe").is_file():
    os.environ.setdefault("KOSAY_FFMPEG", str(ROOT / "bin" / "ffmpeg.exe"))
if (ROOT / "python").is_dir():
    os.environ.setdefault("KOSAY_DATA_DIR", str(Path(os.environ.get("LOCALAPPDATA", ROOT)) / NAME))
sys.path.insert(0, str(ROOT))
sys.path.insert(1, str(ROOT / "webview_lib"))


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def fail(message):
    ctypes.windll.user32.MessageBoxW(None, message, NAME, 0x10)
    raise SystemExit(1)


def main():
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except (AttributeError, OSError):
        pass
    try:
        import webview
    except Exception as error:  # noqa: BLE001
        fail(f"تعذّر تحميل نافذة التطبيق: {error}")
    import server

    port = free_port()
    storage = server.Storage(server.DATA_HOME)
    service = server.StudioServer(port, storage)
    threading.Thread(target=service.serve_forever, daemon=True).start()

    window = webview.create_window(
        NAME, f"http://127.0.0.1:{port}/?app=1", width=1320, height=880, min_size=(760, 560),
        background_color="#0B0E16", text_select=True,
    )

    def pick_folder(initial):
        result = window.create_file_dialog(webview.FileDialog.FOLDER, directory=initial)
        return result[0] if result else ""

    server.PICK_FOLDER = pick_folder

    def set_icon():
        try:
            import clr  # noqa: F401  (pythonnet, loaded by pywebview)
            from System.Drawing import Icon
            window.native.Icon = Icon(str(ROOT / "web" / "favicon.ico"))
        except Exception:  # noqa: BLE001
            pass

    window.events.shown += set_icon
    webview.start(private_mode=False, storage_path=str(Path(server.DATA_HOME) / "webview"))
    service.shutdown()


if __name__ == "__main__":
    data = Path(os.environ.get("KOSAY_DATA_DIR", ROOT / "data")); data.mkdir(parents=True, exist_ok=True)
    if sys.stdout is None:  # pythonw: keep a log instead of a console
        sys.stdout = sys.stderr = open(data / "desktop.log", "w", encoding="utf-8", buffering=1)
    try:
        main()
    except Exception:
        import traceback
        traceback.print_exc()
        fail("حدث خطأ أثناء تشغيل البرنامج. التفاصيل في desktop.log داخل:\n" + str(data))
