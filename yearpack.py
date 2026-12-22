"""1년 모음 영상: 분기 프로젝트 여러 개에서 활동마다 잘 나온 사진만 골라 새 프로젝트 하나로.

자료 정리 방식
- 지난 프로젝트 파일은 절대 바꾸지 않는다 (읽기만).
- 새 프로젝트 폴더: 프로젝트/<이름>/사진/<원래 프로젝트 이름>/<원래 파일 이름>
  (같은 디스크면 하드링크라 용량을 거의 안 씀, 안 되면 복사. 수정 시각은 그대로 → 날짜 유지)
- 활동 묶음·이름·자막·꾸민 카드 표시는 원래 프로젝트 설정에서 그대로 옮겨 온다.
- 사진 분석은 새 프로젝트에서 한 번 더 (고른 사진만이라 금방 끝남). 아이 이름은 얼굴 기억으로 자동 채움.
"""
import os, json, shutil, datetime, re

import core
import groups as G_


def _dt(it):
    return datetime.datetime.fromisoformat(it["date"])


def _pick_n(n_active):
    """활동 사진 수 → 고를 장수 (사진이 많을수록 조금 더)"""
    if n_active <= 3:
        return 1
    if n_active <= 10:
        return 2
    if n_active <= 25:
        return 3
    if n_active <= 50:
        return 4
    return 5


def load_source(path):
    data = core.load_analysis(path)
    pr = core.load_project(path)
    scene = core.load_scene(path) if data else None
    return data, scene, pr


def _photos_on_disk(path):
    out = []
    for root, _, files in os.walk(path):
        if "_영상작업" in root:
            continue
        for f in files:
            if os.path.splitext(f)[1].lower() in core.PHOTO_EXTS:
                full = os.path.join(root, f)
                out.append({"path": os.path.relpath(full, path).replace("\\", "/"), "date": core.item_date(full), "kind": "photo"})
    return out


def picks_for(path):
    """한 프로젝트에서 고를 사진 → {name, period, picks:[{path,label,caption,card,score,faces}], analyzed, total}"""
    data, scene, pr = load_source(path)
    name = os.path.basename(os.path.normpath(path))
    icfg = pr.get("items", {})
    picks = []
    if data:
        sc = core.photo_scores(data)
        gs = G_.build(data, scene, pr)
        nfaces = {}
        kids_in = {}
        names = core.cluster_names(data, pr)
        for f in data["faces"]:
            nfaces[f["item"]] = nfaces.get(f["item"], 0) + 1
            n = names.get(f["cluster"])
            if n:
                kids_in.setdefault(f["item"], set()).add(n)
        for g in gs:
            act = [it for it in g["active"] if it["kind"] == "photo"]
            if not act:
                continue
            cards = [it for it in act if icfg.get(it["path"], {}).get("card", it.get("card", False))]
            normal = [it for it in act if it not in cards]
            k = _pick_n(len(act))
            chosen = []
            if cards:   # 꾸민 카드가 있으면 활동 첫 장으로 하나
                chosen.append(cards[0])
            normal.sort(key=lambda it: -sc.get(it["id"], {}).get("score", 0))
            # 비슷한 사진은 피하고 서로 다른 장면으로
            for it in normal:
                if len(chosen) >= k + (1 if cards else 0):
                    break
                if any(core.hamming(it["hash"], c["hash"]) <= 10 for c in chosen):
                    continue
                chosen.append(it)
            for it in chosen:
                c = icfg.get(it["path"], {})
                picks.append({"path": it["path"], "date": it["date"], "label": g["name"] or "", "caption": c.get("caption", ""),
                              "card": it in cards, "score": sc.get(it["id"], {}).get("score", 0),
                              "faces": nfaces.get(it["id"], 0), "kids": sorted(kids_in.get(it["id"], set())), "gid": g["id"]})
        # 한 번도 안 나온 아이가 있으면 그 아이가 가장 잘 나온 사진을 하나 더
        shown = {k_ for p in picks for k_ in p["kids"]}
        byid = {it["id"]: it for it in data["items"]}
        gid_of = {it["path"]: g for g in gs for it in g["items"]}
        for kid, fl in core.children(data, pr).items():
            if kid in shown:
                continue
            fl = [f for f in fl if byid.get(f["item"], {}).get("kind") == "photo"
                  and not icfg.get(byid[f["item"]]["path"], {}).get("off")]
            if not fl:
                continue
            f = max(fl, key=lambda f: f["box"][2] * f["box"][3] * min(1.0, f.get("fsharp", 50) / 60))
            it = byid[f["item"]]
            if any(p["path"] == it["path"] for p in picks):
                continue
            g = gid_of.get(it["path"])
            picks.append({"path": it["path"], "date": it["date"], "label": (g or {}).get("name", ""), "caption": icfg.get(it["path"], {}).get("caption", ""),
                          "card": False, "score": sc.get(it["id"], {}).get("score", 0), "faces": nfaces.get(it["id"], 0),
                          "kids": sorted(kids_in.get(it["id"], set())), "gid": (g or {}).get("id", "")})
            shown |= set(kids_in.get(it["id"], set()))
        total = sum(1 for it in data["items"] if it["kind"] == "photo")
    else:
        # 분석 정보가 없는 오래된 프로젝트: 날짜별로 고르게
        ph = sorted(_photos_on_disk(path), key=lambda it: it["date"])
        total = len(ph)
        days = {}
        for it in ph:
            days.setdefault(it["date"][:10], []).append(it)
        for d, its in days.items():
            k = _pick_n(len(its))
            step = max(1, len(its) // k)
            for it in its[::step][:k]:
                picks.append({"path": it["path"], "date": it["date"], "label": "", "caption": "", "card": False,
                              "score": 0, "faces": 0, "kids": [], "gid": "d" + d})
    picks.sort(key=lambda p: p["date"])
    dates = [p["date"] for p in picks]
    return {"path": path, "name": name, "analyzed": bool(data), "total": total, "picks": picks,
            "start": dates[0][:10] if dates else "", "end": dates[-1][:10] if dates else "",
            "class_name": pr.get("style", {}).get("class_name", ""), "roster": pr.get("roster", []), "klass_id": pr.get("klass_id"), "style": pr.get("style", {})}


def summary(paths):
    out = []
    for p in paths:
        try:
            r = picks_for(p)
            out.append({"path": p, "name": r["name"], "total": r["total"], "picks": len(r["picks"]), "analyzed": r["analyzed"],
                        "start": r["start"], "end": r["end"], "acts": len({x["gid"] for x in r["picks"]})})
        except Exception as e:
            out.append({"path": p, "name": os.path.basename(p), "error": str(e)[:120]})
    return out


def _then_now(packs):
    """처음 프로젝트 앞부분에서 가장 많이 나온 단체 사진, 마지막 프로젝트 끝부분에서 단체 사진"""
    allp = [p for pk in packs for p in pk["picks"] if not p["card"]]
    if len(allp) < 2:
        return None
    first = min(allp, key=lambda p: p["date"])["date"]
    last = max(allp, key=lambda p: p["date"])["date"]
    d0, d1 = datetime.datetime.fromisoformat(first), datetime.datetime.fromisoformat(last)
    early = [p for p in allp if (datetime.datetime.fromisoformat(p["date"]) - d0).days <= 45]
    late = [p for p in allp if (d1 - datetime.datetime.fromisoformat(p["date"])).days <= 45]
    if not early or not late:
        return None
    a = max(early, key=lambda p: (p["faces"], p["score"]))
    b = max(late, key=lambda p: (p["faces"], p["score"]))
    if a is b or (d1 - d0).days < 60:
        return None
    return a, b


def _link(src, dst):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if os.path.exists(dst):
        return
    try:
        os.link(src, dst)          # 같은 디스크면 공간을 거의 안 씀
    except Exception:
        shutil.copy2(src, dst)     # 수정 시각까지 그대로


def create(paths, dest, progress=None, cancel=None):
    """→ 새 프로젝트 폴더 경로. dest: 만들 폴더(없어야 함)"""
    packs = []
    for i, p in enumerate(sorted(paths, key=lambda p: picks_for_start(p))):
        if progress:
            progress(i, len(paths) + 1, os.path.basename(p) + " 고르는 중")
        packs.append(picks_for(p))
    if not any(pk["picks"] for pk in packs):
        raise RuntimeError("고를 사진이 없어요")
    os.makedirs(os.path.join(dest, "사진"), exist_ok=True)
    pr = core.load_project(dest)
    gcfg = pr.setdefault("groups", {"assign": {}, "labels": {}, "order": []})
    icfg = pr.setdefault("items", {})
    meta_out = {}
    newpath = {}
    n_all = sum(len(pk["picks"]) for pk in packs)
    done = 0
    for k, pk in enumerate(packs):
        sub = re.sub(r'[\\/:*?"<>|]', "_", pk["name"])
        meta_in = core._upload_meta(pk["path"])
        for p in pk["picks"]:
            if cancel and cancel():
                raise RuntimeError("중지했어요")
            rel = f"사진/{sub}/" + os.path.basename(p["path"])
            src = os.path.join(pk["path"], p["path"])
            if not os.path.exists(src):
                continue
            _link(src, os.path.join(dest, rel))
            newpath[(k, p["path"])] = rel
            if p["path"] in meta_in:
                meta_out[rel] = meta_in[p["path"]]
            gcfg["assign"][rel] = f"y{k}_{p['gid']}"
            if p["label"]:
                gcfg["labels"][rel] = p["label"]
            c = {}
            if p["caption"]:
                c["caption"] = p["caption"]
            if p["card"]:
                c["card"] = True
            if c:
                icfg[rel] = c
            done += 1
            if progress and done % 10 == 0:
                progress(len(paths), len(paths) + 1, f"사진 모으는 중 {done}/{n_all}")
    if meta_out:
        wd = core.work_dir(dest)
        os.makedirs(wd, exist_ok=True)
        json.dump(meta_out, open(os.path.join(wd, "upload_meta.json"), "w", encoding="utf-8"), ensure_ascii=False)
    last = packs[-1]
    st = pr["style"]
    for k2 in ("class_name", "aspect", "title_font", "body_font", "quality", "class_age", "clip_sound", "tempo"):
        if k2 in last["style"]:
            st[k2] = last["style"][k2]
    st.update(year=True, theme="story", auto_len=True, months=True, videos=False, motion=False,
              title="{반} 1년 이야기", subtitle="{기간}",
              ending="1년 동안 함께해서 정말 행복했어요\n형님 반에 가서도 씩씩하게!")
    tn = _then_now(packs)
    if tn:
        a, b = tn
        ka = next(k for k, pk in enumerate(packs) if a in pk["picks"])
        kb = next(k for k, pk in enumerate(packs) if b in pk["picks"])
        ra, rb = newpath.get((ka, a["path"])), newpath.get((kb, b["path"]))
        if ra and rb:
            st["then_now"] = {"a": ra, "b": rb}
    pr["roster"] = last["roster"]
    if last.get("klass_id"):
        pr["klass_id"] = last["klass_id"]
    pr["year_sources"] = [{"name": pk["name"], "path": pk["path"], "picks": len(pk["picks"])} for pk in packs]
    core.save_project(dest, pr)
    return dest


def picks_for_start(p):
    data = core.load_analysis(p)
    if data and data["items"]:
        return min(it["date"] for it in data["items"])
    return datetime.datetime.fromtimestamp(os.path.getmtime(p)).isoformat()
