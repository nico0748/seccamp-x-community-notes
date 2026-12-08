"""型分類した581件（types.csv）を手作業で確認するための表 checklist_types.csv を作る。

使い方: python3 -I scripts/make_checklist.py .
samples.csv ですでに確認した投稿は除く。checklist_types.csv がすでにあれば、手で埋めた列は noteId ごとに引き継ぐ。
"""
import sys
from pathlib import Path
import pandas as pd

d = Path(sys.argv[1])
MANUAL = ["元の投稿か引用か", "動画の有無", "動画の言語と字幕の一致", "投稿者の特徴", "メモ"]
t = pd.read_csv(d / "types.csv", dtype=str).fillna("")
s = pd.read_csv(d / "samples.csv", dtype=str).fillna("")
done = set(s.loc[s["元の投稿か引用か"] != "", "noteId"])
c = t[~t["noteId"].isin(done)][["noteId", "投稿URL", "抽出元", "話題", "主な型", "補助の型", "政治"]].copy()
for m in MANUAL:
    c[m] = ""
out = d / "checklist_types.csv"
if out.exists():
    prev = pd.read_csv(out, dtype=str).fillna("").set_index("noteId")
    for m in MANUAL:
        c[m] = c["noteId"].map(prev[m]).fillna("")
c.to_csv(out, index=False, encoding="utf-8-sig")
print(len(t), "件のうち確認済みで除いたもの", len(t) - len(c), "→", len(c), "件")
