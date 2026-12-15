#!/usr/bin/env python3
"""
完走ログ（/finish/）の読みものページを生成する

  python3 tag-work.github.io/finish/tools/build_pages.py           # 書き出す
  python3 tag-work.github.io/finish/tools/build_pages.py --check   # 書き換えずに差分の有無だけ見る

生成するもの:
  finish/<slug>/index.html           読みもの（ARTICLES の数だけ）
  finish/index.html の READS ブロック  「読みもの」の一覧（<!-- READS:START --> 〜 <!-- READS:END -->）
  sitemap.xml の /finish/<slug>/ の行  と /finish/ の行の <lastmod>

守ること:
  - 生成されたページを手で直さない。本文・タイトル・日付はこのファイルの ARTICLES だけを直す
  - 本文は田口さんの原稿のまま（2026-12-15）。言い回しを変えるときは田口さんに確かめる
  - 「無料」「広告なし」「値段」「Android」・他社の名前・実在の大会名は書かない（--check でも止まる）
  - 共通フッターは tools/footer.html をそのまま入れる（build_footer.py が入れるものと同じ文字）。
    footer.html を直したら、このスクリプトも流し直す
  - App Store に出たら、案内ブロックのバッジのコメントを外す（APP_BADGE。/finish/index.html と同じとき）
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
BASE = "https://tagc.works/finish/"
IMAGE = BASE + "lp/icon-512.png"

PUBLISHED = "2026-12-15"
MODIFIED = "2026-12-15"     # 本文を直したら上げる（sitemap の <lastmod> もこれになる）

BANNED = ["無料", "広告なし", "値段", "Android"]

ONE_LINER = "完走証を撮るだけで、大会記録に。トレランもマラソンも。"

# 本文のブロック: ("p", 文) / ("ul", [項目, ...])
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
]

# App Store に出たら、コメントを外す（/finish/index.html のバッジと同じとき）
APP_BADGE = """<!-- ★App Store に出たら、コメントを外す（/finish/index.html と同じとき。build_pages.py の APP_BADGE を直して流し直す）
    <p class="cta"><a class="badge" href="https://apps.apple.com/app/id6845357354"><img src="../../assets/badges/app-store-badge-ja.svg" alt="App Store でダウンロード" width="147" height="54"></a></p>
    -->"""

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
        "datePublished": PUBLISHED,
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


def blocks_html(blocks) -> str:
    out = []
    for kind, v in blocks:
        if kind == "p":
            out.append(f"    <p>{esc(v)}</p>")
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
    <p class="date">書いた日：<time datetime="{PUBLISHED}">{jp_date(PUBLISHED)}</time></p>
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

{footer}
</body>
</html>
"""


def reads_block() -> str:
    items = "\n".join(
        f'    <div class="qa">\n      <h3><a href="./{a["slug"]}/">{esc(a["name"])}</a></h3>\n      <p>{esc(first_sentence(a["summary"]))}</p>\n    </div>'
        for a in ARTICLES)
    return f"""{READS_START}
  <section class="faq reads"><div class="in">
    <h2>読みもの</h2>
{items}
  </div></section>
  {READS_END}"""


def update_lp(text: str) -> str:
    if not READS_RE.search(text):
        raise SystemExit("finish/index.html に <!-- READS:START --> 〜 <!-- READS:END --> がありません")
    return READS_RE.sub(lambda m: reads_block(), text, count=1)


def update_sitemap(text: str) -> str:
    lines = text.split("\n")
    slugs = {a["slug"] for a in ARTICLES}
    sub = re.compile(r"<loc>https://tagc\.works/finish/([a-z0-9-]+)/</loc>")
    kept = [l for l in lines if not (sub.search(l) and sub.search(l).group(1) in slugs)]
    top = "<loc>https://tagc.works/finish/</loc>"
    for i, l in enumerate(kept):
        if top in l:
            kept[i] = re.sub(r"<lastmod>[^<]*</lastmod>", f"<lastmod>{MODIFIED}</lastmod>", l)
    anchor = next(i for i, l in enumerate(kept) if "<loc>https://tagc.works/finish/terms.html</loc>" in l)
    add = [f"<url><loc>{url_of(a)}</loc><lastmod>{MODIFIED}</lastmod><changefreq>monthly</changefreq></url>"
           for a in ARTICLES]
    return "\n".join(kept[:anchor + 1] + add + kept[anchor + 1:])


def check_words(name: str, text: str) -> None:
    hits = [w for w in BANNED if w in text]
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
