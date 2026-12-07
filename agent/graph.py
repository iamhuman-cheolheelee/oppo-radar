"""공고, 주최기관, 접수 주소, 지난 출품을 한 그래프에 잇는다.
- 중복 묶음: 접수 주소가 같거나 (주최기관, 시리즈, 마감)이 같은 공고는 같은 연결 요소다.
- 이력 조회: 공고 -> 주최기관/시리즈 -> 지난 출품 -> 결과, 2홉을 따라간다."""
import json
import networkx as nx
from .store import ROOT


def build(postings, history=None):
    g = nx.Graph()
    history = history or json.loads((ROOT / "data" / "history.json").read_text())["entries"]
    for p in postings:
        pn = f"post:{p['id']}"
        g.add_node(pn, kind="공고", label=p["title"], source=p["source"])
        g.add_node(f"org:{p['org']}", kind="기관", label=p["org"])
        g.add_node(f"url:{p['apply_url']}", kind="접수", label=p["apply_url"])
        g.add_node(f"series:{p['series']}", kind="시리즈", label=p["series"])
        g.add_edge(pn, f"org:{p['org']}", rel="hostedBy")
        g.add_edge(pn, f"url:{p['apply_url']}", rel="applyAt")
        g.add_edge(pn, f"series:{p['series']}", rel="partOf")
    for i, h in enumerate(history):
        hn = f"entry:{i}"
        g.add_node(hn, kind="지난출품", label=h["contest"], result=h["result"], lesson=h["lesson"])
        g.add_node(f"org:{h['org']}", kind="기관", label=h["org"])
        g.add_node(f"series:{h['series']}", kind="시리즈", label=h["series"])
        g.add_edge(hn, f"org:{h['org']}", rel="hostedBy")
        g.add_edge(hn, f"series:{h['series']}", rel="partOf")
    return g


def same_contest(g, pid):
    """접수 주소 노드를 공유하는 공고 = 같은 대회."""
    pn = f"post:{pid}"
    out = set()
    for n in g.neighbors(pn):
        if n.startswith("url:"):
            out |= {m[5:] for m in g.neighbors(n) if m.startswith("post:")}
    return sorted(out)


def cluster_id(g, pid):
    return min(same_contest(g, pid) or [pid])


def history_2hop(g, pid):
    pn = f"post:{pid}"
    found = []
    for mid in g.neighbors(pn):
        if not (mid.startswith("org:") or mid.startswith("series:")):
            continue
        for e in g.neighbors(mid):
            if e.startswith("entry:"):
                d = g.nodes[e]
                found.append({"path": [g.nodes[pn]["label"], g.nodes[mid]["label"], d["label"]],
                              "via": "주최기관" if mid.startswith("org:") else "같은 시리즈",
                              "result": d["result"], "lesson": d["lesson"]})
    uniq = {tuple(f["path"][2:]): f for f in found}
    return list(uniq.values())


def to_json(g):
    return {"nodes": [{"id": n, **d} for n, d in g.nodes(data=True)],
            "edges": [{"source": a, "target": b, **d} for a, b, d in g.edges(data=True)]}
