"""Loopback API and Windows application assets."""
from contextlib import contextmanager
from datetime import datetime, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
from tempfile import NamedTemporaryFile
from threading import Lock, Thread
from urllib.error import URLError
from urllib.parse import urlsplit
from uuid import uuid4

import engine
import clones
import updater
from version import VERSION
from voices import VOICES

HOST = "127.0.0.1"
PORT = 18765
SERVICE_NAME = "Kosay Voice Studio"
DATA_HOME = Path(os.environ.get("KOSAY_DATA_DIR", engine.ROOT / "data")).resolve()
STATIC = engine.ROOT / "static"
TRACK_PATTERN = r"[0-9a-f]{32}"
FORMATS = ("wav", "mp3")
WEB = engine.ROOT / "web"
WEB_TYPES = {".html": "text/html", ".css": "text/css", ".js": "text/javascript", ".json": "application/json",
             ".png": "image/png", ".svg": "image/svg+xml", ".ico": "image/x-icon", ".woff2": "font/woff2",
             ".mp3": "audio/mpeg", ".mp4": "video/mp4", ".webmanifest": "application/manifest+json"}
PICK_FOLDER = None  # set by desktop.py: callable(initial_path) -> chosen path or ""
STATIC_ROUTES = {
    "/classic": ("index.html", "text/html"),
    "/docs": ("docs.html", "text/html"),
    "/static/studio.css": ("studio.css", "text/css"),
    "/static/docs.css": ("docs.css", "text/css"),
    "/static/studio.js": ("studio.js", "text/javascript"),
    "/static/kosay-logo.png": ("kosay-logo.png", "image/png"),
}
log = logging.getLogger("kosay")


class Storage:
    def __init__(self, root):
        self.root = root
        self.tracks = root / "tracks"
        self.default_folder = root / "exports"
        self.database = root / "studio.sqlite3"
        self.tracks.mkdir(parents=True, exist_ok=True)
        self.default_folder.mkdir(exist_ok=True)
        with self.connect() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS tracks (
                    id TEXT PRIMARY KEY, created_at TEXT NOT NULL, voice TEXT NOT NULL,
                    voice_name TEXT NOT NULL, text TEXT NOT NULL, speed REAL NOT NULL,
                    pitch REAL NOT NULL, style TEXT NOT NULL, duration REAL NOT NULL, peaks TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
            """)

    @contextmanager
    def connect(self):
        conn = sqlite3.connect(self.database, timeout=5)
        conn.row_factory = sqlite3.Row
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    def path(self, item_id):
        if not isinstance(item_id, str) or not re.fullmatch(TRACK_PATTERN, item_id):
            raise FileNotFoundError("Invalid track id")
        return self.tracks / (item_id + ".wav")

    def store(self, request, audio, wav):
        item_id = uuid4().hex
        record = {
            "id": item_id, "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "voice": request.voice.id, "voice_name": request.voice.name, "text": request.text,
            "speed": request.speed, "pitch": request.pitch, "style": request.style,
            "duration": round(audio.size / engine.SAMPLE_RATE, 4),
            "peaks": engine.waveform_peaks(audio),
        }
        path = self.path(item_id)
        try:
            path.write_bytes(wav)
            with self.connect() as db:
                db.execute(
                    "INSERT INTO tracks VALUES (:id, :created_at, :voice, :voice_name, :text, :speed, :pitch, :style, :duration, :peaks)",
                    {**record, "peaks": json.dumps(record["peaks"], separators=(",", ":"))},
                )
        except Exception:
            path.unlink(missing_ok=True)
            raise
        return {**record, "url": f"/api/audio/{item_id}"}

    def get(self, item_id):
        self.path(item_id)
        with self.connect() as db:
            row = db.execute("SELECT * FROM tracks WHERE id = ?", (item_id,)).fetchone()
        if row is None:
            raise FileNotFoundError("Track missing")
        return {**dict(row), "peaks": json.loads(row["peaks"]), "url": f"/api/audio/{item_id}"}

    def history(self):
        with self.connect() as db:
            rows = db.execute("""
                SELECT id, created_at, voice_name, duration, substr(text, 1, 144) AS excerpt
                FROM tracks ORDER BY created_at DESC, rowid DESC
            """).fetchall()
        return [dict(row) for row in rows]

    def folder(self):
        with self.connect() as db:
            row = db.execute("SELECT value FROM settings WHERE key='folder'").fetchone()
        return Path(row["value"]) if row else self.default_folder

    def change_folder(self, path):
        if not path.is_dir():
            raise engine.SpeechError("مجلد الحفظ المحدد غير متاح.")
        with self.connect() as db:
            db.execute("INSERT OR REPLACE INTO settings VALUES ('folder', ?)", (str(path),))

    def save_audio(self, wav, fmt, base):
        directory = self.folder()
        if not directory.is_dir():
            raise engine.SpeechError("مجلد الحفظ غير متاح. اختر مجلدًا آخر.")
        data = engine.export_audio(wav, fmt)
        base = re.sub(r"[^\w\-]+", "-", base)[:60] or "kosay-voice"
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        for copy in range(1000):
            target = directory / f"{base}-{stamp}{f'-{copy}' if copy else ''}.{fmt}"
            if not target.exists():
                target.write_bytes(data)
                return target
        raise engine.SpeechError("يوجد عدد كبير من النسخ بالاسم نفسه في مجلد الحفظ.")

    def export(self, item_id, fmt):
        record = self.get(item_id)
        directory = self.folder()
        if not directory.is_dir():
            raise engine.SpeechError("مجلد الحفظ غير متاح. اختر مجلدًا آخر.")
        data = engine.export_audio(self.path(item_id).read_bytes(), fmt)
        stamp = datetime.fromisoformat(record["created_at"]).astimezone().strftime("%Y%m%d-%H%M%S")
        name = f"{record['voice']}-{stamp}-{item_id[:6]}"
        with NamedTemporaryFile(dir=directory, prefix=".kosay-", suffix=".tmp", delete=False) as file:
            temporary = Path(file.name)
            try:
                file.write(data)
            except OSError:
                file.close()
                temporary.unlink(missing_ok=True)
                raise
        try:
            for copy in range(1000):
                suffix = f"-{copy}" if copy else ""
                target = directory / f"{name}{suffix}.{fmt}"
                try:
                    temporary.rename(target)
                    return target
                except FileExistsError:
                    continue
            raise engine.SpeechError("يوجد عدد كبير من النسخ بالاسم نفسه في مجلد الحفظ.")
        finally:
            temporary.unlink(missing_ok=True)


class StudioServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, port, storage):
        super().__init__((HOST, port), Handler)
        self.storage = storage
        self.synthesis = Lock()
        self.picker = Lock()


class RequestError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


def selected_format(body):
    fmt = body.get("format", "wav")
    if fmt not in FORMATS:
        raise engine.SpeechError("صيغة التصدير المتاحة هي WAV أو MP3.")
    if fmt == "mp3" and not engine.FFMPEG:
        raise engine.SpeechError("FFmpeg غير متاح لتصدير MP3.")
    return fmt


class Handler(BaseHTTPRequestHandler):
    timeout = 15
    server_version = "KosayVoiceStudio/1.1"

    def log_message(self, format, *args):
        pass

    def send_data(self, status, content_type, content, headers=()):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; media-src 'self' blob:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'")
        for key, value in headers:
            self.send_header(key, value)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(content)

    def send_json(self, status, data):
        self.send_data(status, "application/json; charset=utf-8",
                       json.dumps(data, ensure_ascii=False).encode("utf-8"))

    def accept_origin(self):
        port = self.server.server_address[1]
        endpoints = {f"127.0.0.1:{port}", f"localhost:{port}"}
        if self.headers.get("Host", "").lower() not in endpoints:
            raise RequestError(HTTPStatus.FORBIDDEN, "هذه الواجهة متاحة من الجهاز المحلي فقط.")
        origin = self.headers.get("Origin")
        if origin and origin not in {f"http://{host}" for host in endpoints}:
            raise RequestError(HTTPStatus.FORBIDDEN, "لا يُسمح لصفحة خارجية باستعمال الاستوديو.")
        if self.headers.get("Sec-Fetch-Site") == "cross-site":
            raise RequestError(HTTPStatus.FORBIDDEN, "لا يُسمح لصفحة خارجية باستعمال الاستوديو.")

    def run_request(self, operation):
        try:
            self.accept_origin()
            operation(urlsplit(self.path).path)
        except RequestError as error:
            self.send_json(error.status, {"error": str(error)})
        except engine.SpeechError as error:
            self.send_json(HTTPStatus.BAD_REQUEST, {"error": str(error)})
        except FileNotFoundError:
            self.send_json(HTTPStatus.NOT_FOUND, {"error": "الملف المطلوب غير موجود."})
        except PermissionError:
            self.send_json(HTTPStatus.FORBIDDEN, {"error": "لا تتوفر صلاحية الوصول إلى هذا المجلد."})
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            return
        except (URLError, TimeoutError):
            self.send_json(HTTPStatus.BAD_GATEWAY, {"error": "تعذّر الاتصال بخادم التحديثات. تحقّق من الإنترنت."})
        except Exception:
            log.exception("Request failed")
            self.send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": "تعذّر إكمال العملية داخل المحرك المحلي."})

    def do_GET(self):
        self.run_request(self.get)

    do_HEAD = do_GET

    def do_POST(self):
        self.run_request(self.post)

    def get(self, path):
        web_file = (WEB / ("index.html" if path == "/" else path.lstrip("/"))).resolve()
        if path in ("/", "/favicon.ico") or (not path.startswith(("/api/", "/v1/")) and web_file.is_file() and WEB.resolve() in web_file.parents):
            if path == "/favicon.ico":
                web_file = WEB / "favicon.ico"
            kind = WEB_TYPES.get(web_file.suffix, "application/octet-stream")
            if kind.startswith("text/"):
                kind += "; charset=utf-8"
            self.send_data(HTTPStatus.OK, kind, web_file.read_bytes())
            return
        if path in STATIC_ROUTES:
            name, kind = STATIC_ROUTES[path]
            if kind.startswith("text/"):
                kind += "; charset=utf-8"
            self.send_data(HTTPStatus.OK, kind, (STATIC / name).read_bytes())
            return
        storage = self.server.storage
        if path == "/v1/health":
            self.send_json(HTTPStatus.OK, {
                "name": SERVICE_NAME, "version": VERSION,
                "status": "ready" if engine.model_files_ready() else "setup_required",
                "device": "cpu", "offline": True,
                "formats": FORMATS if engine.FFMPEG else ("wav",), "max_characters": engine.TEXT_LIMIT,
            })
        elif path == "/v1/voices":
            self.send_json(HTTPStatus.OK, {"voices": [voice.public() for voice in VOICES]})
        elif path == "/api/version":
            self.send_json(HTTPStatus.OK, {"version": updater.installed()[0], "rollback": updater.rollback_info(), "update": dict(updater.state)})
        elif path == "/api/update/check":
            self.send_json(HTTPStatus.OK, updater.check())
        elif path == "/api/clones":
            self.send_json(HTTPStatus.OK, {"available": clones.available(), "voices": clones.list()})
        elif re.fullmatch(f"/api/clones/{TRACK_PATTERN}/recording", path):
            self.serve_audio(clones.recording(path.split("/")[3]))
        elif path == "/api/state":
            self.send_json(HTTPStatus.OK, {"folder": str(storage.folder()), "history": storage.history()})
        elif re.fullmatch(f"/api/tracks/{TRACK_PATTERN}", path):
            self.send_json(HTTPStatus.OK, storage.get(path.rsplit("/", 1)[1]))
        elif re.fullmatch(f"/api/audio/{TRACK_PATTERN}", path):
            self.serve_audio(storage.path(path.rsplit("/", 1)[1]))
        else:
            raise FileNotFoundError(path)

    def serve_audio(self, path):
        size = path.stat().st_size
        request_range = self.headers.get("Range")
        if not request_range:
            self.send_data(HTTPStatus.OK, "audio/wav", path.read_bytes(), [("Accept-Ranges", "bytes")])
            return
        match = re.fullmatch(r"bytes=(\d*)-(\d*)", request_range)
        if not match or not any(match.groups()):
            raise RequestError(HTTPStatus.REQUESTED_RANGE_NOT_SATISFIABLE, "نطاق المعاينة غير صالح.")
        low, high = match.groups()
        start = int(low) if low else max(0, size - int(high))
        end = min(int(high), size - 1) if low and high else size - 1
        if start > end:
            raise RequestError(HTTPStatus.REQUESTED_RANGE_NOT_SATISFIABLE, "نطاق المعاينة خارج الملف.")
        with path.open("rb") as file:
            file.seek(start)
            data = file.read(end - start + 1)
        headers = [("Accept-Ranges", "bytes"), ("Content-Range", f"bytes {start}-{end}/{size}")]
        self.send_data(HTTPStatus.PARTIAL_CONTENT, "audio/wav", data, headers)

    def read_body(self):
        if self.headers.get_content_type() != "application/json":
            raise RequestError(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, "أرسل المحتوى بصيغة JSON.")
        try:
            size = int(self.headers.get("Content-Length", "0"))
        except ValueError as error:
            raise RequestError(HTTPStatus.BAD_REQUEST, "حجم الطلب غير صالح.") from error
        limit = 80 * 1024 * 1024 if self.path.startswith(("/api/save", "/api/clones/new")) else 64 * 1024
        if not 0 < size <= limit:
            raise RequestError(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, "حجم الطلب غير مدعوم.")
        try:
            data = json.loads(self.rfile.read(size))
        except (ValueError, UnicodeDecodeError) as error:
            raise RequestError(HTTPStatus.BAD_REQUEST, "تعذّر قراءة JSON.") from error
        if not isinstance(data, dict):
            raise RequestError(HTTPStatus.BAD_REQUEST, "ينبغي أن يكون الطلب كائن JSON.")
        return data

    @staticmethod
    def run_update(action):
        try:
            action()
        except Exception as error:  # state carries the message to the interface
            log.warning("update failed: %s", error)

    def post(self, path):
        body = self.read_body()
        store = self.server.storage
        if path in ("/api/generate", "/v1/tts"):
            request = engine.parse_request(body)
            fmt = selected_format(body) if path == "/v1/tts" else "wav"
            if not self.server.synthesis.acquire(blocking=False):
                raise RequestError(HTTPStatus.CONFLICT, "المحرك يولّد مقطعًا آخر. أعد المحاولة بعد اكتماله.")
            try:
                audio = engine.generate(request)
                wav = engine.wav_bytes(audio)
                if path == "/api/generate":
                    self.send_json(HTTPStatus.CREATED, store.store(request, audio, wav))
                else:
                    result = engine.export_audio(wav, fmt)
                    media_type = "audio/wav" if fmt == "wav" else "audio/mpeg"
                    headers = [("Content-Disposition", f'attachment; filename="{request.voice.id}.{fmt}"')]
                    self.send_data(HTTPStatus.OK, media_type, result, headers)
            finally:
                self.server.synthesis.release()
        elif path == "/api/export":
            self.send_json(HTTPStatus.OK, {"path": str(store.export(body.get("id"), selected_format(body)))})
        elif path == "/api/folder":
            if not self.server.picker.acquire(blocking=False):
                raise RequestError(HTTPStatus.CONFLICT, "نافذة اختيار المجلد مفتوحة.")
            try:
                if PICK_FOLDER:
                    folder = PICK_FOLDER(str(store.folder()))
                    if folder:
                        store.change_folder(Path(folder))
                    self.send_json(HTTPStatus.OK, {"folder": str(store.folder())})
                    return
                executable = Path(sys.executable).with_name("python.exe")
                result = subprocess.run(
                    [str(executable), str(engine.ROOT / "launch.py"), "--pick-folder", str(store.folder())],
                    capture_output=True, timeout=180, creationflags=engine.CREATE_NO_WINDOW,
                )
                if result.returncode:
                    raise RuntimeError("Windows folder picker failed")
                folder = json.loads(result.stdout)
                if folder:
                    store.change_folder(Path(folder))
                self.send_json(HTTPStatus.OK, {"folder": str(store.folder())})
            finally:
                self.server.picker.release()
        elif path == "/api/save":
            import base64
            fmt = selected_format(body)
            wav = base64.b64decode(body.get("audio") or "")
            if not wav.startswith(b"RIFF"):
                raise RequestError(HTTPStatus.BAD_REQUEST, "ملف صوت غير صالح.")
            self.send_json(HTTPStatus.OK, {"path": str(store.save_audio(wav, fmt, str(body.get("name") or "kosay-voice")))})
        elif path == "/api/clones/new":
            import base64
            if body.get("consent") is not True:
                raise RequestError(HTTPStatus.BAD_REQUEST, "أكّد أنّ الصوت صوتك أو أنّ لديك إذنًا باستعماله.")
            if not self.server.synthesis.acquire(blocking=False):
                raise RequestError(HTTPStatus.CONFLICT, "المحرك مشغول. أعد المحاولة بعد لحظة.")
            try:
                self.send_json(HTTPStatus.CREATED, clones.create(str(body.get("name") or ""), base64.b64decode(body.get("audio") or "")))
            finally:
                self.server.synthesis.release()
        elif path == "/api/clones/delete":
            self.send_json(HTTPStatus.OK, clones.delete(str(body.get("id") or ""), str(body.get("part") or "all")))
        elif path == "/api/update/apply":
            Thread(target=self.run_update, args=(updater.apply,), daemon=True).start()
            self.send_json(HTTPStatus.ACCEPTED, {"started": True})
        elif path == "/api/update/rollback":
            self.send_json(HTTPStatus.OK, updater.rollback())
        elif path == "/api/update/restart":
            pythonw = engine.ROOT / "python" / "pythonw.exe"
            if not pythonw.is_file():
                raise RequestError(HTTPStatus.CONFLICT, "أغلق التطبيق وافتحه من جديد.")
            subprocess.Popen([str(pythonw), str(engine.ROOT / "desktop.py")], cwd=str(engine.ROOT),
                             creationflags=0x00000008 | 0x00000200)
            self.send_json(HTTPStatus.OK, {"restarting": True})
            Thread(target=lambda: (__import__("time").sleep(1.5), os._exit(0)), daemon=True).start()
        elif path == "/api/open-folder":
            os.startfile(str(store.folder()))
            self.send_json(HTTPStatus.OK, {"ok": True})
        elif path == "/api/stop":
            if not self.server.synthesis.acquire(blocking=False):
                raise RequestError(HTTPStatus.CONFLICT, "انتظر انتهاء التوليد قبل إيقاف المحرك.")
            self.send_json(HTTPStatus.OK, {"stopping": True})
            Thread(target=self.server.shutdown, daemon=True).start()
        else:
            raise FileNotFoundError(path)


def serve(port=PORT):
    storage = Storage(DATA_HOME)
    handler = RotatingFileHandler(storage.root / "studio.log", maxBytes=512 * 1024, backupCount=1, encoding="utf-8")
    logging.basicConfig(level=logging.INFO, handlers=[handler])
    with StudioServer(port, storage) as service:
        log.info("%s listening on http://%s:%s", SERVICE_NAME, HOST, port)
        service.serve_forever()
