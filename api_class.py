"""우리 반: 반 이름과 아이 명단을 한 번만 적어두고 모든 영상에 씀. 새 학년이 되면 비우고 다시 시작 (지난 반은 보관)."""
import os, time

import core
from app_state import DATA, S

PAST_P = os.path.join(DATA, "class_past.json")
BLANK = {"name": "", "kids": [], "age": ""}


def clean_names(v):
    """붙여넣은 이름들: 앞뒤 공백·빈 줄·겹치는 이름 정리 (순서는 그대로)"""
    out = []
    for n in v or []:
        n = str(n).strip()[:20]
        if n and n != core.ADULT and n not in out:
            out.append(n)
    return out


def klass():
    """지금 우리 반. 처음이면 지금까지 만든 영상에서 반 이름·명단을 가져옴."""
    k = S.g.get("klass")
    if k is None:
        k = dict(BLANK, id=int(time.time()), seeded=True)
        for p in S.g.get("recent", []):
            if not os.path.isdir(p):
                continue
            pr = core.load_project(p)
            k["name"] = k["name"] or pr["style"].get("class_name", "")
            k["kids"] = k["kids"] or clean_names(pr.get("roster"))
            k["age"] = k["age"] or pr["style"].get("class_age", "")
            if k["name"] and k["kids"]:
                break
        S.g["klass"] = k
        S.save_global()
    return k


def mine(pr=None):
    """이 프로젝트가 지금 우리 반 것인지 (작년 반 영상은 건드리지 않게)"""
    pr = pr if pr is not None else S.pr
    if not pr:
        return False
    k = klass()
    if pr.get("klass_id"):
        return pr["klass_id"] == k["id"]
    return bool(k.get("seeded")) and pr["style"].get("class_name", "") in ("", k["name"])


def adopt(pr):
    """프로젝트에 우리 반 정보를 넣음"""
    k = klass()
    pr["klass_id"] = k["id"]
    pr["roster"] = list(k["kids"])
    pr["style"]["class_name"] = k["name"]
    if k.get("age"):
        pr["style"]["class_age"] = k["age"]


def view():
    k = klass()
    past = core.read_json(PAST_P, [])
    return {"name": k["name"], "kids": k["kids"], "mine": mine(), "since": k["id"],
            "past": [{"name": x["name"], "n": len(x["kids"]), "at": x["at"]} for x in past[-1:]]}


def api_class(q, b):
    return view()


def api_class_save(q, b):
    """반 이름·명단 저장. renames {옛 이름: 새 이름}이면 붙여둔 얼굴 이름도 같이 바꿈."""
    k = klass()
    was_mine = mine()
    ren = {str(a).strip(): str(z).strip()[:20] for a, z in (b.get("renames") or {}).items() if str(a).strip() and str(z).strip()}
    gone = []
    if "name" in b:
        k["name"] = (b["name"] or "").strip()[:20]
    if "kids" in b:
        new = clean_names(b["kids"])
        gone = [n for n in k["kids"] if n not in new and n not in ren]
        k["kids"] = new
    S.save_global()
    core.edit_kid_store(ren, gone)
    if S.folder and was_mine:
        fn = S.pr.get("face_names", {})
        for uid, n in list(fn.items()):
            if n in ren:
                fn[uid] = ren[n]
        adopt(S.pr)
        S.save()
    return view()


def add_kids(names):
    """얼굴에 직접 쓴 새 이름을 명단에도 넣음"""
    new = [n for n in clean_names(names) if n not in klass()["kids"]]
    if new and mine():
        api_class_save({}, {"kids": klass()["kids"] + new})
    return new


def api_class_reset(q, b):
    """새 학년: 반 이름·명단·얼굴 기억을 비움. 만든 영상과 사진은 그대로, 지난 반은 보관함에."""
    k = klass()
    past = core.read_json(PAST_P, [])
    if k["name"] or k["kids"]:
        past.append(dict(k, at=time.strftime("%Y-%m-%d"), faces=core.read_json(core.KID_STORE, {})))
        core.write_json(PAST_P, past[-10:])
    core.write_json(core.KID_STORE, {})
    S.g["klass"] = dict(BLANK, id=max(int(time.time()), k["id"] + 1))
    S.save_global()
    return view()


def api_class_restore(q, b):
    """잘못 비웠을 때: 바로 전 반으로 되돌림"""
    past = core.read_json(PAST_P, [])
    if not past:
        raise RuntimeError("되돌릴 반이 없어요")
    k = past.pop()
    core.write_json(core.KID_STORE, k.pop("faces", {}))
    k.pop("at", None)
    S.g["klass"] = k
    S.save_global()
    core.write_json(PAST_P, past)
    return view()
