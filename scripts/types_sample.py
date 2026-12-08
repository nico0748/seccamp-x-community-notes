"""偽情報の「型」を手で分類するための対象を抽出する。

使い方: python3 -I scripts/types_sample.py data <読む用のファイル>
data/shown.pkl（analyze.py が作る）から、種42で健康医療・経済お金・政治・災害・外国人・その他を各80件、
「字幕」を含むもの全件、「翻訳」「誤訳」を含むものから30件を選ぶ（重複は除く）。
読む用のファイルにはノート本文が入るので、リポジトリの外に出力すること。
"""
import sys
from pathlib import Path
import pandas as pd

data_dir, out = Path(sys.argv[1]), Path(sys.argv[2])
shown = pd.read_pickle(data_dir / "shown.pkl")
parts = []
for t in ["健康医療", "経済お金", "政治", "災害", "外国人", "その他"]:
    g = shown[shown[t]]
    parts.append(g.sample(80, random_state=42).assign(抽出元=t))
sel = pd.concat(parts)
sel = sel[~sel.index.duplicated()]
sub = shown[shown["手口:字幕"]].drop(sel.index, errors="ignore").assign(抽出元="字幕")
sel = pd.concat([sel, sub])
mark = shown["手口:翻訳/誤訳"] & ~shown.index.isin(sel.index)
sel = pd.concat([sel, shown[mark].sample(30, random_state=42).assign(抽出元="翻訳")])
# 字幕・翻訳の母集団に入るか（抽出元に関係なく）
sel["字幕"] = sel["手口:字幕"]
sel["翻訳"] = sel["手口:翻訳/誤訳"]
sel = sel.reset_index(drop=True)
sel[["noteId", "抽出元"]].to_csv(data_dir / "types_targets.csv", index=False)
with open(out, "w", encoding="utf-8") as f:
    for i, r in sel.iterrows():
        txt = " ".join(str(r["summary"]).split())
        f.write(f"{i}\t{r['抽出元']}\tmedia={r['isMediaNote']}\t{txt[:260]}\n")
print(len(sel), sel["抽出元"].value_counts().to_dict(), "字幕全件", int(sel["字幕"].sum()), "翻訳", int(sel["翻訳"].sum()))
