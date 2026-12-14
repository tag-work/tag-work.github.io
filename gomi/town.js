// ★gomi/tools/build_pages.py の生成物。手で直さない。
// 前半は gomi/index.html の <script id="gomi-core">（GomiCore を写したもの）をそのまま写している。
var GomiCore = (function () {
  "use strict";

  var WEEKDAY_NAMES = ["日", "月", "火", "水", "木", "金", "土"];
  var DEFAULT_DEADLINE_MINUTES = 8 * 60; // NextPickup.defaultDeadlineMinutes
  var SEARCH_DAYS = 62;                  // NextPickup.searchDays
  var UPCOMING_COUNT = 4;                // HomeSummary.upcomingCount
  var TEXT = {
    yearEndHoliday: "お休み（年末年始）",
    yearEndCheck: "年末年始は区・市のお知らせを確かめてください",
    unknownPeriod: "年末年始の予定はまだ入っていません。区のページで確かめてください",
    unknownPeriodShort: "年末年始の予定はまだ入っていません",
    nothing: "曜日を入れてください",
    partlyEarly: "一部の地域は朝7時30分まで"
  };

  // ── CivilDate（1970-01-01 からの日数で持つ。Howard Hinnant の days_from_civil） ──
  function ordinal(y, m, d) {
    y = m <= 2 ? y - 1 : y;
    var era = Math.floor((y >= 0 ? y : y - 399) / 400);
    var yoe = y - era * 400;
    var mp = (m + 9) % 12;
    var doy = Math.floor((153 * mp + 2) / 5) + d - 1;
    var doe = yoe * 365 + Math.floor(yoe / 4) - Math.floor(yoe / 100) + doy;
    return era * 146097 + doe - 719468;
  }
  function fromOrdinal(n) {
    var z = n + 719468;
    var era = Math.floor((z >= 0 ? z : z - 146096) / 146097);
    var doe = z - era * 146097;
    var yoe = Math.floor((doe - Math.floor(doe / 1460) + Math.floor(doe / 36524) - Math.floor(doe / 146096)) / 365);
    var doy = doe - (365 * yoe + Math.floor(yoe / 4) - Math.floor(yoe / 100));
    var mp = Math.floor((5 * doy + 2) / 153);
    var d = doy - Math.floor((153 * mp + 2) / 5) + 1;
    var m = mp < 10 ? mp + 3 : mp - 9;
    var y = yoe + era * 400 + (m <= 2 ? 1 : 0);
    return { y: y, m: m, d: d, n: n };
  }
  function date(y, m, d) { return fromOrdinal(ordinal(y, m, d)); }
  function addDays(dt, k) { return fromOrdinal(dt.n + k); }
  function weekday(dt) { return (((dt.n + 4) % 7) + 7) % 7; } // 0=日
  function nthWeekday(dt) { return Math.floor((dt.d - 1) / 7) + 1; }
  function pad2(x) { return x < 10 ? "0" + x : String(x); }
  function monthKey(y, m) { return String(y).padStart(4, "0") + "-" + pad2(m); }
  function shortLabel(dt) { return dt.m + "/" + dt.d + "（" + WEEKDAY_NAMES[weekday(dt)] + "）"; }
  function ymValue(y, m) { return y * 12 + (m - 1); }
  /** "2026-12" → 年月の数。形が違えば null（YearMonth(key:)） */
  function parseMonthKey(key) {
    var parts = key.split("-").filter(function (s) { return s.length > 0; });
    if (parts.length !== 2) return null;
    var y = swiftInt(parts[0]), m = swiftInt(parts[1]);
    if (y === null || m === null || m < 1 || m > 12) return null;
    return ymValue(y, m);
  }
  /** Swift の Int("…") と同じく、符号つきの数字だけを読む */
  function swiftInt(s) { return /^[+-]?[0-9]+$/.test(s) ? parseInt(s, 10) : null; }

  // ── Rule・Schedule ──
  function collects(rule, dt) {
    var key = monthKey(dt.y, dt.m);
    if (Object.prototype.hasOwnProperty.call(rule.dates, key)) return rule.dates[key].indexOf(dt.d) >= 0;
    return usuallyCollects(rule, dt);
  }
  /** 表の日付を見ずに、いつもの曜日なら集める日か（Rule.usuallyCollects。年末年始の「お休み」を出すかどうか） */
  function usuallyCollects(rule, dt) {
    if (rule.weekdays.indexOf(weekday(dt)) < 0) return false;
    // 隔週＝起点の日の週（日曜はじまり）から数えて偶数週（Rule.collects）
    if (rule.biweekly !== null) {
      var weeks = ((dt.n - weekday(dt)) - (rule.biweekly.n - weekday(rule.biweekly))) / 7;
      return weeks % 2 === 0;
    }
    return rule.nth.length === 0 || rule.nth.indexOf(nthWeekday(dt)) >= 0;
  }
  /** "2026-12-09" → 日付。形が違えば null（CivilDate(key:)） */
  function parseDayKey(key) {
    var parts = key.split("-").filter(function (s) { return s.length > 0; })
      .map(swiftInt).filter(function (v) { return v !== null; });
    if (parts.length !== 3 || parts[1] < 1 || parts[1] > 12) return null;
    var last = addDays(date(parts[1] === 12 ? parts[0] + 1 : parts[0], parts[1] === 12 ? 1 : parts[1] + 1, 1), -1).d;
    if (parts[2] < 1 || parts[2] > last) return null;
    return date(parts[0], parts[1], parts[2]);
  }
  function isYearEnd(dt) { return (dt.m === 12 && dt.d >= 29) || (dt.m === 1 && dt.d <= 3); }

  /** その日（Schedule.day）。{kind:"pickup", rules} / "none" / "yearEndHoliday" / "yearEndCheck" / "unknownPeriod" / {kind:"notYet", from} */
  function day(schedule, dt) {
    if (schedule.through !== null && ymValue(dt.y, dt.m) > schedule.through) {
      return { kind: "notYet", from: schedule.through + 1 };
    }
    var found;
    if (schedule.through !== null) {
      // 収録データの地域は区の表どおり（決めごと13）。まだ公表されていない期間は推測で出さない
      if (schedule.unknown.some(function (r) { return r.first.n <= dt.n && dt.n <= r.last.n; })) return { kind: "unknownPeriod" };
      found = schedule.rules.filter(function (r) { return collects(r, dt); });
      if (found.length) return { kind: "pickup", rules: found };
      if (isYearEnd(dt) && schedule.rules.some(function (r) { return usuallyCollects(r, dt); })) return { kind: "yearEndHoliday" };
      return { kind: "none" };
    }
    if (isYearEnd(dt)) return { kind: "yearEndCheck" };
    found = schedule.rules.filter(function (r) { return collects(r, dt); });
    return found.length ? { kind: "pickup", rules: found } : { kind: "none" };
  }
  function wouldCollect(schedule, dt) {
    return schedule.rules.some(function (r) { return collects(r, dt) || usuallyCollects(r, dt); });
  }
  function notYetText(fromValue) {
    return (fromValue % 12 + 1) + "月からの予定はまだ入っていません。区のページで確かめてください";
  }

  // ── NextPickup ──
  function deadlineMinutes(text) {
    if (typeof text !== "string") return DEFAULT_DEADLINE_MINUTES;
    var parts = text.split(":").filter(function (s) { return s.length > 0; });
    if (parts.length !== 2) return DEFAULT_DEADLINE_MINUTES;
    var h = swiftInt(parts[0]), m = swiftInt(parts[1]);
    if (h === null || m === null || h < 0 || h > 23 || m < 0 || m > 59) return DEFAULT_DEADLINE_MINUTES;
    return h * 60 + m;
  }
  function deadlineText(text) {
    var minutes = deadlineMinutes(text);
    var h = Math.floor(minutes / 60), m = minutes % 60;
    var time = m === 0 ? h + "時" : m === 30 ? h + "時半" : h + "時" + m + "分";
    return "朝" + time + "までに出す";
  }
  function findNext(schedule, now, deadline) {
    var today = now.date;
    if (now.minutes < deadlineMinutes(deadline)) {
      var t = day(schedule, today);
      if (t.kind === "pickup") return { kind: "pickup", date: today, rules: t.rules, today: true };
      if (t.kind === "notYet") return { kind: "notYet", from: t.from };
    }
    for (var k = 1; k <= SEARCH_DAYS; k++) {
      var dt = addDays(today, k);
      var x = day(schedule, dt);
      if (x.kind === "pickup") return { kind: "pickup", date: dt, rules: x.rules, today: false };
      if (x.kind === "notYet") return { kind: "notYet", from: x.from };
    }
    return { kind: "nothing" };
  }

  // ── HomeSummary（お知らせの1行は除く。ブラウザは知らせないため） ──
  /** 画面に出す文字のまま返す。Gomi/Tools/web_answers/main.swift の answer() と同じ形 */
  function summary(schedule, now, deadline, partlyEarly) {
    var hero = findNext(schedule, now, deadline);
    var heroOut;
    if (hero.kind === "pickup") {
      heroOut = {
        kind: "pickup",
        line: shortLabel(hero.date) + " " + deadlineText(deadline),
        // 締め切りの下に小さく（ScheduleText.partlyEarly）
        early: partlyEarly ? TEXT.partlyEarly : null,
        today: hero.today,
        rules: hero.rules.map(function (r) { return { n: r.name, c: r.contents }; })
      };
    } else if (hero.kind === "notYet") {
      heroOut = { kind: "notYet", text: notYetText(hero.from) };
    } else {
      heroOut = { kind: "nothing", text: TEXT.nothing };
    }

    // 一覧の1行は [左の日付, 右の文] 。まだ公表されていない期間の行だけ3つめに true（押すと区のページ）。
    // まだ公表されていない期間は日ごとに並べず、期間で1行（「12/29〜1/4」。HomeSummary と同じ）
    var rows = []; // { n: その日, row: [...], range: 期間 | null }
    function rangeOf(dt) {
      for (var k = 0; k < schedule.unknown.length; k++) {
        var r = schedule.unknown[k];
        if (r.first.n <= dt.n && dt.n <= r.last.n) return r;
      }
      return null;
    }
    function rangeRow(list, dt) {
      var r = rangeOf(dt);
      if (!r || list.some(function (x) { return x.range === r; })) return null;
      return { n: dt.n, range: r, row: [r.first.m + "/" + r.first.d + "〜" + r.last.m + "/" + r.last.d, TEXT.unknownPeriodShort, true] };
    }
    if (hero.kind !== "notYet") {
      var dt = hero.kind === "pickup" ? addDays(hero.date, 1) : addDays(now.date, 1);
      for (var i = 0; i < SEARCH_DAYS; i++) {
        if (rows.length < UPCOMING_COUNT) {
          var x = day(schedule, dt);
          if (x.kind === "pickup") {
            rows.push({ n: dt.n, range: null, row: [shortLabel(dt), x.rules.map(function (r) { return r.name; }).join("・")] });
          } else if (x.kind === "yearEndHoliday" && wouldCollect(schedule, dt)) {
            rows.push({ n: dt.n, range: null, row: [shortLabel(dt), TEXT.yearEndHoliday] });
          } else if (x.kind === "yearEndCheck" && wouldCollect(schedule, dt)) {
            rows.push({ n: dt.n, range: null, row: [shortLabel(dt), TEXT.yearEndCheck] });
          } else if (x.kind === "unknownPeriod" && wouldCollect(schedule, dt)) {
            var one = rangeRow(rows, dt);
            if (one) rows.push(one);
          }
          if (x.kind === "notYet") break;
          dt = addDays(dt, 1);
        }
      }
    }

    // まだ公表されていない期間に当たるゴミの日が、主役の日より前にあれば先頭に出す（HomeSummary と同じ）
    if (hero.kind === "pickup") {
      var early = [];
      for (var e = addDays(now.date, 1); e.n < hero.date.n && early.length < UPCOMING_COUNT; e = addDays(e, 1)) {
        if (day(schedule, e).kind === "unknownPeriod" && wouldCollect(schedule, e)) {
          var first = rangeRow(early, e);
          if (first) early.push(first);
        }
      }
      var tail = rows.filter(function (x) { return !(x.range && early.some(function (y) { return y.range === x.range; })); });
      rows = early.concat(tail).slice(0, UPCOMING_COUNT);
    }
    var upcoming = rows.map(function (x) { return x.row; });

    var start = now.minutes < deadlineMinutes(deadline) ? now.date : addDays(now.date, 1);
    var monthly = [];
    // 帯（決めごと6）：その日が主役のカードか一覧の4件に入っているあいだは出さない（HomeSummary.monthlyBand と同じ）
    var shown = rows.map(function (x) { return x.n; });
    if (hero.kind === "pickup") shown.push(hero.date.n);
    schedule.rules.forEach(function (rule) {
      if (rule.nth.length !== 1) return; // Rule.isMonthly
      var d = start;
      for (var j = 0; j < SEARCH_DAYS + 31; j++) {
        var y = day(schedule, d);
        if (y.kind === "notYet") break;
        if (y.kind === "pickup" && y.rules.some(function (r) { return r.name === rule.name; })) {
          if (shown.indexOf(d.n) < 0) monthly.push(["次の" + rule.name + "の日", shortLabel(d)]);
          break;
        }
        d = addDays(d, 1);
      }
    });
    return { hero: heroOut, upcoming: upcoming, monthly: monthly };
  }

  // ── ShareCode（JSON → raw DEFLATE → base64url。読めなければ null） ──
  function isIntArray(a) {
    return Array.isArray(a) && a.every(function (x) { return typeof x === "number" && Number.isInteger(x); });
  }
  function isPlainObject(o) { return o !== null && typeof o === "object" && !Array.isArray(o); }

  /** 届いた JSON（文字列）を Payload に。ShareCode.payload と同じ決まりで弾く */
  function parsePayload(json) {
    var o;
    try { o = JSON.parse(json); } catch (e) { return null; }
    return parseObject(o);
  }
  function parseObject(o) {
    if (!isPlainObject(o) || o.v !== 1) return null;
    if (typeof o.a !== "string" || typeof o.c !== "string" || !Array.isArray(o.r)) return null;
    if (!o.r.every(isPlainObject)) return null;
    var rules = [];
    for (var i = 0; i < o.r.length; i++) {
      var one = o.r[i];
      if (typeof one.n !== "string" || !isIntArray(one.w)) return null;
      if (!one.w.every(function (w) { return w >= 0 && w <= 6; })) return null;
      var nth = isIntArray(one.t) ? one.t : [];
      if (!nth.every(function (t) { return t >= 1 && t <= 5; })) return null;
      // 隔週の起点（"b"。無ければ隔週ではない。読めなければリンクごと読めない）
      var biweekly = null;
      if (typeof one.b === "string") {
        biweekly = parseDayKey(one.b);
        if (biweekly === null) return null;
        nth = [];
      }
      var dates = {};
      if (isPlainObject(one.d) && Object.keys(one.d).every(function (k) { return isIntArray(one.d[k]); })) {
        dates = one.d;
      }
      rules.push({ name: one.n, contents: typeof one.c === "string" ? one.c : null, weekdays: one.w, nth: nth, biweekly: biweekly, dates: dates });
    }
    return {
      areaName: o.a,
      municipalityCode: o.c,
      areaID: typeof o.id === "string" ? o.id : null,
      dataVersion: typeof o.dv === "string" ? o.dv : null,
      deadline: typeof o.dl === "string" ? o.dl : null,
      rules: rules,
      // "dp":1 = 一部だけ朝7:30の町。無いリンク（前の形）は false
      partlyEarly: o.dp === 1,
      // "u" = 区がまだ公表していない期間 "2026-12-29/2027-01-04"。無いリンク（前の形）は空。読めないものは捨てる
      unknownPeriods: (Array.isArray(o.u) ? o.u : []).filter(function (k) { return typeof k === "string" && parseRange(k) !== null; })
    };
  }

  /** "2026-12-29/2027-01-04" → {first, last}。読めなければ null（DayRange(key:)） */
  function parseRange(key) {
    var parts = key.split("/");
    if (parts.length !== 2) return null;
    var a = parseDayKey(parts[0]), b = parseDayKey(parts[1]);
    if (a === null || b === null || a.n > b.n) return null;
    return { first: a, last: b };
  }

  /**
   * 短いリンク `#a=<地区ID>` → Payload（Step 6d）。`table` は gomi/areas.json（14区を1つにまとめたもの）。
   * アプリの Dataset.sharePayload と同じ中身に組み直して、#d= と同じ道（parseObject）で読む。知らない地区IDは null
   */
  function payloadFromAreas(table, id) {
    if (!isPlainObject(table) || table.v !== 1 || !isPlainObject(table.areas)) return null;
    if (!/^[0-9a-z]{10}$/.test(id) || !Object.prototype.hasOwnProperty.call(table.areas, id)) return null;
    var a = table.areas[id], w = table.wards[a[0]];
    if (!Array.isArray(a) || typeof a[5] !== "string") return null;
    if (!w || !Array.isArray(w.k) || !w.k[a[2]]) return null;
    // 地域名は「区＋町」（送った人のホームと同じ。表の地区名は出さない）
    var o = { v: 1, a: w.n + " " + a[5], c: w.c, id: w.c + ":" + a[1], dv: w.dv, r: w.k[a[2]], u: w.u };
    if (typeof a[3] === "string") o.dl = a[3];
    if (a[4] === 1) o.dp = 1;
    return parseObject(o);
  }

  /** `#d=…` の中身（base64url）→ Payload。読めなければ null。DecompressionStream が無ければ "unsupported" */
  async function decode(fragment) {
    if (typeof DecompressionStream === "undefined") return "unsupported";
    if (!fragment || !/^[A-Za-z0-9_-]+$/.test(fragment)) return null;
    try {
      var base64 = fragment.replace(/-/g, "+").replace(/_/g, "/");
      while (base64.length % 4 !== 0) base64 += "=";
      var binary = atob(base64);
      var bytes = new Uint8Array(binary.length);
      for (var i = 0; i < binary.length; i++) bytes[i] = binary.charCodeAt(i);
      var stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream("deflate-raw"));
      var json = await new Response(stream).text();
      return parsePayload(json);
    } catch (e) {
      return null;
    }
  }

  /**
   * 収録データの版（"dv"）→ 表の最後の月（Gomi/Data/<区>.json の period。Step 6c で14区）。
   * ★ブラウザ版は収録データを持たないので、表の期限だけをここに持つ。データの版を上げたら直す（check.mjs が見つける）
   */
  var PERIOD_END = {
    "13102-2026-01": "2027-03", "13105-2026-04": "2027-03", "13106-2026-04": "2027-03", "13108-2026-04": "2027-03",
    "13109-2026-04": "2027-03", "13111-2026-04": "2027-03", "13112-2026-12": "2027-12", "13113-2026-10": "2027-04",
    "13114-2026-04": "2027-03", "13115-2026-04": "2027-03", "13116-2026-04": "2027-03", "13118-2026-04": "2027-03",
    "13119-2026-04": "2027-03", "13120-2026-04": "2027-03"
  };

  /**
   * Payload → Schedule。
   * ★収録データの地域か、自分で入れた地域かを、届いた中身だけで決める（ブラウザ版は収録データを持たない）。
   *   地区ID（id）があり、データの版（dv）が上の表にある → 収録データの地域。表の期限 = その版の表の最後の月（アプリと同じ）。
   *   地区IDがあり、版が表に無く、表の日付（d）がある（前の版のリンク）→ 収録データの地域。表の期限 = d に出てくるいちばん後の月。
   *   それ以外 → 自分で入れた地域（表の期限なし・年末年始は「区・市のお知らせを確かめてください」）
   */
  function scheduleFor(payload) {
    var through = null;
    if (payload.areaID !== null && payload.dataVersion !== null && PERIOD_END[payload.dataVersion]) {
      through = parseMonthKey(PERIOD_END[payload.dataVersion]);
    } else if (payload.areaID !== null) {
      payload.rules.forEach(function (r) {
        Object.keys(r.dates).forEach(function (k) {
          var v = parseMonthKey(k);
          if (v !== null && (through === null || v > through)) through = v;
        });
      });
    }
    var unknown = through === null ? [] : (payload.unknownPeriods || []).map(parseRange).filter(function (r) { return r !== null; });
    return { rules: payload.rules, through: through, unknown: unknown };
  }

  /** いまの日本時間（{date, minutes}）。★ゴミの日は日本の暦で決まるので、端末の時間帯ではなく Asia/Tokyo で見る */
  function nowInJapan(at) {
    var parts = {};
    new Intl.DateTimeFormat("en-US", {
      timeZone: "Asia/Tokyo", year: "numeric", month: "numeric", day: "numeric",
      hour: "numeric", minute: "numeric", hourCycle: "h23"
    }).formatToParts(at || new Date()).forEach(function (p) { parts[p.type] = p.value; });
    return {
      date: date(+parts.year, +parts.month, +parts.day),
      minutes: (+parts.hour % 24) * 60 + (+parts.minute)
    };
  }
  /** "2026-12-08 07:59" → {date, minutes}（答え合わせ用） */
  function parseNow(text) {
    var m = /^(\d{4})-(\d{2})-(\d{2}) (\d{2}):(\d{2})$/.exec(text);
    return { date: date(+m[1], +m[2], +m[3]), minutes: +m[4] * 60 + (+m[5]) };
  }

  return {
    decode: decode, parsePayload: parsePayload, payloadFromAreas: payloadFromAreas, scheduleFor: scheduleFor, summary: summary,
    nowInJapan: nowInJapan, parseNow: parseNow
  };
})();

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
