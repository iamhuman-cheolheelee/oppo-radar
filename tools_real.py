"""제작자가 실제로 준비한 공고 원문을 재생용 공고 파일로 옮긴다: python tools_real.py <대회폴더>..."""
import json, sys, re
from pathlib import Path
from langchain.chat_models import init_chat_model
from pydantic import BaseModel

class Meta(BaseModel):
    title: str
    org: str
    deadline: str          # YYYY-MM-DD HH:MM
    apply_url: str
    prize_pool: int        # 상금 합계(원), 모르면 0
    slots: int
    est_entrants: int      # 모르면 100
    hours_needed: int      # 제출물 형식으로 추정
    source: str

m = init_chat_model("google_genai:gemini-3-flash-preview", temperature=0).with_structured_output(Meta)
out = Path("data/postings"); out.mkdir(exist_ok=True)
for i, d in enumerate(sys.argv[1:], 1):
    d = Path(d); txt = sorted(p for p in d.glob("00*/*.txt"))[0].read_text(errors="ignore")[:6000]
    note = (d / "NOTE.md").read_text(errors="ignore")
    url = (re.search(r"\| 공고 \| (\S+)", note) or re.search(r"(https?://\S+)", note)).group(1)
    meta = m.invoke(f"아래 공모전 공고 원문에서 값을 뽑아라. 연도는 2026, 마감 시각이 없으면 18:00. 접수 주소가 없으면 {url}.\n\n{txt}")
    pid = f"r{i:02d}"
    fm = "\n".join(f"{k}: {v}" for k, v in {"id": pid, **meta.model_dump(), "series": meta.org}.items())
    (out / f"{pid}.md").write_text(f"---\n{fm}\n---\n{txt}\n")
    print(pid, d.name, meta.deadline, meta.prize_pool)
