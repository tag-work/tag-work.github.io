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
  - 印刷には出さない（帯の <style> の @media print で隠す）

対象（2026-12-14 に広げた）:

  - シリーズの LP（kaimono / mochimono / gomi）── 自分以外を並べる。ひとことは LEAD_SERIES
  - 同じ作者のほかのページ（hannya/index.html）── self_id は None。
    （yasumidori/index.html は 2026-12-16 に配信終了のお知らせに置きかえたので外した）
    シリーズを全部並べ、先頭のひとことは LEAD_OTHER（LEAD_SERIES は出さない）
  - hannya/ の読みものページ全部 ── hannya/tools/build_pages.py の出力を glob で拾う（増えても自動で入る）。
    読みものページには共通フッターが無いので、build_pages.py が footer の直前に
    空のマーカー <!-- SERIES:START --><!-- SERIES:END --> を出し、ここで中身を入れる
  - gomi/ の区・町のページ全部（2026-12-15）── gomi/tools/build_pages.py の出力を glob で拾う。
    超ゴミの日自身のページなので self_id は "gomi"（帯に超ゴミの日を並べない）。ひとことは LEAD_SERIES

★流す順番（読みものページを作り直したとき）:

  python3 tag-work.github.io/hannya/tools/build_pages.py   # 読みものページを作る（帯は空に戻る）
  python3 tag-work.github.io/tools/build_series.py         # 帯を入れる
  python3 tag-work.github.io/tools/build_footer.py         # 共通フッターを入れる

  gomi/ の区・町のページも同じ順（gomi/tools/build_pages.py → build_series.py → build_footer.py）。
  gomi の build_pages.py は、すでにある帯の中身を引き継ぐので、それだけを流し直しても帯は消えない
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

# 帯の先頭のひとこと（文言はここだけで持つ）
LEAD_SERIES = "よく使うアプリから、いらないものを引きました。"   # シリーズの LP（中の人向け）
LEAD_OTHER = "同じ作者の、毎日使うアプリ"                        # シリーズの外のページ

# (サイト直下からのパス, そのページのアプリ id。シリーズの外のページは None)
TARGETS = [
    ("kaimono/index.html",    "kaimono"),
    ("mochimono/index.html",  "mochimono"),
    ("gomi/index.html",       "gomi"),
    ("hannya/index.html",     None),
]

# build_pages.py が作るページ（glob, そのページのアプリ id）。
#   hannya/tools/build_pages.py → 読みものページ（hannya/<記事>/ と hannya/butsuzo/<仏さま>/）。シリーズの外
#   gomi/tools/build_pages.py   → 区・町のページ（gomi/<区>/ と gomi/<区>/<町>/）。超ゴミの日自身なので "gomi"（2026-12-15）
# 空のマーカーが入っている前提なので、無ければ「先に build_pages.py を流す」で止める
GENERATED_GLOBS = [
    ("hannya/*/index.html",   None,   "hannya/tools/build_pages.py"),
    ("hannya/*/*/index.html", None,   "hannya/tools/build_pages.py"),
    ("gomi/*/index.html",     "gomi", "gomi/tools/build_pages.py"),
    ("gomi/*/*/index.html",   "gomi", "gomi/tools/build_pages.py"),
]

# 上の glob に当たるが、build_pages.py が作っていない手書きのページ（帯を入れない）
#   hannya/app/ … PC の QR コードの行き先。ストアに振り分けるだけのページ
EXCLUDE = {"hannya/app/index.html"}


def targets() -> list[tuple[str, str | None, str | None]]:
    """(パス, self_id, 生成ページなら作ったスクリプト) の一覧。"""
    out = [(p, s, None) for p, s in TARGETS]
    seen = {p for p, _ in TARGETS} | EXCLUDE
    for g, self_id, script in GENERATED_GLOBS:
        for f in sorted(SITE.glob(g)):
            p = f.relative_to(SITE).as_posix()
            if p not in seen:
                seen.add(p)
                out.append((p, self_id, script))
    return out

BLOCK_RE = re.compile(re.escape(START) + r".*?" + re.escape(END), re.S)

STYLE = """<style>
/* ページ側の .name / .link / .row などに巻き込まれないよう、クラスは ts- で始める */
html.is-list .tagc-series{display:none}
@media print{.tagc-series{display:none!important}}
/* 各ページの footer{} ・ p{} ・ li{} などに巻き込まれないよう、背景・文字色・余白は帯の側で明示する */
.tagc-series{margin:40px 0 0;padding:0;border:0;border-top:1px solid #E6E2DA;background:none;color:#2F2E2C;font-size:16px;line-height:1.7;text-align:center}
.tagc-series .ts-in{max-width:560px;margin:0 auto;padding:32px 20px 4px}
.tagc-series .ts-brand{display:inline-flex;align-items:center;gap:8px;margin:0;font-size:13px;font-weight:700}
.tagc-series .ts-mark{display:inline-flex;align-items:center;justify-content:center;width:20px;height:20px;border-radius:6px;background:#4A5A6A;color:#fff;font-size:12px}
.tagc-series .ts-lead{margin:10px 0 0;font-size:15px;color:#6B6862}
.tagc-series .ts-top{margin:0 0 10px}
.tagc-series .ts-apps{list-style:none;margin:20px 0 0;padding:0;text-align:left}
.tagc-series .ts-apps li{margin:0;padding:0;background:none;border:0;border-radius:0;border-top:1px solid #E6E2DA;font-size:inherit;color:inherit;list-style:none}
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


def render(page: str, self_id: str | None, apps: list[dict]) -> str:
    e = html.escape
    outside = self_id is None            # シリーズの外のページ（般若心経・やすみどりなど）
    lines = [
        f"{START} このブロックは tools/build_series.py が tools/series.json から差し込みます。ページ側で手を入れないこと -->",
        f'<aside class="tagc-series" aria-label="{"同じ作者のアプリ（超シンプルシリーズ）" if outside else "超シンプルシリーズ"}">',
        STYLE,
        '<div class="ts-in">',
    ]
    if outside:
        lines += [
            f'<p class="ts-lead ts-top">{e(LEAD_OTHER)}</p>',
            '<p class="ts-brand"><span class="ts-mark">超</span>超シンプルシリーズ</p>',
        ]
    else:
        lines += [
            '<p class="ts-brand"><span class="ts-mark">超</span>超シンプルシリーズ</p>',
            f'<p class="ts-lead">{e(LEAD_SERIES)}</p>',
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
    for page, self_id, generated in targets():
        path = SITE / page
        src = path.read_text(encoding="utf-8")
        block = render(page, self_id, apps)
        if START in src:
            if END not in src:
                raise SystemExit(f"{page}: SERIES:START はあるのに SERIES:END が無い")
            out = BLOCK_RE.sub(lambda _: block, src, count=1)
        elif generated:
            raise SystemExit(f"{page}: 空の SERIES マーカーが無い。先に {generated} を流す")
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
