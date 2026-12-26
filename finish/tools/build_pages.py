#!/usr/bin/env python3
"""
完走ログ（/finish/）の読みものページを生成する

  python3 tag-work.github.io/finish/tools/build_pages.py           # 書き出す
  python3 tag-work.github.io/finish/tools/build_pages.py --check   # 書き換えずに差分の有無だけ見る

生成するもの:
  finish/<slug>/index.html           読みもの（ARTICLES の数だけ）
  finish/race/<大会>/index.html       レースレポ（RACES の数だけ。2026-12-18〜）
  finish/index.html の READS ブロック  「読みもの」の一覧（<!-- READS:START --> 〜 <!-- READS:END -->）
  sitemap.xml の /finish/<slug>/ の行  と /finish/ の行の <lastmod>

守ること:
  - 生成されたページを手で直さない。本文・タイトル・日付はこのファイルの ARTICLES だけを直す
  - 本文は田口さんの原稿のまま（2026-12-15・AI の2本は 2026-12-16）。言い回しを変えるときは田口さんに確かめる
  - 「無料」「広告なし」「値段」「Android」・他社の名前・実在の大会名は書かない（--check でも止まる）
    例外：AI の2本の title（<title> と og:title）だけ「ChatGPT などの」を入れる（2026-12-16 田口さん決定。h1・本文・要約・description・FAQ・headline には入れない）
  - 共通フッターは tools/footer.html をそのまま入れる（build_footer.py が入れるものと同じ文字）。
    footer.html を直したら、このスクリプトも流し直す
  - App Store のリンクと Smart App Banner は、tools/store_links.py（PT と URL の形）を読んで作る。ct は CT_* の1か所。
    /finish/index.html のバッジ2つとバナーも、ここで入れ直す（ページ側の URL を手で直さない）。JSON-LD は印の無い素の URL のまま
  - URL（slug）は公開後は変えない
"""

import html
import json
import re
import sys
from pathlib import Path

SITE = Path(__file__).resolve().parents[2]          # tag-work.github.io
FIN = SITE / "finish"
FOOTER_HTML = SITE / "tools" / "footer.html"

sys.dont_write_bytecode = True   # __pycache__ を作らない
sys.path.insert(0, str(SITE / "tools"))
import store_links  # noqa: E402

# 完走ログのストアのリンク。PT と URL の形は store_links.py、ct（置き場所の印）はここだけ
store_links.APPS.setdefault("finish", "6845357354")
CT_LP = "finish-lp"            # 紹介ページのバッジ2つ
CT_RACE = "finish-race"        # レースレポ
CT_READ = "finish-read"        # 読みもの
CT_BANNER = "finish-banner"    # 紹介ページの Smart App Banner
BASE = "https://tagc.works/finish/"
IMAGE = BASE + "lp/icon-512.png"

PUBLISHED = "2026-12-15"
MODIFIED = "2026-12-16"     # 本文を直したら上げる（sitemap の <lastmod> もこれになる）
LP_MODIFIED = "2026-12-26"  # 紹介ページ（finish/index.html）を直したら上げる。sitemap の /finish/ の <lastmod> になる（読みものの MODIFIED とは別）

BANNED = ["無料", "広告なし", "値段", "Android"]
# アプリの中で AI が動くと読める言い方は書かない（2026-12-16）
BANNED_PHRASES = ["AI が予想します", "AI が選びます"]

ONE_LINER = "完走証を撮るだけで、大会記録に。トレランもマラソンも。"

# 相談文の例（コピーできる枠に入れる。大会名は ○○・△△・□□ の架空のまま）
EX_G = """次に出る大会の候補を3〜5つ挙げてください。

# これまでのレース（新しい順）
- 2026/10/12 ○○トレイル（長野県） トレイル 32km +1,900m 5:48:10 総合 120位/410人
- 2026/05/17 △△マラソン（静岡県） フル 42.195km 4:05:33

# これから走る予定
- 2027/03/14 □□ハーフマラソン（東京都）

# 希望
- 時期：2027年4〜6月
- 種類：トレイル 30〜50km
- 場所：関東から日帰りか1泊
- ねらい：まだ走っていない県

# お願い
- 上の予定と日程がかぶらないものにしてください
- それぞれ、開催時期・距離・獲得標高・おすすめの理由を表にしてください
- 分からない条件があっても聞き返さず、仮に決めて提案してください。最後に、どう仮定したかを短く書いてください"""

EX_H = """次のレースのタイムを予想してください。

# 出るレース
- ○○トレイル（2027/05/16・長野県） トレイル 45km +2,800m

# これまでの完走（同じ種類・新しい順）
- 2026/10/12 △△トレイル トレイル 32km +1,900m 5:48:10 総合 120位/410人（上位30％）
- 2026/06/07 □□スカイレース トレイル 25km +1,600m 4:12:44 総合 77位/126人（上位62％）

# この大会の前回
- はじめて

# お願い
- 過去の自分の上位％と、この大会の過去のリザルトから、ゴールタイムを幅をもたせて予想してください
- 根拠を短く書いてください
- 分からない条件があっても聞き返さず、仮に決めて予想してください。最後に、どう仮定したかを短く書いてください"""

# 本文のブロック: ("p", 文) / ("ul", [項目, ...]) / ("ex", 相談文の例) / ("note", 小さい注) / ("see", 関連する記事の slug)
# 記事ごとの "published" があれば、それが書いた日（無ければ PUBLISHED）
ARTICLES = [
    {
        "slug": "kansosho-seiri",
        "name": "完走証の整理と保管",
        "title": "完走証の整理と保管｜紙・PDF・Web の記録証をまとめる方法｜完走ログ",
        "h1": "完走証の整理と保管<br>紙・PDF・Web の記録証をまとめる",
        "summary": "完走証は「紙は大事なものだけ残し、全部を写真で撮って1か所にまとめる」と、場所を取らずに見返せます。紙・PDF・Web の記録証が混ざっていても、写真やスクリーンショットにしてしまえば同じように並べられます。",
        "sections": [
            ("完走証がたまって困るのは、なぜ？", [
                ("p", "レースに出るたびに、完走証・ゼッケン・パンフレット・参加賞が増えていきます。最近は紙の完走証のほかに、PDF で届くもの、大会のページで見るだけのものもあり、置き場所がばらばらになりがちです。いざ「あの大会のタイムは？」と思っても、箱やファイルを探すことになります。"),
            ]),
            ("紙のまま残すなら、どうする？", [
                ("ul", [
                    "クリアポケットのファイルに、大会ごとに1枚ずつ入れる。ゼッケンを同じポケットに入れると、あとで見返したときに思い出しやすくなります",
                    "初完走や自己ベストの完走証だけは、額に入れて飾る",
                    "増えすぎたら「残す紙」を決める。たとえば、初めての距離・自己ベスト・思い入れのある大会だけ",
                ]),
            ]),
            ("写真やPDFでまとめるなら、どうする？", [
                ("ul", [
                    "紙の完走証は、届いたらすぐスマホで撮る。まっすぐ上から、影が入らない明るい場所で撮ると、あとで文字が読みやすくなります",
                    "PDF で届いたものは、ファイルのまま保存しておく",
                    "大会のページで見るだけの記録証は、スクリーンショットを撮っておく（掲載が終わると見られなくなる大会もあります）",
                    "写真のアルバムに入れるだけだと、日常の写真に埋もれます。「完走証」のアルバムを作るか、記録用のアプリにまとめると探しやすくなります",
                ]),
            ]),
            ("完走ログでは、どうなる？", [
                ("p", "完走ログは、完走証の写真・PDF・スクリーンショットを選ぶと、大会名・日付・タイム・順位を読み取って、1件の大会記録にするアプリです。完走証は額縁のように一覧に並び、自己ベストは金の額縁で目立ちます。紙を処分するかどうかは、そのあとでゆっくり決められます。"),
            ]),
        ],
        "faq": [
            ("完走証は捨ててもいいですか？",
             "決まりはありません。写真に残してから、思い入れのあるものだけ紙で残す人が多いようです。"),
            ("古い完走証も整理できますか？",
             "色あせていても、写真に撮っておけば残せます。完走ログでは、何枚かまとめて選んで、1枚ずつ確かめながら入れられます。手書きや文字がかすれたものは読み取れないことがあります。"),
        ],
    },
    {
        "slug": "kirokusho-web",
        "name": "Web で出る記録証を残しておく方法",
        "title": "Web で出る記録証を残しておく方法｜完走ログ",
        "h1": "Web で出る記録証を<br>消える前に残しておく",
        "summary": "Web で見る記録証は、大会によっては掲載期間が決まっていて、あとから見られなくなることがあります。見られるうちに、PDF で保存するかスクリーンショットを撮っておくと安心です。",
        "sections": [
            ("Web の記録証は、いつまで見られる？", [
                ("p", "大会や記録の計測の仕組みによって違います。翌年の大会が近づくと前の年の結果が見られなくなる大会もあれば、何年も残っている大会もあります。案内に期間が書かれていないときは、「いつか消えるかもしれない」と考えて、早めに手もとに残しておくのがおすすめです。"),
            ]),
            ("残し方は？", [
                ("ul", [
                    "ダウンロードや印刷のボタンがあれば、PDF で保存する",
                    "ボタンがなければ、スクリーンショットを撮る。大会名・日付・種目・タイム・順位が1枚に入るようにすると、あとで見やすくなります",
                    "速報の画面ではなく、確定した記録の画面で残す（速報と確定でタイムや順位が変わることがあります）",
                ]),
            ]),
            ("残したあと、どこに置く？", [
                ("p", "写真のアルバムやファイルのアプリに置くだけだと、数が増えると探しにくくなります。大会ごと・年ごとにまとまっている場所に置くと、次に同じ大会に出るときに前の記録と比べられます。"),
            ]),
            ("完走ログでは？", [
                ("p", "完走ログは、記録証の PDF やスクリーンショットを選ぶと、大会名・日付・タイム・順位を読み取ります。紙の完走証と同じ一覧に並ぶので、紙・PDF・Web の区別なく、出た大会を1か所で見返せます。"),
            ]),
        ],
        "faq": [],
    },
    {
        "slug": "trail-kiroku",
        "name": "トレランの大会記録の残し方",
        "title": "トレランの大会記録の残し方｜距離・獲得標高・順位・DNF｜完走ログ",
        "h1": "トレランの大会記録の残し方",
        "summary": "トレランの大会記録は、タイムだけでなく、大会の距離・獲得標高・順位、途中でやめた場合はどこまで走ったかを残しておくと、あとで比べられます。距離と獲得標高は、大会の発表とウォッチの値が違うことが多いので、分けて残すのがおすすめです。",
        "sections": [
            ("何を残しておけばいい？", [
                ("ul", [
                    "大会名・日付・種目（距離のカテゴリ）",
                    "完走のタイムと順位（総合・カテゴリ別のどちらか、ラベルをつけて）",
                    "大会の距離と獲得標高（大会の発表の値）",
                    "ウォッチの距離と獲得標高（実際に走った値）",
                    "天気・気温",
                    "途中でやめたときは、どこまで走ったかと、その理由（関門・体調・けが など）",
                    "ふりかえり：補給・装備・ペース配分でよかったこと、次に変えたいこと",
                ]),
            ]),
            ("大会の距離とウォッチの距離は、なぜ違う？", [
                ("p", "山道では、GPS の測り方やコースの細かい曲がりの拾い方で、ウォッチの距離や獲得標高が大会の発表とずれます。どちらが正しいというより、「大会の値」は同じ大会どうしで比べるとき、「ウォッチの値」は自分の走りをくわしく見るときに使う、と分けておくと迷いません。"),
            ]),
            ("DNF も残したほうがいい？", [
                ("p", "残しておくのがおすすめです。どこで、なぜやめたかは、次に同じ大会や同じ距離に出るときにいちばん役に立つ記録です。"),
            ]),
            ("完走ログでは？", [
                ("p", "完走ログは、完走証の写真から大会名・タイム・順位を読み取り、ヘルスケアにその日のワークアウトがあれば、コース・獲得標高・ペースを並べて表示します。大会の値とウォッチの値は分けて出ます。途中でやめたレースも、DNF として残せます。"),
            ]),
        ],
        "faq": [
            ("ウォッチを持っていなくても使えますか？",
             "使えます。完走証の写真だけで大会記録になります。"),
            ("何年も前のレースも入れられますか？",
             "完走証があれば、写真から入れられます。完走証がないレースも、大会名と日付から入れられます。"),
        ],
    },
    {
        "slug": "trail-pb",
        "name": "トレランの自己ベストはどう考える？",
        "title": "トレランの自己ベストはどう考える？｜距離・獲得標高・順位｜完走ログ",
        "h1": "トレランの自己ベストは<br>どう考える？",
        "summary": "トレランは大会ごとにコースが違うので、マラソンのように「種目ごとのタイム」で自己ベストを比べにくいスポーツです。走った距離・獲得標高・順位など、何で比べるかを決めておくと、自分の成長が見えやすくなります。",
        "sections": [
            ("なぜタイムで比べにくい？", [
                ("p", "同じ 50km でも、獲得標高・路面・天気でかかる時間が大きく変わります。同じ大会でも、年によってコースが変わることがあります。そのため、ちがう大会のタイムをそのまま並べても、速くなったかどうかは分かりません。"),
            ]),
            ("何で比べるといい？", [
                ("ul", [
                    "いちばん長い距離：どこまでの距離を完走できたか",
                    "いちばん大きい獲得標高：どれだけ登る大会を完走できたか",
                    "いちばん良い順位：何位で、上位何％だったか",
                    "同じ大会のタイム：同じ大会に何度も出ているなら、その大会の中でのタイムは比べられます（コースが変わっていないかは確かめましょう）",
                ]),
            ]),
            ("マラソンの自己ベストとの違いは？", [
                ("p", "マラソンやハーフ・10km は、距離が決まっているので、種目ごとのタイムで比べます。ロードとトレイルの両方を走る人は、2つを分けて考えると混ざりません。"),
            ]),
            ("完走ログでは？", [
                ("p", "完走ログは、ロードは種目ごとのタイム、トレイルは距離・獲得標高・順位で、自己ベストを自動で決めます。更新したときは、金の額縁でお祝いします。同じ大会に何度出ても、前回からどれだけ縮めたかが分かります。"),
            ]),
        ],
        "faq": [],
    },
    {
        "slug": "hatsu-full",
        "name": "初マラソンを走り終えたら、やっておくこと",
        "title": "初マラソンを走り終えたら、やっておくこと｜完走ログ",
        "h1": "初マラソンを走り終えたら<br>やっておくこと",
        "summary": "初マラソンを走り終えたら、完走証とタイムを残す、当日の写真をまとめる、覚えているうちにふりかえりを書く、の3つをやっておくと、2回目のレースにそのまま活かせます。",
        "sections": [
            ("完走証とタイムを残す", [
                ("p", "紙の完走証はその日のうちに写真に撮っておきます。Web で記録証を見る大会なら、確定したあとに PDF かスクリーンショットで残します。最初の記録は、これからの自己ベストを比べる基準になります。"),
            ]),
            ("当日の写真をまとめる", [
                ("p", "スタート前、コースの途中、ゴールのあと。当日の写真は、日常の写真に埋もれる前に、まとめておくとあとで見返しやすくなります。"),
            ]),
            ("覚えているうちに、ふりかえりを書く", [
                ("ul", [
                    "どこできつくなったか（何km あたりか）",
                    "補給は足りたか、何を食べたか",
                    "前半と後半のペースはどうだったか",
                    "次に変えたいこと（シューズ・ウェア・練習）",
                ]),
                ("p", "数日たつと細かいことは忘れてしまいます。走った翌日までに、数行でも書いておくのがおすすめです。"),
            ]),
            ("次のレースを考える", [
                ("p", "同じ大会にもう一度出るか、別の大会に出るか。エントリーの受付が始まる時期は大会によって違い、人気の大会は早く締め切られます。気になる大会の受付の時期をメモしておくと、出遅れません。"),
            ]),
            ("完走ログでは？", [
                ("p", "完走ログは、完走証の写真から大会名・タイム・順位を読み取り、その日に撮った写真も自動で並べます。ふりかえりも書いておけます。次に走るレースを入れておけば、あと何日かを表示し、気になる大会のエントリーの受付開始日と締切日を入れておけば、その前の日にお知らせします。"),
            ]),
        ],
        "faq": [],
    },
    {
        "slug": "todofuken",
        "name": "走った都道府県を数える楽しみ方",
        "title": "走った都道府県を数える楽しみ方｜完走ログ",
        "h1": "走った都道府県を<br>数える楽しみ方",
        "summary": "出たレースの開催地を都道府県ごとに数えると、「次はまだ走ったことのない県へ」という大会選びの楽しみが増えます。日本地図に色を塗っていくと、どこを走ってきたかがひと目で分かります。",
        "sections": [
            ("どうやって数える？", [
                ("p", "大会の開催地（スタートの場所）がある都道府県を1つと数えるのが分かりやすい方法です。県境をまたぐトレイルのレースは、スタートの県で数えるか、通った県をすべて数えるか、自分で決めておきましょう。"),
            ]),
            ("何が楽しい？", [
                ("ul", [
                    "次に出る大会を「まだ走っていない県」から選ぶと、旅の楽しみが増えます",
                    "同じ県でも、ロードとトレイルで景色がまったく違います",
                    "何年もかけて少しずつ塗っていくので、長く続く楽しみになります",
                ]),
            ]),
            ("遠征のレースを楽しむコツは？", [
                ("p", "前日に会場の近くに泊まると、当日の朝があわただしくなりません。レースのあとに温泉や地元のごはんを楽しむのも、遠征ならではです。行き帰りの時間と宿も、記録といっしょに残しておくと、次に同じ大会へ行くときに役立ちます。"),
            ]),
            ("完走ログでは？", [
                ("p", "完走ログは、記録した大会の開催地から、走ったことのある都道府県を日本地図に塗っていきます。何都道府県を走ったかも分かります。"),
            ]),
        ],
        "faq": [],
    },
    {
        "slug": "ai-taikai-erabi",
        "name": "AI に次の大会選びを相談するときの聞き方",
        "title": "ChatGPT などの AI に次の大会選びを相談するときの聞き方｜完走ログ",
        "h1": "AI に次の大会選びを<br>相談するときの聞き方",
        "published": "2026-12-16",
        "summary": "AI に大会選びを相談するときは、これまでのレース（日付・大会名・距離・獲得標高・タイム・順位）と、次の希望（時期・種類・場所・ねらい）をまとめて1回で渡すと、聞き返されずに具体的な候補が返ってきやすくなります。日程・締切・参加資格は、AI の答えをそのまま信じず、大会の公式の案内でたしかめましょう。",
        "sections": [
            ("なぜ「まとめて1回で」渡すといい？", [
                ("p", "AI は、書かれていないことを推測するか、聞き返してきます。走力や好み、すでに決まっている予定が分からないままだと、だれにでも当てはまる有名な大会を挙げがちです。これまでの記録と希望を最初にまとめて渡すと、自分に合った候補が1回で返ってきやすくなります。"),
            ]),
            ("何を書けばいい？", [
                ("ul", [
                    "これまでのレース：新しい順に5〜10件。日付・大会名・都道府県・種類（フル・ハーフ・トレイルなど）・距離・獲得標高・タイム・順位（完走者の数も分かれば）",
                    "これから出る予定の大会：日程がかぶらないようにするため",
                    "希望：時期、距離や種類、場所や移動のしかた、ねらい（自己ベスト・はじめての距離・まだ走っていない県・景色など）",
                    "避けたいこと：苦手な季節や、出られない日など",
                ]),
            ]),
            ("相談文の例", [
                ("ex", EX_G),
                ("note", "（例の大会名と記録は架空です）"),
            ]),
            ("AI の答えで、たしかめることは？", [
                ("p", "開催日・エントリーの期間・定員・参加資格・制限時間や関門は、年によって変わります。名前が変わったり、開催されなくなったりした大会もあります。AI は古い情報やまちがいを答えることがあるので、気になった大会は、必ず大会の公式の案内でたしかめましょう。"),
            ]),
            ("完走ログでは？", [
                ("p", "完走ログは、これまでの完走・これから走る大会・気になる大会・まだ取っていないバッジから、この相談文を自動で作ります。時期・種類・ねらい・場所などの希望も選べます。相談文はコピーして、ふだん使っている AI に貼り付けて使います（アプリの中で AI が答えるわけではありません）。名前・ゼッケン・写真・住所・ヘルスケアの値は、相談文に入れません。"),
            ]),
        ],
        "faq": [
            ("大会の情報は AI に任せていいですか？",
             "候補を出したり比べたりするのは任せて、日程・締切・参加資格は必ず大会の公式の案内でたしかめてください。"),
            ("どの AI でも使えますか？",
             "文章を貼り付けて質問できる AI なら使えます。"),
        ],
    },
    {
        "slug": "ai-time-yosou",
        "name": "AI にレースのタイムを予想してもらうときの聞き方",
        "title": "ChatGPT などの AI にレースのタイムを予想してもらうときの聞き方｜完走ログ",
        "h1": "AI にレースのタイムを<br>予想してもらうときの聞き方",
        "published": "2026-12-16",
        "summary": "AI にタイムを予想してもらうときは、同じ種類のレースの記録と、順位から出した「上位何％」、出る大会の距離・獲得標高、前に同じ大会に出たときの記録をまとめて渡すと、根拠のある予想が返ってきやすくなります。予想は目安なので、関門や制限時間は大会の公式の案内でたしかめましょう。",
        "sections": [
            ("なぜ「上位何％」が役に立つ？", [
                ("p", "トレランは大会ごとにコースの条件が違うので、ちがう大会のタイムをそのまま比べても、速くなったかどうかは分かりません。完走した人の中で何％の位置だったかは、大会をまたいで比べやすい目安です。たとえば 126人中77位なら、上位62％です。出る大会の過去のリザルトで、同じくらいの順位の人のタイムを見ると、自分のタイムの見当がつきます。"),
                ("see", "trail-pb"),
            ]),
            ("何を書けばいい？", [
                ("ul", [
                    "出る大会：大会名・日付・種類・距離・獲得標高・都道府県・大会ページの URL（分かれば）",
                    "同じ種類の完走記録：新しい順に最大10件。日付・大会名・距離・獲得標高・タイム・総合順位と完走者の数・上位何％",
                    "同じ大会に前に出たときの記録：年・タイム・順位（はじめてなら「はじめて」）",
                    "同じ種類の自己ベスト",
                    "途中でやめたレースや、出なかったレースは入れない：完走した記録だけのほうが比べやすくなります",
                ]),
            ]),
            ("マラソンとトレランで、何がちがう？", [
                ("p", "マラソンは距離が決まっているので、同じ種目の記録や、ハーフ・10km の記録から見当をつけやすいレースです。トレランは獲得標高・路面・天気でかかる時間が大きく変わるので、距離だけでなく、獲得標高と上位何％をいっしょに渡すのがおすすめです。"),
            ]),
            ("相談文の例", [
                ("ex", EX_H),
                ("note", "（例の大会名と記録は架空です）"),
            ]),
            ("予想を使うときに気をつけることは？", [
                ("p", "予想は目安です。当日の天気や体調、コースの変更で大きく変わります。関門や制限時間は、大会の公式の案内でたしかめてください。予想は目標タイムとして書いておき、走り終えたら実際のタイムと比べると、次の予想の手がかりになります。"),
            ]),
            ("完走ログでは？", [
                ("p", "完走ログは、これから走る大会の画面の「この大会のタイムを AI に聞く」から、これまでの記録・上位何％・前に出たときの記録・自己ベストを入れた相談文を自動で作ります。その場で直してからコピーし、ふだん使っている AI に貼り付けて使います。返ってきた予想は、目標タイムとして書いておけます。"),
            ]),
        ],
        "faq": [
            ("AI の予想は当たりますか？",
             "目安として使ってください。天気や体調、コースの変更で大きく変わります。"),
            ("完走者の数が分からないときは？",
             "順位だけでも書いておけば手がかりになります。分からない項目は書かなくてかまいません。"),
        ],
    },
]


def store_href(ct: str) -> str:
    return store_links.attr(store_links.appstore("finish", ct))


# 案内ブロックの App Store のバッジ（読みもの。レースレポは race_page で ct と画像のパスを替える）
APP_BADGE = f"""<p class="cta"><a class="badge" href="{store_href(CT_READ)}"><img src="../../assets/badges/app-store-badge-ja.svg" alt="App Store でダウンロード" width="147" height="54"></a></p>"""

# ── レースレポ（2026-12-18）──────────────────────────────────────────
# /finish/race/<slug>/ に書き出す。読みもの（ARTICLES）とは別の一覧にして、
# 読みものの「ほかの記事」や /finish/ の「読みもの」には混ぜない（/finish/ には「レースレポ」の節を別に出す）。
#   - 本文は田口さんの原稿のまま（Claude outputs/race-<slug>/ の .md）
#   - ★タイム・順位・ゼッケン・名前は、本文・表・alt・JSON-LD・画像のどこにも出さない（田口さんの指示）
#   - 完走ログの画面写真・記録証の写真は載せない
#   - 写真は img/ に長辺 1200px の WebP（メタデータなし）。og は 1200x630 の JPEG
#   - 本文のブロックは ARTICLES と同じ ("p", 文) / ("ul", [...]) に、("img", ファイル名, alt, 幅, 高さ) と
#     ("race_see", ほかのレースレポの slug) を足したもの。幅 480px 以下の写真は元の大きさより広げない
#   - "banned" はそのページだけの見張り（RACE_BANNED に足して調べる）。省略してよい
#   - RACES は新しい大会から順に並べる（/finish/ のレースレポの並び順になる）
#   - "related" は最後の「ほかの記事」。読みものの slug でも、レースレポの slug（race/…）でもよい
#   - 実在の大会名・アルトラ（シューズ）の名前は、レースレポでは出してよい（2026-12-18 田口さん決定）
RACE_BANNED = ["3:48", "77位", "126人", "ゼッケン",                       # 熊野古道
               "6:30", "6時間", "194", "731", "54位", "169", "12:40", "3562"]  # 日光（記録が出ていないかの見張り。ページ全体）

RACES = [
    {
        "slug": "race/kumano-2026",
        "name": "熊野古道トレイルランニングレース2026",
        "title": "熊野古道トレイルランニングレース2026 参加レポ｜雨で49.7kmが25.2kmに｜完走ログ",
        "description": "2026年12月6日の熊野古道トレイルランニングレースに出たレポ。雨でロングコースが49.7kmから25.2kmに短縮。七里御浜、地鶏うどんとめはり寿司、エイドの茶がゆ、ゴール後のラーメン、次に出る人への宿・移動のメモ。",
        "h1": "熊野古道トレイルランニングレース2026<br>雨で25.2kmになった日の記録",
        "published": "2026-12-18",
        "modified": "2026-12-18",
        "summary": "2026年12月6日の熊野古道トレイルランニングレース（KUMANO OLD TRAILS 2026）に、ロングコースで出ました。前日の雨予報で、49.7kmのロングコースはミドルと同じ25.2kmに短縮。世界遺産の道と石の浜、地元のごはん、エイドの茶がゆが心に残る大会でした。",
        "facts": [
            ("大会", "熊野古道トレイルランニングレース（KUMANO OLD TRAILS 2026）"),
            ("日付", "2026年12月6日（日）"),
            ("種目", "ロングコース（本来49.7km → 天候不良のためミドルと同じ25.2kmに短縮）"),
            ("スタート", "6:00（短縮後も変わらず）"),
            ("天気", "雨"),
        ],
        "hero": ("cedar-trail.webp", "杉林の中を通る熊野古道の石畳", 900, 1200),
        "og": "og.jpg",
        "sections": [
            ("なぜこの大会に出た？", [
                ("p", "世界遺産の熊野古道を走ってみたかったのと、景色がいいと評判だったからです。"),
            ]),
            ("前の日：熊野市駅のまわり", [
                ("p", "熊野市駅から近い世界遺産の海岸、七里御浜でまず感動しました。砂浜ではなく、見たことのない石だらけの浜です。石はどれもまん丸で、熊野川から流れてきた石が磨かれて丸くなったのだそう。この浜が20kmほど続いていると聞いて驚きました。"),
                ("img", "shichirimihama.webp", "丸い石が敷きつめられた七里御浜の波打ちぎわ", 900, 1200),
                ("p", "ごはんもおいしかったです。地鶏うどん、古代米のおにぎり、ご当地のめはり寿司を食べました。"),
                ("img", "jidori-udon.webp", "地鶏がのったうどん", 900, 1200),
                ("img", "meharizushi.webp", "高菜の葉で包んだめはり寿司と、古代米のおにぎり", 900, 1200),
                ("p", "ただ、前の晩の夕食は、熊野市の飲食店がほとんど予約でいっぱいで入れず、コンビニのごはんに。ここは悔いが残っています。"),
            ]),
            ("コースはどう変わった？", [
                ("p", "前日、会場に「天候不良のため、ロングコースはミドルコースと同じ25.2kmに変更。スタートは6:00のまま」という手書きの案内が出ていました。49.7kmを走るつもりで来ていたので少し残念でしたが、雨の山を考えると納得です。"),
                ("img", "course-change.webp", "ロングコースを25.2kmに変更すると書かれた手書きの案内", 900, 1200),
            ]),
            ("レースはどうだった？", [
                ("p", "まだ暗い6時にスタート。"),
                ("p", "まわりのペースがわりと速く、つられて速めに入りました。途中のゆるくて長い登りは、ほとんど歩かずに走れたのはよかったところです。"),
                ("img", "start.webp", "まだ暗いスタート地点に集まるランナーたち（後ろ姿）", 1200, 900),
                ("img", "mountain-view.webp", "雲がかかった熊野の山並み", 900, 1200),
                ("p", "そのぶん後半はエネルギー切れ。雨に濡れながら、なんとかゴールしました。ゴール前ではたくさん抜かれました（笑）。途中で少しだけコースをロストしたのも反省点です。"),
                ("p", "エイドの茶がゆがおいしくて、冷えた体にしみました。"),
                ("img", "chagayu.webp", "エイドでもらった茶がゆ", 900, 1200),
            ]),
            ("装備と補給で、よかったこと・失敗したこと", [
                ("ul", [
                    "よかった：アルトラのシューズにしたら、いつもよりダメージが少なかった。扁平足なので、つま先の広いものが合うようです",
                    "失敗：前半を速く入りすぎて、後半にエネルギー切れ。次は前半を抑えて、早めに補給する",
                ]),
            ]),
            ("参加賞とゴールのあと", [
                ("p", "参加記念のみかんのつかみ取りが楽しく、みかんもおいしかったです。参加賞の麻のカバンは、荷物がしっかり入って普段も使えます。"),
                ("img", "mikan.webp", "つかみ取り用のみかんが入った箱", 775, 770),
                ("p", "ゴールのあとは、ふるまいのラーメンが待っていました。雨で冷えた体には何よりのごちそうです。ただ、残念ながら温泉には入れませんでした。"),
                ("img", "ramen.webp", "ゴールのあとにふるまわれたラーメン", 900, 1200),
            ]),
            ("次に走る人へ（次の自分へ）", [
                ("ul", [
                    "前の晩の夕食は、早めに予約しておく",
                    "温泉つきの宿に泊まる",
                    "移動はバスより、レンタカーが楽そう",
                    "前半は抑えめに。雨の日は特に、補給を早めに",
                    "次こそ49.7kmのロングコースを走りたい",
                ]),
            ]),
            ("完走証はどう残した？", [
                ("p", "大会の完走証は、完走ログに写真を撮って残しました。大会名・種目・タイム・順位を読み取ってくれるので、雨で短縮になったこの大会も、あとから見返せます。"),
            ]),
        ],
        "related": ["kansosho-seiri", "kirokusho-web", "race/kobo-trail-2026", "race/nikko-2025"],
    },
    {
        "slug": "race/kobo-trail-2026",
        "name": "弘法大師の道トレイルラン2026（Kobo Trail）",
        "title": "弘法大師の道トレイルラン2026（Kobo Trail）D to K 参加レポ｜洞川温泉から高野山へ｜完走ログ",
        "description": "2026年5月17日の Kobo Trail ～弘法大師の道～ D to K に出たレポ。前日の龍泉寺の護摩と水行、洞川温泉の旅館さら徳と鮎・アマゴ、法螺貝のスタート、山伏ランナー、修行のような山道、高野山・金剛峯寺へのゴール。",
        "h1": "弘法大師の道トレイルラン2026<br>空海の修行の道を、洞川温泉から高野山へ",
        "published": "2026-12-18",
        "modified": "2026-12-18",
        "summary": "2026年5月17日の Kobo Trail ～弘法大師の道～ に、D to K コースで出ました。天川村の洞川温泉から高野山・金剛峯寺までの約43kmを、空海が修行で通った道をたどって走ります。前日は龍泉寺の護摩と水行で身を清め、当日は法螺貝の音でスタート。コースはまさに修行でしたが、景色はすばらしく、金剛峯寺に着いたときは感動しました。",
        "facts": [
            ("大会", "Kobo Trail 2026 ～弘法大師の道～"),
            ("日付", "2026年5月17日（日）（前日5月16日に受付・護摩・水行）"),
            ("種目", "D to K（天川村 洞川温泉 → 高野山 金剛峯寺）"),
            ("距離", "約43km"),
            ("獲得標高", "自分の時計で 2,878m"),
            ("天気", "晴れ"),
            ("前泊", "洞川温泉 旅館さら徳"),
        ],
        "hero": ("forest-trail.webp", "新緑の広葉樹と杉林のあいだを登るトレイル", 900, 1200),
        "og": "og.jpg",
        "sections": [
            ("なぜこの大会に出た？", [
                ("p", "空海が修行で通った道を、自分の足で走りたかったからです。Kobo Trail は、吉野山・洞川温泉と高野山を結ぶ「弘法大師の道」を走る大会です。吉野山の金峯山寺から走る K to K と、天川村の洞川温泉から走る D to K があり、今回は D to K に出ました。"),
            ]),
            ("前の日：龍泉寺の護摩と水行", [
                ("p", "D to K の参加者は、前日に洞川の龍泉寺で道中の安全を祈る護摩があり、そのあと水行も体験できます。白い行衣に着替えて水行を受け、身を清めてからレースに臨みました。"),
                ("img", "byakue.webp", "「大峯 龍泉寺」と書かれた水行用の白い行衣", 900, 1200),
                ("img", "ryusenji-pond.webp", "龍泉寺の池と、石柱の立つ水行場", 660, 1024),
            ]),
            ("洞川温泉はどんなところ？", [
                ("p", "洞川温泉は、山あいに古い旅館が並ぶ温泉街で、とても風情があります。"),
                ("img", "dorogawa-river.webp", "新緑の山あいを流れる川と、朱色の欄干の橋", 1200, 941),
                ("img", "dorogawa-inn.webp", "提灯とのれんが下がる洞川温泉の旅館の軒先", 1200, 900),
                ("p", "温泉街を散歩しながら、鮎とアマゴをはしごしました。"),
                ("img", "ayu-stall.webp", "「アマゴ 岩魚」の看板と「鮎の塩焼き」ののぼり、炭火で焼かれる串の魚", 768, 768),
                ("img", "ayu-shioyaki.webp", "舟形の皿にのった鮎の塩焼き", 768, 1024),
                ("img", "amago-shioyaki.webp", "串に刺さった大きなアマゴの塩焼き", 900, 1200),
                ("p", "泊まったのは「旅館さら徳」。宿のごはんもおいしかったです。"),
                ("img", "saratoku-dinner.webp", "旅館さら徳の夕食。お造りと小鍋の膳", 1200, 900),
                ("img", "saratoku-breakfast.webp", "旅館さら徳の朝食。ごはん、卵、川魚の甘露煮など", 1200, 900),
            ]),
            ("レースはどうだった？", [
                ("p", "スタートは法螺貝の音とともに。気持ちが引き締まります。"),
                ("p", "途中では、山伏の姿で走る人もいて、爽やかに抜き去られました！"),
                ("p", "コースはまさに修行で、きつかったです。それでもやはり、景色はすばらしかった。獲得標高は自分の時計で 2,878m。自分としてはがんばりました。"),
                ("img", "ridge-view.webp", "青空の下、尾根から見渡す紀伊山地の山並み", 1200, 900),
                ("p", "体調がよく、最後まで結構走れました。"),
            ]),
            ("高野山に着いたときは？", [
                ("p", "高野山に着き、金剛峯寺へゴールしたときは感動しました。"),
                ("img", "koyasan-daito.webp", "高野山・壇上伽藍の朱色の根本大塔と、ゴール会場のテント", 1024, 768),
                ("p", "エネルギーは、もちろん使いきりました。"),
                ("img", "applewatch-energy.webp", "エネルギーが1まで減った Apple Watch の画面", 330, 253),
            ]),
            ("次に走る人へ（次の自分へ）", [
                ("ul", [
                    "前日の龍泉寺の護摩と水行は、ぜひ。気持ちが整う",
                    "前泊は洞川温泉で。温泉街の散歩と、鮎・アマゴの食べ歩きが楽しい",
                    "コースは修行のようにきつい。そのぶん景色はすばらしい",
                    "この大会は、7回完走すると「先達証」がもらえます。続けて出る楽しみがある",
                    "またぜひ行きたい大会です",
                ]),
            ]),
            ("完走証はどう残した？", [
                ("p", "完走証は、完走ログで写真に撮って残しました。大会名・種目・タイム・順位を読み取ってくれるので、あとから見返せます。"),
            ]),
        ],
        "related": ["kansosho-seiri", "race/kumano-2026", "race/nikko-2025"],
        "banned": ["入賞", "表彰", "18:17", "209", "212", "216", "220", "228", "248"],   # このページだけの見張り
    },
    {
        "slug": "race/nikko-2025",
        "name": "日光国立公園マウンテンランニング大会2025",
        "title": "日光国立公園マウンテンランニング大会2025 参加レポ｜ミドル35km・天空回廊の階段｜完走ログ",
        "description": "2025年11月9日の日光国立公園マウンテンランニング大会（ミドル35km）に、7年ぶりのトレイルレースとして出たレポ。東照宮の表参道スタート、霧降高原・天空回廊の1445段、紅葉の景色。前泊のトレイルイン日光いまいち、洋食かたりな、帰りのやしおの湯と羽生PA。",
        "h1": "日光国立公園マウンテンランニング大会2025<br>7年ぶりのトレイルレースで走った35km",
        "published": "2026-12-18",
        "modified": "2026-12-18",
        "summary": "2025年11月9日の第10回 日光国立公園マウンテンランニング大会に、ミドル35kmで出ました。トレイルレースは7年ぶりくらい。世界遺産「日光の社寺」の表参道をスタートし、霧降高原の天空回廊を登って戻ってくるコースです。天空回廊の階段で足が売り切れましたが、紅葉の景色は最高でした。",
        "facts": [
            ("大会", "第10回 日光国立公園マウンテンランニング大会"),
            ("日付", "2025年11月9日（日）"),
            ("種目", "ミドル 35km"),
            ("スタート・ゴール", "日光東照宮の表参道"),
            ("主な見どころ", "世界遺産「日光の社寺」、霧降高原・キスゲ平の天空回廊（1445段）"),
            ("天気", "くもり"),
            ("東京から", "車で3時間ほど"),
        ],
        "hero": ("start-arch.webp", "紅葉の中、表参道に立つスタートゲートとランナーたち", 768, 1024),
        "og": "og.jpg",
        "sections": [
            ("なぜこの大会に出た？", [
                ("p", "世界遺産「日光の社寺」がコースに入っていて、日光の自然を感じたかったからです。"),
                ("p", "トレイルレースは7年ぶりくらい。久々なので、がんばれば走りきれそうな距離として、ミドルの35kmを選びました（ほかにウルトラ75km、ショート15kmなどがあります）。"),
            ]),
            ("前の日：トレイラーハウスに泊まった", [
                ("p", "前泊は「トレイルイン日光いまいち」。トレイラーハウスに泊まるのは初めてでした。見た目はコンテナのようですが、中は意外と快適です。"),
                ("img", "trailer-house.webp", "夜の駐車場の奥に並ぶトレイルイン日光いまいちのトレイラーハウス", 1024, 768),
                ("img", "trailer-room.webp", "木の壁のトレイラーハウスの室内。大きなベッドとソファ", 1024, 768),
                ("p", "夕ごはんは近くの洋食屋「かたりな」へ。ハンバーグがおいしかったです。"),
                ("img", "katarina-sign.webp", "夜に照らされた洋食屋かたりなの看板", 768, 1024),
                ("img", "hamburg.webp", "かたりなのハンバーグとライス", 1024, 768),
            ]),
            ("スタート前の様子は？", [
                ("p", "朝早く、まだ薄暗いうちに会場の表参道へ。杉並木の参道にテントが並び、参加者がとても多くて驚きました。"),
                ("img", "venue-dawn.webp", "夜明け前、杉並木の参道に並ぶ出店のテントと会場へ向かうランナー", 768, 1024),
            ]),
            ("レースはどうだった？", [
                ("p", "久々のレースなので、無理しないペースで走りました。体調もよく、くもり空の下、紅葉の中を気持ちよく走れていました。"),
                ("img", "river-valley.webp", "紅葉した山の斜面と、谷を流れる川", 768, 950),
                ("img", "bridge-stairs.webp", "紅葉の山へ向かって続く階段を登るランナーたち（後ろ姿）", 768, 1024),
            ]),
            ("天空回廊の階段はきつい？", [
                ("p", "きついです。霧降高原・キスゲ平の天空回廊は、レストハウスから展望台まで全部で1445段。ここで足がやられました。もう手を使わないと登れない！ 手すりを駆使して、なんとか登りきりました。"),
                ("img", "resthouse-stairs.webp", "霧降高原のレストハウスの先に続く、天空回廊の階段", 768, 1024),
                ("img", "boardwalk-stairs.webp", "草原の丘へまっすぐ延びる天空回廊の階段", 768, 1024),
                ("p", "登りきった先の景色は最高でした。"),
                ("img", "bamboo-runner.webp", "笹原の中のトレイルを走るランナーの後ろ姿", 768, 1024),
                ("img", "ridge-trail.webp", "笹におおわれた尾根へ続く土のトレイル", 768, 1024),
            ]),
            ("ゴールのあとは？", [
                ("p", "ゴールしたとき、Apple Watch のエネルギーは「1」。出しきりました。"),
                ("img", "applewatch-energy.webp", "エネルギーが1まで減った Apple Watch の画面", 450, 308),
                ("p", "帰りは日光の温泉「やしおの湯」で汗を流してから、車で帰りました。"),
                ("p", "東北道では、お腹がすきすぎて、都賀西方PAでラーメン、羽生PAでうどんと、両方食べてしまいました（笑）。羽生PAは江戸の町並みを再現した「鬼平江戸処」で、夜の景色もいい雰囲気です。"),
                ("img", "tsuganishikata-ramen.webp", "都賀西方PAで食べたラーメン", 768, 1024),
                ("img", "hanyu-onihei.webp", "夜の羽生PA（鬼平江戸処）に建つ、江戸の町並み風の建物", 1024, 768),
                ("img", "hanyu-udon.webp", "羽生PAで食べたつけ汁うどん", 480, 360),
            ]),
            ("次に走る人へ（次の自分へ）", [
                ("ul", [
                    "東京から車で3時間ほど。前泊すると朝が楽",
                    "天空回廊の1445段は思った以上に足にくる。手すりも使って、ここで足を使いきらない",
                    "久々のレースなら、無理しないペースで景色を楽しむのがおすすめ",
                    "ゴールのあとは、やしおの湯で汗を流して帰るのがよかった",
                    "また行きたい大会です",
                ]),
            ]),
            ("この大会のあとで", [
                ("p", "このレースをきっかけに、またトレイルの大会に出る回数を増やしたいと思いました。翌年12月には熊野古道のレースにも出ています。"),
                ("race_see", "race/kumano-2026"),
            ]),
            ("完走証はどう残した？", [
                ("p", "紙の完走証を、完走ログで写真に撮って残しました。大会名・種目・タイム・順位を読み取ってくれるので、紙をなくしても記録はあとから見返せます。"),
            ]),
        ],
        "related": ["kansosho-seiri", "race/kobo-trail-2026"],
    },
]


READS_START = "<!-- READS:START このブロックは finish/tools/build_pages.py が書き出します。ページ側で手を入れないこと -->"
READS_END = "<!-- READS:END -->"
READS_RE = re.compile(r"<!-- READS:START.*?<!-- READS:END -->", re.S)


def esc(s: str) -> str:
    return html.escape(s, quote=True)


def plain(h1: str) -> str:
    return h1.replace("<br>", " ")


def first_sentence(s: str) -> str:
    """「ほかの記事」の1行の説明 ＝ 要約の最初の1文（原稿の外の文を足さないため）"""
    i = s.find("。")
    return s if i < 0 else s[: i + 1]


def jp_date(d: str) -> str:
    y, m, dd = d.split("-")
    return f"{int(y)}年{int(m)}月{int(dd)}日"


def pub(a: dict) -> str:
    return a.get("published", PUBLISHED)


def url_of(a: dict) -> str:
    return f"{BASE}{a['slug']}/"


def ld(obj: dict) -> str:
    return ('<script type="application/ld+json">\n'
            + json.dumps(obj, ensure_ascii=False, indent=2)
            + "\n</script>")


def jsonld(a: dict) -> list[dict]:
    u = url_of(a)
    org = {"@type": "Organization", "name": "tagc.works", "url": "https://tagc.works/"}
    out = [{
        "@context": "https://schema.org",
        "@type": "Article",
        "headline": plain(a["h1"]),
        "description": a["summary"],
        "inLanguage": "ja",
        "datePublished": pub(a),
        "dateModified": MODIFIED,
        "author": org,
        "publisher": org,
        "mainEntityOfPage": {"@type": "WebPage", "@id": u},
        "image": IMAGE,
    }]
    if a["faq"]:
        out.append({
            "@context": "https://schema.org",
            "@type": "FAQPage",
            "mainEntity": [
                {"@type": "Question", "name": q,
                 "acceptedAnswer": {"@type": "Answer", "text": ans}}
                for q, ans in a["faq"]
            ],
        })
    out.append({
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "tagc.works", "item": "https://tagc.works/"},
            {"@type": "ListItem", "position": 2, "name": "完走ログ", "item": BASE},
            {"@type": "ListItem", "position": 3, "name": a["name"], "item": u},
        ],
    })
    return out


CSS = """  :root {
    --green: #2F5D46;
    --ink: #1E2320;
    --sub: #5F665F;
    --cream: #F5F3EF;
    --gold: #C9A227;
    --line: #E2E1DC;
    --jp: "Zen Kaku Gothic New", "Hiragino Sans", "Hiragino Kaku Gothic ProN", "Noto Sans JP", "Yu Gothic", sans-serif;
    --num: "Inter", "Helvetica Neue", Arial, var(--jp);
  }
  * { box-sizing: border-box; -webkit-tap-highlight-color: transparent; }
  html, body { margin: 0; padding: 0; }
  body {
    background: #fff; color: var(--ink); font-family: var(--jp);
    font-size: 16px; line-height: 1.6; -webkit-text-size-adjust: 100%; overflow-x: hidden;
  }
  #rd h1, #rd h2, #rd h3, #rd p, #rd ul { margin: 0; }
  #rd img { display: block; }
  #rd .in { max-width: 720px; margin: 0 auto; padding: 0 22px; box-sizing: content-box; }

  /* ヘッダー（/finish/ と同じ） */
  #rd .hd { background: var(--green); }
  #rd .hd .in { max-width: 1120px; height: 56px; display: flex; align-items: center; justify-content: space-between; }
  #rd .hd .logo { height: 28px; width: auto; }
  #rd .hd .site { font-family: var(--num); font-size: 13px; font-weight: 600; color: rgba(255,255,255,.75); text-decoration: none; }

  /* パンくず */
  #rd .bc { padding-top: 18px; font-size: 13px; line-height: 1.8; color: var(--sub); }
  #rd .bc a { color: inherit; text-underline-offset: .2em; }
  #rd .bc .sep { margin: 0 6px; }

  /* 見出しと要約 */
  #rd .head { padding: 22px 0 8px; }
  #rd h1 { font-size: 27px; line-height: 1.4; font-weight: 900; }
  #rd .date { margin-top: 12px; font-size: 13px; color: var(--sub); }
  #rd .summary { margin-top: 22px; background: var(--cream); border-radius: 18px; padding: 18px 20px; font-size: 16px; line-height: 1.9; font-weight: 700; }

  /* 本文 */
  #rd .body { padding-bottom: 48px; }
  #rd .body h2 { margin-top: 40px; font-size: 21px; line-height: 1.5; font-weight: 900; padding-bottom: 8px; border-bottom: 2px solid var(--green); }
  #rd .body p { margin-top: 14px; font-size: 16px; line-height: 1.95; }
  #rd .body ul { margin-top: 14px; padding-left: 1.3em; }
  #rd .body li { margin-top: 8px; font-size: 16px; line-height: 1.85; }
  #rd .body li::marker { color: var(--green); }
  #rd .body .note { margin-top: 8px; font-size: 13px; line-height: 1.7; color: var(--sub); }
  #rd .body .see { font-size: 15px; }
  #rd .body .see a { color: var(--green); font-weight: 700; text-underline-offset: .2em; }

  /* 相談文の例（コピーできる枠） */
  #rd .ex { margin-top: 16px; background: #fff; border: 1px solid var(--line); border-radius: 14px; padding: 12px 16px 16px; }
  #rd .ex .copy {
    display: block; margin: 0 0 4px auto; background: #fff; color: var(--green); border: 1px solid var(--green);
    border-radius: 16px; padding: 4px 14px; font: inherit; font-size: 13px; font-weight: 700; line-height: 1.6; cursor: pointer;
  }
  #rd .ex .copy[hidden] { display: none; }
  #rd .ex pre { margin: 0; font-family: inherit; font-size: 14px; line-height: 1.85; white-space: pre-wrap; overflow-wrap: anywhere; }

  /* よくある質問（/finish/ と同じ作り） */
  #rd .faq h2 { margin-bottom: 18px; }
  #rd .faq .qa { border-top: 1px solid var(--line); padding: 18px 0; }
  #rd .faq .qa:last-child { border-bottom: 1px solid var(--line); }
  #rd .faq h3 { font-size: 16px; font-weight: 900; line-height: 1.6; display: flex; gap: 10px; }
  #rd .faq .q { font-family: var(--num); color: var(--green); }
  #rd .faq .qa p { margin-top: 8px; padding-left: 22px; font-size: 15px; line-height: 1.8; color: var(--sub); }

  /* 完走ログの案内（/finish/ の「もう一度」と同じ作り） */
  #rd .app { background: var(--green); padding: 48px 0; text-align: center; color: #fff; }
  #rd .appicon { width: 72px; height: 72px; border-radius: 22%; box-shadow: 0 8px 20px rgba(0,0,0,.2); margin: 0 auto; }
  #rd .app .name { margin-top: 16px; font-size: 20px; font-weight: 900; line-height: 1.6; }
  #rd .app .one { margin-top: 8px; font-size: 15px; line-height: 1.8; color: rgba(255,255,255,.9); }
  #rd .app .more {
    display: inline-block; margin-top: 22px; background: #fff; color: var(--green);
    border-radius: 22px; padding: 10px 26px; font-size: 15px; font-weight: 900; text-decoration: none;
  }
  #rd .app .more:hover, #rd .app .more:focus-visible { text-decoration: underline; text-underline-offset: .2em; }
  #rd .cta { margin-top: 22px; }
  #rd .badge { display: inline-block; line-height: 0; }
  #rd .badge img { height: 48px; width: auto; }

  /* ほかの記事 */
  #rd .rel { background: var(--cream); padding: 44px 0 48px; }
  #rd .rel h2 { font-size: 21px; font-weight: 900; line-height: 1.6; margin-bottom: 16px; }
  #rd .rel ul { list-style: none; padding: 0; display: flex; flex-direction: column; gap: 10px; }
  #rd .rel a { display: block; background: #fff; border-radius: 18px; padding: 16px 18px; color: inherit; text-decoration: none; box-shadow: 0 2px 8px rgba(0,0,0,.05); }
  #rd .rel b { display: block; font-size: 16px; line-height: 1.6; font-weight: 900; color: var(--green); }
  #rd .rel span { display: block; margin-top: 4px; font-size: 14px; line-height: 1.7; color: var(--sub); }
  #rd .rel a:hover b, #rd .rel a:focus-visible b { text-decoration: underline; text-underline-offset: .2em; }

  /* いちばん下の黒い帯（/finish/ と同じ） */
  #rd .policy { background: var(--ink); padding: 26px 22px; text-align: center; font-size: 13px; line-height: 1.6; color: rgba(255,255,255,.7); }
  #rd .policy a { color: inherit; margin: 0 10px; text-decoration: none; }
  #rd .policy a:hover, #rd .policy a:focus-visible { text-decoration: underline; text-underline-offset: .25em; }
  /* ★ページ独自の帯があるので、共通フッターの上の 44px を消す（CLAUDE.md の決まり） */
  body .tagc-footer { margin-top: 0; }

  @media (min-width: 768px) {
    #rd .in { padding: 0 40px; }
    #rd .hd .in { height: 64px; }
    #rd .hd .logo { height: 30px; }
    #rd .bc { padding-top: 24px; }
    #rd .head { padding-top: 30px; }
    #rd h1 { font-size: 36px; }
    #rd .body h2 { margin-top: 52px; font-size: 24px; }
    #rd .app { padding: 64px 0; }
    #rd .app .name { font-size: 24px; }
    #rd .badge img { height: 54px; }
    #rd .rel { padding: 56px 0 64px; }
    #rd .rel h2 { font-size: 24px; }
    #rd .policy { padding: 26px 80px; }
  }"""


# 相談文の例の「コピー」ボタン。押したら2秒だけ「コピーしました」
COPY_JS = """<script>
(function () {
  if (!navigator.clipboard || !navigator.clipboard.writeText) return;
  document.querySelectorAll("#rd .ex").forEach(function (box) {
    var b = box.querySelector(".copy"), t = box.querySelector("pre"), timer;
    b.hidden = false;
    b.addEventListener("click", function () {
      navigator.clipboard.writeText(t.textContent).then(function () {
        b.textContent = "コピーしました";
        clearTimeout(timer);
        timer = setTimeout(function () { b.textContent = "コピー"; }, 2000);
      });
    });
  });
})();
</script>"""


def blocks_html(blocks) -> str:
    out = []
    for kind, *rest in blocks:
        v = rest[0] if len(rest) == 1 else tuple(rest)
        if kind == "p":
            out.append(f"    <p>{esc(v)}</p>")
        elif kind == "ex":
            # JS が使えるとき（navigator.clipboard があるとき）だけ、ボタンの hidden を外す
            out.append('    <div class="ex">\n      <button type="button" class="copy" hidden aria-live="polite">コピー</button>\n'
                       f'      <pre>{esc(v)}</pre>\n    </div>')
        elif kind == "img":
            fn, alt, w, h = v
            out.append(img_html(fn, alt, w, h, lazy=True))
        elif kind == "note":
            out.append(f'    <p class="note">{esc(v)}</p>')
        elif kind == "race_see":
            o = next(x for x in RACES if x["slug"] == v)
            out.append(f'    <p class="see">関連：<a href="../{v.split("/", 1)[1]}/">{esc(o["name"])} 参加レポ</a></p>')
        elif kind == "see":
            o = next(x for x in ARTICLES if x["slug"] == v)
            out.append(f'    <p class="see">関連：<a href="../{v}/">{esc(o["name"])}</a></p>')
        else:
            out.append("    <ul>\n" + "\n".join(f"      <li>{esc(x)}</li>" for x in v) + "\n    </ul>")
    return "\n".join(out)


def page(a: dict) -> str:
    u = url_of(a)
    secs = "\n".join(f"    <h2>{esc(h)}</h2>\n{blocks_html(b)}" for h, b in a["sections"])
    faq = ""
    if a["faq"]:
        qas = "\n".join(
            f'    <div class="qa">\n      <h3><span class="q">Q</span>{esc(q)}</h3>\n      <p>{esc(ans)}</p>\n    </div>'
            for q, ans in a["faq"])
        faq = f'\n  <section class="faq">\n    <h2>よくある質問</h2>\n{qas}\n  </section>'
    others = "\n".join(
        f'      <li><a href="../{o["slug"]}/"><b>{esc(o["name"])}</b><span>{esc(first_sentence(o["summary"]))}</span></a></li>'
        for o in ARTICLES if o is not a)
    lds = "\n".join(ld(x) for x in jsonld(a))
    footer = FOOTER_HTML.read_text(encoding="utf-8").strip()
    copy_js = COPY_JS
    return f"""<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="color-scheme" content="light">
<!-- ★finish/tools/build_pages.py の生成物。手で直さない（本文は ARTICLES を直して流し直す） -->
<title>{esc(a["title"])}</title>
<meta name="description" content="{esc(a["summary"])}">
<link rel="canonical" href="{u}">
<link rel="icon" href="../lp/icon.png">
<link rel="apple-touch-icon" href="../lp/icon-512.png">
<meta property="og:title" content="{esc(a["title"])}">
<meta property="og:description" content="{esc(a["summary"])}">
<meta property="og:url" content="{u}">
<meta property="og:type" content="article">
<meta property="og:image" content="{IMAGE}">
<meta name="twitter:card" content="summary">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Zen+Kaku+Gothic+New:wght@400;500;700;900&amp;family=Inter:wght@500;600;700;800&amp;display=swap" media="print" onload="this.media='all'">
<noscript><link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Zen+Kaku+Gothic+New:wght@400;500;700;900&amp;family=Inter:wght@500;600;700;800&amp;display=swap"></noscript>
<style>
{CSS}
</style>
{lds}
</head>
<body>
<div id="rd">

  <header class="hd"><div class="in">
    <a href="../"><img class="logo" src="../lp/logo-reverse.svg" alt="完走ログ" width="172" height="30"></a>
    <a class="site" href="https://tagc.works/">tagc.works</a>
  </div></header>

  <main>
  <div class="in">
  <nav class="bc" aria-label="パンくずリスト"><a href="../../">tagc.works</a><span class="sep" aria-hidden="true">›</span><a href="../">完走ログ</a><span class="sep" aria-hidden="true">›</span><span aria-current="page">{esc(a["name"])}</span></nav>

  <article>
  <div class="head">
    <h1>{a["h1"]}</h1>
    <p class="date">書いた日：<time datetime="{pub(a)}">{jp_date(pub(a))}</time></p>
    <p class="summary">{esc(a["summary"])}</p>
  </div>

  <div class="body">
{secs}
{faq}
  </div>
  </article>
  </div>

  <section class="app"><div class="in">
    <img class="appicon" src="../lp/icon.png" srcset="../lp/icon.png 256w, ../lp/icon-512.png 512w" sizes="72px" alt="完走ログのアイコン" width="72" height="72" loading="lazy">
    <p class="name">完走ログ</p>
    <p class="one">{esc(ONE_LINER)}</p>
    <a class="more" href="../">くわしく見る</a>
    {APP_BADGE}
  </div></section>

  <section class="rel"><div class="in">
    <h2>ほかの記事</h2>
    <ul>
{others}
    </ul>
  </div></section>
  </main>

  <div class="policy">
    <a href="../privacy.html">プライバシーポリシー</a><a href="../terms.html">利用規約</a>
  </div>

</div>

{copy_js if any(k == "ex" for _, b in a["sections"] for k, _ in b) else ""}
{footer}
</body>
</html>
"""


def img_html(fn: str, alt: str, w: int, h: int, lazy: bool) -> str:
    cls = "ph small" if w <= 480 else ("ph tall" if h > w else "ph")
    load = ' loading="lazy" decoding="async"' if lazy else ' fetchpriority="high"'
    return f'    <figure class="{cls}"><img src="./img/{fn}" alt="{esc(alt)}" width="{w}" height="{h}"{load}></figure>'


RACE_CSS = """
  /* レースレポ：表と写真 */
  #rd .facts { width: 100%; margin-top: 22px; border-collapse: collapse; font-size: 15px; line-height: 1.75; }
  #rd .facts th, #rd .facts td { border-top: 1px solid var(--line); padding: 10px 0; text-align: left; vertical-align: top; }
  #rd .facts tr:last-child th, #rd .facts tr:last-child td { border-bottom: 1px solid var(--line); }
  #rd .facts th { width: 5.5em; padding-right: 12px; font-weight: 700; color: var(--green); white-space: nowrap; }
  #rd .ph { margin: 22px 0 0; }
  #rd .ph img { width: 100%; height: auto; border-radius: 14px; background: var(--cream); }
  #rd .ph.tall img { max-width: 480px; margin: 0 auto; }
  #rd .ph.small img { width: auto; max-width: 100%; margin: 0 auto; }
  #rd .hero-ph { margin-top: 26px; }"""


def race_url(r: dict) -> str:
    return f"{BASE}{r['slug']}/"


def race_jsonld(r: dict) -> list[dict]:
    u = race_url(r)
    org = {"@type": "Organization", "name": "tagc.works", "url": "https://tagc.works/"}
    return [{
        "@context": "https://schema.org",
        "@type": "Article",
        "headline": r["title"],
        "description": r["description"],
        "inLanguage": "ja",
        "datePublished": r["published"],
        "dateModified": r["modified"],
        "author": org,
        "publisher": org,
        "mainEntityOfPage": {"@type": "WebPage", "@id": u},
        "image": f"{u}img/{r['og']}",
    }, {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "tagc.works", "item": "https://tagc.works/"},
            {"@type": "ListItem", "position": 2, "name": "完走ログ", "item": BASE},
            {"@type": "ListItem", "position": 3, "name": "レースレポ", "item": BASE + "#race-report"},
            {"@type": "ListItem", "position": 4, "name": r["name"], "item": u},
        ],
    }]


def race_page(r: dict) -> str:
    """読みもののページ（page）と同じ作り。深さが1つ深いので、相対パスは ../../ から"""
    u = race_url(r)
    P = "../../"
    secs = "\n".join(f"    <h2>{esc(h)}</h2>\n{blocks_html(b)}" for h, b in r["sections"])
    facts = "\n".join(f"      <tr><th>{esc(k)}</th><td>{esc(v)}</td></tr>" for k, v in r["facts"])
    fn, alt, w, h = r["hero"]
    hero = img_html(fn, alt, w, h, lazy=False).replace('class="ph', 'class="ph hero-ph', 1)
    by_slug = {a["slug"]: a for a in ARTICLES + RACES}
    rel = "\n".join(
        f'      <li><a href="{P}{s}/"><b>{esc(by_slug[s]["name"])}</b><span>{esc(first_sentence(by_slug[s]["summary"]))}</span></a></li>'
        for s in r["related"])
    lds = "\n".join(ld(x) for x in race_jsonld(r))
    footer = FOOTER_HTML.read_text(encoding="utf-8").strip()
    badge = (APP_BADGE.replace('src="../../assets/', f'src="{P}../assets/')
             .replace(store_href(CT_READ), store_href(CT_RACE)))
    og = f"{u}img/{r['og']}"
    return f"""<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="color-scheme" content="light">
<!-- ★finish/tools/build_pages.py の生成物。手で直さない（本文は RACES を直して流し直す） -->
<title>{esc(r["title"])}</title>
<meta name="description" content="{esc(r["description"])}">
<link rel="canonical" href="{u}">
<link rel="icon" href="{P}lp/icon.png">
<link rel="apple-touch-icon" href="{P}lp/icon-512.png">
<meta property="og:title" content="{esc(r["title"])}">
<meta property="og:description" content="{esc(r["description"])}">
<meta property="og:url" content="{u}">
<meta property="og:type" content="article">
<meta property="og:image" content="{og}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Zen+Kaku+Gothic+New:wght@400;500;700;900&amp;family=Inter:wght@500;600;700;800&amp;display=swap" media="print" onload="this.media='all'">
<noscript><link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Zen+Kaku+Gothic+New:wght@400;500;700;900&amp;family=Inter:wght@500;600;700;800&amp;display=swap"></noscript>
<style>
{CSS}
{RACE_CSS}
</style>
{lds}
</head>
<body>
<div id="rd">

  <header class="hd"><div class="in">
    <a href="{P}"><img class="logo" src="{P}lp/logo-reverse.svg" alt="完走ログ" width="172" height="30"></a>
    <a class="site" href="https://tagc.works/">tagc.works</a>
  </div></header>

  <main>
  <div class="in">
  <nav class="bc" aria-label="パンくずリスト"><a href="{P}../">tagc.works</a><span class="sep" aria-hidden="true">›</span><a href="{P}">完走ログ</a><span class="sep" aria-hidden="true">›</span><a href="{P}#race-report">レースレポ</a><span class="sep" aria-hidden="true">›</span><span aria-current="page">{esc(r["name"])}</span></nav>

  <article>
  <div class="head">
    <h1>{r["h1"]}</h1>
    <p class="date">書いた日：<time datetime="{r["published"]}">{jp_date(r["published"])}</time></p>
    <p class="summary">{esc(r["summary"])}</p>
    <table class="facts">
{facts}
    </table>
{hero}
  </div>

  <div class="body">
{secs}
  </div>
  </article>
  </div>

  <section class="app"><div class="in">
    <img class="appicon" src="{P}lp/icon.png" srcset="{P}lp/icon.png 256w, {P}lp/icon-512.png 512w" sizes="72px" alt="完走ログのアイコン" width="72" height="72" loading="lazy">
    <p class="name">完走ログ</p>
    <p class="one">{esc(ONE_LINER)}</p>
    <a class="more" href="{P}">くわしく見る</a>
    {badge}
  </div></section>

  <section class="rel"><div class="in">
    <h2>ほかの記事</h2>
    <ul>
{rel}
    </ul>
  </div></section>
  </main>

  <div class="policy">
    <a href="{P}privacy.html">プライバシーポリシー</a><a href="{P}terms.html">利用規約</a>
  </div>

</div>

{footer}
</body>
</html>
"""


def reads_block() -> str:
    items = "\n".join(
        f'    <div class="qa">\n      <h3><a href="./{a["slug"]}/">{esc(a["name"])}</a></h3>\n      <p>{esc(first_sentence(a["summary"]))}</p>\n    </div>'
        for a in ARTICLES)
    races = "\n".join(
        f'    <div class="qa">\n      <h3><a href="./{r["slug"]}/">{esc(r["name"])}</a></h3>\n      <p>{esc(first_sentence(r["summary"]))}</p>\n    </div>'
        for r in RACES)
    race_sec = f"""
  <section class="faq reads" id="race-report"><div class="in">
    <h2>レースレポ</h2>
{races}
  </div></section>""" if RACES else ""
    return f"""{READS_START}
  <section class="faq reads"><div class="in">
    <h2>読みもの</h2>
{items}
  </div></section>{race_sec}
  {READS_END}"""


def update_lp(text: str) -> str:
    if not READS_RE.search(text):
        raise SystemExit("finish/index.html に <!-- READS:START --> 〜 <!-- READS:END --> がありません")
    text = READS_RE.sub(lambda m: reads_block(), text, count=1)
    # バッジ2つのリンクと Smart App Banner
    text, n = re.subn(r'(<a class="badge" href=")[^"]*(")', lambda m: m[1] + store_href(CT_LP) + m[2], text)
    if n != 2:
        raise SystemExit(f"finish/index.html のバッジが2つではありません（{n}）")
    text, n = re.subn(r'<meta name="apple-itunes-app"[^>]*>', lambda m: store_links.banner("finish", CT_BANNER), text)
    if n != 1:
        raise SystemExit(f"finish/index.html の Smart App Banner が1つではありません（{n}）")
    return text


def update_sitemap(text: str) -> str:
    lines = text.split("\n")
    slugs = {a["slug"] for a in ARTICLES} | {r["slug"] for r in RACES}
    sub = re.compile(r"<loc>https://tagc\.works/finish/((?:race/)?[a-z0-9-]+)/</loc>")
    lp_mod = max([LP_MODIFIED, MODIFIED] + [r["modified"] for r in RACES])   # /finish/ は読みものとレースレポの一覧も載るので、いちばん新しい日
    kept = [l for l in lines if not (sub.search(l) and sub.search(l).group(1) in slugs)]
    top = "<loc>https://tagc.works/finish/</loc>"
    for i, l in enumerate(kept):
        if top in l:
            kept[i] = re.sub(r"<lastmod>[^<]*</lastmod>", f"<lastmod>{lp_mod}</lastmod>", l)
    anchor = next(i for i, l in enumerate(kept) if "<loc>https://tagc.works/finish/terms.html</loc>" in l)
    add = [f"<url><loc>{url_of(a)}</loc><lastmod>{MODIFIED}</lastmod><changefreq>monthly</changefreq></url>"
           for a in ARTICLES]
    add += [f"<url><loc>{race_url(r)}</loc><lastmod>{r['modified']}</lastmod><changefreq>monthly</changefreq></url>"
            for r in RACES]
    return "\n".join(kept[:anchor + 1] + add + kept[anchor + 1:])


def check_words(name: str, text: str) -> None:
    hits = [w for w in BANNED + BANNED_PHRASES if w in text]
    if hits:
        raise SystemExit(f"{name} に書かない言葉があります: {hits}")


def main() -> None:
    check = "--check" in sys.argv[1:]
    changed: list[str] = []

    def save(p: Path, text: str) -> None:
        old = p.read_text(encoding="utf-8") if p.exists() else None
        if old == text:
            return
        changed.append(p.relative_to(SITE).as_posix())
        if not check:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text, encoding="utf-8")

    for a in ARTICLES:
        t = page(a)
        check_words(a["slug"], t)
        for x in jsonld(a):
            json.loads(json.dumps(x))
        save(FIN / a["slug"] / "index.html", t)

    for r in RACES:
        t = race_page(r)
        check_words(r["slug"], t)
        hits = [w for w in RACE_BANNED + r.get("banned", []) if w in t]
        if hits:
            raise SystemExit(f"{r['slug']} に記録の数字・語があります: {hits}")
        for x in race_jsonld(r):
            json.loads(json.dumps(x))
        for _, b in r["sections"]:
            for kind, *rest in b:
                if kind == "img" and not (FIN / r["slug"] / "img" / rest[0]).exists():
                    raise SystemExit(f"{r['slug']}: 写真がありません img/{rest[0]}")
        save(FIN / r["slug"] / "index.html", t)

    lp = FIN / "index.html"
    lp_text = update_lp(lp.read_text(encoding="utf-8"))
    save(lp, lp_text)

    sm = SITE / "sitemap.xml"
    save(sm, update_sitemap(sm.read_text(encoding="utf-8")))

    if changed:
        print(("差分あり（--check）:" if check else "書き出し:"), *changed, sep="\n  ")
        if check:
            sys.exit(1)
    else:
        print("すべて最新")


if __name__ == "__main__":
    main()
