"""コミュニティノート公開データから日本語ノートを集計する（セキュリティ・キャンプ問3用）。

使い方: python3 -I scripts/analyze.py <data_dir> <out_dir> <data_date>
"""
import re
import sys
import zipfile
from pathlib import Path

import pandas as pd

data_dir, out_dir, data_date = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
out_dir.mkdir(parents=True, exist_ok=True)

KANA = re.compile(r"[぀-ヿ]")
REASONS = [
    "misleadingFactualError", "misleadingManipulatedMedia", "misleadingOutdatedInformation",
    "misleadingMissingImportantContext", "misleadingUnverifiedClaimAsFact",
    "misleadingSatire", "misleadingOther",
]
NOTE_COLS = ["noteId", "createdAtMillis", "tweetId", "classification", "isMediaNote", "summary"] + REASONS
# 変更前（v1）のキーワード。1文字・多義の語が多く誤判定が多かったため、比較用に残す。
TOPICS_V1 = {
    "政治": "選挙 政府 首相 総理 大臣 議員 国会 政党 自民 立憲 維新 公明 共産 参政 れいわ 与党 野党 政策 大統領 トランプ 外交",
    "災害": "地震 津波 台風 豪雨 大雨 洪水 避難 救助 被災 能登 火災 噴火",
    "健康医療": "ワクチン コロナ 感染 医療 医師 薬 がん 健康 病気",
    "経済お金": "株 投資 円安 物価 税 給付 年金 暗号資産 ビットコイン 詐欺",
    "外国人": "外国人 移民 難民 中国人 クルド",
    "戦争国際": "ウクライナ ロシア イスラエル ガザ 中国 韓国 北朝鮮 台湾",
}
# 変更後（v2）。1文字・多義の語を具体的な語に置き換えた。
TOPICS = dict(TOPICS_V1)
TOPICS["健康医療"] = "ワクチン コロナ 感染 医療 医師 医薬品 薬剤 処方薬 飲み薬 副作用 がん 健康 病気"
TOPICS["経済お金"] = "株価 株式 日経平均 投資 円安 物価 税金 増税 減税 消費税 所得税 給付 年金 暗号資産 ビットコイン 詐欺"
TOPICS_V1 = {k: v.split() for k, v in TOPICS_V1.items()}
TOPICS = {k: v.split() for k, v in TOPICS.items()}
TACTICS_V1 = {
    "字幕": ["字幕"],
    "翻訳/誤訳": ["翻訳", "誤訳"],
    "切り抜き/切り取り": ["切り抜き", "切り取り"],
    "AI生成/生成AI/ディープフェイク": ["AI生成", "生成AI", "ディープフェイク"],
    "古い画像・動画の使い回し": ["過去の", "古い"],
    "別の場所/別の国": ["別の場所", "別の国"],
    "加工/合成": ["加工", "合成"],
}
TACTICS = dict(TACTICS_V1)
TACTICS["古い画像・動画の使い回し"] = ["古い画像", "古い動画", "過去の画像", "過去の動画", "過去の映像", "以前の写真", "年前の"]
TACTICS["加工/合成"] = ["画像合成", "合成画像", "合成音声", "合成した", "合成された",
                      "加工された", "画像加工", "加工画像", "加工した"]

def read_tsv_from_zips(pattern, usecols):
    frames = []
    for zp in sorted(data_dir.glob(pattern)):
        with zipfile.ZipFile(zp) as z:
            for name in z.namelist():
                with z.open(name) as f:
                    for chunk in pd.read_csv(f, sep="\t", usecols=lambda c: c in usecols, dtype=str,
                                             chunksize=500_000, quoting=3, on_bad_lines="warn"):
                        frames.append(chunk)
                        if "summary" in usecols:
                            frames[-1] = chunk[chunk["summary"].fillna("").str.contains(KANA)]
    return pd.concat(frames, ignore_index=True)


notes = read_tsv_from_zips("notes-*.zip", NOTE_COLS)
notes = notes.drop_duplicates("noteId")
hist = read_tsv_from_zips("noteStatusHistory-*.zip", ["noteId", "currentStatus"]).drop_duplicates("noteId")

ja = notes.merge(hist, on="noteId", how="left")
n_ja = len(ja)
shown = ja[(ja["currentStatus"] == "CURRENTLY_RATED_HELPFUL")
           & (ja["classification"] == "MISINFORMED_OR_POTENTIALLY_MISLEADING")].copy()
n_shown = len(shown)
shown["year"] = pd.to_datetime(shown["createdAtMillis"].astype("int64"), unit="ms", utc=True).dt.year
for r in REASONS:
    shown[r] = shown[r].fillna("0").astype(int)
shown["isMediaNote"] = shown["isMediaNote"].fillna("0").astype(int)
s = shown["summary"].fillna("")


def has_any(words):
    return s.apply(lambda t: any(w in t for w in words))


for t, words in TOPICS.items():
    shown[t] = has_any(words)
shown["その他"] = ~shown[list(TOPICS)].any(axis=1)
topic_cols = list(TOPICS) + ["その他"]
for t, words in TACTICS.items():
    shown["手口:" + t] = has_any(words)
for t, words in TOPICS_V1.items():
    shown["v1:" + t] = has_any(words)
shown["v1:その他"] = ~shown[["v1:" + t for t in TOPICS_V1]].any(axis=1)
for t, words in TACTICS_V1.items():
    shown["v1手口:" + t] = has_any(words)


def pct(n, d):
    return f"{n:,}（{n / d * 100:.1f}%）" if d else f"{n:,}"


def clip(t, n=80):
    t = t.replace("\n", " ").replace("|", "｜")
    return t[:n] + ("…" if len(t) > n else "")


L = []
L.append(f"# コミュニティノート 日本語ノート集計\n\n使用データ: {data_date} 公開分（notes, noteStatusHistory）\n")
L.append("判定: summary にひらがな・カタカナ（U+3040–U+30FF）を含むものを日本語ノートとする。"
         "「表示されたノート」は currentStatus=CURRENTLY_RATED_HELPFUL かつ classification=MISINFORMED_OR_POTENTIALLY_MISLEADING。\n")
L.append("## 件数\n")
L.append(f"- 日本語ノート全体: {n_ja:,}")
L.append(f"- うち表示されたノート: {pct(n_shown, n_ja)}")
st = ja["currentStatus"].fillna("(履歴なし)").value_counts()
L.append("- 日本語ノートの currentStatus 内訳: " + "、".join(f"{k} {v:,}" for k, v in st.items()))
L.append("\n### 表示されたノートの年別件数（createdAt, UTC）\n")
L.append("| 年 | 件数 | 割合 |\n|---|---|---|")
yc = shown["year"].value_counts().sort_index()
for y, c in yc.items():
    L.append(f"| {y} | {c:,} | {c / n_shown * 100:.1f}% |")
L.append(f"| 合計 | {yc.sum():,} | |")

L.append("\n## 誤解を招く理由（複数選択あり、分母は表示されたノート）\n")
L.append("| 理由 | 件数 | 割合 |\n|---|---|---|")
for r in REASONS:
    c = int(shown[r].sum())
    L.append(f"| {r} | {c:,} | {c / n_shown * 100:.1f}% |")
L.append(f"\n- isMediaNote=1: {pct(int(shown['isMediaNote'].sum()), n_shown)}")
L.append(f"- 理由が1つも選ばれていないもの: {pct(int((shown[REASONS].sum(axis=1) == 0).sum()), n_shown)}")

L.append("\n## 話題（summary のキーワード、複数該当あり）\n")
L.append("キーワードによる機械的な分類で、どちらも目安。変更後（v2）は1文字・多義の語（株・税・薬）を具体的な語に置き換えたもの。\n")
L.append("| 話題 | 変更後 件数 | 割合 | 変更前 件数 | 割合 |\n|---|---|---|---|---|")
for t in topic_cols:
    c, c1 = int(shown[t].sum()), int(shown["v1:" + t].sum())
    L.append(f"| {t} | {c:,} | {c / n_shown * 100:.1f}% | {c1:,} | {c1 / n_shown * 100:.1f}% |")
L.append("\n変更後のキーワード:\n")
for t, w in TOPICS.items():
    L.append(f"- {t}: {' '.join(w)}")
multi = int((shown[list(TOPICS)].sum(axis=1) >= 2).sum())
L.append(f"\n- 2つ以上の話題に該当: {pct(multi, n_shown)}（このため件数の合計は表示されたノートの件数を超える）")

L.append("\n## 手口を示す語（summary に含むもの）\n")
for t in TACTICS:
    col = "手口:" + t
    sub = shown[shown[col]]
    L.append(f"### {t}: 変更後 {pct(len(sub), n_shown)} ／ 変更前 {pct(int(shown['v1手口:' + t].sum()), n_shown)}\n")
    L.append(f"語（変更後）: {' '.join(TACTICS[t])}\n")
    for _, row in sub.sample(min(3, len(sub)), random_state=42).iterrows():
        L.append(f"- [{row['noteId']}] {clip(row['summary'])}")
    L.append("")

dis = shown[shown["災害"]]
res = dis[dis["summary"].fillna("").str.contains("救助")]
L.append(f"## 災害の話題のうち「救助」を含むもの\n\n- 災害の話題: {n_shown and len(dis):,} 件、うち「救助」を含む: {pct(len(res), len(dis))}\n")
for _, row in res.sample(min(5, len(res)), random_state=42).iterrows():
    L.append(f"- [{row['noteId']}] {clip(row['summary'])}")

lion = shown[s.str.contains("ライオン|動物園から|逃げ出した")]
L.append(f"\n## 参考: 「ライオン」「動物園から」「逃げ出した」を含むもの（熊本地震のライオン投稿の類型）\n\n- {pct(len(lion), n_shown)}\n- 注: 大半は無関係（歯磨き粉メーカーのライオン等）。2016年の熊本地震のライオン投稿は、コミュニティノートの日本展開（2022年）より前のためデータに含まれない。\n")
for _, row in lion.sample(min(5, len(lion)), random_state=42).iterrows():
    L.append(f"- [{row['noteId']}] {clip(row['summary'])}")

# 確認用サンプル: 主話題（最初に該当した話題）ごとに PER 件ずつ
PER = 50  # samples_extra.csv 用
shown["主話題"] = shown[topic_cols].idxmax(axis=1)
groups = {t: g for t, g in shown.groupby("主話題")}
per = PER
picked = pd.concat([g.sample(min(per, len(g)), random_state=42) for t, g in groups.items()])
for t in TACTICS:  # 手口の語に当たるものも、話題のサンプルと別に最大 PER 件ずつ足す
    g = shown[shown["手口:" + t]].drop(picked.index, errors="ignore")
    picked = pd.concat([picked, g.sample(min(per, len(g)), random_state=42)])
picked = picked[~picked.index.duplicated()]


def label_rows(df):
    return pd.DataFrame({
        "noteId": df["noteId"],
        "作成日": pd.to_datetime(df["createdAtMillis"].astype("int64"), unit="ms", utc=True).dt.strftime("%Y-%m-%d"),
        "主話題": df["主話題"],
        "話題": df[topic_cols].apply(lambda r: "・".join(c for c in topic_cols if r[c]), axis=1),
        "手口の語": df[["手口:" + t for t in TACTICS]].apply(lambda r: "・".join(t for t in TACTICS if r["手口:" + t]), axis=1),
        "理由": df[REASONS].apply(lambda r: "・".join(c.replace("misleading", "") for c in REASONS if r[c]), axis=1),
        "メディアノート": df["isMediaNote"],
        "投稿URL": "https://x.com/i/status/" + df["tweetId"],
    })


shown.to_pickle(data_dir / "shown.pkl")  # 型分類用の中間ファイル（ノート本文を含むので data/ に置き、コミットしない）

# 表示されたノート全件の一覧（ノート本文は載せない）
label_rows(shown).to_csv(out_dir / "all_shown_notes.csv", index=False, encoding="utf-8-sig")
extra = label_rows(picked).assign(**{"元の投稿か引用か": "", "動画の有無": "", "動画の言語と字幕の一致": "", "投稿者の特徴": "", "メモ": ""})
extra.to_csv(out_dir / "samples_extra.csv", index=False, encoding="utf-8-sig")

# 手作業用 samples.csv（100件）: 最初の30件（主話題ごとに4件、種42、不足分を無作為に補う）を先頭に残し、
# 種43で主話題ごとに10件ずつ70件を足す。足す70件は主話題を順番に回して並べ、先頭から見ても話題が偏らないようにする。
base = pd.concat([g.sample(min(4, len(g)), random_state=42) for t, g in groups.items()])
if len(base) < 30:
    base = pd.concat([base, shown.drop(base.index).sample(30 - len(base), random_state=42)])
pool = shown.drop(base.index)
add = {t: g.sample(min(10, len(g)), random_state=43) for t, g in pool.groupby("主話題")}
order = []
for i in range(10):
    for t in topic_cols:
        if t in add and i < len(add[t]):
            order.append(add[t].iloc[[i]])
manual = pd.concat([base] + order)
assert manual.index.is_unique and len(manual) == 100
samp = pd.DataFrame({
    "noteId": manual["noteId"],
    "話題": manual[topic_cols].apply(lambda r: "・".join(c for c in topic_cols if r[c]), axis=1),
    "理由": manual[REASONS].apply(lambda r: "・".join(c.replace("misleading", "") for c in REASONS if r[c]), axis=1),
    "投稿URL": "https://x.com/i/status/" + manual["tweetId"],
    "元の投稿か引用か": "", "動画の有無": "", "動画の言語と字幕の一致": "", "投稿者の特徴": "", "メモ": "",
})
MANUAL = ["元の投稿か引用か", "動画の有無", "動画の言語と字幕の一致", "投稿者の特徴", "メモ"]
prev_path = out_dir / "samples.csv"
if prev_path.exists():  # 手作業で埋めた列は、作り直しても消さずに noteId で引き継ぐ
    prev = pd.read_csv(prev_path, dtype=str).fillna("").set_index("noteId")
    for c in MANUAL:
        if c in prev.columns:
            samp[c] = samp["noteId"].map(prev[c]).fillna("")
samp.to_csv(out_dir / "samples.csv", index=False, encoding="utf-8-sig")

done = samp[samp["元の投稿か引用か"] != ""]
if len(done):
    L.append(f"\n## 手作業確認の結果（{len(done)} 件、元の投稿を開いて確認）\n")
    vis = done[done["元の投稿か引用か"] != "削除・非公開"]
    L.append("- 元の投稿か引用か: " + "、".join(f"{k} {v}" for k, v in done["元の投稿か引用か"].value_counts().items()))
    first = done["話題"].str.split("・").str[0]
    dl = (done["元の投稿か引用か"] == "削除・非公開").groupby(first).agg(["sum", "count"])
    L.append("- 削除・非公開の割合（話題の先頭で分類）: " + "、".join(f"{k} {int(r['sum'])}/{int(r['count'])}" for k, r in dl.iterrows()))
    isdel = done["元の投稿か引用か"] == "削除・非公開"
    L.append("- 削除・非公開の割合（その話題を含むもの。複数の話題に入るノートは重ねて数える）: " + "、".join(
        f"{t} {int((isdel & done['話題'].str.contains(t)).sum())}/{int(done['話題'].str.contains(t).sum())}" for t in topic_cols))
    L.append(f"- 以下は確認できた {len(vis)} 件について")
    L.append("- 動画の有無: " + "、".join(f"{k} {v}" for k, v in vis["動画の有無"].value_counts().items()))
    L.append("- 動画の言語と字幕の一致: " + "、".join(f"{k} {v}" for k, v in vis["動画の言語と字幕の一致"].value_counts().items()))
    feat = vis["投稿者の特徴"]
    kind = feat.str.extract(r"^(\S+?アカウント)")[0].fillna("不明")
    L.append("- 投稿者の種類: " + "、".join(f"{k} {v}" for k, v in kind.value_counts().items()))
    ver = feat.str.contains("認証済み|政府認証|組織認証").sum()
    L.append(f"- 認証済み（青バッジ・政府認証・組織認証）: {ver} / {len(vis)}")

    def followers(t):
        import re
        m = re.search(r"フォロワー約?([\d.]+)(万)?", t)
        return float(m.group(1)) * (10000 if m.group(2) else 1) if m else None
    fo = feat.map(followers).dropna()
    if len(fo):
        L.append(f"- フォロワー数: 中央値 約{fo.median():,.0f}、1万人以上 {int((fo >= 10000).sum())} / {len(fo)}、10万人以上 {int((fo >= 100000).sum())} / {len(fo)}")
    L.append("- 削除・非公開の投稿は、外部の手段でも取得できなかったもの。")
L.append(f"\n## 手作業確認用サンプル\n\nsamples.csv に {len(samp)} 件（先頭30件は主話題ごとに4件・種42、続く70件は主話題ごとに10件・種43を話題が偏らない順に並べたもの）。"
         f"より多く見るための samples_extra.csv に {len(extra)} 件（主話題ごとに最大 {per} 件、手口の語ごとに最大 {per} 件、種42）。"
         f"表示されたノート全件の一覧（本文なし）は all_shown_notes.csv（{n_shown:,} 件）。"
         "主話題の内訳: " + "、".join(f"{k} {v}" for k, v in picked["主話題"].value_counts().items()))

# 集計の数値を CSV に
rows = [("件数", "日本語ノート全体", n_ja, n_ja), ("件数", "表示されたノート", n_shown, n_ja)]
rows += [("currentStatus", k, int(v), n_ja) for k, v in st.items()]
rows += [("年別", str(y), int(c), n_shown) for y, c in yc.items()]
rows += [("理由", r, int(shown[r].sum()), n_shown) for r in REASONS]
rows += [("メディア", "isMediaNote", int(shown["isMediaNote"].sum()), n_shown)]
rows += [("話題", t, int(shown[t].sum()), n_shown) for t in topic_cols]
rows += [("話題", "2つ以上に該当", multi, n_shown)]
rows += [("手口の語", t, int(shown["手口:" + t].sum()), n_shown) for t in TACTICS]
rows += [("話題（変更前）", t, int(shown["v1:" + t].sum()), n_shown) for t in topic_cols]
rows += [("手口の語（変更前）", t, int(shown["v1手口:" + t].sum()), n_shown) for t in TACTICS_V1]
rows += [("災害", "災害の話題", len(dis), n_shown), ("災害", "うち救助を含む", len(res), len(dis))]
cdf = pd.DataFrame(rows, columns=["区分", "項目", "件数", "分母"])
cdf["割合%"] = (cdf["件数"] / cdf["分母"] * 100).round(1)
cdf.to_csv(out_dir / "counts.csv", index=False, encoding="utf-8-sig")

# 検算
assert yc.sum() == n_shown
assert sum(int(shown[t].sum()) for t in topic_cols) >= n_shown
assert int(shown[topic_cols].any(axis=1).sum()) == n_shown
L.append("\n## 検算\n\n- 年別件数の合計 = 表示されたノートの件数: OK\n- 全ノートが少なくとも1つの話題（その他を含む）に入る: OK")

if len(sys.argv) > 4:  # 的中率確認用（ノート本文を含むのでリポジトリには入れない）
    with open(sys.argv[4], "w", encoding="utf-8") as f:
        for t in topic_cols:
            g = shown[shown[t]]
            f.write(f"## {t}\n")
            for _, row in g.sample(min(20, len(g)), random_state=42).iterrows():
                f.write(f"- {clip(row['summary'], 60)}\n")

(out_dir / "summary.md").write_text("\n".join(L) + "\n", encoding="utf-8")
print("\n".join(L))
