"""手で付けた型（scripts/types_labels.txt）を集計し、types.csv と types_summary.md を作る。

使い方: python3 -I scripts/types_aggregate.py data .
types_labels.txt の各行: 番号 主な型 補助の型 政治(1/0) 迷い(1/0) [誤訳の元の言語]
番号は types_sample.py が作る data/types_targets.csv の行番号。
媒体と拡散の形は、ノート本文のキーワードから機械的に付ける（下の media() と spread()）。
"""
import sys
from pathlib import Path
import pandas as pd

data_dir, out_dir = Path(sys.argv[1]), Path(sys.argv[2])
here = Path(__file__).parent
TYPES = {
    "A": "捏造（存在しない出来事や発言）",
    "B": "文脈の切り取り",
    "C": "誤訳・字幕のすり替え",
    "D": "古い/別の場所の画像・動画の使い回し",
    "E": "AI生成・加工・合成",
    "F": "数字や統計の誤用・誤解",
    "G": "詐欺・なりすまし",
    "H": "根拠のない予言・陰謀論",
    "I": "風刺やネタの誤読",
    "J": "その他・判断できない",
}
shown = pd.read_pickle(data_dir / "shown.pkl").set_index("noteId")
tg = pd.read_csv(data_dir / "types_targets.csv", dtype=str)
rows = []
for line in (here / "types_labels.txt").read_text(encoding="utf-8").splitlines():
    p = line.split()
    rows.append({"i": int(p[0]), "主な型詳細": p[1], "補助の型": "" if p[2] == "-" else p[2],
                 "政治": "はい" if p[3] == "1" else "いいえ", "迷い": p[4] == "1",
                 "誤訳の元の言語": p[5] if len(p) > 5 else ""})
lab = pd.DataFrame(rows).set_index("i").sort_index()
assert len(lab) == len(tg) and list(lab.index) == list(range(len(tg)))
df = tg.join(lab)
note = shown.loc[df["noteId"]]
txt = note["summary"].fillna("").values


def media(t):
    if any(w in t for w in ["動画", "映像", "ビデオ"]):
        return "動画"
    if any(w in t for w in ["画像", "写真", "スクショ", "スクリーンショット", "グラフ"]):
        return "画像"
    return "不明"


def spread(t):
    t = t.replace("転載可", "")
    if any(w in t for w in ["切り抜き", "切り取り"]):
        return "切り抜き動画" if media(t) == "動画" else "切り抜き"
    if any(w in t for w in ["スクリーンショット", "スクショ", "転載"]):
        return "スクリーンショットの転載"
    if any(w in t for w in ["引用ポスト", "引用リポスト", "引用RT", "引用元のポスト", "引用されているポスト"]):
        return "引用"
    return "なし"


df["主な型"] = df["主な型詳細"].str[0]
df["媒体"] = [media(t) for t in txt]
df["拡散の形"] = [spread(t) for t in txt]
df["話題"] = ["・".join(c for c in ["政治", "災害", "健康医療", "経済お金", "外国人", "戦争国際", "その他"] if note.iloc[k][c])
              for k in range(len(df))]
df["字幕を含む"] = note["手口:字幕"].values
df["翻訳を含む"] = note["手口:翻訳/誤訳"].values
df["投稿URL"] = "https://x.com/i/status/" + note["tweetId"].values
out = df[["noteId", "投稿URL", "抽出元", "話題", "主な型", "主な型詳細", "補助の型", "媒体", "政治", "拡散の形", "迷い", "誤訳の元の言語"]]
out.to_csv(out_dir / "types.csv", index=False, encoding="utf-8-sig")

N = len(df)
L = [f"# 偽情報の「型」の分類（ノート本文を読んで手で判定）\n",
     f"対象: 表示されたノートから {N} 件。健康医療・経済お金・政治・災害・外国人・その他の各話題から80件ずつ（乱数の種42、話題のキーワードはv2）、"
     f"「字幕」を含むノートの残り全件、「翻訳」「誤訳」を含むノートから30件。"
     "ノートの本文（summary）を読んで、主な型を1つ、補助の型があればもう1つ付けた。判定は1人（Claude）によるもので、目安として扱う。\n",
     "元の投稿そのものは見ていない。ノートが指摘している内容から型を判断した。\n",
     "- J は2つに分けた。J1 = 単純な事実誤認・誤った主張（A〜I の手口に当たらないもの）、J2 = 本文だけでは判断できないもの。",
     "- 媒体と拡散の形は、ノート本文に「動画」「画像」「切り抜き」「引用ポスト」などの語があるかで機械的に付けた。ノートが触れていなければ「不明」「なし」になる。\n"]


def tab(sub, title):
    n = len(sub)
    L.append(f"\n### {title}（{n} 件）\n")
    L.append("| 型 | 件数 | 割合 |\n|---|---|---|")
    vc = sub["主な型"].value_counts()
    for k, v in TYPES.items():
        c = int(vc.get(k, 0))
        L.append(f"| {k} {v} | {c} | {c / n * 100:.1f}% |" if n else f"| {k} {v} | 0 | |")
    L.append(f"| 合計 | {int(vc.sum())} | |")
    assert vc.sum() == n


L.append("## 型ごとの件数（主な型）\n")
tab(df, "全体")
j = df[df["主な型"] == "J"]["主な型詳細"].value_counts()
L.append(f"\nJ の内訳: J1（事実誤認）{int(j.get('J1', 0))} 件、J2（判断できない）{int(j.get('J2', 0))} 件")
aux = df["補助の型"].replace("", pd.NA).dropna().value_counts()
L.append("\n補助の型が付いたもの: " + "、".join(f"{k} {v}件" for k, v in aux.items()) + f"（計 {int(aux.sum())} 件）")

L.append("\n## 話題（抽出元）別\n")
L.append("| 抽出元 | 件数 | " + " | ".join(TYPES) + " |\n|---|---|" + "---|" * len(TYPES))
for src, g in df.groupby("抽出元", sort=False):
    vc = g["主な型"].value_counts()
    L.append(f"| {src} | {len(g)} | " + " | ".join(f"{int(vc.get(k, 0))}" for k in TYPES) + " |")
L.append("\n（字幕・翻訳の行は、話題の80件ずつに入らなかった分だけを数えている。）")

L.append("\n## 媒体別\n")
L.append("| 媒体 | 件数 | " + " | ".join(TYPES) + " |\n|---|---|" + "---|" * len(TYPES))
for m, g in df.groupby("媒体"):
    vc = g["主な型"].value_counts()
    L.append(f"| {m} | {len(g)} | " + " | ".join(f"{int(vc.get(k, 0))}" for k in TYPES) + " |")

pol = df["政治"].value_counts()
L.append(f"\n## 政治的な主張を含むか\n\n- はい {int(pol.get('はい', 0))} 件（{pol.get('はい', 0) / N * 100:.1f}%）、いいえ {int(pol.get('いいえ', 0))} 件")
L.append("- 政治的な主張を含むものの型: " + "、".join(f"{k} {v}" for k, v in df[df["政治"] == "はい"]["主な型"].value_counts().items()))
sp = df["拡散の形"].value_counts()
L.append("\n## 拡散の形への言及\n\n" + "、".join(f"{k} {v}件" for k, v in sp.items()))

L.append("\n## 字幕・翻訳を含むノートでの C（誤訳・字幕のすり替え）の割合\n")
for col, name in [("字幕を含む", "「字幕」を含む"), ("翻訳を含む", "「翻訳」「誤訳」を含む")]:
    g = df[df[col]]
    c = int(((g["主な型"] == "C") | (g["補助の型"] == "C")).sum())
    c1 = int((g["主な型"] == "C").sum())
    L.append(f"- {name}: {len(g)} 件のうち、主な型が C {c1} 件（{c1 / len(g) * 100:.1f}%）、補助の型まで含めると {c} 件（{c / len(g) * 100:.1f}%）")
lang = df[df["主な型"] == "C"]["誤訳の元の言語"].replace("", "不明").value_counts()
L.append("- 主な型が C のものの、元の言語: " + "、".join(f"{k} {v}" for k, v in lang.items()))
L.append("  - 「日本語」は、日本語の映像のテロップの上に別の字幕を被せたもの（すり替え）。「不明」はノートに言語が書かれていないもの。")

L.append("\n## 各型の代表例（要約は私の言葉。ノート本文の引用ではない）\n")
ex = pd.read_csv(here / "types_examples.tsv", sep="\t", header=None, names=["型", "i", "要約"])
for k, v in TYPES.items():
    L.append(f"\n### {k} {v}\n")
    for _, e in ex[ex["型"] == k].iterrows():
        r = df.loc[e["i"]]
        assert r["主な型"] == k, (k, e["i"])
        L.append(f"- {e['要約']}（{r['投稿URL']}）")

nm = int(df["迷い"].sum())
L.append(f"\n## 判定に迷ったもの\n\n- {nm} 件（{nm / N * 100:.1f}%）。内訳（主な型）: " + "、".join(f"{k} {v}" for k, v in df[df["迷い"]]["主な型詳細"].value_counts().items()))
L.append("- 同じ文面のノートが複数の投稿に付いている例がある（例: ファイザーの株主総会についてのノート9件）。重複を除いていないので、件数がその分ふくらんでいる。")
(out_dir / "types_summary.md").write_text("\n".join(L) + "\n", encoding="utf-8")
print("\n".join(L))
