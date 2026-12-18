#!/usr/bin/env python3
"""
超シンプルゴミの日 — 検索の受け皿になる「区のページ」「町のページ」を生成する。

  python3 gomi/tools/build_pages.py            書き出す
  python3 gomi/tools/build_pages.py --check    書き出さずに、差分があるかだけ見る（あれば 1 で終わる）

★データの源はアプリの収録データ（../Gomi/Data/131xx-*.json と municipalities.json）だけ。
  ページ側で曜日や日付を手で書かない。アプリのデータを直したら、これを流し直すだけでそろう
  （見本は hannya/tools/build_pages.py。同じ考え方）。
  町名の読みは ../Gomi/Tools/postal/utf_ken_all.csv（日本郵便の郵便番号データ）から引く。
  曜日の言い方・年末年始・表の期限の決まりは GomiCore（Schedule.swift）と同じ規則をここに Python で持つ。
  GomiCore の Schedule を変えたら、ここ（Rule・day()・freq_text()）も直して test_build_pages.py を流す。

出力:
  gomi/<区>/                区のページ（14本）。年末年始のまとめ・町名の一覧・出典・出す時刻
  gomi/<区>/<町>/           町のページ。丁目ごとの表・出す時刻・年末年始・次のゴミの日（JS）・出典
  gomi/town.js              町のページの「次のゴミの日」。gomi/index.html の GomiCore をそのまま写したもの＋小さな画面の処理
  gomi/index.html           紹介のページの「地域から探す」（<!-- AREAS:START --> 〜 <!-- AREAS:END --> の中だけ）
  ../sitemap.xml            /gomi/<区>/ と /gomi/<区>/<町>/ の行だけを入れ直す（/gomi/・privacy・terms は触らない）

流す順番（★この順で。2026-12-15）:
  python3 gomi/tools/build_pages.py
  python3 tools/build_series.py     # 帯を入れる（gomi/ 配下は self_id "gomi"＝超ゴミの日は並べない）
  python3 tools/build_footer.py
  ※ 帯（SERIES）は、すでにあるページから中身を引き継ぐので、このスクリプトだけを流し直しても消えない。
  ※ 共通フッター（FOOTER）は tools/footer.html をそのまま入れる（build_footer.py が入れるものと同じ文字）。
    footer.html を直したら、build_footer.py のあとにこのスクリプトも流し直す。

年末年始（Gomi/CLAUDE.md 決めごと13）:
  12/29〜1/3 は区の表（dates）どおり。いつもの曜日なのに表に日付が無い日だけ「お休み（年末年始）」。
  unknownPeriods に入っている期間は推測で出さず「まだ公表されていません」。
  ビルドした日が 12/1〜1/10 なら、町のページで年末年始の節を表の上に出す（JS では動かさない）。
"""
from __future__ import annotations

import csv
import datetime as dt
import html
import json
import os
import re
import sys
import unicodedata
from pathlib import Path

GOMI = Path(__file__).resolve().parent.parent          # .../tag-work.github.io/gomi
SITE = GOMI.parent                                      # .../tag-work.github.io
WORKSPACE = SITE.parent                                 # .../tagc.works
DATA = WORKSPACE / "Gomi" / "Data"
KEN_ALL = WORKSPACE / "Gomi" / "Tools" / "postal" / "utf_ken_all.csv"
FOOTER_HTML = SITE / "tools" / "footer.html"
sys.path.insert(0, str(SITE / "tools"))
import store_links  # noqa: E402  tools/store_links.py（PT・ct・Smart App Banner）

BASE = "https://tagc.works/gomi"
APP_NAME = "超シンプルゴミの日"
# 区・町ページの App Store へのリンク（ct=gomi-area）。PT を入れたら流し直すだけでそろう
APPSTORE = store_links.appstore("gomi", "gomi-area")
# ★GA の測定 ID（トップと同じ。2026-12-15 田口さん）。入れるのは区・町のページだけ（head() から）。
#   gomi/index.html（紹介のページ・ブラウザ版）には入れない（# の中身を送らないため）。空ならタグを入れない
GA_ID = "G-YF2F6KJ848"

WEEKDAY_NAMES = "日月火水木金土"
YEAR_END_TEXT = "お休み（年末年始）"
NOTE_LINE = "大規模集合住宅などは、別の収集日の場合があります。集積所の看板も確かめてください"


def esc(s) -> str:
    return html.escape(str(s), quote=True)


# ============================================================
# 日付と曜日（GomiCore の CivilDate・Schedule と同じ規則）
# ============================================================
def weekday(d: dt.date) -> int:
    """0=日 … 6=土"""
    return (d.weekday() + 1) % 7


def short_label(d: dt.date) -> str:
    return f"{d.month}/{d.day}（{WEEKDAY_NAMES[weekday(d)]}）"


def month_key(d: dt.date) -> str:
    return f"{d.year:04d}-{d.month:02d}"


def ym(y: int, m: int) -> int:
    return y * 12 + (m - 1)


def parse_ym(key: str) -> int | None:
    m = re.fullmatch(r"(\d{4})-(\d{1,2})", key or "")
    if not m or not 1 <= int(m.group(2)) <= 12:
        return None
    return ym(int(m.group(1)), int(m.group(2)))


def parse_day(key: str) -> dt.date | None:
    try:
        return dt.date.fromisoformat(key)
    except (TypeError, ValueError):
        return None


def week_order(w: int) -> int:
    """月曜はじまり（日曜は最後）"""
    return (w + 6) % 7


class Rule:
    """GomiCore の Rule と同じ中身"""

    def __init__(self, raw: dict, contents: str | None):
        self.name = raw["name"]
        self.contents = raw.get("contents") or contents
        self.weekdays = list(raw.get("weekdays") or [])
        self.biweekly = parse_day(raw.get("biweeklyFrom") or "")
        # ★隔週と第◯は同時に持たない（隔週を優先する）
        self.nth = [] if self.biweekly else list(raw.get("nth") or [])
        self.dates = {k: list(v) for k, v in (raw.get("dates") or {}).items()}

    def usually(self, d: dt.date) -> bool:
        """表の日付を見ずに、いつもの曜日なら集める日か"""
        if weekday(d) not in self.weekdays:
            return False
        if self.biweekly:
            a = d - dt.timedelta(days=weekday(d))
            b = self.biweekly - dt.timedelta(days=weekday(self.biweekly))
            return ((a - b).days // 7) % 2 == 0
        return not self.nth or ((d.day - 1) // 7 + 1) in self.nth

    def collects(self, d: dt.date) -> bool:
        k = month_key(d)
        if k in self.dates:
            return d.day in self.dates[k]
        return self.usually(d)

    def freq(self) -> str | None:
        """「毎週 水・土」「隔週 水」「毎月 第4月曜」「毎月 第2・第4土曜」（Rule.frequencyText）"""
        days = [WEEKDAY_NAMES[w] for w in sorted(self.weekdays, key=week_order)]
        if not days:
            return None
        if self.biweekly:
            return "隔週 " + "・".join(days)
        if not self.nth:
            return "毎週 " + "・".join(days)
        ns = "・".join(f"第{n}" for n in sorted(self.nth))
        return f"毎月 {ns}{'・'.join(days)}曜"


def freq_text(name: str, rules: list[Rule]) -> str | None:
    """同じ名前が2本あれば「毎月 第2・第4木曜／第3日曜」（Rule.frequencyText(of:in:)）"""
    texts = [t for t in (r.freq() for r in rules if r.name == name) if t]
    if not texts:
        return None
    out = texts[0]
    head = out.split(" ")[0]
    for t in texts[1:]:
        if t in out:
            continue
        out += "／" + (t[len(head) + 1:] if t.startswith(head + " ") else t)
    return out


def kind_names(rules: list[Rule]) -> list[str]:
    out: list[str] = []
    for r in rules:
        if r.name not in out:
            out.append(r.name)
    return out


def is_year_end(d: dt.date) -> bool:
    return (d.month == 12 and d.day >= 29) or (d.month == 1 and d.day <= 3)


def day(rules: list[Rule], d: dt.date, through: int | None, unknown: list[tuple[dt.date, dt.date]]):
    """Schedule.day（収録データの地域）。("pickup", [Rule]) / ("none",) / ("holiday",) / ("unknown",) / ("notYet",)"""
    if through is not None and ym(d.year, d.month) > through:
        return ("notYet",)
    if any(a <= d <= b for a, b in unknown):
        return ("unknown",)
    found = [r for r in rules if r.collects(d)]
    if found:
        return ("pickup", found)
    if is_year_end(d) and any(r.usually(d) for r in rules):
        return ("holiday",)
    return ("none",)


def deadline_text(text: str | None) -> str:
    """「朝8時までに出す」「朝7時半までに出す」（NextPickup.deadlineText）"""
    minutes = 8 * 60
    m = re.fullmatch(r"(\d{1,2}):(\d{2})", text or "")
    if m and 0 <= int(m.group(1)) <= 23 and 0 <= int(m.group(2)) <= 59:
        minutes = int(m.group(1)) * 60 + int(m.group(2))
    h, mm = divmod(minutes, 60)
    t = f"{h}時" if mm == 0 else f"{h}時半" if mm == 30 else f"{h}時{mm}分"
    return f"朝{t}までに出す"


PARTLY_EARLY = "一部の地域は朝7時30分まで"


# ============================================================
# 町名の読み → ローマ字（ヘボン式・小文字・ハイフン）
# ============================================================
_KANA = dict(zip(
    "アイウエオカキクケコサシスセソタチツテトナニヌネノハヒフヘホマミムメモヤユヨラリルレロワヰヱヲ"
    "ガギグゲゴザジズゼゾダヂヅデドバビブベボパピプペポヴ",
    "a i u e o ka ki ku ke ko sa shi su se so ta chi tsu te to na ni nu ne no ha hi fu he ho "
    "ma mi mu me mo ya yu yo ra ri ru re ro wa i e o "
    "ga gi gu ge go za ji zu ze zo da ji zu de do ba bi bu be bo pa pi pu pe po vu".split()))
_SMALL_Y = {"ャ": "a", "ュ": "u", "ョ": "o"}
_SMALL_V = {"ァ": "a", "ィ": "i", "ゥ": "u", "ェ": "e", "ォ": "o"}


def romaji(kana: str) -> str:
    syl: list[str] = []
    for ch in unicodedata.normalize("NFKC", kana):
        if ch in _KANA:
            syl.append(_KANA[ch])
        elif ch in _SMALL_Y and syl and syl[-1].endswith("i"):
            base = syl.pop()[:-1]
            syl.append(base + _SMALL_Y[ch] if base in ("sh", "ch", "j") else base + "y" + _SMALL_Y[ch])
        elif ch in _SMALL_V and syl:
            syl.append(syl.pop()[:-1] + _SMALL_V[ch])
        elif ch in "ッン":
            syl.append(ch)
        elif ch == "ー":
            continue
        # それ以外（記号・空白）は落とす
    out = ""
    for i, s in enumerate(syl):
        nxt = next((x for x in syl[i + 1:] if x not in "ッン"), "")
        if s == "ッ":
            out += "t" if nxt.startswith("ch") else (nxt[:1] if nxt else "")
        elif s == "ン":
            out += "m" if nxt[:1] in ("b", "m", "p") and syl[i + 1:i + 2] != ["ン"] else "n"
        else:
            out += s
    # 長音は書かない（ou・oo → o、uu → u）
    out = re.sub(r"o[ou]", "o", out)
    out = re.sub(r"uu", "u", out)
    return out


def _clean_town(name: str) -> str:
    return unicodedata.normalize("NFKC", name.split("（")[0]).replace("ヶ", "ケ").strip()


def load_readings() -> dict[str, dict[str, str]]:
    """区コード5桁 → {町名: 読み（カタカナ）}"""
    out: dict[str, dict[str, str]] = {}
    with open(KEN_ALL, encoding="utf-8", newline="") as f:
        for row in csv.reader(f):
            code, kana, town = row[0], row[5], row[8]
            if not code.startswith("131") or town == "以下に掲載がない場合":
                continue
            name = _clean_town(town)
            reading = unicodedata.normalize("NFKC", kana.split("（")[0].split("(")[0])
            out.setdefault(code, {}).setdefault(name, reading)
    return out


def town_slugs(towns: list[str], readings: dict[str, str]):
    """町名 → (スラッグ, 読み)。読みが無い・重なった町は notes に残す。
    ハイフンは、同じ区の別の町名が頭に付いている町だけ（日本橋本町 → nihombashi-honcho）。"""
    notes: list[str] = []
    out: dict[str, tuple[str, str]] = {}
    names = set(readings)
    for town in towns:
        key = _clean_town(town)
        kana = readings.get(key)
        if kana is None:
            out[town] = ("", "")
            notes.append(f"{town}：郵便番号データに読みが無い")
            continue
        slug = romaji(kana)
        prefixes = [p for p in names if p != key and len(p) >= 2 and key.startswith(p)
                    and len(key) - len(p) >= 2 and kana.startswith(readings[p])]
        if prefixes:
            p = max(prefixes, key=len)
            slug = romaji(readings[p]) + "-" + romaji(kana[len(readings[p]):])
        out[town] = (slug, kana)
    # 読みが無い町は、区の中の通し番号で決める
    for i, town in enumerate(towns):
        if not out[town][0]:
            out[town] = (f"town-{i + 1}", "")
    # 重なったら、後ろの町に -2, -3 …
    seen: dict[str, str] = {}
    for town in towns:
        slug, kana = out[town]
        if slug in seen:
            n = 2
            while f"{slug}-{n}" in seen:
                n += 1
            notes.append(f"{town}：{seen[slug]} と同じ {slug} になるので {slug}-{n}")
            slug = f"{slug}-{n}"
            out[town] = (slug, kana)
        seen[slug] = town
    return out, notes


def kata2hira(s: str) -> str:
    return "".join(chr(ord(c) - 0x60) if "ァ" <= c <= "ヶ" else c for c in s)


_ROWS = [("あ", "アイウエオヴ"), ("か", "カキクケコ"), ("さ", "サシスセソ"), ("た", "タチツテト"),
         ("な", "ナニヌネノ"), ("は", "ハヒフヘホ"), ("ま", "マミムメモ"), ("や", "ヤユヨ"),
         ("ら", "ラリルレロ"), ("わ", "ワヲン")]


def gojuon_row(kana: str) -> str:
    if not kana:
        return "ほか"
    c = unicodedata.normalize("NFD", unicodedata.normalize("NFKC", kana)[0])[0]
    c = {"ァ": "ア", "ィ": "イ", "ゥ": "ウ", "ェ": "エ", "ォ": "オ"}.get(c, c)
    for head, chars in _ROWS:
        if c in chars:
            return head
    return "ほか"


# ============================================================
# データを読む
# ============================================================
def load_municipalities() -> dict[str, dict]:
    data = json.loads((DATA / "municipalities.json").read_text(encoding="utf-8"))
    return {m["code"][:5]: m for m in data["municipalities"]}


def ward_files() -> list[Path]:
    return sorted(DATA.glob("131*-*.json"))


class Area:
    def __init__(self, raw: dict, rules: list[Rule], ward: "Ward"):
        self.town = raw["town"]
        self.range = raw.get("range") or ""
        self.course = raw["course"]
        self.sid = raw["sid"]
        self.note = raw.get("note") or ""
        self.partly_early = raw.get("partlyEarly") is True
        self.deadline = raw.get("deadline") or ward.mun.get("deadline") or "8:00"
        self.rules = rules

    @property
    def label(self) -> str:
        return self.range or "全域"


class Ward:
    def __init__(self, raw: dict, slug: str, code5: str, mun: dict, readings: dict[str, str]):
        self.raw = raw
        self.slug = slug
        self.code5 = code5
        self.mun = mun
        self.name = mun["name"]
        self.version = raw["version"]
        self.source_title = raw["source"]["title"]
        self.source_url = raw["source"].get("url") or mun.get("url") or ""
        a, b = raw["period"].split("/")
        self.period = (parse_ym(a), parse_ym(b))
        self.unknown = [r for r in (_range(k) for k in raw.get("unknownPeriods") or []) if r]
        contents = mun.get("contents") or {}
        self.courses = {c["id"]: [Rule(r, contents.get(r["name"])) for r in c["rules"]] for c in raw["courses"]}
        self.areas = [Area(a, self.courses[a["course"]], self) for a in raw["areas"]]
        towns: list[str] = []
        for area in self.areas:
            if area.town not in towns:
                towns.append(area.town)
        slugs, self.slug_notes = town_slugs(towns, readings)
        self.towns = [Town(self, t, slugs[t][0], slugs[t][1]) for t in towns]
        self.towns.sort(key=lambda t: (unicodedata.normalize("NFKC", t.kana) or "ン", t.name))

    @property
    def period_label(self) -> str:
        (y1, m1), (y2, m2) = divmod(self.period[0], 12), divmod(self.period[1], 12)
        return f"（{y1}年{m1 + 1}月〜{y2}年{m2 + 1}月）"

    @property
    def period_end(self) -> dt.date:
        y, m = divmod(self.period[1] + 1, 12)
        return dt.date(y, m + 1, 1) - dt.timedelta(days=1)

    def expired(self, today: dt.date) -> bool:
        return today > self.period_end

    def expired_text(self) -> str:
        y, m = divmod(self.period[1], 12)
        return f"この区の表は{y}年{m + 1}月までです。新しい表は区のページで確かめてください"

    def ward_deadline(self) -> str:
        return deadline_text(self.mun.get("deadline"))


def _range(key: str):
    parts = key.split("/")
    if len(parts) != 2:
        return None
    a, b = parse_day(parts[0]), parse_day(parts[1])
    return (a, b) if a and b and a <= b else None


class Town:
    def __init__(self, ward: Ward, name: str, slug: str, kana: str):
        self.ward = ward
        self.name = name
        self.slug = slug
        self.kana = kana
        self.areas = [a for a in ward.areas if a.town == name]

    def kinds(self) -> list[str]:
        out: list[str] = []
        for a in self.areas:
            for n in kind_names(a.rules):
                if n not in out:
                    out.append(n)
        return out

    def title_kinds(self) -> list[str]:
        k = self.kinds()[:3]
        return k if len("・".join(k)) <= 18 else k[:2]

    def has_banchi(self) -> bool:
        return any("番" in a.range for a in self.areas)

    def has_chome(self) -> bool:
        return any("丁目" in a.range for a in self.areas)


def load_wards(readings: dict[str, dict[str, str]] | None = None) -> list[Ward]:
    readings = load_readings() if readings is None else readings
    muns = load_municipalities()
    out = []
    for f in ward_files():
        code5, slug = f.stem.split("-", 1)
        raw = json.loads(f.read_text(encoding="utf-8"))
        out.append(Ward(raw, slug, code5, muns[code5], readings.get(code5, {})))
    return out


# ============================================================
# 年末年始
# ============================================================
def season(today: dt.date) -> tuple[dt.date, dt.date]:
    """見せる年末年始（12/29〜1/3）。1/10 までは明けたばかりの年末年始、それより後は次の年末年始"""
    y = today.year - 1 if (today.month == 1 and today.day <= 10) else today.year
    return dt.date(y, 12, 29), dt.date(y + 1, 1, 3)


def season_on_top(today: dt.date) -> bool:
    """12/1〜1/10 は、町のページで年末年始の節を表の上に出す"""
    return today.month == 12 or (today.month == 1 and today.day <= 10)


def _days(a: dt.date, b: dt.date):
    d = a
    while d <= b:
        yield d
        d += dt.timedelta(days=1)


def year_end(ward: Ward, rules: list[Rule], today: dt.date) -> dict:
    """1つのコースの年末年始。{"status": "ok"/"unknown"/"notYet", "days": [(日, 文)], "firsts": [(種類, 日)]}"""
    first, last = season(today)
    through = ward.period[1]
    window = list(_days(first, last))
    if any(a <= last and first <= b for a, b in ward.unknown):
        return {"status": "unknown"}
    results = [(d, day(rules, d, through, ward.unknown)) for d in window]
    if any(r[0] == "notYet" for _, r in results):
        return {"status": "notYet"}
    days = []
    for d, r in results:
        if r[0] == "pickup":
            names = []
            for x in r[1]:
                if x.name not in names:
                    names.append(x.name)
            days.append((d, "・".join(names)))
        elif r[0] == "holiday":
            days.append((d, YEAR_END_TEXT))
    firsts = []
    jan1 = dt.date(last.year, 1, 1)
    for name in kind_names(rules):
        for d in _days(jan1, dt.date(last.year, 1, 31)):
            r = day(rules, d, through, ward.unknown)
            if r[0] in ("notYet", "unknown"):
                break
            if r[0] == "pickup" and any(x.name == name for x in r[1]):
                firsts.append((name, d))
                break
    return {"status": "ok", "days": days, "firsts": firsts}


def ward_year_end_line(ward: Ward, today: dt.date) -> tuple[str, str]:
    """区全体のまとめ。("common", 文) / ("differ", 文) / ("unknown", 文) / ("notYet", 文)"""
    first, last = season(today)
    if any(a <= last and first <= b for a, b in ward.unknown):
        return "unknown", "年末年始の予定はまだ公表されていません。"
    used = []
    for a in ward.areas:
        if a.course not in used:
            used.append(a.course)
    through = ward.period[1]
    if any(day(ward.courses[c], d, through, ward.unknown)[0] == "notYet" for c in used for d in _days(first, last)):
        return "notYet", f"{first.year}年の年末年始の予定は、まだ区の表に入っていません。"
    normal, off = set(), set()
    for c in used:
        rules = ward.courses[c]
        for d in _days(first, last + dt.timedelta(days=7)):
            usual = {id(r) for r in rules if r.usually(d)}
            got = {id(r) for r in rules if r.collects(d)}
            if d <= last:
                if got and got == usual:
                    normal.add(d)
                elif usual and not got:
                    off.add(d)
                elif got or usual:
                    return "differ", "町によって違います。町名から探してください。"
            elif usual - got:
                # 1/4 より後もお休みが続くコースがある
                return "differ", "町によって違います。町名から探してください。"
    if not off:
        return "differ", "町によって違います。町名から探してください。"
    lo, hi = min(off), max(off)
    if any(lo <= d <= hi for d in normal):
        return "differ", "町によって違います。町名から探してください。"
    before = [d for d in normal if d < lo]
    start = max(before) + dt.timedelta(days=1) if before else first
    resume = None
    for d in _days(hi + dt.timedelta(days=1), last + dt.timedelta(days=7)):
        if any(r.collects(d) for c in used for r in ward.courses[c]):
            resume = d
            break
    if resume is None:
        return "differ", "町によって違います。町名から探してください。"
    end = resume - dt.timedelta(days=1)
    return "common", f"{short_label(start)}〜{short_label(end)}は収集なし。{short_label(resume)}から、いつもの曜日にもどります。"


# ============================================================
# HTML の部品
# ============================================================
CSS = """
:root{--ground:#F6F4EF;--card:#FFFFFF;--ink:#2F2E2C;--sub:#5C5953;--accent:#4A5A6A;--line:#E6E2DA;--memo:#EEEBE4}
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%;text-size-adjust:100%}
body{margin:0;background:var(--ground);color:var(--ink);font-family:-apple-system,BlinkMacSystemFont,"Hiragino Sans","Hiragino Kaku Gothic ProN","Noto Sans JP","Yu Gothic",Meiryo,sans-serif;font-size:16px;line-height:1.7;overflow-wrap:anywhere}
a{color:var(--accent)}
.in{max-width:860px;margin:0 auto;padding:0 20px}
.bar{border-bottom:1px solid var(--line)}
.bar .in{display:flex;align-items:center;min-height:52px}
.brand{display:inline-flex;align-items:center;gap:8px;font-size:14px;font-weight:700;color:var(--ink);text-decoration:none}
.brand img{width:28px;height:28px;border-radius:7px}
.bc{margin:14px 0 0;font-size:13px;color:var(--sub)}
.bc a{color:var(--sub)}
h1{margin:8px 0 6px;font-size:26px;line-height:1.4}
.lead{margin:0 0 6px;font-size:15px;color:var(--sub)}
.applink{margin:0 0 6px}
.applink a{display:inline-flex;align-items:center;min-height:44px}
h2{margin:0 0 12px;font-size:19px;line-height:1.5}
h3{margin:16px 0 6px;font-size:16px}
.box{margin:18px 0;padding:20px;background:var(--card);border-radius:16px}
.box p{margin:0 0 6px}
.box p:last-child{margin-bottom:0}
.sub{color:var(--sub);font-size:15px}
.notice{margin:16px 0;padding:14px 16px;background:var(--memo);border-radius:12px;font-size:15px}
.notice p{margin:0}
table.rules{width:100%;border-collapse:collapse;font-size:15px}
.rules th,.rules td{padding:10px 8px;border-top:1px solid var(--line);text-align:left;vertical-align:top}
.rules thead th{border-top:0;font-size:13px;font-weight:700;color:var(--sub)}
.rules tbody th{font-weight:700}
.rules .none{color:var(--sub)}
.contents{list-style:none;margin:14px 0 0;padding:0;font-size:14px;color:var(--sub)}
.contents li{margin:2px 0}
.contents b{color:var(--ink);font-weight:700;margin-right:.6em}
.ye{list-style:none;margin:0;padding:0}
.ye li{display:flex;gap:1em;padding:6px 0;border-top:1px solid var(--line)}
.ye li:first-child{border-top:0}
.ye .d{min-width:6.2em;color:var(--sub)}
.ye .off{color:var(--sub)}
.ye-group+.ye-group{margin-top:16px}
.ye-group h3{margin-top:0}
.firsts{margin:10px 0 0;padding:10px 12px;background:var(--memo);border-radius:10px;font-size:15px}
.firsts p{margin:0}
.towns{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(auto-fill,minmax(9.5em,1fr));gap:4px 12px}
.towns a{display:block;padding:6px 0;text-decoration:none;color:var(--ink)}
.towns small{display:block;font-size:12px;color:var(--sub);line-height:1.3}
.rowhead{margin:14px 0 4px;font-size:14px;font-weight:700;color:var(--sub)}
.wards{list-style:none;margin:0;padding:0;display:flex;flex-wrap:wrap;gap:6px 16px}
.near{list-style:none;margin:0;padding:0}
.near li{padding:4px 0}
.app{text-align:center}
.badge{display:inline-block;line-height:0}
.badge img{height:48px;width:auto}
.share{margin:12px 0 0}
#next label{display:block;font-size:14px;color:var(--sub);margin:0 0 6px}
#next select{width:100%;max-width:100%;font:inherit;padding:8px 10px;border:1px solid var(--line);border-radius:10px;background:var(--card);color:var(--ink)}
.hero{margin:12px 0 0}
.hero .line{margin:0;color:var(--sub)}
.hero .name{margin:4px 0 0;font-size:22px;font-weight:700}
.hero .contents1{margin:0;font-size:14px;color:var(--sub)}
.hero .early{margin:0;font-size:14px;color:var(--sub)}
.small{font-size:14px;color:var(--sub)}
@media (max-width:640px){
  .rules thead{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
  .rules,.rules tbody,.rules tr,.rules th,.rules td{display:block;width:100%}
  .rules tr{padding:10px 0;border-top:1px solid var(--line)}
  .rules tbody th,.rules td{padding:2px 0;border:0}
  .rules tbody th{margin-bottom:4px}
  .rules td::before{content:attr(data-k);display:inline-block;min-width:8.5em;margin-right:.5em;color:var(--sub);font-size:14px}
  h1{font-size:23px}
}
"""


def ld(obj) -> str:
    return f'<script type="application/ld+json">{json.dumps(obj, ensure_ascii=False)}</script>'


def head(title: str, desc: str, url: str, up: str, crumbs: list[tuple[str, str]]) -> str:
    ga = (f'<script async src="https://www.googletagmanager.com/gtag/js?id={GA_ID}"></script>\n'
          f"<script>window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments)}}\n"
          f"gtag('js',new Date());gtag('config','{GA_ID}');</script>\n") if GA_ID else ""
    bc = ld({"@context": "https://schema.org", "@type": "BreadcrumbList",
             "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": n, "item": u}
                                 for i, (n, u) in enumerate(crumbs)]})
    return f"""<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="color-scheme" content="light">
<!-- ★このページは gomi/tools/build_pages.py の生成物。手で直さない（データは Gomi/Data） -->
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{url}">
{store_links.banner("gomi", "gomi-banner")}
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{url}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="{APP_NAME}">
<meta property="og:image" content="{BASE}/lp/icon.png">
<meta name="twitter:card" content="summary">
<link rel="icon" href="{up}lp/icon.png">
{ga}<style>{CSS}</style>
{bc}
</head>
<body>
<header class="bar"><div class="in"><a class="brand" href="{up}"><img src="{up}lp/icon.png" alt="" width="28" height="28">{APP_NAME}</a></div></header>
"""


def breadcrumb_nav(items: list[tuple[str, str | None]]) -> str:
    parts = [f'<a href="{h}">{esc(n)}</a>' if h else esc(n) for n, h in items]
    return f'<nav class="bc" aria-label="現在地">{" › ".join(parts)}</nav>'


def app_box(up: str, place: str) -> str:
    """アプリの案内の箱。place は町名（町ページ）か区名（区ページ）"""
    return f"""<section class="box app">
<p>{esc(place)}のゴミの日を、前の日の夜8時にお知らせします</p>
<p class="small">郵便番号から地区を選ぶだけ。アカウント不要</p>
<p class="cta"><a class="badge" href="{store_links.attr(APPSTORE)}"><img src="{up}../assets/badges/app-store-badge-ja.svg" alt="App Store でダウンロード" width="147" height="54"></a></p>
</section>"""


def app_link(ward: "Ward", place: str, today: dt.date) -> str:
    """h1 の下の1行（本文と同じ大きさのリンク文字）。表の期限が切れた区では出さない"""
    if ward.expired(today):
        return ""
    return (f'<p class="applink"><a href="{store_links.attr(APPSTORE)}">'
            f'{esc(place)}のゴミの日を、前の日の夜8時にお知らせ（iPhoneアプリ）›</a></p>')


def source_box(ward: Ward) -> str:
    return f"""<section class="box">
<h2>出典と期間</h2>
<p>出典：{esc(ward.source_title)}{esc(ward.period_label)}</p>
<p><a href="{esc(ward.source_url)}" rel="noopener">{esc(ward.name)}のページで確かめる ›</a></p>
<p class="sub">この表の期間を過ぎた日は載せていません。</p>
</section>"""


def expired_notice(ward: Ward, today: dt.date) -> str:
    if not ward.expired(today):
        return ""
    return (f'<div class="notice" role="note"><p>{esc(ward.expired_text())}'
            f'（<a href="{esc(ward.source_url)}" rel="noopener">区のページ</a>）</p></div>')


def footer_block() -> str:
    return FOOTER_HTML.read_text(encoding="utf-8").strip()


EMPTY_SERIES = "<!-- SERIES:START --><!-- SERIES:END -->"
SERIES_RE = re.compile(r"<!-- SERIES:START.*?<!-- SERIES:END -->", re.S)


def tail(scripts: str = "") -> str:
    return f"""{EMPTY_SERIES}
{footer_block()}
{scripts}</body>
</html>
"""


def season_heading(today: dt.date) -> str:
    first, last = season(today)
    return f"年末年始のゴミの日（{first.year}年{first.month}月{first.day}日〜{last.year}年{last.month}月{last.day}日）"


# ============================================================
# 区のページ
# ============================================================
def page_ward(ward: Ward, wards: list[Ward], today: dt.date) -> str:
    title = f"{ward.name}のゴミの日（収集日）｜町名から探す"
    desc = (f"{ward.name}のゴミの日を町名から探せます。丁目ごとの曜日と、年末年始の収集日。"
            f"{ward.source_title}をもとにしています。")
    url = f"{BASE}/{ward.slug}/"
    up = "../"
    crumbs = [("tagc.works", "https://tagc.works/"), (APP_NAME, BASE + "/"), (ward.name, url)]
    kind, line = ward_year_end_line(ward, today)
    link = f'<p><a href="{esc(ward.source_url)}" rel="noopener">{esc(ward.name)}のページで確かめる ›</a></p>' \
        if kind in ("unknown", "notYet") else ""
    ye = f"""<section class="box" id="nenmatsu">
<h2>{esc(season_heading(today))}</h2>
<p>{esc(line)}</p>
{link}</section>"""

    groups: dict[str, list[Town]] = {}
    for t in ward.towns:
        groups.setdefault(gojuon_row(t.kana), []).append(t)
    order = [h for h, _ in _ROWS] + ["ほか"]
    lists = []
    for h in order:
        if h not in groups:
            continue
        items = "".join(f'<li><a href="{t.slug}/">{esc(t.name)}<small>{esc(kata2hira(t.kana))}</small></a></li>'
                        for t in groups[h])
        lists.append(f'<p class="rowhead">{h}行</p>\n<ul class="towns">{items}</ul>' if h != "ほか"
                     else f'<p class="rowhead">ほか</p>\n<ul class="towns">{items}</ul>')
    towns_html = "\n".join(lists)

    partly = ward.mun.get("partlyEarly") or ""
    early_areas = [a for a in ward.areas if a.deadline != (ward.mun.get("deadline") or "8:00")]
    deadline_html = f"<p>{esc(ward.ward_deadline())}</p>"
    if partly:
        deadline_html += f'<p class="sub">{esc(partly)}</p>'
    elif early_areas:
        deadline_html += f'<p class="sub">{esc(PARTLY_EARLY)}</p>'

    others = "".join(f'<li><a href="../{w.slug}/">{esc(w.name)}</a></li>' for w in wards if w is not ward)
    body = f"""<main class="in">
{breadcrumb_nav([("tagc.works", "../../"), (APP_NAME, "../"), (ward.name, None)])}
{expired_notice(ward, today)}
<h1>{esc(ward.name)}のゴミの日</h1>
<p class="lead">町名を選ぶと、丁目ごとのゴミの日と、年末年始の収集日がわかります。</p>
{app_link(ward, ward.name, today)}
{ye}
<section class="box">
<h2>町名から探す</h2>
{towns_html}
</section>
{app_box(up, ward.name)}
{source_box(ward)}
<section class="box">
<h2>出す時刻</h2>
{deadline_html}
</section>
<p class="small">{esc(NOTE_LINE)}</p>
<section class="box">
<h2>ほかの区</h2>
<ul class="wards">{others}</ul>
<p class="small"><a href="../">{APP_NAME}について ›</a></p>
</section>
</main>
"""
    return head(title, desc, url, up, crumbs) + body + tail()


# ============================================================
# 町のページ
# ============================================================
def _row_groups(town: Town) -> list[list[Area]]:
    """同じコース・同じ締め切りの丁目は1行にまとめる（並びは表の順）"""
    groups: dict[tuple, list[Area]] = {}
    for a in town.areas:
        groups.setdefault((a.course, a.deadline, a.partly_early), []).append(a)
    return list(groups.values())


def _join_labels(areas: list[Area]) -> str:
    return "、".join(a.label for a in areas)


def town_table(town: Town) -> str:
    kinds = town.kinds()
    head_cells = "".join(f'<th scope="col">{esc(k)}</th>' for k in kinds)
    label_head = "丁目・番地" if town.has_banchi() else "丁目"
    rows = []
    for g in _row_groups(town):
        rules = g[0].rules
        cells = []
        for k in kinds:
            f = freq_text(k, rules)
            cells.append(f'<td data-k="{esc(k)}">{esc(f)}</td>' if f
                         else f'<td data-k="{esc(k)}" class="none">—</td>')
        rows.append(f'<tr><th scope="row">{esc(_join_labels(g))}</th>{"".join(cells)}</tr>')
    contents = []
    rules_all = [r for a in town.areas for r in a.rules]
    for k in kinds:
        c = next((r.contents for r in rules_all if r.name == k and r.contents), None)
        if c:
            contents.append(f"<li><b>{esc(k)}</b>{esc(c)}</li>")
    contents_html = f'<ul class="contents">{"".join(contents)}</ul>' if contents else ""
    h2 = "丁目・番地ごとのゴミの日" if town.has_banchi() else "丁目ごとのゴミの日"
    return f"""<section class="box" id="youbi">
<h2>{h2}</h2>
<table class="rules">
<thead><tr><th scope="col">{label_head}</th>{head_cells}</tr></thead>
<tbody>
{chr(10).join(rows)}
</tbody>
</table>
{contents_html}
</section>"""


def town_deadline(town: Town) -> str:
    counts: dict[str, int] = {}
    for a in town.areas:
        counts[a.deadline] = counts.get(a.deadline, 0) + 1
    main = max(counts, key=lambda k: (counts[k], k == (town.ward.mun.get("deadline") or "8:00")))
    lines = [f"<p>{esc(deadline_text(main))}</p>"]
    for g in _row_groups(town):
        if g[0].deadline != main:
            note = f"（{g[0].note}）" if g[0].note else ""
            lines.append(f'<p class="sub">{esc(_join_labels(g))}{esc(note)}：{esc(deadline_text(g[0].deadline))}</p>')
    if any(a.partly_early for a in town.areas):
        lines.append(f'<p class="sub">{esc(PARTLY_EARLY)}</p>')
    return f"""<section class="box">
<h2>出す時刻</h2>
{chr(10).join(lines)}
</section>"""


def town_year_end(town: Town, today: dt.date) -> str:
    ward = town.ward
    blocks: dict[str, list[Area]] = {}
    rendered: dict[str, str] = {}
    for g in _row_groups(town):
        r = year_end(ward, g[0].rules, today)
        if r["status"] == "unknown":
            inner = (f'<p>年末年始の予定はまだ公表されていません。</p>'
                     f'<p><a href="{esc(ward.source_url)}" rel="noopener">{esc(ward.name)}のページで確かめる ›</a></p>')
        elif r["status"] == "notYet":
            first, _ = season(today)
            inner = (f'<p>{first.year}年の年末年始の予定は、まだ区の表に入っていません。</p>'
                     f'<p><a href="{esc(ward.source_url)}" rel="noopener">{esc(ward.name)}のページで確かめる ›</a></p>')
        else:
            off = ' class="off"'
            lis = "".join(
                f'<li><span class="d">{esc(short_label(d))}</span>'
                f'<span{off if t == YEAR_END_TEXT else ""}>{esc(t)}</span></li>'
                for d, t in r["days"])
            ul = f'<ul class="ye">{lis}</ul>' if lis else '<p class="sub">この期間に収集の曜日はありません。</p>'
            firsts = "".join(f"<p>{esc(n)}　{esc(short_label(d))}から</p>" for n, d in r["firsts"])
            inner = ul + (f'<div class="firsts"><p class="sub">年明けは</p>{firsts}</div>' if firsts else "")
        blocks.setdefault(inner, []).extend(g)
        rendered[inner] = inner
    parts = []
    if len(blocks) == 1:
        parts.append(next(iter(blocks)))
    else:
        for inner, areas in blocks.items():
            parts.append(f'<div class="ye-group"><h3>{esc(_join_labels(areas))}</h3>{inner}</div>')
    return f"""<section class="box" id="nenmatsu">
<h2>{esc(season_heading(today))}</h2>
{chr(10).join(parts)}
</section>"""


def town_next(town: Town) -> str:
    if len(town.areas) == 1:
        a = town.areas[0]
        picker = f'<input type="hidden" id="pick" value="{esc(a.sid)}">'
    else:
        word = "丁目・番地" if town.has_banchi() else "丁目"
        opts = "".join(f'<option value="{esc(a.sid)}">{esc(a.label)}</option>' for a in town.areas)
        picker = (f'<label for="pick">{word}を選ぶ</label>'
                  f'<select id="pick"><option value="">選んでください</option>{opts}</select>')
    return f"""<section class="box" id="next" data-up="../../" hidden>
<h2>次のゴミの日</h2>
{picker}
<div class="hero" id="nextOut" aria-live="polite"></div>
<p class="share" id="share" hidden><a id="shareLink" href="#">この丁目のゴミの日を家族に送る ›</a></p>
</section>"""


def page_town(town: Town, today: dt.date) -> str:
    ward = town.ward
    kinds = "・".join(town.title_kinds())
    unit = "丁目・番地" if town.has_banchi() else "丁目"
    top = season_on_top(today)
    # 年末年始を表の上に出す時期（12/1〜1/10）は、title も年末年始を先に出す
    # （丁目にも番地にも分かれない町は「丁目ごと」と書かない）
    by_unit = f"{unit}ごと" if town.has_chome() or town.has_banchi() else "収集"
    title_tail = f"年末年始と{by_unit}の曜日" if top else f"{kinds}の曜日"
    title = f"{ward.name} {town.name}のゴミの日（収集日）｜{title_tail}"
    desc = f"{ward.name} {town.name}の{kinds}の収集曜日と、年末年始の収集日。{unit}ごとに表で。"
    url = f"{BASE}/{ward.slug}/{town.slug}/"
    up = "../../"
    crumbs = [("tagc.works", "https://tagc.works/"), (APP_NAME, BASE + "/"),
              (ward.name, f"{BASE}/{ward.slug}/"), (town.name, url)]
    i = ward.towns.index(town)
    near = [t for t in ward.towns[max(0, i - 2):i] + ward.towns[i + 1:i + 3]]
    near_html = "".join(f'<li><a href="../{t.slug}/">{esc(t.name)}</a></li>' for t in near)
    ye = town_year_end(town, today)
    body = f"""<main class="in">
{breadcrumb_nav([("tagc.works", "../../../"), (APP_NAME, "../../"), (ward.name, "../"), (town.name, None)])}
{expired_notice(ward, today)}
<h1>{esc(ward.name)} {esc(town.name)}のゴミの日</h1>
{app_link(ward, town.name, today)}
{ye if top else ""}
{town_table(town)}
{app_box(up, town.name)}
{town_deadline(town)}
{"" if top else ye}
{town_next(town)}
{source_box(ward)}
<p class="small">{esc(NOTE_LINE)}</p>
<section class="box">
<h2>{esc(ward.name)}のほかの町</h2>
<ul class="near">{near_html}</ul>
<p><a href="../">{esc(ward.name)}の町名一覧へ ›</a></p>
</section>
</main>
"""
    return head(title, desc, url, up, crumbs) + body + tail(f'<script src="{up}town.js" defer></script>\n')


# ============================================================
# 町のページの JS（gomi/index.html の GomiCore を写す）
# ============================================================
TOWN_JS = r"""
// 町のページ（gomi/<区>/<町>/）の「次のゴミの日」。丁目を選ぶと、gomi/areas.json から引いて出す。
// ★areas.json は14区を1つにまとめたもの（どの区かはサーバーに分からない）。選んだ丁目はどこにも送らない
(function () {
  "use strict";
  var root = document.getElementById("next");
  if (!root) return;
  var up = root.getAttribute("data-up") || "../../";
  var pick = document.getElementById("pick");
  var out = document.getElementById("nextOut");
  var share = document.getElementById("share");
  var shareLink = document.getElementById("shareLink");
  var table = null;
  var currentID = "";

  async function loadAreas() {
    if (table) return table;
    var res = await fetch(up + "areas.json", { cache: "no-cache" });
    if (!res.ok) throw new Error("areas.json " + res.status);
    table = await res.json();
    return table;
  }
  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined) e.textContent = text;
    return e;
  }
  async function show(id) {
    currentID = id;
    out.replaceChildren();
    if (share) share.hidden = true;
    if (!id) return;
    var payload;
    try {
      payload = GomiCore.payloadFromAreas(await loadAreas(), id);
    } catch (e) {
      out.appendChild(el("p", "line", "読み込めませんでした。つながるところで、もう一度開いてください"));
      return;
    }
    if (id !== currentID) return;
    if (!payload) {
      out.appendChild(el("p", "line", "この丁目のゴミの日を読み込めませんでした"));
      return;
    }
    var s = GomiCore.summary(GomiCore.scheduleFor(payload), GomiCore.nowInJapan(), payload.deadline, payload.partlyEarly);
    if (s.hero.kind === "pickup") {
      out.appendChild(el("p", "line", s.hero.line));
      if (s.hero.early) out.appendChild(el("p", "early", s.hero.early));
      s.hero.rules.forEach(function (r) {
        out.appendChild(el("p", "name", r.n));
        if (r.c) out.appendChild(el("p", "contents1", r.c));
      });
    } else {
      out.appendChild(el("p", "line", s.hero.text));
    }
    if (share && shareLink) {
      shareLink.href = up + "?openExternalBrowser=1#a=" + encodeURIComponent(id);
      share.hidden = false;
    }
  }
  root.hidden = false;
  if (pick.tagName === "SELECT") {
    pick.addEventListener("change", function () { show(pick.value); });
    if (pick.value) show(pick.value);
  } else {
    show(pick.value);
  }
  // 開いたままでも、締め切りや日付が変わったら切り替える（ブラウザ版と同じく1分ごと）
  setInterval(function () { if (currentID) show(currentID); }, 60 * 1000);
})();
"""


def town_js() -> str:
    src = (GOMI / "index.html").read_text(encoding="utf-8")
    m = re.search(r'<script id="gomi-core">\n(.*?)</script>', src, re.S)
    if not m:
        raise SystemExit("gomi/index.html に <script id=\"gomi-core\"> が見つからない")
    return ("// ★gomi/tools/build_pages.py の生成物。手で直さない。\n"
            "// 前半は gomi/index.html の <script id=\"gomi-core\">（GomiCore を写したもの）をそのまま写している。\n"
            + m.group(1) + TOWN_JS)


# ============================================================
# 紹介のページ（gomi/index.html）の「地域から探す」
# ============================================================
def areas_block(wards: list[Ward]) -> str:
    items = "".join(f'<li><a href="./{w.slug}/">{esc(w.name)}</a></li>' for w in wards)
    return f"""<!-- AREAS:START このブロックは gomi/tools/build_pages.py が差し込みます。ページ側で手を入れないこと -->
  <section class="areas"><div class="in narrow">
    <style>
      #lp .areas {{ padding: 30px 0 10px; }}
      #lp .areas h2 {{ margin: 0 0 8px; font-size: 21px; font-weight: 700; }}
      #lp .areas p {{ margin: 0 0 14px; font-size: 15px; color: var(--lp-sub); }}
      #lp .areas ul {{ list-style: none; margin: 0; padding: 0; display: grid; grid-template-columns: repeat(auto-fill, minmax(7.5em, 1fr)); gap: 8px; }}
      #lp .areas a {{ display: block; padding: 10px 12px; background: var(--card); border-radius: 12px; color: var(--ink); text-decoration: none; font-size: 15px; }}
    </style>
    <h2>地域から探す</h2>
    <p>東京の14区は、町名から丁目ごとのゴミの日を見られます。</p>
    <ul>{items}</ul>
  </div></section>
<!-- AREAS:END -->"""


AREAS_RE = re.compile(r"<!-- AREAS:START.*?<!-- AREAS:END -->", re.S)


def update_lp(wards: list[Ward]) -> str:
    p = GOMI / "index.html"
    s = p.read_text(encoding="utf-8")
    block = areas_block(wards)
    if AREAS_RE.search(s):
        s = AREAS_RE.sub(lambda _: block, s, count=1)
    else:
        anchor = '  <section class="faq">'
        if anchor not in s:
            raise SystemExit("gomi/index.html に <section class=\"faq\"> が見つからない")
        s = s.replace(anchor, block + "\n\n" + anchor, 1)
    return s


# ============================================================
# sitemap.xml（/gomi/<区>/ と /gomi/<区>/<町>/ の行だけ）
# ============================================================
SUBPAGE_RE = re.compile(r"<loc>https://tagc\.works/gomi/[a-z0-9-]+/(?:[a-z0-9-]+/)?</loc>")


def update_sitemap(urls: list[str]) -> str:
    p = SITE / "sitemap.xml"
    lines = p.read_text(encoding="utf-8").split("\n")
    kept = [l for l in lines if not SUBPAGE_RE.search(l)]
    add = [f"<url><loc>{u}</loc><changefreq>monthly</changefreq></url>" for u in urls]
    anchor = next((i for i, l in enumerate(kept) if "<loc>https://tagc.works/gomi/terms.html</loc>" in l), None)
    if anchor is None:
        anchor = next(i for i, l in enumerate(kept) if "</urlset>" in l) - 1
    return "\n".join(kept[:anchor + 1] + add + kept[anchor + 1:])


# ============================================================
# 書き出し
# ============================================================
def keep_series(path: Path, html_text: str) -> str:
    """すでにあるページの帯（SERIES）の中身を引き継ぐ（このスクリプトだけを流しても帯が消えないように）"""
    if path.exists():
        m = SERIES_RE.search(path.read_text(encoding="utf-8"))
        if m:
            return html_text.replace(EMPTY_SERIES, m.group(0), 1)
    return html_text


def _save(path: Path, text: str, check: bool, changed: list[str]) -> None:
    old = path.read_text(encoding="utf-8") if path.exists() else None
    if old == text:
        return
    changed.append(path.relative_to(SITE).as_posix())
    if check:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    # マウント越しでも壊れないように、unlink せず truncate して書く（hannya と同じ）
    with open(path, "r+" if path.exists() else "w", encoding="utf-8") as f:
        f.write(text)
        f.truncate()


def check_areas_json(wards: list[Ward]) -> None:
    """gomi/areas.json（短いリンクと「次のゴミの日」が読む）がデータと同じ版か"""
    table = json.loads((GOMI / "areas.json").read_text(encoding="utf-8"))
    dv = {w["c"][:5]: w["dv"] for w in table["wards"]}
    for w in wards:
        if dv.get(w.code5) != w.version:
            raise SystemExit(f"gomi/areas.json の {w.name} が {dv.get(w.code5)}（データは {w.version}）。"
                             "先に Gomi/Tools/web_areas/export.sh を流す")
        missing = [a.sid for a in w.areas if a.sid not in table["areas"]]
        if missing:
            raise SystemExit(f"gomi/areas.json に {w.name} の地区ID が無い（{missing[:3]}…）。先に export.sh を流す")


def today_jst() -> dt.date:
    return (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=9)).date()


def build(today: dt.date, check: bool = False) -> dict:
    wards = load_wards()
    check_areas_json(wards)
    changed: list[str] = []
    pages: list[tuple[Path, str]] = []
    urls: list[str] = []
    for w in wards:
        pages.append((GOMI / w.slug / "index.html", page_ward(w, wards, today)))
        urls.append(f"{BASE}/{w.slug}/")
        for t in w.towns:
            pages.append((GOMI / w.slug / t.slug / "index.html", page_town(t, today)))
            urls.append(f"{BASE}/{w.slug}/{t.slug}/")
    for path, text in pages:
        _save(path, keep_series(path, text), check, changed)
    _save(GOMI / "town.js", town_js(), check, changed)
    _save(GOMI / "index.html", update_lp(wards), check, changed)
    _save(SITE / "sitemap.xml", update_sitemap(urls), check, changed)

    # 作っていないのに残っているページ（データから町が消えたなど）。★消すのは人が見てから
    made = {p.parent for p, _ in pages}
    stray = sorted(p.parent.relative_to(SITE).as_posix() for p in GOMI.glob("*/index.html")
                   if p.parent not in made) + \
        sorted(p.parent.relative_to(SITE).as_posix() for p in GOMI.glob("*/*/index.html")
               if p.parent not in made and p.parent.parent.name not in ("tools", "lp"))
    return {"wards": wards, "pages": pages, "changed": changed, "stray": stray}


def main() -> int:
    check = "--check" in sys.argv
    today = today_jst()
    r = build(today, check)
    wards = r["wards"]
    n_town = sum(len(w.towns) for w in wards)
    print(f"超シンプルゴミの日 区・町のページ（{today.isoformat()} 時点）")
    print(f"  区 {len(wards)} ／ 町 {n_town} ／ 地区 {sum(len(w.areas) for w in wards)}")
    notes = [(w.name, n) for w in wards for n in w.slug_notes]
    if notes:
        print("\n  ローマ字で迷った町:")
        for wn, n in notes:
            print(f"    {wn} {n}")
    print("\n  年末年始のまとめ（区のページ）:")
    for w in wards:
        kind, line = ward_year_end_line(w, today)
        print(f"    {w.name:　<4} {kind:7} {line}")
    soon = [(w, (w.period_end - today).days) for w in wards if (w.period_end - today).days < 30]
    print("\n  表の期間の終わりまで30日を切った区:" + ("" if soon else " なし"))
    for w, n in soon:
        print(f"    {w.name} {w.period_label} " + (f"あと {n} 日" if n >= 0 else f"{-n} 日前に終わっている"))
    if r["stray"]:
        print("\n  ⚠️ データに無いのに残っているページ（人が見てから消す）:")
        for p in r["stray"]:
            print(f"    {p}")
    print()
    if not r["changed"]:
        print("すべて最新。やることなし。")
        return 0
    verb = "差分あり" if check else "書き換え"
    print(f"{len(r['changed'])} ファイル {verb}")
    if check:
        return 1
    print("\n次: python3 tools/build_series.py → python3 tools/build_footer.py")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
