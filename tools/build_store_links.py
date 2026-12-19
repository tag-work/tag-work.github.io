#!/usr/bin/env python3
"""
手で書いているページの、ストアへのリンクと Smart App Banner を入れ直す

  tag-work.github.io/tools/store_links.py        ← PT・アプリの ID・URL の形はここだけ
  tag-work.github.io/tools/build_store_links.py

使い方（どこから実行してもよい）:

  python3 tag-work.github.io/tools/build_store_links.py            # 入れ直す
  python3 tag-work.github.io/tools/build_store_links.py --check    # 書き換えずに差分の有無だけ見る

仕組み:

  PAGES の各ページで、次の URL を store_links.py の形に置きかえる（何度流しても同じ結果になる）。
    - バッジ（<a class="badge" href="…">）の App Store ／ Google Play の URL
    - ページごとの決まった場所（gomi のブラウザ版の「App Store」、kaimono の APP_STORE_URL）
    - <meta name="apple-itunes-app">。無ければ「★App Store に出たら…」のコメントの行を置きかえ、
      それも無ければ <link rel="canonical"> の次の行に足す
  コメント（<!-- … -->）の中は書き換えない。JSON-LD（installUrl など）は対象にしない（素の URL のまま）。
  見つかった数が COUNT と違うときは、書き換えずに止まる（ページの作りが変わったら、ここを直す）。

  生成物（hannya/ の読みもの・gomi/ の区と町）は、それぞれの build_pages.py が store_links.py を読む。
"""

import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True   # __pycache__ を作らない（deploy.sh の git add -A に混ざるため）
sys.path.insert(0, str(Path(__file__).resolve().parent))
import store_links as S  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
APP_BY_ID = {v: k for k, v in S.APPS.items()}

# ページ → (Smart App Banner のアプリ・ct、バッジの ct、決まった場所の置きかえ、件数)
PAGES = {
    "hannya/index.html": {
        "banner": ("hannya", "hannya-banner"), "badge_ct": "hannya-lp",
        "count": {"appstore": 2, "play": 2},
    },
    # PC の QR コードの行き先（端末でストアに振り分ける）。noindex なのでバナーは入れない
    "hannya/app/index.html": {
        "banner": None, "badge_ct": "hannya-qr",
        "count": {"appstore": 1, "play": 1},
    },
    "gomi/index.html": {
        "banner": ("gomi", "gomi-banner"), "badge_ct": "gomi-lp",
        "count": {"appstore": 2, "gomi_web": 1},
    },
    "kaimono/index.html": {
        "banner": ("kaimono", "kaimono-banner"), "badge_ct": "kaimono-lp",
        "count": {"appstore": 2, "kaimono_web": 1},
    },
    "mochimono/index.html": {
        "banner": ("mochimono", "mochimono-banner"), "badge_ct": "mochimono-lp",
        "count": {"appstore": 2},
    },
    "simple/index.html": {
        "banner": None, "badge_ct": "simple",
        "count": {"appstore": 3},
    },
}

COMMENT = re.compile(r"<!--.*?-->", re.S)
AS_URL = r'https://apps\.apple\.com/(?:jp/)?app/id(\d+)(?:\?[^"]*)?'
BADGE_AS = re.compile(r'(<a class="badge" href=")' + AS_URL + '(")')
BADGE_PLAY = re.compile(r'(<a class="badge" href=")https://play\.google\.com/store/apps/details\?id=work\.tagc\.hannya[^"]*(")')
GOMI_WEB = re.compile(r'(<p class="store"><a href=")' + AS_URL + r'(">App Store</a>)')
KAIMONO_WEB = re.compile(r'(const APP_STORE_URL = ")' + AS_URL + '(";)')
META = re.compile(r'<meta name="apple-itunes-app" content="[^"]*">')
OLD_NOTE = re.compile(r'<!-- ★App Store に出たら[^\n]*?apple-itunes-app[^\n]*?-->')
CANONICAL = re.compile(r'(<link rel="canonical" href="[^"]*">\n)')


def outside_comments(text: str, fn) -> str:
    """コメントの外側だけに fn をかける"""
    out, pos = [], 0
    for m in COMMENT.finditer(text):
        out.append(fn(text[pos:m.start()]))
        out.append(m.group(0))
        pos = m.end()
    out.append(fn(text[pos:]))
    return "".join(out)


def rewrite(rel: str, text: str) -> str:
    conf = PAGES[rel]
    ct = conf["badge_ct"]
    found = {k: 0 for k in conf["count"]}

    def sub(name, pattern, make):
        def repl(m):
            found[name] = found.get(name, 0) + 1
            return m.group(1) + make(m) + m.group(m.lastindex)
        return lambda s: pattern.sub(repl, s)

    steps = [
        sub("appstore", BADGE_AS, lambda m: S.attr(S.appstore(APP_BY_ID[m.group(2)], ct))),
        sub("play", BADGE_PLAY, lambda m: S.attr(S.play(ct))),
        sub("gomi_web", GOMI_WEB, lambda m: S.attr(S.appstore("gomi", "gomi-web"))),
        # JS の文字列（innerHTML で href に入る）。& のままでよい
        sub("kaimono_web", KAIMONO_WEB, lambda m: S.appstore("kaimono", "kaimono-web")),
    ]
    for step in steps:
        text = outside_comments(text, step)
    got = {k: v for k, v in found.items() if v or k in conf["count"]}
    if got != conf["count"]:
        sys.exit(f"[store_links] {rel}: 見つかった数 {got} が {conf['count']} と違います（ページの作りを確かめる）")

    if conf["banner"]:
        meta = S.banner(*conf["banner"])
        live = [m for m in META.finditer(COMMENT.sub(lambda m: " " * len(m.group(0)), text))]
        if len(live) > 1:
            sys.exit(f"[store_links] {rel}: apple-itunes-app が {len(live)} 個あります")
        if live:
            m = live[0]
            text = text[:m.start()] + meta + text[m.end():]
        elif OLD_NOTE.search(text):
            text = OLD_NOTE.sub(lambda _: meta, text, count=1)
        else:
            text, n = CANONICAL.subn(lambda m: m.group(1) + meta + "\n", text, count=1)
            if n != 1:
                sys.exit(f"[store_links] {rel}: バナーを入れる場所（canonical）が見つかりません")
    return text


def main() -> int:
    check = "--check" in sys.argv
    changed = []
    for rel in PAGES:
        path = ROOT / rel
        before = path.read_text(encoding="utf-8")
        after = rewrite(rel, before)
        if after != before:
            changed.append(rel)
            if not check:
                path.write_text(after, encoding="utf-8")
            print(f"  {'差分あり' if check else '書き換え '}  {rel}")
    if check:
        print(f"{len(changed)} ファイルに差分。--check を外すと書き換える。" if changed else "すべて最新")
        return 1 if changed else 0
    print(f"{len(changed)} ファイルを書き換え（PT={'空' if not S.PT else S.PT}）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
