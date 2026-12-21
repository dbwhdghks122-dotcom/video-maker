# -*- coding: utf-8 -*-
"""원클릭 업데이트: GitHub 릴리스(또는 패치 zip)에서 바뀐 파일만 받아 교체.

릴리스 형식: 자산 'update.zip' 안에 manifest.json + 바뀐 파일들.
  manifest.json = {"version": "4.3", "notes": "...", "files": {"server.py": "<sha256>", ...}, "requirements": "<sha256>"}
교체 전 지금 파일을 백업(DATA/update/backup_<버전>)하고, 되돌리기를 지원한다.
사진·프로젝트·설정(DATA 폴더)은 건드리지 않는다.
"""
import hashlib
import io
import json
import os
import shutil
import time
import urllib.error
import urllib.request
import zipfile

import core

APP = core.APP_DIR
UPD = os.path.join(core.DATA_DIR, "update")
SKIP_PREFIX = (".venv", "__pycache__", ".git")


def vtuple(v):
    out = []
    for p in str(v or "0").lstrip("vV").split("."):
        num = "".join(ch for ch in p if ch.isdigit())
        out.append(int(num) if num else 0)
    return tuple(out + [0] * (4 - len(out)))


def sha(path_or_bytes):
    h = hashlib.sha256()
    if isinstance(path_or_bytes, (bytes, bytearray)):
        h.update(path_or_bytes)
    else:
        with open(path_or_bytes, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
    return h.hexdigest()


def _safe_rel(rel):
    rel = rel.replace("\\", "/").lstrip("/")
    if not rel or ".." in rel.split("/") or rel.startswith(SKIP_PREFIX) or ":" in rel:
        raise ValueError(f"잘못된 파일 경로: {rel}")
    return rel


# ---------------------------------------------------------------- GitHub
class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def _get(url, token="", accept="application/vnd.github+json", timeout=30):
    """GitHub API 호출. 비공개 저장소의 파일은 다른 주소로 넘겨주는데, 그때는 열쇠를 떼고 받는다."""
    headers = {"Accept": accept, "User-Agent": "video-maker-updater", "X-GitHub-Api-Version": "2022-11-28"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    opener = urllib.request.build_opener(_NoRedirect)
    try:
        r = opener.open(urllib.request.Request(url, headers=headers), timeout=timeout)
        return r
    except urllib.error.HTTPError as e:
        if e.code in (301, 302, 303, 307, 308) and e.headers.get("Location"):
            return urllib.request.urlopen(urllib.request.Request(e.headers["Location"], headers={"User-Agent": "video-maker-updater"}), timeout=timeout)
        if e.code == 404:
            raise RuntimeError("저장소나 릴리스를 찾지 못했어요. 저장소 이름과 열쇠(비공개면 필요)를 확인해 주세요")
        if e.code in (401, 403):
            raise RuntimeError("GitHub 접근이 거절됐어요. 열쇠(토큰)를 확인해 주세요")
        raise RuntimeError(f"GitHub 응답 오류 {e.code}")
    except urllib.error.URLError:
        raise RuntimeError("인터넷에 연결되지 않았어요")


def _repo(cfg):
    repo = (cfg or {}).get("repo", "").strip().strip("/")
    if not repo or "/" not in repo:
        raise RuntimeError("먼저 저장소 이름을 넣어주세요 (예: 내아이디/video-maker)")
    return repo


def _raw(cfg, rel, branch="main"):
    """저장소 main 브랜치의 파일 하나 (비공개면 열쇠로)"""
    rel = urllib.request.quote(rel)
    return _get(f"https://api.github.com/repos/{_repo(cfg)}/contents/{rel}?ref={branch}", cfg.get("token", ""),
                accept="application/vnd.github.raw", timeout=120).read()


def check(cfg, current):
    """새 버전 확인. 저장소 main 브랜치의 manifest.json을 보고, 이 PC와 다른 파일만 셈."""
    man = json.loads(_raw(cfg, "manifest.json").decode("utf-8"))
    todo = diff(man)
    sizes = man.get("sizes", {})
    return {"latest": str(man.get("version", "")), "newer": vtuple(man.get("version")) > vtuple(current) and bool(todo),
            "notes": (man.get("notes") or "")[:2000], "size": sum(sizes.get(r, 0) for r in todo), "files": len(todo),
            "manifest": man, "mode": "branch"}


def check_release(cfg, current):
    """(예비) GitHub 릴리스에 update.zip을 올린 경우"""
    repo = _repo(cfg)
    rel = json.load(_get(f"https://api.github.com/repos/{repo}/releases/latest", cfg.get("token", "")))
    tag = rel.get("tag_name", "")
    asset = next((a for a in rel.get("assets", []) if a.get("name") == "update.zip"), None)
    if not asset:
        raise RuntimeError(f"릴리스 {tag}에 update.zip이 없어요")
    return {"latest": tag.lstrip("vV"), "newer": vtuple(tag) > vtuple(current), "notes": (rel.get("body") or "").strip()[:2000],
            "size": asset.get("size", 0), "asset": asset.get("url"), "public_url": asset.get("browser_download_url")}


def download_files(cfg, info, progress=None):
    """바뀐 파일만 하나씩 받아서 확인 → (manifest, {경로: 내용})"""
    man = info["manifest"]
    todo = diff(man)
    files = {}
    for i, rel in enumerate(todo):
        b = _raw(cfg, _safe_rel(rel))
        if sha(b) != man["files"][rel]:
            raise RuntimeError(f"받은 파일이 손상됐어요: {rel}")
        files[rel] = b
        if progress:
            progress((i + 1) / max(1, len(todo)), f"받는 중 {i + 1}/{len(todo)} · {rel}")
    return man, files


def download(cfg, info, progress=None):
    tok = cfg.get("token", "")
    r = _get(info["asset"], tok, accept="application/octet-stream", timeout=60) if tok else \
        urllib.request.urlopen(urllib.request.Request(info["public_url"], headers={"User-Agent": "video-maker-updater"}), timeout=60)
    total = int(r.headers.get("Content-Length") or info.get("size") or 0)
    buf = io.BytesIO()
    while True:
        chunk = r.read(1 << 16)
        if not chunk:
            break
        buf.write(chunk)
        if progress and total:
            progress(min(0.99, buf.tell() / total), f"받는 중 {buf.tell() // 1024}KB / {total // 1024}KB")
    return buf.getvalue()


# ---------------------------------------------------------------- 적용·되돌리기
def read_zip(data):
    z = zipfile.ZipFile(io.BytesIO(data))
    names = z.namelist()
    root = ""
    if "manifest.json" not in names:       # 폴더째 압축한 경우
        m = [n for n in names if n.endswith("/manifest.json")]
        if not m:
            raise RuntimeError("업데이트 파일이 아니에요 (manifest.json 없음)")
        root = m[0][: -len("manifest.json")]
    man = json.loads(z.read(root + "manifest.json").decode("utf-8"))
    files = {}
    for rel, h in man.get("files", {}).items():
        rel = _safe_rel(rel)
        if root + rel in names:
            b = z.read(root + rel)
            if sha(b) != h:
                raise RuntimeError(f"받은 파일이 손상됐어요: {rel}")
            files[rel] = b
    return man, files


def diff(man):
    """이 PC 파일과 내용이 다른(또는 없는) 파일 목록"""
    out = []
    for rel, h in man.get("files", {}).items():
        p = os.path.join(APP, _safe_rel(rel))
        if not os.path.exists(p) or sha(p) != h:
            out.append(rel)
    return out


def plan(man, files):
    """바꿀 파일, 새 파일, 받지 못했는데 다른 파일(전체 받기 필요) 계산"""
    change, add, missing = [], [], []
    for rel, h in man.get("files", {}).items():
        p = os.path.join(APP, rel)
        cur = sha(p) if os.path.exists(p) else None
        if cur == h:
            continue
        if rel in files:
            (change if cur else add).append(rel)
        else:
            missing.append(rel)
    return change, add, missing


def apply(data, current, progress=None):
    man, files = read_zip(data)
    return apply_files(man, files, current, progress)


def apply_files(man, files, current, progress=None):
    if vtuple(man.get("min_version", "0")) > vtuple(current):
        raise RuntimeError(f"이 업데이트는 {man['min_version']} 이상에서만 돼요. 전체 설치 파일을 받아주세요")
    change, add, missing = plan(man, files)
    if missing:
        raise RuntimeError("이 업데이트에 빠진 파일이 있어요: " + ", ".join(missing[:5]) + " — 전체 설치 파일을 받아주세요")
    if not change and not add:
        return {"version": man.get("version"), "changed": 0, "restart": False}
    os.makedirs(UPD, exist_ok=True)
    bk = os.path.join(UPD, f"backup_{current}_{time.strftime('%m%d%H%M%S')}")
    os.makedirs(bk, exist_ok=True)
    for rel in change:
        dst = os.path.join(bk, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(os.path.join(APP, rel), dst)
    json.dump({"from": current, "to": man.get("version"), "changed": change, "added": add, "time": time.time()},
              open(os.path.join(bk, "_backup.json"), "w", encoding="utf-8"), ensure_ascii=False)
    req_before = sha(os.path.join(APP, "requirements.txt")) if os.path.exists(os.path.join(APP, "requirements.txt")) else ""
    todo = change + add
    for i, rel in enumerate(todo):
        p = os.path.join(APP, rel)
        os.makedirs(os.path.dirname(p) or APP, exist_ok=True)
        tmp = p + ".new"
        with open(tmp, "wb") as f:
            f.write(files[rel])
        os.replace(tmp, p)
        if progress:
            progress((i + 1) / len(todo), f"바꾸는 중 {i + 1}/{len(todo)}")
    req_after = sha(os.path.join(APP, "requirements.txt")) if os.path.exists(os.path.join(APP, "requirements.txt")) else ""
    if req_after != req_before:
        open(os.path.join(UPD, "need_pip"), "w").write("1")
    _prune()
    return {"version": man.get("version"), "changed": len(todo), "restart": True, "backup": bk}


def _backups():
    if not os.path.isdir(UPD):
        return []
    out = []
    for d in os.listdir(UPD):
        p = os.path.join(UPD, d, "_backup.json")
        if d.startswith("backup_") and os.path.exists(p):
            try:
                out.append((json.load(open(p, encoding="utf-8")), os.path.join(UPD, d)))
            except Exception:
                pass
    return sorted(out, key=lambda x: -x[0].get("time", 0))


def _prune(keep=3):
    for _, d in _backups()[keep:]:
        shutil.rmtree(d, ignore_errors=True)


def last_backup():
    b = _backups()
    return {"from": b[0][0]["from"], "to": b[0][0]["to"]} if b else None


def rollback():
    b = _backups()
    if not b:
        raise RuntimeError("되돌릴 이전 버전이 없어요")
    meta, d = b[0]
    for rel in meta.get("changed", []):
        src = os.path.join(d, rel)
        if os.path.exists(src):
            shutil.copy2(src, os.path.join(APP, rel))
    for rel in meta.get("added", []):
        try:
            os.remove(os.path.join(APP, _safe_rel(rel)))
        except OSError:
            pass
    shutil.rmtree(d, ignore_errors=True)
    return {"version": meta.get("from"), "restart": True}


def pending_pip():
    return os.path.exists(os.path.join(UPD, "need_pip"))


def run_pip():
    """requirements.txt가 바뀌었으면 다시 켤 때 한 번 설치"""
    import subprocess
    import sys
    py = sys.executable
    if py.lower().endswith("pythonw.exe"):
        py = py[:-len("pythonw.exe")] + "python.exe"
    flags = 0x08000000 if os.name == "nt" else 0       # 콘솔 창 안 띄우기
    r = subprocess.run([py, "-m", "pip", "install", "-q", "-r", os.path.join(APP, "requirements.txt")],
                       capture_output=True, text=True, creationflags=flags)
    if r.returncode == 0:
        try:
            os.remove(os.path.join(UPD, "need_pip"))
        except OSError:
            pass
    return r.returncode == 0, (r.stdout + r.stderr)[-2000:]


# ---------------------------------------------------------------- 릴리스 만들기 (개발용)
SHIP_EXT = {".py", ".js", ".css", ".html", ".txt", ".bat", ".json", ".png", ".svg", ".ttf", ".onnx"}


def build(app_dir, out_zip, version, notes="", prev_manifest=None, min_version="4.2"):
    """app_dir 전체의 manifest + (이전 manifest와 다른 파일만 담은) update.zip"""
    files = {}
    for root, dirs, fs in os.walk(app_dir):
        dirs[:] = [d for d in dirs if not d.startswith(SKIP_PREFIX)]
        for f in fs:
            p = os.path.join(root, f)
            rel = os.path.relpath(p, app_dir).replace("\\", "/")
            if os.path.splitext(f)[1].lower() in SHIP_EXT or f in ("requirements.txt",):
                files[rel] = sha(p)
    sizes = {rel: os.path.getsize(os.path.join(app_dir, rel)) for rel in files}
    man = {"version": version, "notes": notes, "min_version": min_version, "files": files, "sizes": sizes}
    prev = (prev_manifest or {}).get("files", {})
    with zipfile.ZipFile(out_zip, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("manifest.json", json.dumps(man, ensure_ascii=False, indent=1))
        n = 0
        for rel, h in files.items():
            if prev.get(rel) != h:
                z.write(os.path.join(app_dir, rel), rel)
                n += 1
    return man, n
