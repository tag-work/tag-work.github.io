# tagc.works ポートフォリオ — プロジェクトメモ

https://tagc.works/ のトップページ。GitHub Pages のユーザーサイト用リポジトリ。
ワークスペース共通のルールは親ディレクトリの CLAUDE.md を参照。

## 重要

- **`CNAME` ファイルを削除しない。** 中身は `tagc.works`。消すとカスタムドメインが外れ、
  配下の eigo-quiz / sansu-quiz も含めてドメインでのアクセスができなくなる
- **リポジトリ名 `tag-work.github.io` はGitHubユーザー名と一致している必要がある。** 変更しない
- `sitemap.xml` はドメイン全体の正式版。ページを増やしたらここに追記する
  （eigo-quiz 側にも同名ファイルがあるが、そちらは使われない）

## 構成

- `index.html` — トップページ。フレームワークなし、外部依存は Google Fonts だけ
- `hannya/` — 毎日般若心経（iOS/Android）のLP。旧 hannya.app から移設したもの。
  `index.html` / `privacy.html` / `terms.html` と画像。リンクはすべて相対パス。
  eigo-quiz / sansu-quiz と違い別リポジトリにしていないのは、
  hannya-lp リポジトリを hannya.app からのリダイレクト置き場として残しているため
- `hannya/index.html` — アプリのLP。手で書いているが、「よみもの」一覧と構造化データは生成される
- `hannya/towa/` `zenbun/` `insatsu/` `imi/` `yougo/` `yougo/<語>/` `tonaekata/` `oboekata/` `shakyo/` `butsuzo/` —
  検索の受け皿になる読みものページ（計54ページ。2026-12-15 に insatsu と用語ページ15本を足した）。**手で編集しない。** すべて生成物
- `hannya/tools/build_pages.py` — 上のページと sitemap.xml を生成する
- `tools/footer.html` — **ドメイン全体の共通フッターの実体。文言を直すのはここだけ**
- `tools/build_footer.py` — そのフッターを対象ページの
  `<!-- FOOTER:START -->` 〜 `<!-- FOOTER:END -->` に差し込む。ワークスペース直下から実行する。
  対象は**10ページ**（3アプリの `for-parents/` ／ `hannya/` の index / privacy / terms ／
  **`yasumidori/` の index / privacy / terms**（2026-09-05 に追加）／ **トップの `index.html`**（2026-09-06 に追加））。
  **子どもが遊ぶ画面には入れない**（外部リンクを置かない約束）。
  **★トップにも入れます**（2026-09-06。■OJ。田口さん ── 「変な約束事のほうを直して」）。
  前は「自分へのリンクになるため」入れていませんでしたが、**フッターの体裁がページごとに違うほうが困ります**。
  トップにあった `<footer><span class="mono">© 2026 tagc</span></footer>` は**削除**しました
  （**© が2つ並ぶため**。同じ理由で `hannya/` の3ページと `yasumidori/` の2ページからも、
  ページ独自の © を外しています）。
  **★★ページ独自の帯があるページにだけ、`body .tagc-footer{margin-top:0}` を書くこと**
  （`hannya/` 3ページ ／ `yasumidori/` の privacy・terms ／ トップ）。`tools/footer.html` の
  `margin:44px 0 0` が、**帯の下に白い空白として出る**ためです。**実体は触らず、ページ側で詳細度を上げて打ち消します**。
  **★3アプリの `for-parents/` には要りません**（2026-09-06 に確かめました）── あちらは `replace-footer` で
  **帯そのものが無く**、44px は「帯の下の空白」になりません。**★前はここを「対象ページには書くこと」と
  広く書いていて、誤りでした**（CC が気づいて報告 ── ★指示より実物のほうが正しかった例）
- `tools/series.json` ／ `tools/build_series.py` — **超シンプルシリーズの帯**（2026-12-05）。
  各LPのフッターのすぐ上の `<!-- SERIES:START -->` 〜 `<!-- SERIES:END -->` に差し込む（作りは build_footer.py と同じ。冪等・`--check` あり）。
  対象は `kaimono/index.html`・`mochimono/index.html`・`gomi/index.html`（シリーズの LP）。**`simple/` には入れない**（ページ自体がシリーズの紹介）。
  帯には `released: true` のアプリのうち**そのページ自身以外**を並べる。0件なら1行とシリーズへのリンクだけ。
  **アプリを公開したら `released` を true にして流し直す**（アイコンか LP が無いとエラーで止まる。mochimono のアイコンは `mochimono/lp/icon.png`）。
  kaimono のブラウザ版（`html.is-list`）では帯を隠す。帯のクラスは `ts-` で始める（kaimono の `.name` などとぶつけない）。
  シリーズの言葉（2026-12-05 田口さん決定）：見出し「よく使うアプリから、いらないものを引きました。」／約束「登録しない・迷わない・邪魔されない」。**「広告なし」とは書かない**
  **★シリーズの外のページにも出す**（2026-12-14）：`hannya/index.html`・**hannya/ の読みものページ54本**（2026-12-15 時点）。
  ここでは self_id なしでシリーズを全部並べ、先頭のひとことは「同じ作者の、毎日使うアプリ」（上の見出しの文は出さない）。
  文言は `build_series.py` の `LEAD_SERIES` ／ `LEAD_OTHER` の1か所。読みものページは `build_pages.py` の出力を glob で拾うので、ページが増えても自動で入る。
  読みものページには共通フッターが無いので、**`build_pages.py` が自分の `<footer>` の直前に空のマーカーを出し**、そこへ入れる。
  印刷には出さない（帯の `@media print`）。
  **★★流す順番は `build_pages.py` → `build_series.py` → `build_footer.py`**（build_pages.py を流すと読みものページの帯は空に戻る）
  **★gomi/ の区・町のページにも出す**（2026-12-15）：`gomi/<区>/` と `gomi/<区>/<町>/` を glob で拾い、self_id は `"gomi"`（超ゴミの日自身なので帯に並べない）。
- `gomi/<区>/`（14本）・`gomi/<区>/<町>/`（494本）・`gomi/town.js` — 超ゴミの日の**区・町のページ**（2026-12-15）。**手で編集しない。すべて `gomi/tools/build_pages.py` の生成物**。
  データの源は `../Gomi/Data/`（131xx-*.json・municipalities.json）、町名の読みは `../Gomi/Tools/postal/utf_ken_all.csv`。アプリのデータを直したら流し直すだけでそろう。
  `gomi/index.html` の「地域から探す」（`<!-- AREAS:START -->` 〜 `<!-- AREAS:END -->`）と、sitemap.xml の `/gomi/<区>/` `/gomi/<区>/<町>/` の行もこれが入れ直す。
  `town.js` の前半は `gomi/index.html` の `<script id="gomi-core">` の写し。**GomiCore を直して index.html を直したら、これも流し直す**。
  町の URL（ローマ字）は公開後は変えない。テストは `python3 gomi/tools/test_build_pages.py`。
  ```bash
  python3 gomi/tools/build_pages.py
  python3 tools/build_store_links.py
  python3 tools/build_series.py     # ★この順番で（2026-12-15。2026-12-18 に build_store_links を足した）
  python3 tools/build_footer.py
  ```
  共通フッターは build_pages.py が `tools/footer.html` から直接入れる（build_footer.py の対象には入れていない）。**footer.html を直したら gomi の build_pages.py も流す**。
- **★★push は `tag-work` アカウントで**（2026-09-06 に踏みました）── `gh` のアクティブアカウントが
  `tagc-unlog` になっていると、**`tag-work/tag-work.github.io` への書き込みで 403** になります。
  `gh auth switch` で `tag-work` に切り替えてから push し、**終わったら元に戻すこと**。
  **★403 が出たら、まずアカウントを疑う**（★権限やトークンの期限ではありませんでした）
- `yasumidori/` — やすみどり（iOS）。**2026-12-16 配信終了。** 紹介ページ（`index.html`）は配信終了のお知らせに置きかえ、noindex（canonical なし・自動転送なし）。
  privacy・terms は既存の利用者と課金（広告非表示・チップ）のため残す。トップの一覧・sitemap の `/yasumidori/`・`build_series.py` の対象からは外した
  （共通フッターは `build_footer.py` で引き続き入れる）。画像と `app-ads.txt` はそのまま置いてある
- `app-ads.txt` — AdMob用。毎日般若心経のストア掲載URLがこのドメインなので、
  ドメイン直下に置く必要がある。**消さない**

## hannya/ の読みものページ

原稿は `../hannya-app/src/data/` が唯一の真実の源。
アプリの本文・現代語訳・解説・仏さまの説明を直したら、必ずこれを流し直す。

```bash
python3 hannya/tools/build_pages.py
python3 tools/build_store_links.py
python3 tools/build_series.py     # ★この順番で（2026-12-14）。build_pages.py で空に戻った帯を入れ直す
python3 tools/build_footer.py
./deploy.sh top "..."
```

生成されるもの（54ページ）:

| URL | 中身 | 原資 |
|---|---|---|
| `towa/` | 般若心経とは（成立・歴史・宗派） | スクリプト内の散文 |
| `zenbun/` | 全文（ふりがな・現代語訳） | `sutra.ts` `sutra_ruby_all.ts` |
| `insatsu/` | 全文（ふりがな付き・印刷用 A4 縦書き）。印刷のときは `hannya-shingyo-a4.svg`（A4 1枚・余白込み）だけが出る。PDF（`hannya-shingyo-a4.pdf`）も同じ形。**作り直し方は下の「守ること」** | 画面は `sutra.ts` `sutra_ruby_all.ts`（zenbun と同じ `ruby()`）。SVG・PDF は `hannya/tools/insatsu_ku.json` |
| `imi/` | 意味（9つの場面） | `sutra.ts` |
| `yougo/` | 用語集15語 | スクリプト内 `GLOSSARY` |
| `yougo/<語>/` ×15 | 言葉ごとのページ（意味・お経のどこに出るか・その場面の現代語訳・あわせて知りたい言葉） | `GLOSSARY` ＋ `sutra.ts`。URL は `TERM_SLUG` |
| `tonaekata/` | 唱え方 | スクリプト内 `STEPS` |
| `oboekata/` | 覚え方 | `sutra.ts` ＋ `OBOE_STEPS` |
| `shakyo/` | 写経（印刷用の手本つき） | `sutra.ts` ＋ `SHAKYO_STEPS` |
| `butsuzo/` ＋ 30体 | 仏さま図鑑 | `deities.ts` |

守ること:

- **生成物を手で直さない。** 直すならアプリ側のデータか、スクリプト内の定数
- **`insatsu/` の SVG と PDF は `build_pages.py` では作られない。** お経の本文やふりがなを変えたら、`hannya/tools/insatsu_ku.json` を直し、
  `hannya/tools/make_insatsu_sheet.py` で SVG を作り直して、PDF も SVG から作り直す（フォントは Shippori Mincho Medium。リポジトリには入れていない）。
  `python3 hannya/tools/make_insatsu_sheet.py hannya/tools/insatsu_ku.json <フォントの ttf> hannya/insatsu/hannya-shingyo-a4.svg`
- `insatsu/` の **`@page` の余白は 0 のまま変えない**（余白は SVG の中にある）
- **更新日はスクリプトの `MODIFIED` の1か所で決める**（2026-12-15）。Article の `dateModified`・各ページの「このページについて」の更新日・
  sitemap.xml の `<lastmod>` が全部これになる。**本文や定数を直したら `MODIFIED` を上げてから流す**。
  `datePublished` は、そのページの index.html が最初に commit された日を git から読む（手で書かない）
- 各ページの h1 の下の「要約」は `SUMMARY`、「このページについて」は `ABOUT_MAKER` ／ `ABOUT_TEXT`（田口さんの原稿。言い回しを変えるときは確かめる）。
  meta description・og:description は要約にそろう（120字をこえるときは1文目だけ）。仏さま30体には要約を入れていない
- 用語ページの要約は `GLOSSARY` の説明の1文目（25字未満なら2文目まで）、「どういう意味？」は残りの文だけ。残りが無い語はその節を出さない
- 用語ページの URL は `TERM_SLUG` で決めている。**公開後は変えない**。お経のデータで字が違う語は `TERM_FORMS`（「呪」はデータでは「咒」）
- `hannya/index.html` の「よみもの」セクションと `<!-- LD:START -->` の中身も生成される。
  記事を足すときはスクリプトの `HUBS` に1行足せばLPのリンクも sitemap も揃う
- sitemap.xml の `/hannya/` 行はスクリプトが入れ直す。手で足さない
- 仏さまのURLはスクリプトの `SLUG` で決めている。**公開後は変えない**（リンクが切れる）
- AdSense は `ADS = False` で切ってある。お経の本文の横に広告を並べたくないため
- **効能・ご利益は書かない。** 「唱えると○○に効く」は載せない方針。
  全ページのフッターに「効果を約束するものではありません」と入れてある
- 9段の個別ページ（`imi/shikisokuzeku/` など）は**あえて作っていない**。
  `imi/` と内容が重なって共食いするため
- `hannya/index.html` の共通フッター（`FOOTER:START` 〜 `FOOTER:END`）は `</body>` の直前にあり、
  `build_pages.py` が書き換える `<section class="read">` と `<!-- LD:START -->` の外側なので流し直しても消えない。
  ただし **読みもの54ページには共通フッターを入れていない。**
  入れるなら `build_pages.py` 側のテンプレートに足すこと（生成物を手で直さない）

## デザイン

両クイズとは意図的に別の顔にしている。見るのが大人（本人・仕事関係・気になった親）だから。

- 白いカードを2カラムのグリッドに並べる。720px 以下で1カラムに落ちる
- カードの中身は上から **アイコン＋プラットフォームのチップ / 番号 `001` / タイトル / 説明 / タグ**
- アイコンは各アプリの実物を出す。`https://tagc.works/{app}/icons/icon-192.png`、
  般若心経だけ `https://tagc.works/hannya/icon.png`。
  **絶対パスのままにしてある**（プレビュー環境でも見えるようにするため）。相対にしない
- グリッドの上に **カテゴリー切替タブ**。`ALL` / `子ども向け` / `ライフスタイル`。
  素のJSでカードの `hidden` を出し入れするだけ。依存ライブラリなし
- 色は 紙 `#FAF9F6` / カード白 `#FFFFFF` / 墨 `#171614` / 朱 `#C8452B` / 罫 `#E8E4DB`
- 見出しとラベルは IBM Plex Mono、本文は Zen Kaku Gothic New
- カードはホバーで少し浮く（`translateY(-2px)` ＋ 影）。台帳時代の `OPEN →` は廃止
- 小アイコン（Web / iOS・Android のチップ）はインラインSVG。
  共通ルール3のとおり `<symbol>` + `<use>` は使わない

## プロジェクトを追加するとき

`<!-- ▼ プロジェクトを増やすときは… -->` のコメント下にある `<a class="item">` を複製し、
番号を繰り上げて中身を書き換える。

- **`data-cat` に `kids` か `life` を必ず入れる。**
  入れ忘れるとタブで絞ったときにそのカードだけ消えて、`ALL` でしか見えなくなる
- タブの件数表示（`<i>4</i>` `<i>3</i>` `<i>1</i>`）は手書き。**カードを増やしたら一緒に直す**
- アイコンの `<img>` も足す。`https://tagc.works/{app}/icons/icon-192.png` の形（絶対パスのまま）
- チップはプラットフォーム（`Web` か `iOS / Android`）だけ。
  **`LIVE` バッジは廃止した。** 載っているものは公開済みという前提なので、全部に付く印は情報量がない
- **作りかけはトップに載せない。公開してから追加する。**
  台帳時代の `WIP` チップと `.item.soon`（href なしの淡いグレー行）は、
  カード型に合う見せ方が決まっていないのでCSSごと落としてある。
  「もうすぐ公開」を出したくなったら、まずチップと非リンクカードのスタイルを設計するところから
- `desc` は1〜2行。**何のために作ったか、誰の何が楽になるか**を書く
- 追加したら `sitemap.xml` にもURLを足す
- **超シンプルシリーズのアプリなら、`tools/series.json` にも1件足し**（公開したら `released: true`）、`simple/index.html` の `.app` も1つ増やして、`build_series.py` を流す

## ストアのリンクと Smart App Banner（2026-12-18）

検索で来た人をアプリの DL につなぎ、**どの種類のページから入ったか**を App Store Connect で数えるための印。
**URL の形・アプリの ID・PT は `tools/store_links.py` の1か所だけ**。ページに URL を手で書かない。

- **流す順番**（全部まとめて流すとき。どれか1つを直したときも、この順で後ろを全部流す）
  ```bash
  python3 hannya/tools/build_pages.py     # ★--check が無い。流すと読みものの帯が空に戻る
  python3 gomi/tools/build_pages.py
  python3 tools/build_store_links.py      # 手書きのページ（hannya・gomi・kaimono・mochimono の index.html と hannya/app/・simple/）
  python3 tools/build_series.py
  python3 tools/build_footer.py
  ```
  `build_store_links.py`・`build_series.py`・`build_footer.py`・gomi の `build_pages.py` は `--check` で差分の有無だけ見られる
- **PT は `128899807`**（4アプリ共通。公開してよい数字。2026-12-18 に入れた）。App Store Connect の「アプリ分析」→「キャンペーン」で見えるプロバイダートークンで、
  `tools/store_links.py` の `PT` だけに書く。変えたら上の順に流す。App Store のリンクは `?pt=…&ct=…&mt=8` の形になる（`PT` を空にすると、印の無い素の URL に戻る）
- Google Play（毎日般若心経だけ）には PT が無いので、`referrer`（`utm_source=tagc.works&utm_medium=web&utm_campaign=<ct>`）をいつも付ける
- **ct は細かく分けない**（初回 DL が5件たまらないと App Store Connect に出ない）

| ct | 使う場所 |
|---|---|
| `hannya-lp` | `hannya/index.html` のバッジ2か所（App Store・Google Play） |
| `hannya-yomimono` | `hannya/` の読みもの全部（`cta()` の箱） |
| `hannya-qr` | `hannya/app/index.html` のバッジ2か所（PC の QR コードから来た人。自動で移る先も同じ URL） |
| `gomi-lp` | `gomi/index.html` の紹介のバッジ2か所 |
| `gomi-area` | gomi の区・町ページ全部（h1 下の1行と案内の箱） |
| `gomi-web` | `gomi/index.html` のブラウザ版の「App Store」リンク |
| `kaimono-lp` | `kaimono/index.html` のバッジ2か所 |
| `kaimono-web` | `kaimono/index.html` の `APP_STORE_URL`（受け取った人の画面） |
| `mochimono-lp` | `mochimono/index.html` のバッジ2か所 |
| `simple` | `simple/index.html` のバッジ3つ |
| `finish-lp` | `finish/index.html` のバッジ2か所 |
| `finish-race` | finish のレースレポ全部（案内の箱） |
| `finish-read` | finish の読みもの全部（案内の箱） |
| `hannya-banner`・`gomi-banner`・`kaimono-banner`・`mochimono-banner`・`finish-banner` | Smart App Banner（`<meta name="apple-itunes-app">`） |

- **Smart App Banner** があるのは `hannya/index.html` と読みもの全部、`gomi/index.html` と区・町ページ全部、`kaimono/index.html`、`mochimono/index.html`、`finish/index.html`。
  **`app-argument` は入れない**。**選んだ丁目・地区 ID・`#` の中身を、リンクにもバナーにも入れない**
- **JSON-LD の `installUrl` などは、印の無い素の URL のまま**（`hannya/tools/build_pages.py` の `APPSTORE` ／ `PLAY`）
- `build_store_links.py` はコメント（`<!-- … -->`）の中を書き換えない。見つかったリンクの数がページごとの `count` と違うと止まる
  （ページにバッジを足した・減らしたら `PAGES` の `count` も直す）
- **アプリを公開したら、バナーも足す**：`store_links.py` の `APPS` に ID を足し、手書きのページなら `build_store_links.py` の `PAGES` に1件足す
  （`<meta name="apple-itunes-app">` が無ければ「★App Store に出たら…」のコメントの行を置きかえ、それも無ければ canonical の次の行に入れる）。
  **finish/ は 1.0 公開済み（2026-12-20、id6845357354）**。バナーは `finish/index.html` だけ。ID と ct は `finish/tools/build_pages.py` にあり（`CT_*`）、バッジとバナーもこれが入れ直す（`build_store_links.py` の対象ではない）
- 読みものの案内の箱（`#app`）と要約の下の1行リンクの文言は、`hannya/tools/build_pages.py` の `CTA_TEXT` の1か所。
  1行リンクはストアではなく `#app` へ飛ぶ（iPhone と Android の両方があるため）。印刷には出さない（`.noprint`）

### QR コード（毎日般若心経の読みもの。PC だけ。2026-12-19）

PC で読んでいる人がスマホでアプリを開けるように、読みもの全部の2か所に出す。①要約の下（1行リンクの代わり。120px）②案内の箱 `#app` のバッジの上（140px）。

- **出す・出さないは CSS だけ**：`@media (min-width:900px) and (hover:hover) and (pointer:fine)`。スマホ・タブレットと印刷には出さない。
  文言（`QR_*`）と見た目は `hannya/tools/build_pages.py` の1か所
- 行き先は **`hannya/app/index.html`（手書き）**。iPhone・iPad は App Store、Android は Google Play へ移る。PC と JS の動かない人にはバッジだけのページ。
  GA の page_view を送ってから移る（待つのは最長 0.8 秒）。**noindex。canonical・Smart App Banner・sitemap・シリーズの帯には入れない**
  （`build_series.py` の `EXCLUDE`）。**URL は QR に入っているので変えない**
- 画像は `assets/qr/hannya-app.svg`（`https://tagc.works/hannya/app/`・誤り訂正 M・余白4マス・`#233a5e`）。
  作る道具はリポジトリに置かない。作り直すときは Python の segno で `error="m", boost_error=False, border=4, omitsize=True`（`omitsize` が無いと `viewBox` が付かず、縮めたときに切れる）。**作ったら必ず読み取って URL を確かめる**

## ストアのバッジ

**★★App Store と Google Play のバッジは、公式の配布素材を、改変せずに使う**（2026-09-10 決定）。

自分でCSSボタンを作らない。3ページとも、いったんは自作の色付きボタンだった
（`yasumidori/index.html` / `hannya/oboekata/index.html` / `hannya/index.html`）。
**サイトの色に合わせたくなるが、そこは合わせてよい場所ではない。**

- 素材は **リポジトリに置く**。ストア側のURLを直接読まない（消えたら全ページのボタンが消える）
- **色・文字・比率・角丸を変えない。**日本語のロケール素材を使う
- **余白と最小の大きさは、公式ページに書いてある値に従う。**★このファイルに数値は書かない
  （★変わるので、そのつど公式を読むこと）
- **★★2つ並べるときは、同じ高さにそろえる。**★これは好みではなく、**唯一の解**です ──
  ★Apple は「App Store バッジは他ストアと同じ大きさ以上」、
  ★Google は「Google Play バッジは他ストアと同じ大きさ以上」と、**両方が同じことを求めます。**
  ★**App Store を先頭に**（Apple 側の指定）
- **まだ出していないストアのバッジは、置かない。**「まもなく」を出したいときは、
  バッジではなく文字で書く（★バッジは「そこで買える」という意味だから）

**★素材は `assets/badges/` に1か所**（2026-09-10）。

```
app-store-badge-ja.svg     Apple の App Store Marketing Tools（black / ja-jp）
                           公式名 Download_on_the_App_Store_Badge_JP_RGB_blk_100317・108.85×40
google-play-badge-ja.png   Google Partner Marketing Hub → Get it on Google Play Badges → Digital → png
                           原名 GetItOnGooglePlay_Badge_Web_color_Japanese.png・270×80
```

- ★**Google の PNG は、内蔵の余白がゼロ**（270×80 がバッジそのもの）。
  ★Apple の SVG と**同じ CSS 高さ**にすれば、見た目もそろいます
- ★★**Google の素材は、ダウンロード前に法的な同意（機密保持・利用条件）のチェックが要ります。**
  ★**AI が代わりに押しません。**★あれは tagc.works の運営者としての同意です ──
  ★**人がチェックして Submit する**（2026-09-10。★CC がここで正しく止まりました）
- ★**読みものページ（`hannya/oboekata/`）は生成物です。**★HTML を手で直さない ──
  `hannya/tools/build_pages.py` の `cta()` を直して流し直すこと。
  ★**コミットは2つに分ける**（①スクリプト ②読みものページの再生成）
- ★★**バッジを置いたら、ページ側の `img` 規則が当たっていないか確かめること**（2026-09-11）。
  ★実際に踏みました ── `build_pages.py` の `.cta img{…border-radius:16px}` は
  **アプリアイコン用**でしたが、**バッジも `.cta` の中にある**ので角丸を拾い、
  ★**バッジの角が切れていました。**（★同じ強さなので `width`/`height` だけ上書きされ、
  ★`border-radius` は上書きされずに残る ── ★いちばん気づきにくい形です）
  ★見るのは `border-radius` ／ `box-shadow` ／ `filter` ／ `opacity` ／ `border` ／
  `max-width` ／ `height`。★**CSS を目で追わず、ブラウザの「計算済みスタイル」を読む**
  ★★**直しかたは、2つの形で違います**（2026-09-11。★はじめ広く書いていて、誤りでした）

```
① 別の目的の規則が、届いてしまっている      例：.cta img（アプリアイコン用）
   → ★セレクタを絞る（.cta > img）。★打ち消さない
     ★打ち消しは、届いていること自体を残します

② 全体リセットの、正当な例外                例：img{max-width:100%}（本文画像用）
   → ★★例外の側（.badge img）で上書きするのが正しい
     ★リセットを絞ると、本文画像ぜんぶに響きます ── ★やりすぎです
```

  ★②で `max-width` を外すときは **`max-width:none` ではなく `object-fit:contain`**。
  ★`none` は比率を守るかわりに**はみ出して横スクロールが出ます。**
  ★`contain` なら、★箱が縮んでも**バッジは比率のまま中に収まります**

## AdMob と app-ads.txt

**★広告を出すアプリには、`app-ads.txt` が要ります**（2026-09-11 に、やすみどりで踏みました）。

```
中身（★1行・59バイト・LF・BOM なし）
google.com, pub-7791812422300435, DIRECT, f08c47fec0942fa0
   ↑ ★AdMob アカウントは1つ。★アプリが増えても この1行のまま
```

| 置き場所 | |
|---|---|
| `tagc.works/app-ads.txt` | ★**本体。**★App Store のデベロッパサイトの**ルートドメイン**に置くのが仕様 |
| `tagc.works/yasumidori/app-ads.txt` | ★**保険**（2026-09-11）。★やすみどりだけ**デベロッパサイトがサブパス**なので、★解釈違いに備えた写し |
| `hannya.app/app-ads.txt` | ★般若心経ぶん（★別ドメイン。★そちらは**ルート**） |

- ★**`ads.txt` とは別物。**★混ぜない・触らない
- ★**写しは `cp` で作る。手で打たない**（★1文字違うと、静かに落ちます）。
  ★`cmp` ／ `sha256` で一致を確かめ、★**公開後にも curl で突き合わせる**
  （★手元で一致していることは、配信されているものが一致している証明になりません）

**★★「確認できませんでした」が出たら、まず待つ**

```
① app-ads.txt を読みに行く          ★数分（Google の説明）
② App Store のリスティングを取り込む  ★★遅い ← ここが、たいてい未了
```

★**公開から24時間経っていないうちは、設定を疑わない。**★触ると、かえって分からなくなります。
★★**2026-09-12、実際に「待っただけ」で通りました**（★やすみどり。★公開の翌々日）。
★**設定は1文字も直していません。**★サブパスの写しは保険として置きましたが、
★**効いたのがそれなのか、単にクロールが来たのかは、区別できません**（★CC の報告どおり）。
★見分けかた ── ★**同じ1行で通っている別アプリがあるか**（★般若心経が通っていました ＝ アカウントは正常）。

**★デベロッパサイトのURLは、App Store Connect の「マーケティングURL」で決まります。**
★`itunes.apple.com/lookup?id=<appID>` の `sellerUrl` で、**外から確かめられます。**

## finish/（完走ログ）

完走ログ（iOS アプリ）の紹介ページ。`index.html` / `privacy.html` / `terms.html` と `lp/` の画像。

- `finish/kansosho-seiri/` `kirokusho-web/` `trail-kiroku/` `trail-pb/` `hatsu-full/` `todofuken/` `ai-taikai-erabi/` `ai-time-yosou/` — 読みもの8本、`finish/race/` の `kumano-2026/` `nikko-2025/` `kobo-trail-2026/` — レースレポ3本。**手で編集しない。すべて `finish/tools/build_pages.py` の生成物**。
  本文・タイトル・日付・ほかの記事の一覧は、スクリプトの `ARTICLES`（レースレポは `RACES`）だけを直して流し直す（本文は田口さんの原稿のまま。言い回しを変えるときは田口さんに確かめる）。
  `finish/index.html` の「読みもの」（`<!-- READS:START -->` 〜 `<!-- READS:END -->`）と、sitemap.xml の `/finish/<読みもの>/` の行・`/finish/` の `<lastmod>` もこれが入れ直す。
  URL（slug）は公開後は変えない。`--check` で差分の有無だけ見られる。
  ```bash
  python3 finish/tools/build_pages.py
  ```
  共通フッターは build_pages.py が `tools/footer.html` から直接入れる（build_footer.py の対象には入れていない）。**footer.html を直したら finish の build_pages.py も流す**。
  **1.0 公開済み（2026-12-20、id6845357354）**。読みものとレースレポの案内ブロックのバッジは、スクリプトの `APP_BADGE` の1か所。

### お知らせのファイル `finish/hitokoto.json`（2026-12-14）

アプリの「このアプリについて」は `https://tagc.works/finish/hitokoto.json` を読み、
お知らせや PR を吹き出しに出す（アプリの Step 4j-13）。**お知らせが無いときは `{"items": []}`**
（アプリはいつものひとことを出す）。JSON にはコメントが書けないので、形はここに書く。

```
{"items": [
  {
    "id":    "2027-01-guide",          文字
    "text":  "お知らせの本文",           120字まで
    "link":  {"title": "使い方を見る",   30字まで
              "url":   "https://..."},  https だけ
    "pr":    false,                     true なら PR の札が付く
    "from":  "2027-01-01",              YYYY-MM-DD。この日から出す
    "until": "2027-01-31"               YYYY-MM-DD。この日まで出す
  }
]}
```

- `items` は配列。**先頭の1件が出る**
- 書き換えたら JSON として読めるか確かめてから出す（`python3 -m json.tool finish/hitokoto.json`）
- **privacy.html の「通信」と「送っているもの」に、このファイルを読むこと・押されたお知らせの番号を送ることを書いてある。**
  送るものを増やすなら privacy も直す

## 書かないこと

- 会社名・本名は出さない。クレジットは `tagc`
- 連絡先は `hey@tagc.works` のみ
