"""이벤트 재생: python run.py [--profile data/profile.json] [--only e01,e02]"""
import argparse, json, sys
from pathlib import Path
from agent.core import Runner, ROOT
from agent import graph as G

ap = argparse.ArgumentParser()
ap.add_argument("--profile", default="data/profile.json")
ap.add_argument("--events", default="events/scenario.jsonl")
ap.add_argument("--only", default="")
a = ap.parse_args()
r = Runner(ROOT / a.profile)
only = set(filter(None, a.only.split(",")))
for line in (ROOT / a.events).read_text().splitlines():
    ev = json.loads(line)
    if only and ev["id"] not in only:
        continue
    rec = r.handle(ev)
    mark = {"notify": "🔔 알림", "hold": "⏸ 보류", "silent": "· 침묵"}[rec["action"]]
    print(f"{ev['id']} {ev['at']} {mark:6} [{rec['decided_by']}] {rec['reason'][:90]}")
    for ap_ in rec["approvals"]:
        print(f"      승인요청 {ap_['tool']} -> {ap_['reply']}")
(r.dir / "graph.json").write_text(json.dumps(G.to_json(G.build(r.st.all_postings())), ensure_ascii=False))
