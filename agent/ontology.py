"""사이트마다 다른 자격 표현을 data/ontology.jsonld 의 클래스로 맞추고, 프로필과 대조한다."""
import json, re
from .store import ROOT

ONTO = json.loads((ROOT / "data" / "ontology.jsonld").read_text())
CLASSES = {c["@id"]: c for c in ONTO["@graph"] if "op:aliases" in c}


def classify(text):
    hits = []
    for cid, c in CLASSES.items():
        for pat in c["op:aliases"]:
            m = re.search(pat, text)
            if m:
                hits.append({"class": cid, "quote": m.group(0)})
                break
    return hits


def shape_check(p):
    miss = [k for k in ONTO["shapes"][0]["required"] if not p.get(k)]
    return {"ok": not miss, "missing": miss}


def check(p, profile):
    """자격, 참가 형태, 제출 형식을 판정한다. 근거 문장(원문 일부)을 함께 돌려준다."""
    f = profile["facts"]
    text = p["body"]
    hits = classify(text)
    ids = {h["class"] for h in hits}
    problems, ok = [], []
    for h in hits:
        c, q = h["class"], h["quote"]
        if c == "op:AgeLimit":
            n = int(re.search(r"\d+", q).group())
            (ok if f["age"] <= n else problems).append(f"나이 조건 '{q}' (프로필 만 {f['age']}세)")
        elif c == "op:Youth" and "op:AgeLimit" not in ids:
            (ok if f["age"] <= 39 else problems).append(f"청년 조건 '{q}' (프로필 만 {f['age']}세)")
        elif c in ("op:Student", "op:PreFounder"):
            need = CLASSES[c]["op:status"]
            (ok if set(need) & set(f["status"]) else problems).append(f"신분 조건 '{q}' (프로필 {', '.join(f['status'])})")
        elif c == "op:Resident":
            (ok if f["region"] in q else problems).append(f"지역 조건 '{q}' (프로필 {f['region']})")
        elif c == "op:TeamRequired":
            (ok if f["team"] != "개인" else problems).append(f"참가 형태 '{q}' (프로필 {f['team']} 참가)")
    fmt = "개발형" if "op:Build" in ids else ("문서형" if "op:Document" in ids else "미상")
    if "op:Leaderboard" in ids:
        fmt = "리더보드형"
    return {"eligible": not problems, "problems": problems, "matched": ok,
            "classes": sorted(ids), "format": fmt, "shape": shape_check(p)}
