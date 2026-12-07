"""원문 리비전, 알림, 승인된 일정을 SQLite 에 둔다. 판단 직전 '이전 상태'를 여기서 읽는다."""
import hashlib, json, re, sqlite3, threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
POSTINGS = ROOT / "data" / "postings"


def parse_posting(path: Path) -> dict:
    raw = path.read_text()
    m = re.match(r"---\n(.*?)\n---\n(.*)", raw, re.S)
    meta = {}
    for line in m.group(1).splitlines():
        k, _, v = line.partition(":")
        meta[k.strip()] = v.strip()
    for k in ("prize_pool", "slots", "est_entrants", "hours_needed"):
        if k in meta:
            meta[k] = int(meta[k])
    meta["body"] = m.group(2).strip()
    meta["file"] = path.name
    # 확인 시각 같은 수집 메타는 해시에서 뺀다
    meta["hash"] = hashlib.sha256(meta["body"].encode() + meta["deadline"].encode()).hexdigest()[:12]
    return meta


def _locked(f):
    def w(self, *a, **k):
        with self.lock:
            return f(self, *a, **k)
    return w


class Store:
    def __init__(self, db: Path):
        self.db = sqlite3.connect(db, check_same_thread=False)
        self.lock = threading.RLock()
        self.db.executescript("""
        create table if not exists revisions(pid text, rev int, hash text, file text, at text, primary key(pid, rev));
        create table if not exists alerts(pid text, cluster text, kind text, fact text, at text, event text);
        create table if not exists calendar(pid text primary key, title text, date text, status text, at text);
        create table if not exists decisions(event text primary key, json text);
        """)

    @_locked
    def latest(self, pid):
        r = self.db.execute("select rev, hash, file, at from revisions where pid=? order by rev desc limit 1", (pid,)).fetchone()
        return dict(zip(("rev", "hash", "file", "at"), r)) if r else None

    @_locked
    def add_revision(self, p, at):
        last = self.latest(p["id"])
        if last and last["hash"] == p["hash"]:
            return False, last
        rev = (last["rev"] + 1) if last else 1
        self.db.execute("insert into revisions values(?,?,?,?,?)", (p["id"], rev, p["hash"], p["file"], at))
        self.db.commit()
        return True, last

    @_locked
    def revisions(self, pid):
        return [dict(zip(("rev", "hash", "file", "at"), r)) for r in
                self.db.execute("select rev, hash, file, at from revisions where pid=? order by rev", (pid,))]

    @_locked
    def all_postings(self):
        out = []
        for (pid,) in self.db.execute("select distinct pid from revisions").fetchall():
            out.append(parse_posting(POSTINGS / self.latest(pid)["file"]))
        return out

    @_locked
    def alerts(self, pid=None, cluster=None):
        q, a = "select pid, cluster, kind, fact, at, event from alerts", ()
        if cluster:
            q, a = q + " where cluster=?", (cluster,)
        elif pid:
            q, a = q + " where pid=?", (pid,)
        return [dict(zip(("pid", "cluster", "kind", "fact", "at", "event"), r)) for r in self.db.execute(q, a)]

    @_locked
    def add_alert(self, pid, cluster, kind, fact, at, event):
        self.db.execute("insert into alerts values(?,?,?,?,?,?)", (pid, cluster, kind, fact, at, event))
        self.db.commit()

    @_locked
    def calendar(self):
        return [dict(zip(("pid", "title", "date", "status", "at"), r)) for r in self.db.execute("select * from calendar")]

    @_locked
    def set_calendar(self, pid, title, date, status, at):
        self.db.execute("insert or replace into calendar values(?,?,?,?,?)", (pid, title, date, status, at))
        self.db.commit()

    @_locked
    def save_decision(self, event, rec):
        self.db.execute("insert or replace into decisions values(?,?)", (event, json.dumps(rec, ensure_ascii=False)))
        self.db.commit()
