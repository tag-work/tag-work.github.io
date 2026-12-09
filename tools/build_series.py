#!/usr/bin/env python3
"""
超シンプルシリーズの帯（各LPの下・共通フッターのすぐ上）の差し込み

  tag-work.github.io/tools/series.json      ← アプリの一覧。直すのはここだけ
  tag-work.github.io/tools/build_series.py

使い方（どこから実行してもよい）:

  python3 tag-work.github.io/tools/build_series.py            # 差し込む
  python3 tag-work.github.io/tools/build_series.py --check    # 書き換えずに差分の有無だけ見る

仕組み:

  各ページの <!-- SERIES:START --> 〜 <!-- SERIES:END --> を丸ごと置き換える（冪等）。
  マーカーがまだ無いページには、初回だけ <!-- FOOTER:START の直前に設置する。

  - 並べるのは released: true のアプリのうち、そのページ自身以外
  - 0件のときはアプリの行を出さず、ひとこととシリーズへのリンクだけ
  - アプリを公開したら series.json の released を true にして流し直すだけ
  - パスは series.json ではサイト直下からの相対で書き、ページごとに ../ の形へ直す
  - ブラウザ版のリスト表示（html.is-list）では出さない。帯の <style> の中で隠す
  - simple/ には入れない（そのページ自体がシリーズの紹介なので）
"""

import html
import json
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SITE = HERE.parent                       # tag-work.github.io
SERIES = HERE / "series.json"

START = "<!-- SERIES:START"
END = "<!-- SERIES:END -->"
ANCHOR = "<!-- FOOTER:START"

# (サイト直下からのパス, そのページのアプリ id)
TARGETS = [
    ("kaimono/index.html",   "kaimono"),
    ("mochimono/index.html", "mochimono"),
    ("gomi/index.html",      "gomi"),
]

BLOCK_RE = re.compile(re.escape(START) + r".*?" + re.escape(END), re.S)

STYLE = """<style>
/* ページ側の .name / .link / .row などに巻き込まれないよう、クラスは ts- で始める */
html.is-list .tagc-series{display:none}
.tagc-series{margin:40px 0 0;border-top:1px solid #E6E2DA;color:#2F2E2C;line-height:1.7;text-align:center}
.tagc-series .ts-in{max-width:560px;margin:0 auto;padding:32px 20px 4px}
.tagc-series .ts-brand{display:inline-flex;align-items:center;gap:8px;margin:0;font-size:13px;font-weight:700}
.tagc-series .ts-mark{display:inline-flex;align-items:center;justify-content:center;width:20px;height:20px;border-radius:6px;background:#4A5A6A;color:#fff;font-size:12px}
.tagc-series .ts-lead{margin:10px 0 0;font-size:15px;color:#6B6862}
.tagc-series .ts-apps{list-style:none;margin:20px 0 0;padding:0;text-align:left}
.tagc-series .ts-apps li{margin:0;border-top:1px solid #E6E2DA}
.tagc-series .ts-apps li:last-child{border-bottom:1px solid #E6E2DA}
.tagc-series .ts-app{display:flex;align-items:center;gap:14px;padding:12px 0;color:inherit;text-decoration:none}
.tagc-series .ts-app img{flex:none;width:48px;height:48px;border-radius:11px;margin:0}
.tagc-series .ts-name{display:block;font-size:15px;font-weight:700}
.tagc-series .ts-catch{display:block;font-size:13px;color:#6B6862}
.tagc-series .ts-more{display:inline-block;margin:18px 0 0;font-size:14px;font-weight:700;color:#4A5A6A;text-underline-offset:.25em}
</style>"""


def rel(page: str, target: str) -> str:
    """page（サイト直下からのパス）から target への相対パス。"""
    r = os.path.relpath(target, os.path.dirname(page) or ".")
    if target.endswith("/") and not r.endswith("/"):
        r += "/"
    return r if r.startswith(".") else "./" + r


def render(page: str, self_id: str, apps: list[dict]) -> str:
    e = html.escape
    lines = [
        f"{START} このブロックは tools/build_series.py が tools/series.json から差し込みます。ページ側で手を入れないこと -->",
        '<aside class="tagc-series" aria-label="超シンプルシリーズ">',
        STYLE,
        '<div class="ts-in">',
        '<p class="ts-brand"><span class="ts-mark">超</span>超シンプルシリーズ</p>',
        '<p class="ts-lead">よく使うアプリから、いらないものを引きました。</p>',
    ]
    shown = [a for a in apps if a["released"] and a["id"] != self_id]
    if shown:
        lines.append('<ul class="ts-apps">')
        for a in shown:
            lines.append(
                f'<li><a class="ts-app" href="{e(rel(page, a["lp"]))}">'
                f'<img src="{e(rel(page, a["icon"]))}" alt="" width="48" height="48">'
                f'<span><span class="ts-name">{e(a["name"])}</span>'
                f'<span class="ts-catch">{e(a["catch"])}</span></span></a></li>'
            )
        lines.append("</ul>")
    lines += [
        f'<a class="ts-more" href="{e(rel(page, "simple/"))}">シリーズのアプリを見る →</a>',
        "</div>",
        "</aside>",
        END,
    ]
    return "\n".join(lines)


def load() -> list[dict]:
    apps = json.loads(SERIES.read_text(encoding="utf-8"))
    ids = set()
    for a in apps:
        for k in ("id", "name", "catch", "icon", "lp", "released"):
            if k not in a:
                raise SystemExit(f"series.json: {a.get('id', '?')} に {k} が無い")
        if a["id"] in ids:
            raise SystemExit(f"series.json: id {a['id']} が重複")
        ids.add(a["id"])
        if a["released"]:
            # 公開したアプリは、アイコンとLPが実在しないと各ページの帯が壊れる
            if not (SITE / a["icon"]).exists():
                raise SystemExit(f"series.json: {a['id']} のアイコン {a['icon']} が無い")
            if not (SITE / a["lp"] / "index.html").exists():
                raise SystemExit(f"series.json: {a['id']} のLP {a['lp']} が無い")
    return apps


def main() -> int:
    check = "--check" in sys.argv
    apps = load()

    changed = []
    for page, self_id in TARGETS:
        path = SITE / page
        src = path.read_text(encoding="utf-8")
        block = render(page, self_id, apps)
        if START in src:
            if END not in src:
                raise SystemExit(f"{page}: SERIES:START はあるのに SERIES:END が無い")
            out = BLOCK_RE.sub(lambda _: block, src, count=1)
        else:
            if src.count(ANCHOR) != 1:
                raise SystemExit(f"{page}: 共通フッター（FOOTER:START）が1つ見つからない。先に build_footer.py を流す")
            out = src.replace(ANCHOR, block + "\n" + ANCHOR, 1)
        if out == src:
            print(f"  そのまま  {page}")
            continue
        changed.append(page)
        if not check:
            path.write_text(out, encoding="utf-8")
        print(f"  {'差分あり' if check else '書き換え '}  {page}")

    print()
    if not changed:
        print("すべて最新。やることなし。")
        return 0
    if check:
        print(f"{len(changed)} ファイルに差分。--check を外すと書き換える。")
        return 1
    print(f"{len(changed)} ファイルを書き換えた。表示を確認してから deploy する。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
