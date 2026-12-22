"""영상 만들기 서버: PC에서 돌고, 같은 와이파이의 폰이 화면(web/)으로 접속한다. 주소(라우팅)와 HTTP만 여기서 다루고, 기능은 api_* 파일에 있다."""
import gzip, json, mimetypes, os, re, secrets, sys, threading, time, traceback, urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pics
import api_class as kl, api_make as mk, api_photos as ph, api_project as pj, api_songs as sg, api_system as sy, api_timeline as tl
from app_state import APP, DATA, S, _under, busy, lan_ip      # noqa: F401  (busy, lan_ip는 main.py가 씀)

WEB = os.path.join(APP, "web")

# ---------------------------------------------------------------- 주소표
# (기능, 필요한 것, 잠금)  필요한 것: "" 없음 / "project" 열린 프로젝트 / "data" 분석이 끝난 사진
# 잠금 1: 프로젝트를 고치는 짧은 일 → 폰과 PC가 동시에 눌러도 하나씩 차례로
GET = {
    "/api/state": (pj.api_state, "", 0),
    "/api/projects": (pj.api_projects, "", 0),
    "/api/upload_index": (pj.api_upload_index, "project", 0),
    "/api/groups": (ph.api_groups, "data", 0),
    "/api/clusters": (ph.api_clusters, "data", 0),
    "/api/cluster_faces": (ph.api_cluster_faces, "data", 0),
    "/api/kid_photos": (ph.api_kid_photos, "", 0),
    "/api/cleanup": (ph.api_cleanup, "data", 0),
    "/api/pics": (ph.api_pics, "", 0),
    "/api/plan": (mk.api_plan, "data", 0),
    "/api/outputs": (mk.api_outputs, "project", 0),
    "/api/songs": (sg.api_songs, "", 0),
    "/api/songs/recommend": (sg.api_song_recommend, "", 0),
    "/api/meta": (sy.api_meta, "", 0),
    "/api/update/info": (sy.api_update_info, "", 0),
    "/api/ai/info": (sy.api_ai_info, "", 0),
}
POST = {
    # 프로젝트·저장 위치
    "/api/project/new": (pj.api_project_new, "", 0),
    "/api/project/open": (pj.api_project_open, "", 0),
    "/api/project/rename": (pj.api_project_rename, "project", 1),
    "/api/project/delete": (pj.api_project_delete, "", 0),
    "/api/project/range": (pj.api_project_range, "", 1),
    "/api/project/tidy": (pj.api_project_tidy, "", 0),
    "/api/import_folder": (pj.api_import_folder, "", 0),
    "/api/fs/list": (pj.api_fs_list, "", 0),
    "/api/fs/mkdir": (pj.api_fs_mkdir, "", 0),
    "/api/storage": (pj.api_storage, "", 0),
    "/api/storage/set": (pj.api_storage_set, "", 0),
    "/api/storage/move": (pj.api_storage_move, "", 0),
    "/api/pick": (pj.api_pick, "", 0),
    "/api/open_path": (pj.api_open_path, "", 0),
    "/api/ping": (pj.api_ping, "", 0),
    # 우리 반
    "/api/class": (kl.api_class, "", 0),
    "/api/class/save": (kl.api_class_save, "", 1),
    "/api/class/reset": (kl.api_class_reset, "", 1),
    "/api/class/restore": (kl.api_class_restore, "", 1),
    # 사진·아이
    "/api/analyze": (ph.api_analyze, "project", 0),
    "/api/cancel": (ph.api_cancel, "", 0),
    "/api/group": (ph.api_group, "data", 1),
    "/api/item": (ph.api_item, "data", 1),
    "/api/names": (ph.api_names, "data", 1),
    "/api/face_toggle": (ph.api_face_toggle, "data", 1),
    "/api/roster": (ph.api_roster, "project", 1),
    "/api/privacy": (ph.api_privacy, "", 1),
    "/api/kid_boost": (ph.api_kid_boost, "data", 1),
    "/api/pick_log": (ph.api_pick_log, "", 1),
    "/api/photo/delete": (ph.api_photo_delete, "project", 1),
    "/api/photo/restore": (ph.api_photo_restore, "", 1),
    # 노래
    "/api/songs/set": (sg.api_songs_set, "project", 1),
    "/api/songs/pc": (sg.api_song_pc, "project", 0),
    "/api/songs/edit": (sg.api_song_edit, "", 0),
    "/api/songs/youtube": (sg.api_song_youtube, "", 0),
    "/api/songs/search": (sg.api_song_search, "", 0),
    "/api/ytdlp/update": (sg.api_ytdlp_update, "", 0),
    # 구성·완성
    "/api/timeline": (tl.api_timeline, "data", 1),
    "/api/style": (mk.api_style, "project", 1),
    "/api/render": (mk.api_render, "data", 0),
    "/api/export": (mk.api_export, "", 0),
    "/api/kid_videos": (mk.api_kid_videos, "", 0),
    "/api/kid_list": (mk.api_kid_list, "", 0),
    "/api/output/delete": (mk.api_output_delete, "project", 0),
    # 업데이트·AI
    "/api/update/config": (sy.api_update_config, "", 0),
    "/api/update/check": (sy.api_update_check, "", 0),
    "/api/update/apply": (sy.api_update_apply, "", 0),
    "/api/update/rollback": (sy.api_update_rollback, "", 0),
    "/api/ai/install": (sy.api_ai_install, "", 0),
    "/api/ai/test": (sy.api_ai_test, "", 0),
    "/api/ai/off": (sy.api_ai_off, "", 0),
    "/api/ai/names": (sy.api_ai_names, "", 0),
    "/api/ai/sizes": (sy.api_ai_sizes, "", 0),
    "/api/ai/caption": (sy.api_ai_caption, "data", 0),
    "/api/ai/transcribe": (sy.api_ai_transcribe, "data", 0),
}
UPLOAD = {"/api/upload": pj.handle_upload, "/api/voice/upload": tl.handle_voice_upload, "/api/songs/upload": sg.handle_song_upload, "/api/update/zip": sy.handle_update_zip}
NO_ACCESS = {"error": "접속 권한이 없어요. PC 화면의 QR을 다시 찍어주세요"}
FOREVER = {"Cache-Control": "max-age=31536000, immutable"}     # 주소에 내용 번호가 들어 있는 그림
CLOSE = {"Connection": "close"}                                 # 본문을 다 안 읽고 답할 때는 연결을 끊음 (다음 요청이 꼬이지 않게)


class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def _send(self, code, body, ctype="application/json; charset=utf-8", extra=None):
        if isinstance(body, (dict, list)):
            body = json.dumps(body, ensure_ascii=False, default=lambda o: o.item() if hasattr(o, "item") else str(o)).encode("utf-8")
        elif isinstance(body, str):
            body = body.encode("utf-8")
        extra = dict(extra or {})
        if len(body) > 4096 and ctype.startswith(("application/json", "text/", "application/javascript")) \
                and "gzip" in (self.headers.get("Accept-Encoding") or ""):
            body = gzip.compress(body, 5)
            extra["Content-Encoding"] = "gzip"
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        if "Cache-Control" not in extra:
            self.send_header("Cache-Control", "no-store" if ctype.startswith(("application/json", "text/html")) else "max-age=86400")
        for k, v in extra.items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            try:
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                pass

    def _auth(self, q):
        t = self.headers.get("X-Token", "") or q.get("t", [""])[0]
        return secrets.compare_digest(t.encode("utf-8", "replace"), S.token.encode())

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        q = urllib.parse.parse_qs(u.query)
        if u.path in ("/", "/index.html"):
            return self._static("index.html")
        if u.path in ("/manifest.json", "/icon.png", "/favicon.ico"):
            return self._static(u.path.lstrip("/").replace("favicon.ico", "icon.png"))
        if u.path.startswith("/static/"):
            return self._static(u.path[len("/static/"):])
        if not self._auth(q):
            return self._send(403, NO_ACCESS)
        S.last_ping = time.time()
        was, data = S.folder, S.data
        try:
            if u.path == "/media":
                return self._media(q.get("p", [""])[0], q.get("dl", ["0"])[0] == "1")
            img = self._picture(u.path, q)
            if img is not None:
                return img
        except Exception as e:
            if S.folder != was or S.data is not data:      # 그리는 사이에 다른 프로젝트를 열었거나 사진이 바뀜
                return self._send(404, {"error": "없음"}, extra={"Cache-Control": "no-store"})
            print(traceback.format_exc())
            return self._send(500, {"error": str(e)})
        self._call(GET.get(u.path), q, {})

    def _picture(self, path, q):
        """그림을 주는 주소들. 그림 주소가 아니면 None"""
        g = lambda k, d="": q.get(k, [d])[0]
        ctype, extra = "image/jpeg", None
        if path == "/api/pic.png":
            img, ctype, extra = pics.png(g("n"), max(48, min(400, int(g("s", "120") or 120)))), "image/png", {"Cache-Control": "max-age=86400"}
        elif path == "/api/label.png":
            img = ph.kcards_label(g("shape", "cloud"), g("key", "rainbow"), g("color"), g("text", "우리 반")[:20])
            ctype, extra = "image/png", {"Cache-Control": "max-age=86400"}
        elif path == "/api/mark.png":
            img, ctype, extra = tl.mark_png(q), "image/png", {"Cache-Control": "max-age=86400"}
        elif path == "/api/qr.png":
            img, ctype = sy.api_qr(q), "image/png"
        elif path in ("/api/slide_thumb", "/api/still"):
            if not S.data:
                img = None
            elif path == "/api/still":
                img = mk.api_still(q)
            else:
                img, extra = mk.api_slide_thumb(q), FOREVER if g("k") else None
        else:
            return None
        if img is None:
            self._send(404, {"error": "없음"}, extra={"Cache-Control": "no-store"})
        else:
            self._send(200, img, ctype, extra)
        return True

    def do_POST(self):
        u = urllib.parse.urlparse(self.path)
        q = urllib.parse.parse_qs(u.query)
        if not self._auth(q):
            return self._send(403, NO_ACCESS, extra=CLOSE)
        S.last_ping = time.time()
        if u.path in UPLOAD:
            try:
                if u.path != "/api/update/zip" and not S.folder:
                    raise RuntimeError("먼저 프로젝트를 만들어주세요")
                return self._send(200, UPLOAD[u.path](self))
            except Exception as e:
                print(traceback.format_exc())
                return self._send(400, {"error": str(e)}, extra=CLOSE)
        n = int(self.headers.get("Content-Length") or 0)
        try:
            b = json.loads(self.rfile.read(n) or b"{}")
        except Exception:
            b = {}
        self._call(POST.get(u.path), q, b)

    def _call(self, route, q, b):
        if not route:
            return self._send(404, {"error": "not found"})
        fn, needs, lock = route
        was = S.folder
        try:
            if needs and not S.folder:
                raise RuntimeError("먼저 프로젝트를 만들어주세요")
            if needs == "data" and not S.data:
                raise RuntimeError("먼저 사진을 올리고 분석해주세요")
            if lock:
                with S.lock:
                    r = fn(q, b)
            else:
                r = fn(q, b)
            self._send(200, r)
        except Exception as e:
            if needs and S.folder != was:      # 답을 만드는 사이에 다른 프로젝트를 열었음 (오류가 아님)
                return self._send(409, {"error": "다른 프로젝트를 여는 중이에요", "moved": True})
            print(traceback.format_exc())
            self._send(400, {"error": str(e)})

    def _static(self, name):
        p = os.path.normpath(os.path.join(WEB, name))
        if not _under(p, WEB) or not os.path.isfile(p):
            return self._send(404, "not found", "text/plain")
        ext = os.path.splitext(p)[1].lower()
        ctype = {".js": "application/javascript", ".css": "text/css", ".html": "text/html", ".json": "application/manifest+json",
                 ".png": "image/png", ".woff2": "font/woff2"}.get(ext) or mimetypes.guess_type(p)[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype.endswith(("javascript", "json")):
            ctype += "; charset=utf-8"
        st = os.stat(p)
        etag = f'"{int(st.st_mtime)}-{st.st_size}"'
        if self.headers.get("If-None-Match") == etag:
            self.send_response(304)
            self.send_header("ETag", etag)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        with open(p, "rb") as f:
            data = f.read()
        self._send(200, data, ctype, {"Cache-Control": "no-cache", "ETag": etag})

    def _media(self, p, dl):
        p = os.path.normpath(p)
        allowed = [DATA] + ([S.folder, S.out_dir()] if S.folder else [])
        if not any(_under(p, a) for a in allowed) or not os.path.isfile(p):
            return self._send(404, "not found", "text/plain")
        size = os.path.getsize(p)
        ctype = mimetypes.guess_type(p)[0] or "application/octet-stream"
        if p.lower().endswith(".m4a"):
            ctype = "audio/mp4"
        rng = self.headers.get("Range")
        start, end, code = 0, size - 1, 200
        mm = re.fullmatch(r"bytes=(\d*)-(\d*)", (rng or "").strip())
        if mm and (mm[1] or mm[2]):
            a, bb = mm[1], mm[2]
            start = int(a) if a else max(0, size - int(bb))
            end = min(int(bb) if (a and bb) else size - 1, size - 1)
            code = 206
            if start > end:                    # 파일 끝을 넘는 구간
                return self._send(416, "", "text/plain", {"Content-Range": f"bytes */{size}"})
        length = end - start + 1
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(length))
        self.send_header("Cache-Control", "no-cache" if p.lower().endswith((".mp4", ".m4a", ".mp3")) else "max-age=86400")
        if dl:
            fn = urllib.parse.quote(os.path.basename(p))
            self.send_header("Content-Disposition", f"attachment; filename*=UTF-8''{fn}")
        if code == 206:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.end_headers()
        if self.command == "HEAD":
            return
        try:
            with open(p, "rb") as f:
                f.seek(start)
                left = length
                while left > 0:
                    chunk = f.read(min(1 << 16, left))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    left -= len(chunk)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass

    do_HEAD = do_GET


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, request, client_address):
        e = sys.exc_info()[1]
        if isinstance(e, (ConnectionError, TimeoutError)):   # 폰 화면이 꺼지거나 창을 닫으면 흔히 생김
            return
        super().handle_error(request, client_address)


def serve(port=8765, host="0.0.0.0"):
    last = None
    for p in [port] + list(range(port + 1, port + 12)) + [0]:
        try:
            httpd = Server((host, p), H)
            S.port = httpd.server_address[1]
            t = threading.Timer(25, sy.auto_ai_install)      # AI는 기본으로 (그래픽카드가 있으면 알아서 설치)
            t.daemon = True
            t.start()
            return httpd
        except OSError as e:
            last = e
    raise last
