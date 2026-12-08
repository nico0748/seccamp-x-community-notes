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
if out.exists():  # 一度作った表の行と並びは変えない（作業中のファイルとずれないように）
    keep = pd.read_csv(out, dtype=str)["noteId"]
    c = t.set_index("noteId").loc[keep].reset_index()[["noteId", "投稿URL", "抽出元", "話題", "主な型", "補助の型", "政治"]].copy()
    for m in MANUAL:
        c[m] = ""
    prev = pd.read_csv(out, dtype=str).fillna("").set_index("noteId")
    for m in MANUAL:
        c[m] = c["noteId"].map(prev[m]).fillna("")
c.to_csv(out, index=False, encoding="utf-8-sig")
print("checklist_types.csv:", len(c), "件")

# 埋まった行だけを集計して summary.md に反映する（analyze.py の後に実行する）
filled = c[c["元の投稿か引用か"] != ""]
START, END = "<!-- checklist:start -->", "<!-- checklist:end -->"
L = [START, f"\n## 型分類した投稿の手作業確認（checklist_types.csv、{len(filled)} / {len(c)} 件確認済み）\n"]
if len(filled):
    vis = filled[filled["元の投稿か引用か"] != "削除・非公開"]
    L.append("- 元の投稿か引用か: " + "、".join(f"{k} {v}" for k, v in filled["元の投稿か引用か"].value_counts().items()))
    if len(vis):
        L.append(f"- 確認できた {len(vis)} 件の動画の有無: " + "、".join(f"{k} {v}" for k, v in vis["動画の有無"].replace("", "未記入").value_counts().items()))
        L.append("- 動画の言語と字幕の一致: " + "、".join(f"{k} {v}" for k, v in vis["動画の言語と字幕の一致"].replace("", "未記入").value_counts().items()))
        L.append(f"- 認証済み（青バッジ・政府認証）: {int(vis['投稿者の特徴'].str.contains('認証済み|政府認証').sum())} / {len(vis)}")
    L.append("\n主な型ごとの確認状況（メモに「型が違う」と書かれた件数を数える）\n")
    L.append("| 主な型 | 確認済み | 削除・非公開 | 型が違う |\n|---|---|---|---|")
    for k, g in filled.groupby("主な型"):
        L.append(f"| {k} | {len(g)} | {int((g['元の投稿か引用か'] == '削除・非公開').sum())} | {int(g['メモ'].str.contains('型が違う').sum())} |")
    L.append(f"| 合計 | {len(filled)} | {int((filled['元の投稿か引用か'] == '削除・非公開').sum())} | {int(filled['メモ'].str.contains('型が違う').sum())} |")
else:
    L.append("- まだ確認済みの行はない。")
L.append("\n" + END)
sm = d / "summary.md"
text = sm.read_text(encoding="utf-8")
block = "\n".join(L)
if START in text:
    text = text[:text.index(START)] + block + text[text.index(END) + len(END):]
else:
    text = text.rstrip("\n") + "\n\n" + block + "\n"
sm.write_text(text, encoding="utf-8")
print(f"summary.md に反映: 確認済み {len(filled)} 件")
