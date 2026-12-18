#!/usr/bin/env python3
"""
ストアへのリンクと Smart App Banner を、1か所で作る（標準ライブラリだけ）。

  使う側：hannya/tools/build_pages.py ・ gomi/tools/build_pages.py ・ tools/build_store_links.py

- PT は App Store Connect のプロバイダートークン（「アプリ分析」の「キャンペーン」で見える数字）。
  4アプリ共通で、公開してよい数字。変えたら、上の3つを流し直すと全ページにそろう（空にすると、印の無い素の URL に戻る）
- ct（キャンペーン名）は、初回 DL が5件たまらないと App Store Connect に出ない。細かく分けない。
  一覧は tag-work.github.io/CLAUDE.md の「ストアのリンク」にある
- Google Play には PT が無いので、referrer（utm_*）をいつも付ける
- 返す URL は生のまま（& のまま）。HTML の属性に入れるときは attr() を通す
"""
from urllib.parse import quote

PT = "128899807"   # App Store Connect のプロバイダートークン（4アプリ共通。公開してよい数字）

APPS = {
    "hannya":    "6775722614",
    "kaimono":   "6840890017",
    "mochimono": "6842999310",
    "gomi":      "6844425080",
}
PLAY_ID = "work.tagc.hannya"   # Google Play にあるのは毎日般若心経だけ


def appstore(app: str, ct: str) -> str:
    url = f"https://apps.apple.com/app/id{APPS[app]}"
    return f"{url}?pt={PT}&ct={ct}&mt=8" if PT else url


def play(ct: str) -> str:
    ref = quote(f"utm_source=tagc.works&utm_medium=web&utm_campaign={ct}", safe="")
    return f"https://play.google.com/store/apps/details?id={PLAY_ID}&referrer={ref}"


def attr(url: str) -> str:
    """HTML の属性に入れる形（& → &amp;）"""
    return url.replace("&", "&amp;")


def banner(app: str, ct: str) -> str:
    content = f"app-id={APPS[app]}"
    if PT:
        content += f", affiliate-data=pt={PT}&ct={ct}&mt=8"
    return f'<meta name="apple-itunes-app" content="{attr(content)}">'
