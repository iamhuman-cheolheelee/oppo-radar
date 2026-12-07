"""runs/<profile>/*.json 을 대시보드 시드로 묶는다: python export.py <seed.json 경로>"""
import json, sys
from pathlib import Path
from agent.store import ROOT, POSTINGS, parse_posting
from agent import ontology as O

def load(tag):
    d = ROOT / "runs" / tag
    return [json.loads(f.read_text()) for f in sorted(d.glob("e*.json"))]

main, alt = load("doyun"), load("seoa")
prof = {p: json.loads((ROOT / "data" / f).read_text()) for p, f in (("doyun", "profile.json"), ("seoa", "profile_student.json"))}
LABEL = {"notify": "알림", "hold": "보류", "silent": "침묵"}
TONE = {"notify": "ok", "hold": "warn", "silent": "danger"}
cnt = {k: sum(r["action"] == k for r in main) for k in LABEL}
appr = [dict(a, event=r["event"]["id"]) for r in main for a in r["approvals"]]
llm = sum(r["decided_by"] in ("LLM 판단", "근거 인용이 원문에 없어 보류로 낮춤", "같은 사실을 이미 알림") for r in main)
records = [{"id": r["event"]["id"], "name": (r.get("posting") or {}).get("title", "예약 시각 점검"), "item": r["reason"],
            "channel": (r.get("posting") or {}).get("source", "예약"), "amount": r["ms"], "status": TONE[r["action"]],
            "statusLabel": LABEL[r["action"]], "at": r["event"]["at"].replace("T", " "), "source": r["decided_by"]} for r in main]
onto = []
for f in sorted(POSTINGS.glob("*.md")):
    p = parse_posting(f)
    onto.append({"file": f.name, "title": p["title"], "source": p["source"],
                 "doyun": O.check(p, prof["doyun"]), "seoa": O.check(p, prof["seoa"])})
seed = {
 "kpis": [
  {"key": "ev", "label": "받은 이벤트", "value": str(len(main)), "delta": "재생", "trend": "up", "good": True, "basis": "12-08 ~ 12-15 공고 도착, 정정, 재수집, 예약 시각", "spark": [1,2,3,4,5,6,7,8,9,10]},
  {"key": "notify", "label": "말 건 횟수", "value": str(cnt["notify"]), "delta": f"{cnt['notify']*100//len(main)}%", "trend": "down", "good": True, "basis": "새 기회, 정정, 취소 반전", "spark": [0,1,1,1,2,2,2,3,4,4]},
  {"key": "quiet", "label": "침묵, 보류", "value": str(cnt["silent"] + cnt["hold"]), "delta": f"LLM 생략 {len(main)-llm}", "trend": "up", "good": True, "basis": "중복, 재수집, 자격 불일치, 기대수익 미달", "spark": [0,1,2,3,3,4,5,5,5,6]},
  {"key": "appr", "label": "승인 요청", "value": f"{sum(a['reply']=='approve' for a in appr)}/{len(appr)}", "delta": f"거절 {sum(a['reply']!='approve' for a in appr)}", "trend": "up", "good": True, "basis": "일정 생성, 변경, 삭제, 메일 발송", "spark": [1,1,1,2,2,2,2,3,4,4]},
 ],
 "series": {"labels": [r["event"]["id"] for r in main], "current": [r["ms"] for r in main], "previous": [0]*len(main), "unit": "ms"},
 "funnel": [{"label": "이벤트", "value": len(main)}, {"label": "재수집 통과", "value": sum(r["decided_by"] != "관문1 재수집" for r in main)},
            {"label": "중복 통과", "value": sum(r["decided_by"] not in ("관문1 재수집", "관문2 중복") for r in main)},
            {"label": "에이전트 판단", "value": llm}, {"label": "알림", "value": cnt["notify"]}],
 "records": records,
 "tasks": [{"title": f"{a['tool']} {a['args'].get('posting_id', a['args'].get('to',''))}", "due": a["event"], "count": 1, "status": "ok" if a["reply"] == "approve" else "danger"} for a in appr],
 "checks": [],
 "oppo": {"profiles": prof, "events": main, "alt": alt, "ontology": onto,
          "graph": json.loads((ROOT / "runs" / "doyun" / "graph.json").read_text()),
          "outbox": {f.name: f.read_text() for f in sorted((ROOT / "runs" / "doyun" / "outbox").glob("*"))}},
}
Path(sys.argv[1]).write_text(json.dumps(seed, ensure_ascii=False, indent=1))
print("seed", len(main), len(alt), cnt)
