"""활동별 자동 묶기 + 손으로 고친 내용(합치기·나누기·이름·순서) 반영."""
import datetime
import numpy as np

import core

GAP_MIN = 45          # 이보다 오래 사진이 없으면 다른 활동
SPLIT_SIM = 0.55      # 긴 활동 안에서 장면이 확 바뀌면 나눔
MERGE_SIM = 0.80      # 같은 날, 가까운 시간, 장면이 비슷하면 합침
MERGE_GAP_H = 2.5
MIN_GROUP = 3

ACTIVITY_PRESETS = ["바깥놀이", "미술놀이", "음률활동", "신체활동", "요리활동", "블록놀이", "역할놀이", "과학놀이",
                    "생일파티", "부모참여수업", "특별활동", "견학", "현장학습", "체험학습", "숲체험", "산책", "놀이터 놀이",
                    "병원놀이", "풍선놀이", "휴지심 놀이", "모양 낚시", "동물 보살피기", "강당 자동차 놀이", "역할 옷 입기",
                    "색깔선 따라 걷기", "무지개 놀이", "미니운동회", "영양교육", "안전교육", "물놀이", "발표회", "명절행사"]
# 달마다 먼저 보여줄 이름
SEASONAL = {
    1: ["눈놀이", "썰매놀이", "새해 인사", "떡국 만들기"], 2: ["설날 놀이", "눈놀이", "졸업식", "한 해 돌아보기"],
    3: ["입학식", "봄나들이", "새 친구 만나기"], 4: ["봄 소풍", "꽃 관찰", "텃밭 가꾸기"], 5: ["어린이날", "어버이날 카드", "봄 소풍"],
    6: ["물놀이", "비눗방울 놀이", "텃밭 가꾸기"], 7: ["물놀이", "수박 놀이", "여름 캠프"], 8: ["물놀이", "여름 캠프", "부채 만들기"],
    9: ["추석 놀이", "고구마 사전놀이", "운동회"], 10: ["고구마캐기", "가을 소풍", "허수아비 놀이", "할로윈"],
    11: ["김장", "낙엽 놀이", "허수아비 놀이", "고구마 사전놀이"],
    12: ["크리스마스 트리 꾸미기", "꼬마산타", "눈사람 만들기", "썰매놀이", "보자기 썰매", "눈놀이", "레트로 퍼포먼스"],
}


def _dt(it):
    return datetime.datetime.fromisoformat(it["date"])


def _mean(vecs):
    m = vecs.mean(0)
    return m / (np.linalg.norm(m) + 1e-9)


def auto_groups(data, scene, cards=None):
    """→ [[item_id, ...], ...] 시간순. 꾸민 카드(cards: id 집합)는 저장한 시각이 촬영 시각과 달라서
    시간이 아니라 장면이 가장 비슷한 활동에 붙인다."""
    cards = cards or set()
    allitems = sorted(data["items"], key=lambda it: it["date"])
    items = [it for it in allitems if it["id"] not in cards]
    S = scene if scene is not None and len(scene) == len(data["items"]) else None
    if not items:
        return [[it["id"]] for it in allitems] if allitems else []
    out = _auto_groups(items, S)
    for it in allitems:
        if it["id"] not in cards:
            continue
        if S is not None:
            v = S[it["id"]]
            best = max(range(len(out)), key=lambda k: float(_mean(S[out[k]]) @ v))
        else:
            byid = {x["id"]: x for x in items}
            best = min(range(len(out)), key=lambda k: abs((_dt(byid[out[k][0]]) - _dt(it)).total_seconds()))
        out[best].append(it["id"])
    return out


def _auto_groups(items, S):
    # 1) 시간 간격·날짜로 나누기
    groups, cur = [], [items[0]]
    for a, b in zip(items, items[1:]):
        gap = (_dt(b) - _dt(a)).total_seconds() / 60
        diff_batch = a.get("batch") and b.get("batch") and a["batch"] != b["batch"]
        if gap > GAP_MIN or _dt(a).date() != _dt(b).date() or diff_batch:
            groups.append(cur)
            cur = []
        cur.append(b)
    groups.append(cur)
    if S is not None:
        # 2) 긴 묶음 안에서 장면이 바뀌는 곳 나누기 (앞 6장 평균 vs 뒤 6장 평균)
        out = []
        for g in groups:
            if len(g) < 16:
                out.append(g)
                continue
            ids = [it["id"] for it in g]
            cuts, last = [], 0
            for k in range(6, len(g) - 6):
                if k - last < 8:
                    continue
                a, b = _mean(S[ids[k - 6:k]]), _mean(S[ids[k:k + 6]])
                if float(a @ b) < SPLIT_SIM:
                    cuts.append(k)
                    last = k
            prev = 0
            for c in cuts + [len(g)]:
                out.append(g[prev:c])
                prev = c
        groups = out
        # 3) 같은 날 가까운 시간에 비슷한 장면이면 합치기
        merged = [groups[0]]
        for g in groups[1:]:
            p = merged[-1]
            gap_h = (_dt(g[0]) - _dt(p[-1])).total_seconds() / 3600
            same_day = _dt(g[0]).date() == _dt(p[-1]).date()
            sim = float(_mean(S[[it["id"] for it in p]]) @ _mean(S[[it["id"] for it in g]]))
            if same_day and gap_h < MERGE_GAP_H and sim > MERGE_SIM:
                merged[-1] = p + g
            else:
                merged.append(g)
        groups = merged
    # 4) 너무 작은 묶음은 같은 날 가까운 쪽에 붙이기
    changed = True
    while changed and len(groups) > 1:
        changed = False
        for i, g in enumerate(groups):
            if len(g) >= MIN_GROUP:
                continue
            cands = []
            for j in (i - 1, i + 1):
                if 0 <= j < len(groups) and _dt(groups[j][0]).date() == _dt(g[0]).date():
                    gap = abs((_dt(groups[j][-1 if j < i else 0]) - _dt(g[0 if j < i else -1])).total_seconds())
                    cands.append((gap, j))
            if cands:
                _, j = min(cands)
                if j < i:
                    groups[j] = groups[j] + g
                else:
                    groups[j] = g + groups[j]
                groups.pop(i)
                changed = True
                break
    return [[it["id"] for it in g] for g in groups]


def default_name(items, same_day_count):
    d = _dt(items[0])
    name = f"{d.month}월 {d.day}일"
    if same_day_count > 1:
        name += " 오전" if d.hour < 12 else " 오후"
    return name


def build(data, scene, pr):
    """사람이 고친 내용을 반영한 최종 활동 목록.
    → [{"id", "name", "named", "items": [item...], "start", "end"}]"""
    items = {it["id"]: it for it in data["items"]}
    gcfg = pr.setdefault("groups", {"assign": {}, "labels": {}, "order": []})
    assign, labels = gcfg.get("assign", {}), gcfg.get("labels", {})
    off = {p for p, v in pr.get("items", {}).items() if v.get("off")}
    icfg = pr.get("items", {})
    cards = {iid for iid, it in items.items() if icfg.get(it["path"], {}).get("card", it.get("card", False))}
    auto = auto_groups(data, scene, cards)
    gid_of = {}
    for g in auto:
        gid = "a_" + items[g[0]]["uid"]
        for iid in g:
            gid_of[iid] = gid
    for iid, it in items.items():
        if it["path"] in assign:
            gid_of[iid] = assign[it["path"]]
    for iid, it in items.items():          # 프로젝트 기간 밖 사진은 '기간 밖' 칸으로 (지우지 않음)
        if iid in gid_of and not core.in_range(pr, it):
            del gid_of[iid]
    by = {}
    for iid, gid in gid_of.items():
        by.setdefault(gid, []).append(items[iid])
    out = []
    for gid, its in by.items():
        its.sort(key=lambda it: it["date"])
        votes = {}
        for it in its:
            lb = labels.get(it["path"])
            if lb:
                votes[lb] = votes.get(lb, 0) + 1
        name = max(votes, key=votes.get) if votes else ""
        out.append({"id": gid, "name": name, "items": its, "start": its[0]["date"], "end": its[-1]["date"],
                    "active": [it for it in its if it["path"] not in off]})
    order = gcfg.get("order") or []
    pos = {g: k for k, g in enumerate(order)}
    out.sort(key=lambda g: (pos.get(g["id"], 10 ** 6), g["start"]) if order else g["start"])
    if order:  # 순서 목록에 없는 새 묶음은 시간에 맞는 자리로
        fixed = [g for g in out if g["id"] in pos]
        new = [g for g in out if g["id"] not in pos]
        for g in sorted(new, key=lambda g: g["start"]):
            k = next((i for i, f in enumerate(fixed) if f["start"] > g["start"]), len(fixed))
            fixed.insert(k, g)
        out = fixed
    days = {}
    for g in out:
        days[g["start"][:10]] = days.get(g["start"][:10], 0) + 1
    for g in out:
        g["auto_name"] = default_name(g["items"], days[g["start"][:10]])
        ai_n = ((pr or {}).get("ai_names") or {}).get(g["id"]) or []
        g["ai_label"] = bool(not g["name"] and ai_n)          # 이름을 안 붙였으면 AI가 사진 보고 찾은 이름으로
        g["label"] = g["name"] or (ai_n[0] if ai_n else g["auto_name"])
    return out


# ---------------------------------------------------------------- 손으로 고치기
def rename(groups, pr, gid, name):
    labels = pr["groups"].setdefault("labels", {})
    g = next(g for g in groups if g["id"] == gid)
    for it in g["items"]:
        if name:
            labels[it["path"]] = name
        else:
            labels.pop(it["path"], None)


def merge_prev(groups, pr, gid):
    k = next(i for i, g in enumerate(groups) if g["id"] == gid)
    if k == 0:
        return
    tgt = groups[k - 1]
    assign = pr["groups"].setdefault("assign", {})
    labels = pr["groups"].setdefault("labels", {})
    for it in groups[k]["items"] + tgt["items"]:
        assign[it["path"]] = tgt["id"]
        if tgt["name"]:
            labels[it["path"]] = tgt["name"]


def split_at(groups, pr, path):
    g = next(g for g in groups if any(it["path"] == path for it in g["items"]))
    k = next(i for i, it in enumerate(g["items"]) if it["path"] == path)
    if k == 0:
        return
    new_id = "m_" + core.uid_of(path, 12)
    assign = pr["groups"].setdefault("assign", {})
    labels = pr["groups"].setdefault("labels", {})
    for it in g["items"][:k]:
        assign[it["path"]] = g["id"]
    for it in g["items"][k:]:
        assign[it["path"]] = new_id
        labels.pop(it["path"], None)


def move_item(groups, pr, path, gid):
    pr["groups"].setdefault("assign", {})[path] = gid
    g = next((g for g in groups if g["id"] == gid), None)
    if g and g["name"]:
        pr["groups"].setdefault("labels", {})[path] = g["name"]


def reorder(groups, pr, gid, delta):
    ids = [g["id"] for g in groups]
    k = ids.index(gid)
    j = k + delta
    if 0 <= j < len(ids):
        ids[k], ids[j] = ids[j], ids[k]
    pr["groups"]["order"] = ids


def outside(data, pr):
    """프로젝트 기간 밖이라 영상에서 빠진 사진·동영상 (찍은 날 순)"""
    return sorted([it for it in data["items"] if not core.in_range(pr, it)], key=lambda it: it["date"])
