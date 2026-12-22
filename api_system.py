"""프로그램 업데이트, AI 기능, 글꼴·접속 QR."""
import io, os, shutil, sys, threading, time, traceback

import core, groups, render, textkit, updater, ai
from api_photos import find_ai_names
from app_state import DATA, DEFAULT_REPO, S, VERSION, busy, lan_ip, lan_ips, run_job



# ---------------------------------------------------------------- 업데이트 (원클릭)
def _upd_cfg():
    c = S.g.setdefault("update", {"repo": "", "token": ""})
    if not c.get("repo"):
        c["repo"] = DEFAULT_REPO
    return c


def api_update_info(q, b):
    c = _upd_cfg()
    return {"version": VERSION, "repo": c.get("repo", ""), "has_token": bool(c.get("token")), "backup": updater.last_backup(),
            "last_check": S.g.get("update_last")}


def api_update_config(q, b):
    c = _upd_cfg()
    if "repo" in b:
        c["repo"] = (b.get("repo") or "").strip().replace("https://github.com/", "").strip("/")
    if b.get("token") is not None:
        c["token"] = (b.get("token") or "").strip()
    S.save_global()
    return api_update_info(q, b)


def api_update_check(q, b):
    try:
        r = updater.check(_upd_cfg(), VERSION)
    except Exception as e:
        if not b.get("quiet"):
            raise
        return {"newer": False, "error": str(e)}      # 저절로 확인할 때는 조용히 넘어감
    S.g["update_last"] = {"latest": r["latest"], "newer": r["newer"], "notes": r["notes"], "size": r["size"], "time": time.time()}
    S.save_global()
    return {k: r[k] for k in ("latest", "newer", "notes", "size", "files")}


def _restart_soon():
    S.restart = True


def api_update_apply(q, b):
    if busy("main"):
        raise RuntimeError("영상 만들기·분석이 끝난 뒤에 업데이트해 주세요")

    def job(j):
        def prog(f, msg):
            j["progress"], j["total"], j["msg"] = int(f * 100), 100, msg
        cfg = _upd_cfg()
        prog(0.02, "새 버전 확인 중")
        info = updater.check(cfg, VERSION)
        if not info["newer"]:
            j["result"] = {"version": VERSION, "changed": 0, "restart": False, "msg": "이미 최신 버전이에요"}
            return
        man, files = updater.download_files(cfg, info, lambda f, m: prog(0.05 + f * 0.6, m))
        r = updater.apply_files(man, files, VERSION, lambda f, m: prog(0.7 + f * 0.28, m))
        j["result"] = r
        if r.get("restart"):
            prog(1.0, "다시 켜는 중이에요")
            threading.Timer(1.5, _restart_soon).start()
    run_job("app_update", job, "프로그램 업데이트", slot="aux")
    return {"ok": True}


def api_update_rollback(q, b):
    if busy("main"):
        raise RuntimeError("하고 있는 일이 끝난 뒤에 해주세요")
    r = updater.rollback()
    threading.Timer(1.0, _restart_soon).start()
    return r


def handle_update_zip(h):
    """패치 zip을 직접 올려서 업데이트 (인터넷 저장소 없이)"""
    if busy("main"):
        raise RuntimeError("영상 만들기·분석이 끝난 뒤에 업데이트해 주세요")
    n = int(h.headers.get("Content-Length") or 0)
    if n <= 0 or n > 200 * 1024 * 1024:
        raise RuntimeError("파일 크기가 이상해요")
    data = h.rfile.read(n)
    r = updater.apply(data, VERSION)
    if r.get("restart"):
        threading.Timer(1.5, _restart_soon).start()
    return r
# ---------------------------------------------------------------- AI 기능
_nvidia = None


def has_nvidia():
    global _nvidia
    if _nvidia is None:
        _nvidia = bool(shutil.which("nvidia-smi")) or os.path.exists(r"C:\Windows\System32\nvidia-smi.exe")
    return _nvidia


def gpu_hint():
    """NVIDIA 그래픽카드가 있는데 AI 기능이 덜 깔렸으면 알려주기"""
    return has_nvidia() and not ai.ok("gpu", False) and not ai.ok("scene", False)


def api_ai_info(q, b):
    out = ai.summary()
    out["busy"] = bool(S.jobs.get("aux") and not S.jobs["aux"].get("done") and S.jobs["aux"].get("kind") in ("ai_install", "ai_test"))
    return out


def api_ai_sizes(q, b):
    return ai.plan_sizes(b.get("scene_size", "g"))


def auto_ai_install():
    """AI는 기본: NVIDIA 그래픽카드가 있는데 아직 안 깐 부분이 있으면 알아서 설치 (버전마다 한 번만 다시 시도)"""
    try:
        if S.g.get("ai_auto") is False or not has_nvidia():
            return
        st = ai._status()
        miss = [p for p in ai.ALL_PARTS if not ai.ok(p, False) and not st.get("off", {}).get(p)]
        if not miss:
            return
        tried = S.g.get("ai_auto_tried", {})
        if tried.get(VERSION) and set(miss) <= set(tried.get(VERSION) or []):
            return                         # 이 버전에서 이미 해봤는데 안 된 것만 남음 → 다음 업데이트 때 다시
        if busy("aux"):
            t = threading.Timer(60, auto_ai_install)
            t.daemon = True
            t.start()
            return
        S.g["ai_auto_tried"] = {VERSION: miss}
        S.save_global()
        api_ai_install({}, {"parts": miss, "auto": True})
        S.jobs["aux"]["auto"] = True
    except Exception:
        print(traceback.format_exc())


def api_ai_install(q, b):
    parts = [p for p in (b.get("parts") or ai.ALL_PARTS) if p in ai.ALL_PARTS]
    size = b.get("scene_size", "g") if b.get("scene_size") in ai.SCENE_MODELS else "g"

    def job(j):
        def prog(f, msg):
            if f is not None:
                j["progress"], j["total"] = int(f * 100), 100
            j["msg"] = msg
            j.setdefault("log", []).append(msg)
            del j["log"][:-80]
        j["result"] = ai.install(parts, size, prog, lambda: S.cancel_flags["aux"])
        j["progress"] = 100
    run_job("ai_install", job, "AI 기능 설치", slot="aux")
    return {"ok": True}


def api_ai_test(q, b):
    def job(j):
        j["msg"] = "AI 점검 중"
        j["result"] = ai.self_test()
    run_job("ai_test", job, "AI 점검", slot="aux")
    return {"ok": True}


def api_ai_off(q, b):
    ai.set_off(b["part"], b.get("off", True))
    return ai.summary()


def api_ai_caption(q, b):
    """화면 하나의 자막 초안 3개 (Kanana) — 활동 이름·AI가 본 장면·아이 수만 넘김"""
    if not ai.ok("caption"):
        raise RuntimeError("먼저 'AI 기능'에서 자막 초안 쓰기를 설치해 주세요")
    P = S.plan()
    u = P["slides"][int(b["i"])]
    its = [it for it in u["items"] if it["kind"] == "photo"]
    if u["kind"] in ("month", "text"):
        raise RuntimeError("사진 화면에서만 돼요")
    tags = []
    if its and ai.ok("scene"):
        try:
            r = ai.name_groups(S.folder, {"x": [os.path.join(S.folder, its[0]["path"])]})
            tags = [n for n, _ in r.get("x", [])]
        except Exception as e:
            print("장면 보기 실패:", e)
    fids = {it["id"] for it in its[:1]}
    kids = sum(1 for f in S.data["faces"] if f["item"] in fids)
    ex = [e for e in ((its[0].get("expr") if its else None) or []) if e]
    smile = bool(ex) and sum(e["smile"] for e in ex) / len(ex) > 0.5
    return {"captions": ai.captions(u.get("group_label") or "", tags, kids, smile)}


def api_ai_transcribe(q, b):
    """동영상 조각의 말소리 → 자막 후보 (Whisper)"""
    if not ai.ok("speech"):
        raise RuntimeError("먼저 'AI 기능'에서 말소리 → 자막을 설치해 주세요")
    P = S.plan()
    u = P["slides"][int(b["i"])]
    it = u["items"][0] if u["items"] else {"kind": ""}
    if it["kind"] != "video":
        raise RuntimeError("동영상 화면에서만 돼요")
    B = render.Builder3(S.folder, S.data, S.pr, P, render.Ctx(S.pr["style"], 0.3, P.get("aspect")))
    cs = [c for c in B.clip_sounds() if c["path"] == os.path.join(S.folder, it["path"]) and abs(c["ss"] - u["in"]) < 0.01]
    ss, ln = (cs[0]["ss"], cs[0]["len"] * cs[0]["spd"]) if cs else (u["in"], min(u["dur"], 8.0) * u["spd"])
    return {"text": ai.transcribe(os.path.join(S.folder, it["path"]), ss, ln)}


def api_ai_names(q, b):
    """사진 보고 활동 이름 추천 (SigLIP 2)"""
    if not ai.ok("scene"):
        raise RuntimeError("먼저 'AI 기능'에서 활동 이름 맞히기를 설치해 주세요")
    if not S.data:
        raise RuntimeError("사진 분석이 끝난 뒤에 해주세요")
    folder = S.folder
    G = groups.build(S.data, S.scene, S.pr)

    def job(j):
        def prog(i, n):
            j["progress"], j["total"], j["msg"] = i, max(1, n), f"사진 살펴보는 중 {i}/{n}"
        j["result"] = {"groups": find_ai_names(folder, G, prog)}
    run_job("ai_names", job, "AI 활동 이름 찾기")
    return {"ok": True}
_fonts = {"list": None}


def font_list():
    """설치된 한글 글꼴 목록 (윈도우 글꼴 폴더를 한 번만 읽고 디스크에 저장)."""
    if _fonts["list"] is None:
        cp = os.path.join(DATA, "fonts_cache.json")
        sig = ""
        if sys.platform == "win32":
            try:
                sig = str(int(os.path.getmtime("C:/Windows/Fonts"))) + str(len(os.listdir("C:/Windows/Fonts")))
            except Exception:
                pass
        c = core.read_json(cp, {})
        if c.get("sig") == sig and c.get("v") == 2:
            _fonts["list"] = [tuple(x) for x in c["fonts"]]
        if _fonts["list"] is None:
            _fonts["list"] = textkit.korean_fonts()
            try:
                core.write_json(cp, {"sig": sig, "v": 2, "fonts": _fonts["list"]})
            except Exception:
                pass
    return _fonts["list"]


def _prewarm():
    """처음 미리보기가 느리지 않게 글꼴을 미리 읽어 둠."""
    try:
        font_list()
        for f in textkit.BUNDLED:
            p = textkit.resolve(f)
            if p:
                textkit.cmap(p)
                textkit.font(p, 40)
        for f in textkit.FALLBACK:
            p = textkit.resolve(f)
            if p:
                textkit.cmap(p)
    except Exception:
        pass


def api_meta(q, b):
    fonts = [{"value": p, "label": n} for p, n in font_list()]
    themes = [{"id": k, "label": v["label"], "desc": v["desc"], "title_font": v["title_font"], "body_font": v["body_font"]}
              for k, v in render.THEMES.items()]
    return {"fonts": fonts, "themes": themes, "presets": groups.ACTIVITY_PRESETS}


def api_qr(q):
    import qrcode
    ip = q.get("ip", [""])[0]
    if ip not in lan_ips():
        ip = lan_ip()
    url = f"http://{ip}:{S.port}/#t={S.token}"
    img = qrcode.make(url, box_size=8, border=2)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


threading.Thread(target=_prewarm, daemon=True).start()
