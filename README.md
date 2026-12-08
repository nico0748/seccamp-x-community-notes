# community-notes-ja-analysis

X（旧 Twitter）のコミュニティノート公開データを使った、日本語の偽情報の集計です。

## 目的

偽情報が X でどのように紛れ込むかを調べます。投稿が誤解を招くかどうかを自分で判断する代わりに、コミュニティノートを第三者の判定として使います。具体的には、どの話題に多いか、どんな理由で誤解を招くと判定されたか、どんな手口（字幕のすり替え、古い映像の使い回し、AI 生成など）が使われているかを数えます。

## データ

- X が公開しているコミュニティノートのデータ（https://communitynotes.x.com/guide/ja/under-the-hood/download-data ）
- 取得日: 2026-12-08（`https://ton.twimg.com/birdwatch-public-data/2026/12/08/` の公開分）
- 使ったファイル: `notes-00000.zip`、`notes-00001.zip`、`noteStatusHistory-00000.zip`（ratings は使っていません）
- X のデータはこのリポジトリでは再配布しません。`data/` は `.gitignore` に入っています。取得するには「再現手順」を参照してください。

## 方法

- **日本語の判定**: ノートの本文（summary）にひらがなかカタカナ（U+3040–U+30FF）を含むものを日本語ノートとしました。
- **表示されたノート**: noteStatusHistory と noteId で結合し、`currentStatus = CURRENTLY_RATED_HELPFUL` かつ `classification = MISINFORMED_OR_POTENTIALLY_MISLEADING` のものです。投稿に実際に表示されて、「誤解を招く」と判定されたノートにあたります。
- **理由**: notes の `misleadingFactualError`、`misleadingManipulatedMedia`、`misleadingOutdatedInformation`、`misleadingMissingImportantContext`、`misleadingUnverifiedClaimAsFact`、`misleadingSatire`、`misleadingOther` の各列です（ノートを書いた人が選んだもので、複数選択があります）。`isMediaNote` も数えました。
- **話題**: summary に含まれるキーワードで、政治・災害・健康医療・経済お金・外国人・戦争国際に分けました（複数該当あり。どれにも当たらなければ「その他」）。キーワードは `scripts/analyze.py` と `summary.md` に載せています。1文字や多義の語（株・税・薬）を具体的な語に置き換えた版（変更後）を主に使い、変更前の数値も並べて残しています。
- **手口の語**: 字幕、翻訳/誤訳、切り抜き/切り取り、AI 生成/ディープフェイク、古い画像・動画の使い回し、別の場所/別の国、加工/合成 を表す語が summary に含まれるかを数えました。
- **型の分類**: 表示されたノートから話題ごとに80件ずつ（種42）、「字幕」を含むもの全件、「翻訳」「誤訳」を含むものから30件の計581件を選び、ノート本文を読んで A 捏造／B 文脈の切り取り／C 誤訳・字幕のすり替え／D 古い・別の場所の画像や動画の使い回し／E AI生成・加工・合成／F 数字や統計の誤用／G 詐欺・なりすまし／H 根拠のない予言・陰謀論／I 風刺の誤読／J その他・判断できない に分けました（`scripts/types_sample.py`、判定は `scripts/types_labels.txt`、集計は `scripts/types_aggregate.py`）。判定は1人によるもので、元の投稿は見ていません。
- **確認用サンプル**: 表示されたノートから話題ごとに偏りなく 100 件を無作為に選びました（先頭30件は乱数の種 42、続く70件は種 43 で、話題が偏らない順に並べています）。`samples.csv` には noteId、投稿 URL、話題、理由だけを載せ、ノートの本文は載せていません（X の利用者が書いた文章のため）。空欄の列は、元の投稿を見て手作業で埋めるためのものです。

## 結果の要約

- キーワードによる集計: [summary.md](summary.md)（数値は [counts.csv](counts.csv)）
- ノート本文を読んで偽情報の「型」を分類した結果（581件）: [types_summary.md](types_summary.md)（1件ごとの判定は [types.csv](types.csv)）
- 手作業で確認するためのサンプル: [samples.csv](samples.csv)（100件）、より多く見るための [samples_extra.csv](samples_extra.csv)（661件）、表示されたノート全件の一覧 [all_shown_notes.csv](all_shown_notes.csv)（31,866件）。型分類した581件の元の投稿を確認するための [checklist_types.csv](checklist_types.csv)（samples.csv で確認済みのものを除いた571件）もあります。いずれもノートの本文は載せていません。
- 手作業の列の書き方: 「投稿者の特徴」には @ID と表示名を書かず、種別（個人・公人・報道機関など）、認証の有無、フォロワー数、肩書きの一般名（例: 参議院議員）だけを書きます。メモで別のアカウントに触れるときは「別アカウント」「報道機関」と書きます。型が違うと思ったら、メモに「型が違う：正しい型」と書きます。

## 限界

- 話題と手口はキーワードによる機械的な分類で、誤判定を含みます。数値は目安です。
- 日本語の判定は summary の文字種によるので、漢字だけのノートや、日本語の投稿に付いた英語のノートは入りません。
- コミュニティノートが付くのは、利用者が取り上げた一部の投稿だけです。偽情報全体の分布を表すものではありません。
- 型の分類は1人の判定で、ノートの本文だけを根拠にしています。同じ文面のノートが複数の投稿に付いている場合も、そのまま数えています。
- 元の投稿の本文や動画は見ていません。「元の投稿かリポスト（引用）か」「動画の言語と字幕が食い違うか」などは、`samples.csv` を使って手作業で確かめる必要があります。

## 再現手順

macOS か Linux で、Python 3 と pandas を使います。

```bash
scripts/download.sh 2026/12/08
```

```bash
python3 -I scripts/analyze.py data . 2026-12-08
```

```bash
python3 -I scripts/types_sample.py data /tmp/types_read.tsv
```

```bash
python3 -I scripts/types_aggregate.py data .
```

手作業の確認を集計に反映するには、最後に `python3 -I scripts/make_checklist.py .` を実行します（`analyze.py` が summary.md を作り直すので、その後に実行してください。埋めた列は消えません）。

`types_sample.py` が書き出す読む用のファイルにはノート本文が入るので、リポジトリの外に置いてください。

`download.sh` に日付を渡さなければ、今日からさかのぼって取得できる最新の日付を使います。公開データは毎日更新されるので、日付が違うと件数も変わります。
