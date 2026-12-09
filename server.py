"""Qur'on so'zlari — Railway server.

Statik sahifani (public/) beradi va tuzatishlarni SQLite bazasida saqlaydi.
Faqat Python standart kutubxonasi ishlatiladi, qo'shimcha paket kerak emas.

Muhit o'zgaruvchilari:
  PORT        — Railway o'zi beradi
  EDIT_TOKEN  — tahrirlash paroli (o'rnatilmasa, tahrirlash yopiq)
  DB_PATH     — baza fayli (standart: /data/fixes.db, /data bo'lmasa ./fixes.db)
"""
import gzip
import hmac
import json
import mimetypes
import os
import re
import sqlite3
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlparse

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "public")
PORT = int(os.environ.get("PORT", "8080"))
TOKEN = os.environ.get("EDIT_TOKEN", "")
DB_PATH = os.environ.get("DB_PATH") or ("/data/fixes.db" if os.path.isdir("/data") else "fixes.db")
KEY_RE = re.compile(r"^\d{1,4}-\d{1,5}$")
LOC_RE = re.compile(r"^\d{1,3}:\d{1,3}:\d{1,3}$")
MAX_BODY = 5 * 1024 * 1024

_lock = threading.Lock()
_db = sqlite3.connect(DB_PATH, check_same_thread=False)
_db.execute("PRAGMA journal_mode=WAL")
_db.execute("""CREATE TABLE IF NOT EXISTS fixes(
    key TEXT PRIMARY KEY, loc TEXT, word TEXT, updated REAL NOT NULL)""")
_db.execute("""CREATE TABLE IF NOT EXISTS history(
    id INTEGER PRIMARY KEY AUTOINCREMENT, key TEXT NOT NULL, loc TEXT, word TEXT, at REAL NOT NULL)""")
_db.commit()

_gz_cache = {}


def all_fixes():
    with _lock:
        rows = _db.execute("SELECT key, loc, word, updated FROM fixes").fetchall()
    out = {}
    for k, loc, word, upd in rows:
        f = {"updated": upd}
        if loc:
            f["loc"] = loc
        if word:
            f["word"] = word
        out[k] = f
    return out


def clean(v, kind):
    if v is None:
        return ""
    v = str(v).strip()
    if not v:
        return ""
    if kind == "loc":
        return v if LOC_RE.match(v) else None
    return v[:200]


def put_fix(key, loc, word, now):
    """loc/word: '' = o'chirish. Ikkalasi ham bo'sh bo'lsa tuzatish o'chiriladi."""
    with _lock:
        if loc or word:
            _db.execute("INSERT INTO fixes(key,loc,word,updated) VALUES(?,?,?,?) "
                        "ON CONFLICT(key) DO UPDATE SET loc=excluded.loc, word=excluded.word, updated=excluded.updated",
                        (key, loc or None, word or None, now))
        else:
            _db.execute("DELETE FROM fixes WHERE key=?", (key,))
        _db.execute("INSERT INTO history(key,loc,word,at) VALUES(?,?,?,?)", (key, loc or None, word or None, now))
        _db.commit()


class Handler(BaseHTTPRequestHandler):
    server_version = "QuronSozlari/1.0"

    def log_message(self, fmt, *args):
        print("%s %s" % (self.address_string(), fmt % args), flush=True)

    # ---------- yordamchi ----------
    def send_json(self, obj, status=200):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def authed(self):
        if not TOKEN:
            self.send_json({"error": "Serverda EDIT_TOKEN o'rnatilmagan, tahrirlash yopiq"}, 403)
            return False
        given = self.headers.get("X-Edit-Token", "")
        if not hmac.compare_digest(given.encode(), TOKEN.encode()):
            self.send_json({"error": "Parol noto'g'ri"}, 401)
            return False
        return True

    def read_json(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n <= 0 or n > MAX_BODY:
            raise ValueError("bo'sh yoki juda katta so'rov")
        return json.loads(self.rfile.read(n).decode("utf-8"))

    # ---------- GET ----------
    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/api/fixes":
            return self.send_json({"fixes": all_fixes(), "editable": bool(TOKEN)})
        if path == "/api/check":
            if self.authed():
                self.send_json({"ok": True})
            return
        if path == "/api/history":
            if not self.authed():
                return
            with _lock:
                rows = _db.execute("SELECT key,loc,word,at FROM history ORDER BY id DESC LIMIT 500").fetchall()
            return self.send_json([{"key": k, "loc": l, "word": w, "at": a} for k, l, w, a in rows])
        if path == "/healthz":
            return self.send_json({"ok": True})
        self.serve_static(path)

    def serve_static(self, path):
        rel = unquote(path).lstrip("/") or "index.html"
        full = os.path.realpath(os.path.join(ROOT, rel))
        if not full.startswith(os.path.realpath(ROOT) + os.sep) or not os.path.isfile(full):
            self.send_response(404)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write("Topilmadi".encode())
            return
        ctype = mimetypes.guess_type(full)[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype in ("application/json", "application/javascript"):
            ctype += "; charset=utf-8"
        data = None
        enc = None
        if full.endswith((".json", ".html")) and "gzip" in self.headers.get("Accept-Encoding", ""):
            mtime = os.path.getmtime(full)
            hit = _gz_cache.get(full)
            if not hit or hit[0] != mtime:
                with open(full, "rb") as f:
                    hit = (mtime, gzip.compress(f.read(), 6))
                _gz_cache[full] = hit
            data, enc = hit[1], "gzip"
        if data is None:
            with open(full, "rb") as f:
                data = f.read()
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        if enc:
            self.send_header("Content-Encoding", enc)
            self.send_header("Vary", "Accept-Encoding")
        cache = "no-cache" if full.endswith((".html", ".json")) else "public, max-age=604800"
        self.send_header("Cache-Control", cache)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    # ---------- POST ----------
    def do_POST(self):
        path = urlparse(self.path).path
        if path not in ("/api/fixes", "/api/import"):
            return self.send_json({"error": "Topilmadi"}, 404)
        if not self.authed():
            return
        try:
            body = self.read_json()
        except Exception as e:
            return self.send_json({"error": "JSON o'qilmadi: %s" % e}, 400)
        now = time.time()
        if path == "/api/fixes":
            items = body if isinstance(body, list) else [body]
            todo = []
            for it in items:
                if not isinstance(it, dict):
                    return self.send_json({"error": "Noto'g'ri yozuv"}, 400)
                key = str(it.get("key", ""))
                loc, word = clean(it.get("loc"), "loc"), clean(it.get("word"), "word")
                if not KEY_RE.match(key) or loc is None:
                    return self.send_json({"error": "Noto'g'ri kalit yoki joy: %s" % key}, 400)
                todo.append((key, loc, word))
            for key, loc, word in todo:
                put_fix(key, loc, word, now)
            saved = len(todo)
            return self.send_json({"ok": True, "saved": saved, "updated": now})
        # /api/import — zaxira fayldan birlashtirish (mavjudlarini almashtiradi)
        src = body.get("fixes", body) if isinstance(body, dict) else {}
        n = 0
        for key, v in src.items():
            if isinstance(v, str):
                v = {"loc": v}
            if not KEY_RE.match(str(key)) or not isinstance(v, dict):
                continue
            loc, word = clean(v.get("loc"), "loc"), clean(v.get("word"), "word")
            if loc is None or not (loc or word):
                continue
            put_fix(str(key), loc, word, now)
            n += 1
        return self.send_json({"ok": True, "imported": n})


if __name__ == "__main__":
    print("Baza: %s | Tahrirlash: %s | Port: %d" % (DB_PATH, "ochiq (parol bilan)" if TOKEN else "YOPIQ (EDIT_TOKEN yo'q)", PORT), flush=True)
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
