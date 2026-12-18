#!/usr/bin/env python3
"""
gomi/tools/build_pages.py のテスト（ファイルは書かない）

  python3 gomi/tools/test_build_pages.py

- 渋谷区 上原1丁目の表が、アプリの答え（Gomi/Tools/web_answers/shibuya-answers.json）と同じ曜日になる
- 品川区・荒川区で、12/31〜1/3 は収集なし（いつもの曜日なら「お休み」）、12/29・12/30 は表どおり
- unknownPeriods があると「まだ公表されていません」が出て、日付を推測しない
- 表の期間を過ぎると、ページの先頭に注意が出る
"""
import base64
import copy
import datetime as dt
import json
import re
import sys
import unittest
import zlib
from pathlib import Path

sys.dont_write_bytecode = True   # __pycache__ を作らない（deploy.sh の git add -A に混ざるため）
sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_pages as B  # noqa: E402

TODAY = dt.date(2026, 12, 15)
ANSWERS = B.WORKSPACE / "Gomi" / "Tools" / "web_answers" / "shibuya-answers.json"

READINGS = B.load_readings()
WARDS = {w.slug: w for w in B.load_wards(READINGS)}


def ward_with(slug: str, **changes) -> "B.Ward":
    """データを変えた区（テスト用）"""
    w = WARDS[slug]
    raw = copy.deepcopy(w.raw)
    raw.update(changes)
    return B.Ward(raw, w.slug, w.code5, w.mun, READINGS.get(w.code5, {}))


def town(w, name):
    return next(t for t in w.towns if t.name == name)


def text_of(html_text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html_text))


class TestTable(unittest.TestCase):
    def test_uehara_1_matches_app_answers(self):
        data = json.loads(ANSWERS.read_text(encoding="utf-8"))
        payload = None
        for c in data["cases"]:
            frag = c["link"].split("#d=")[1]
            p = json.loads(zlib.decompress(base64.urlsafe_b64decode(frag + "=" * (-len(frag) % 4)), -15))
            if p.get("id") == "131130:上原 1丁目":
                payload = p
                break
        self.assertIsNotNone(payload, "答えに上原1丁目が無い")
        expect = [B.Rule({"name": r["n"], "weekdays": r["w"], "nth": r["t"], "biweeklyFrom": r.get("b")}, None)
                  for r in payload["r"]]
        expect_text = {n: B.freq_text(n, expect) for n in B.kind_names(expect)}

        w = WARDS["shibuya"]
        t = town(w, "上原")
        area = next(a for a in t.areas if a.range == "1丁目")
        got_text = {n: B.freq_text(n, area.rules) for n in B.kind_names(area.rules)}
        self.assertEqual(got_text, expect_text)
        self.assertEqual(expect_text["可燃ごみ"], "毎週 水・土")

        # ページの表の行にも、その文がそのまま出ている
        html_text = B.page_town(t, TODAY)
        row = re.search(r'<tr><th scope="row">1丁目</th>(.*?)</tr>', html_text).group(1)
        for name, f in expect_text.items():
            self.assertIn(f'<td data-k="{name}">{f}</td>', row)

    def test_merge_same_name(self):
        rules = [B.Rule({"name": "びん・缶、古紙", "weekdays": [4], "nth": [2, 4]}, None),
                 B.Rule({"name": "びん・缶、古紙", "weekdays": [0], "nth": [3]}, None)]
        self.assertEqual(B.freq_text("びん・缶、古紙", rules), "毎月 第2・第4木曜／第3日曜")


class TestYearEnd(unittest.TestCase):
    def check_ward(self, slug):
        w = WARDS[slug]
        first, last = B.season(TODAY)
        holiday_seen = collect_29_30 = 0
        for c, rules in w.courses.items():
            r = B.year_end(w, rules, TODAY)
            self.assertEqual(r["status"], "ok", f"{slug} コース{c}")
            days = dict(r["days"])
            for d in B._days(dt.date(2026, 12, 31), dt.date(2027, 1, 3)):
                # 12/31〜1/3 は収集なし。いつもの曜日なら「お休み」
                if any(x.usually(d) for x in rules):
                    self.assertEqual(days.get(d), B.YEAR_END_TEXT, f"{slug} コース{c} {d}")
                    holiday_seen += 1
                else:
                    self.assertNotIn(d, days, f"{slug} コース{c} {d}")
            for d in (dt.date(2026, 12, 29), dt.date(2026, 12, 30)):
                # 表どおり（表の日付・いつもの曜日から出す種類と同じ）
                names = []
                for x in rules:
                    if x.collects(d) and x.name not in names:
                        names.append(x.name)
                if names:
                    self.assertEqual(days.get(d), "・".join(names), f"{slug} コース{c} {d}")
                    collect_29_30 += 1
                else:
                    self.assertNotEqual(days.get(d, ""), "・".join(names) or None)
        self.assertGreater(holiday_seen, 0)
        # 一律の「お休み」ではない（12/29・12/30 に集めるコースがある）
        self.assertGreater(collect_29_30, 0)

    def test_shinagawa(self):
        self.check_ward("shinagawa")

    def test_arakawa(self):
        self.check_ward("arakawa")

    def test_unknown_period_is_not_guessed(self):
        w = ward_with("shibuya", unknownPeriods=["2026-12-29/2027-01-04"])
        t = town(w, "上原")
        page = B.page_town(t, TODAY)
        sec = re.search(r'<section class="box" id="nenmatsu">(.*?)</section>', page, re.S).group(1)
        self.assertIn("年末年始の予定はまだ公表されていません", sec)
        self.assertNotIn("お休み", sec)
        self.assertNotIn("から", text_of(sec).replace("のページで確かめる", ""))
        self.assertIsNone(re.search(r"\d+/\d+（", sec), "日付を出している")
        kind, line = B.ward_year_end_line(w, TODAY)
        self.assertEqual(kind, "unknown")
        self.assertIn("まだ公表されていません", B.page_ward(w, list(WARDS.values()), TODAY))

    def test_season_position(self):
        t = town(WARDS["shibuya"], "上原")
        for today, on_top in ((dt.date(2026, 12, 1), True), (dt.date(2027, 1, 10), True),
                              (dt.date(2027, 1, 11), False), (dt.date(2026, 11, 30), False)):
            page = B.page_town(t, today)
            self.assertEqual(page.index('id="nenmatsu"') < page.index('id="youbi"'), on_top, today)


class TestTitle(unittest.TestCase):
    """町のページの title（12/1〜1/10 は年末年始、それ以外は品目）。og:title も同じ"""

    IN_SEASON = (dt.date(2026, 12, 1), TODAY, dt.date(2027, 1, 10))
    OFF_SEASON = (dt.date(2026, 11, 30), dt.date(2027, 1, 11))

    def check_title(self, t, today, expect):
        page = B.page_town(t, today)
        self.assertEqual(re.findall(r"<title>(.*?)</title>", page), [expect], today)
        self.assertEqual(re.findall(r'<meta property="og:title" content="([^"]*)">', page), [expect], today)

    def test_chome(self):
        t = town(WARDS["shibuya"], "上原")
        self.assertFalse(t.has_banchi())
        for d in self.IN_SEASON:
            self.check_title(t, d, "渋谷区 上原のゴミの日（収集日）｜年末年始と丁目ごとの曜日")
        for d in self.OFF_SEASON:
            self.check_title(t, d, "渋谷区 上原のゴミの日（収集日）｜可燃ごみ・不燃ごみ・資源の曜日")

    def test_banchi(self):
        t = next(t for w in WARDS.values() for t in w.towns if t.has_banchi())
        head = f"{t.ward.name} {t.name}のゴミの日（収集日）｜"
        for d in self.IN_SEASON:
            self.check_title(t, d, head + "年末年始と丁目・番地ごとの曜日")
        for d in self.OFF_SEASON:
            self.check_title(t, d, head + "・".join(t.title_kinds()) + "の曜日")

    def test_no_chome(self):
        # 丁目にも番地にも分かれない町
        t = town(WARDS["chuo"], "明石町")
        self.assertFalse(t.has_chome() or t.has_banchi())
        for d in self.IN_SEASON:
            self.check_title(t, d, "中央区 明石町のゴミの日（収集日）｜年末年始と収集の曜日")
        for d in self.OFF_SEASON:
            self.check_title(t, d, "中央区 明石町のゴミの日（収集日）｜" + "・".join(t.title_kinds()) + "の曜日")
        # 丁目は無いが番地で分かれる町は、番地の形のまま
        t = town(WARDS["chuo"], "日本橋小伝馬町")
        self.check_title(t, TODAY, "中央区 日本橋小伝馬町のゴミの日（収集日）｜年末年始と丁目・番地ごとの曜日")

    def test_unique(self):
        for d in (TODAY, self.OFF_SEASON[1]):
            titles = [re.search(r"<title>(.*?)</title>", B.page_town(t, d)).group(1)
                      for w in WARDS.values() for t in w.towns]
            self.assertEqual(len(titles), len(set(titles)), d)


class TestExpired(unittest.TestCase):
    def test_banner_after_period(self):
        w = ward_with("shibuya", period="2025-10/2026-11")
        self.assertTrue(w.expired(TODAY))
        t = town(w, "上原")
        page = B.page_town(t, TODAY)
        h1 = page.index("<h1>")
        notice = page.index("この区の表は2026年11月までです。新しい表は区のページで確かめてください")
        self.assertLess(notice, h1)
        # 曜日の表は残す
        self.assertIn("毎週 水・土", page)
        self.assertIn("この区の表は2026年11月まで", B.page_ward(w, list(WARDS.values()), TODAY))

    def test_no_banner_in_period(self):
        page = B.page_town(town(WARDS["shibuya"], "上原"), TODAY)
        self.assertNotIn("この区の表は", page)


class TestSlug(unittest.TestCase):
    def test_examples(self):
        sl = {t.name: t.slug for w in WARDS.values() for t in w.towns}
        self.assertEqual(sl["上原"], "uehara")
        self.assertEqual(sl["神宮前"], "jingumae")
        self.assertEqual(sl["西原"], "nishihara")
        self.assertEqual(sl["日本橋本町"], "nihombashi-honcho")

    def test_unique_and_safe(self):
        for w in WARDS.values():
            slugs = [t.slug for t in w.towns]
            self.assertEqual(len(slugs), len(set(slugs)), w.name)
            for s in slugs:
                self.assertRegex(s, r"^[a-z0-9]+(-[a-z0-9]+)*$")


class TestWords(unittest.TestCase):
    def test_banned_words(self):
        wards = list(WARDS.values())
        pages = [B.page_ward(w, wards, TODAY) for w in wards]
        pages += [B.page_town(t, TODAY) for w in wards for t in w.towns[:5]]
        for p in pages:
            body = text_of(p.split("<body>")[1].split("<!-- SERIES:START")[0])
            for word in ("無料", "値段", "全国", "必ず", "広告なし"):
                self.assertNotIn(word, body)


class TestAppLink(unittest.TestCase):
    """アプリへの導線（h1 の下の1行・案内の箱・家族に送る）の位置と文"""

    def setUp(self):
        self.town_page = B.page_town(town(WARDS["shibuya"], "上原"), TODAY)
        self.ward_page = B.page_ward(WARDS["shibuya"], list(WARDS.values()), TODAY)

    def order(self, page, *marks):
        pos = [page.index(m) for m in marks]
        self.assertEqual(pos, sorted(pos), marks)

    def test_town_line_under_h1(self):
        line = '<p class="applink"><a href="' + B.store_links.attr(B.APPSTORE) + '">上原のゴミの日を、前の日の夜8時にお知らせ（iPhoneアプリ）›</a></p>'
        self.assertIn("のゴミの日</h1>\n" + line, self.town_page)

    def test_town_box_after_table(self):
        p = self.town_page
        self.order(p, '<table class="rules"', '<section class="box app">', 'id="next"', "出典と期間")
        # 表の節が閉じたすぐ後ろが箱
        self.assertIn('</section>\n<section class="box app">', p)
        box = p.split('<section class="box app">')[1].split("</section>")[0]
        self.assertIn("<p>上原のゴミの日を、前の日の夜8時にお知らせします</p>", box)
        self.assertIn('<p class="small">郵便番号から地区を選ぶだけ。アカウント不要</p>', box)
        self.assertNotIn("家族に送る", box)

    def test_share_inside_next(self):
        nxt = self.town_page.split('<section class="box" id="next"')[1].split("</section>")[0]
        self.assertIn('id="nextOut"', nxt)
        self.order(nxt, 'id="nextOut"', 'id="share"')
        self.assertIn('<a id="shareLink" href="#">この丁目のゴミの日を家族に送る ›</a>', nxt)
        self.assertEqual(self.town_page.count('id="share"'), 1)
        self.assertEqual(self.town_page.count('id="shareLink"'), 1)

    def test_ward_line_and_box(self):
        p = self.ward_page
        self.assertIn("収集日がわかります。</p>\n" + '<p class="applink">', p)
        self.assertIn("渋谷区のゴミの日を、前の日の夜8時にお知らせ（iPhoneアプリ）›", p)
        self.order(p, "<h2>町名から探す</h2>", '<section class="box app">', "<h2>出典と期間</h2>")
        self.assertIn("<p>渋谷区のゴミの日を、前の日の夜8時にお知らせします</p>", p)

    def test_no_line_when_expired(self):
        w = ward_with("shibuya", period="2025-10/2026-11")
        t = town(w, "上原")
        for p in (B.page_town(t, TODAY), B.page_ward(w, list(WARDS.values()), TODAY)):
            self.assertNotIn('class="applink"', p)
            self.assertIn('<section class="box app">', p)

    def test_one_banner(self):
        for p in (self.town_page, self.ward_page):
            self.assertEqual(p.count('name="apple-itunes-app"'), 1)
            self.assertIn('<meta name="apple-itunes-app" content="app-id=6844425080', p)

    def test_no_area_in_links(self):
        # 選んだ丁目・地区 ID をリンクにもバナーにも入れない
        for href in re.findall(r'href="(https://apps\.apple\.com[^"]*)"', self.town_page):
            self.assertNotIn("131130", href)
            self.assertNotIn("#", href)


if __name__ == "__main__":
    unittest.main(verbosity=2)
