"""あたまの たいそう：共通部分と ① 逆ストループの通しテスト（Playwright / python）

使い方:  python3 tests/test_stroop.py （kioku-no-heya などと同じ親フォルダに置く）
         python3 tests/test_stroop.py            （画面写真も shots/ に保存）
         python3 tests/test_stroop.py --no-shots
         python3 tests/test_stroop.py challenge widths   （名前の一部で しぼりこみ）
本物の時間で 30 秒のゲームを数回遊ぶので 3〜4 分かかります。
"""
import functools
import http.server
import json
import os
import socketserver
import sys
import threading
import time
import urllib.parse

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kyuppo_kit_pw  # キュッポ工房キットの読みこみを手元のファイルで返す（KYUPPO_KIT=off で読めない状態）
kyuppo_kit_pw.install()

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SHOTS = os.path.join(ROOT, "shots")
TAKE_SHOTS = "--no-shots" not in sys.argv
KEY = "atama.v1"
NORMAL = ["aka", "ao", "midori", "kiiro"]
HARD = ["aka", "ao", "midori", "kiiro", "kuro", "mizuiro"]

results = []
page_errors = []


def check(name, ok, detail=""):
    results.append((name, bool(ok), detail))
    print(("  OK  " if ok else "  NG  ") + name + (("  … " + str(detail)) if detail and not ok else ""))


# ---------- ローカルサーバー ----------
class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def start_server():
    # 4本のリポジトリを並べた親フォルダを配り、nou-tore は /nou-tore/ に（本番の Pages と同じ形）
    handler = functools.partial(Quiet, directory=os.path.dirname(ROOT))
    srv = socketserver.ThreadingTCPServer(("127.0.0.1", 0), handler)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, "http://127.0.0.1:%d/nou-tore/" % srv.server_address[1]


def new_page(browser, base, width=390, height=844, storage=None, init=None, touch=True):
    ctx = browser.new_context(viewport={"width": width, "height": height}, device_scale_factor=1,
                              has_touch=touch, locale="ja-JP", timezone_id="Asia/Tokyo")
    ctx.grant_permissions(["clipboard-read", "clipboard-write"], origin=base.split("/nou-tore")[0])
    if storage is not None:
        ctx.add_init_script("try{ if(!sessionStorage.getItem('__seeded')){ localStorage.setItem(%s,%s); sessionStorage.setItem('__seeded','1'); } }catch(e){}"
                            % (json.dumps(KEY), json.dumps(storage)))
    if init:
        ctx.add_init_script(init)
    pg = ctx.new_page()
    pg.on("pageerror", lambda e: page_errors.append("%s: %s" % (pg.url, e)))
    pg.on("console", lambda m: m.type == "error" and page_errors.append("%s console: %s" % (pg.url, m.text)))
    return ctx, pg


def shot(pg, name, full=False):
    if TAKE_SHOTS:
        os.makedirs(SHOTS, exist_ok=True)
        pg.screenshot(path=os.path.join(SHOTS, name), full_page=full)


def q(pg):
    return pg.evaluate("window.__stroop && __stroop.question()")


def wait_running(pg):
    pg.wait_for_function("window.__stroop && __stroop.running()", timeout=8000)


def press(pg, key, how="dispatch"):
    loc = pg.locator('#pad [data-color="%s"]' % key)
    if how == "tap":
        loc.tap()
    elif how == "click":
        loc.click()
    else:
        loc.dispatch_event("pointerdown")


def wrong_key(ans, keys):
    return [k for k in keys if k != ans][0]


def time_left(pg):
    return float(pg.inner_text("#timenum"))


def play_until_end(pg, keys, interval=220, wrong_every=0, seen=None):
    """終わるまで正解し続ける（wrong_every>0 なら n 問ごとに不正解）"""
    n = 0
    while pg.evaluate("__stroop.running()"):
        cur = q(pg)
        if cur is None:
            break
        if seen is not None:
            seen.add(cur["rule"])
        n += 1
        k = wrong_key(cur["answer"], keys) if (wrong_every and n % wrong_every == 0) else cur["answer"]
        try:
            press(pg, k)
        except Exception:
            break
        pg.wait_for_timeout(interval)
    pg.wait_for_selector("#scr-result:not([hidden])", timeout=8000)


def stored(pg):
    return pg.evaluate("JSON.parse(localStorage.getItem(%s)||'null')" % json.dumps(KEY))


def no_overflow(pg):
    return pg.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 0.5")


# ======================================================================
def test_top_and_first_play(browser, base):
    print("[1] トップ → ① → お手本 → 30秒プレイ → 結果")
    ctx, pg = new_page(browser, base)
    pg.goto(base + "index.html")
    cards = pg.locator(".card-link")
    check("トップにカードが4枚", cards.count() == 4)
    hrefs = [pg.get_attribute('a[data-game="%s"]' % g, "href") for g in ("memory", "domino", "hitofude")]
    check("②〜④は それぞれの URL へのリンク", hrefs == ["../kioku-no-heya/", "../keisan-domino/", "../hitofude/"] and pg.locator(".card-link.soon").count() == 0, hrefs)
    check("今日のチャレンジに日付", pg.inner_text("#ch-date").startswith("12/") or "/" in pg.inner_text("#ch-date"))
    body = pg.inner_text("body")
    check("健康効果をうたう言葉がない", not any(w in body for w in ["認知症", "脳年齢", "予防", "若返"]))
    shot(pg, "top.png")

    pg.click('a[data-game="stroop"]')
    pg.wait_for_selector("#tut:not([hidden])")
    check("最初の1回は お手本が出る", pg.is_visible("#tut"))
    pg.wait_for_timeout(1800)  # 「いみ」で あか を押すところ
    shot(pg, "tutorial.png")
    cap1 = pg.inner_text("#tut-cap")
    pg.wait_for_selector("#tut-actions:not([hidden])", timeout=9000)
    check("お手本：いみ→いろ の両方を見せる", "いみ" in cap1 and pg.get_attribute("#tut-rule", "data-rule") == "iro")
    pg.click("#tut-start")
    check("お手本を見たことを保存", stored(pg)["tutorial"].get("stroop") is True)
    wait_running(pg)

    # 正解 5 問（×1）→ 6 問目（×2）
    for i in range(5):
        press(pg, q(pg)["answer"], "tap" if i < 2 else "dispatch")
        pg.wait_for_timeout(120)
    check("正解5問で 50点", pg.inner_text("#score") == "50", pg.inner_text("#score"))
    press(pg, q(pg)["answer"], "click")  # PC のマウスでも
    pg.wait_for_timeout(120)
    check("6問目はコンボ倍率×2で 70点", pg.inner_text("#score") == "70", pg.inner_text("#score"))
    check("コンボ表示", "コンボ 6" in pg.inner_text("#combo") and "×2" in pg.inner_text("#combo"), pg.inner_text("#combo"))
    check("正解フラッシュ", "flash" in pg.get_attribute("#wordcard", "class"))

    # 不正解：コンボリセット・−2秒・揺れ
    t0 = time_left(pg)
    press(pg, wrong_key(q(pg)["answer"], NORMAL))
    pg.wait_for_timeout(60)
    t1 = time_left(pg)
    check("不正解で −2秒", 1.7 <= t0 - t1 <= 2.6, "%.1f → %.1f" % (t0, t1))
    check("不正解でコンボリセット", pg.inner_text("#combo") == "")
    check("不正解で画面が揺れる", "shake" in pg.get_attribute("#scr-play", "class"))
    check("得点は減らない", pg.inner_text("#score") == "70")

    # 切りかえ：「いみ」「いろ」の両方の画面写真
    seen_rules, shot_rules, swaps = set(), set(), 0
    prev = None
    for i in range(40):
        cur = q(pg)
        if cur is None:
            break
        seen_rules.add(cur["rule"])
        if prev and prev != cur["rule"]:
            swaps += 1
        prev = cur["rule"]
        if cur["rule"] not in shot_rules and i > 2:
            pg.wait_for_timeout(450)
            shot(pg, "play-%s.png" % cur["rule"])
            shot_rules.add(cur["rule"])
            label = pg.inner_text("#rule .rtext")
            check("お題「%s」の表示（文字・背景・アイコン）" % label,
                  label == {"imi": "いみ", "iro": "いろ"}[cur["rule"]] and pg.locator("#rule svg.ico").count() == 1
                  and pg.get_attribute("#wordcard", "data-rule") == cur["rule"])
        press(pg, cur["answer"])
        pg.wait_for_timeout(150)
    check("お題が「いみ」「いろ」で切りかわる", seen_rules == {"imi", "iro"} and swaps >= 2, "swaps=%d" % swaps)
    word = pg.locator("#word")
    check("文字の色と意味が違う（ストループ）", word.get_attribute("data-meaning") != word.get_attribute("data-ink"))
    check("色の見分けサポート オフ（はじめ）：形のしるしは出さない", pg.is_hidden("#wshape") and pg.locator("#pad .cbtn svg.shape").first.is_hidden())
    check("ボタンに色の名前", pg.locator("#pad .cname").count() == 4)

    play_until_end(pg, NORMAL, wrong_every=7)
    check("30秒で結果画面へ", pg.is_visible("#scr-result"))
    acc = pg.inner_text("#res-acc")
    avg = pg.inner_text("#res-avg")
    check("結果に正答率", acc.endswith("%") and 0 < int(acc[:-1]) < 100, acc)
    check("結果に平均回答時間", "秒" in avg, avg)
    check("はじめての記録の表示", "はじめて" in pg.inner_text("#res-score"))
    check("グラフ（SVG）", pg.locator("#res-graph svg.spark").count() == 1 and pg.locator("#res-graph .pt.now").count() == 1)
    check("スタンプを押した", "スタンプを おしました" in pg.inner_text("#scr-result"))
    st = stored(pg)
    today = pg.evaluate("NT.today()")
    check("記録を保存（ベスト・前回・日ごと）", st["games"]["stroop"]["modes"]["normal"]["best"] > 0
          and st["games"]["stroop"]["modes"]["normal"]["daily"].get(today) is not None
          and st["games"]["stroop"]["modes"]["normal"]["last"]["acc"] > 0)
    check("スタンプを保存", "stroop" in st["stamps"].get(today, []))
    check("今日の日付は JST", today == pg.evaluate("""(function(){var t=new Date(Date.now()+9*3600e3);return t.toISOString().slice(0,10)})()"""))
    shot(pg, "result-first.png")

    # 共有
    text = pg.inner_text("#share-text")
    href = pg.get_attribute("#share-line", "href")
    check("LINE共有URL", href.startswith("https://line.me/R/share?text="))
    check("LINE共有の中身が共有文と同じ", urllib.parse.unquote(href.split("text=", 1)[1]) == text)
    check("共有文に点と絵文字", "点" in text and "🟩" in text and "あたまの たいそう" in text, text)
    pg.click("#share-copy")
    pg.wait_for_selector("#toast.show")
    check("コピーできた", pg.inner_text("#toast") == "コピーしました", pg.inner_text("#toast"))
    try:
        clip = pg.evaluate("navigator.clipboard.readText()")
        check("クリップボードに共有文", clip == text)
    except Exception as e:  # 環境によっては読めない
        check("クリップボードに共有文（読めず省略）", True, str(e))

    # スタンプカード
    pg.click("#res-stamps")
    pg.wait_for_selector("#stampcard:not([hidden])")
    pg.wait_for_timeout(2200)  # 開くアニメーションとトーストが終わるまで
    check("スタンプカードに今日の押印", pg.locator('.cal-cell.today.stamped .stamp-mark').count() == 1)
    shot(pg, "stampcard-first.png")
    pg.click("#stampcard [data-close]")

    # 2回目：前回・ベストとの比較
    first_score = st["games"]["stroop"]["modes"]["normal"]["last"]["score"]
    pg.click("#again")
    wait_running(pg)
    check("2回目はお手本なし", pg.is_hidden("#tut"))
    play_until_end(pg, NORMAL, interval=400, wrong_every=3)
    cmp_text = pg.inner_text("#res-cmp")
    check("前回・ベストを比較表示", str(first_score) in cmp_text and ("▲" in cmp_text or "▼" in cmp_text or "±0" in cmp_text), cmp_text)

    # トップに戻ると ベストとスタンプが出る
    pg.goto(base + "index.html")
    check("トップにベスト表示", "ベスト" in pg.inner_text('a[data-game="stroop"]'))
    check("トップのスタンプ数", pg.inner_text("#stamp-mini") == "今月 1日")
    ctx.close()


def test_seeded_history_unlock_hard(browser, base):
    print("[2] 記録が入った状態：グラフ・自動の難しさ・上級の開放")
    today = None
    ctx, pg = new_page(browser, base)
    pg.goto(base + "index.html")
    today = pg.evaluate("NT.today()")
    days = [pg.evaluate("NT.addDays(NT.today(), %d)" % -i) for i in (13, 9, 5, 2, 1)]
    ctx.close()
    daily = {d: s for d, s in zip(days, [120, 160, 150, 210, 240])}
    seed = {
        "v": 1, "settings": {"se": False, "bgm": False}, "tutorial": {"stroop": True},
        "games": {"stroop": {"modes": {"normal": {"best": 240, "last": {"score": 210, "d": days[-1]}, "plays": 5,
                                                  "daily": daily, "history": []}},
                             "extra": {"lv_normal": 1}}},
        "stamps": {d: ["stroop"] for d in days}, "challenge": {}
    }
    ctx, pg = new_page(browser, base, storage=json.dumps(seed))
    pg.goto(base + "games/stroop.html")
    check("お手本済みなら出ない", pg.is_hidden("#tut"))
    check("上級はまだ閉じている", "locked" in pg.get_attribute('[data-mode="hard"]', "class"))
    pg.click('[data-mode="hard"]', force=True)
    check("閉じた上級は選べない", pg.get_attribute('[data-mode="hard"]', "aria-pressed") == "false")
    check("むずかしさ Lv.1 表示", "Lv.1" in pg.inner_text("#lv-label"))
    pg.click("#start")
    wait_running(pg)
    play_until_end(pg, NORMAL, interval=700, wrong_every=12)  # 人に近い速さで
    res = pg.inner_text("#scr-result")
    shot(pg, "result.png")
    shot(pg, "result-full.png", full=True)
    pg.click("#res-stamps")
    pg.wait_for_selector("#stampcard:not([hidden])")
    pg.wait_for_timeout(600)
    shot(pg, "stampcard.png")
    pg.click("#stampcard [data-close]")
    check("前回(210)・ベスト(240)と比較", "210" in pg.inner_text("#res-cmp") and "240" in pg.inner_text("#res-cmp"))
    check("ベスト更新の表示", "ベスト こうしん" in res)
    check("グラフに過去の日の点（6点）", pg.locator("#res-graph .pt").count() == 6, pg.locator("#res-graph .pt").count())
    check("むずかしさが1つ上がる", "Lv.2 に あがりました" in res)
    check("上級が開く", "上級モードが ひらきました" in res)
    pg.click("#res-ready")
    check("上級が選べる", "locked" not in pg.get_attribute('[data-mode="hard"]', "class"))
    check("ふつう Lv.2 になった", "Lv.2" in pg.inner_text("#lv-label"))
    pg.click('[data-mode="hard"]')
    check("上級を選んだ", pg.get_attribute('[data-mode="hard"]', "aria-pressed") == "true")
    pg.click("#start")
    wait_running(pg)
    check("上級は6色", pg.locator("#pad .cbtn").count() == 6)
    orders = []
    for i in range(8):
        orders.append(",".join(pg.eval_on_selector_all("#pad .cbtn", "bs=>bs.map(b=>b.dataset.color)")))
        press(pg, q(pg)["answer"])
        pg.wait_for_timeout(150)
    changed = sum(1 for a, b in zip(orders, orders[1:]) if a != b)
    check("上級はボタンの並びが毎問かわる", changed == len(orders) - 1, orders[:3])
    check("上級の6色は決めた色だけ", set(orders[0].split(",")) == set(HARD))
    shot(pg, "play-hard.png")
    pg.click("#quit")
    check("やめるで最初の画面へ（記録しない）", pg.is_visible("#scr-ready") and stored(pg)["games"]["stroop"]["modes"].get("hard") is None)
    ctx.close()


def record_challenge_sequence(pg, n):
    seq = []
    for i in range(n):
        cur = q(pg)
        seq.append((cur["rule"], cur["meaning"], cur["ink"]))
        press(pg, cur["answer"])
        pg.wait_for_timeout(100)
    return seq


def test_challenge(browser, base):
    print("[3] 今日のチャレンジ（同じ日は同じ問題）")
    ctx, pg = new_page(browser, base, storage=json.dumps({"tutorial": {"stroop": True}}))
    pg.goto(base + "index.html")
    pg.click("#challenge")
    pg.wait_for_selector("#ch-banner:not([hidden])")
    check("チャレンジはモード選択なし", pg.is_hidden("#modes"))
    pg.click("#start")
    wait_running(pg)
    seq1 = record_challenge_sequence(pg, 12)

    ctx2, pg2 = new_page(browser, base, storage=json.dumps({"tutorial": {"stroop": True}}), touch=False)
    pg2.goto(base + "games/stroop.html?challenge=1")
    pg2.click("#start")
    wait_running(pg2)
    seq2 = record_challenge_sequence(pg2, 12)
    check("同じ日は同じ問題（別の端末でも）", seq1 == seq2, (seq1[:3], seq2[:3]))
    pg2.click("#quit")
    s_a = pg2.evaluate("NT.challengeSeed('stroop','2026-12-12')")
    s_b = pg2.evaluate("NT.challengeSeed('stroop','2026-12-13')")
    check("日が変わると問題がかわる", s_a != s_b)
    ctx2.close()

    play_until_end(pg, NORMAL, interval=250)
    res = pg.inner_text("#scr-result")
    text = pg.inner_text("#share-text")
    check("チャレンジの結果から ②へ", pg.get_attribute("#ch-next", "href") == "../../kioku-no-heya/?challenge=1", pg.get_attribute("#ch-next", "href"))
    check("チャレンジ共有文", "今日のチャレンジ" in text and "✅ ①" in text and "⬜ ②" in text, text)
    check("共有文にネタバレ（色の名前）がない", not any(w in text for w in ["あか", "あお", "みどり", "きいろ"]))
    first = pg.evaluate("NT.store.challenge().scores.stroop")
    pg.goto(base + "games/stroop.html?challenge=1")
    check("2回目は記録ずみの表示", "きろくずみ" in pg.inner_text("#ch-banner"))
    pg.click("#start")
    wait_running(pg)
    play_until_end(pg, NORMAL, interval=500, wrong_every=2)
    check("チャレンジの記録は1回目の点のまま", pg.evaluate("NT.store.challenge().scores.stroop") == first)
    pg.goto(base + "index.html")
    check("トップのチャレンジ 1/4", "1/4" in pg.inner_text("#ch-state") and pg.get_attribute("#challenge", "href") == "../kioku-no-heya/?challenge=1", pg.inner_text("#ch-state"))
    ctx.close()


def test_settings(browser, base):
    print("[4] 設定の保存")
    ctx, pg = new_page(browser, base)
    pg.goto(base + "index.html")
    pg.click("#open-settings2")
    se = pg.locator('#settings [data-setting="se"]')
    bgm = pg.locator('#settings [data-setting="bgm"]')
    check("最初は効果音 ON / BGM ON", se.inner_text() == "ON" and bgm.inner_text() == "ON")
    se.click()
    bgm.click()
    check("OFF にできる", se.inner_text() == "OFF" and bgm.get_attribute("aria-checked") == "false")
    pg.reload()
    pg.click("#open-settings")
    check("再読みこみ後も OFF", pg.locator('#settings [data-setting="se"]').inner_text() == "OFF"
          and pg.locator('#settings [data-setting="bgm"]').inner_text() == "OFF")
    pg.goto(base + "games/stroop.html")
    pg.click("#tut-skip")
    pg.click("#open-settings")
    check("ゲーム画面でも同じ設定", pg.locator('#settings [data-setting="bgm"]').inner_text() == "OFF")
    pg.locator('#settings [data-setting="bgm"]').click()
    pg.click("#settings [data-close]")
    pg.click("#start")
    wait_running(pg)
    pg.wait_for_timeout(300)
    check("BGM ON ならゲーム中に鳴る", pg.evaluate("NT.sound.isBgmPlaying()"))
    pg.click("#quit")
    check("やめたら BGM 止まる", not pg.evaluate("NT.sound.isBgmPlaying()"))
    st = stored(pg)
    check("設定が localStorage に", st["settings"] == {"se": False, "bgm": True, "cvd": False}, st["settings"])
    ctx.close()


def test_broken_storage(browser, base):
    print("[5] localStorage が空・壊れている・使えない")
    cases = {
        "こわれたJSON": "{broken",
        "型がちがう": json.dumps({"settings": "x", "games": {"stroop": {"modes": {"normal": {"best": "abc", "daily": [1], "history": "zz", "last": 5}}, "extra": {"lv_normal": "big"}}},
                              "stamps": [1, 2], "challenge": {"bad": 1, "2026-12-01": {"scores": {"stroop": "x"}}}, "tutorial": None}),
        "null": "null",
        "数字だけ": "12345",
    }
    for name, raw in cases.items():
        before = len(page_errors)
        ctx, pg = new_page(browser, base, storage=raw)
        pg.goto(base + "index.html")
        ok_top = pg.locator(".card-link").count() == 4
        pg.goto(base + "games/stroop.html")
        if pg.is_visible("#tut"):
            pg.click("#tut-skip")
        pg.click("#start")
        wait_running(pg)
        for i in range(3):
            press(pg, q(pg)["answer"])
            pg.wait_for_timeout(100)
        ok_play = pg.inner_text("#score") == "30"
        pg.click("#quit")
        check("%s でも動く" % name, ok_top and ok_play and len(page_errors) == before, page_errors[before:])
        ctx.close()

    before = len(page_errors)
    ctx, pg = new_page(browser, base, init="""
      (function(){var e=function(){throw new Error('denied')};
        Storage.prototype.getItem=e; Storage.prototype.setItem=e; Storage.prototype.removeItem=e;})();""")
    pg.goto(base + "index.html")
    ok = pg.locator(".card-link").count() == 4
    pg.goto(base + "games/stroop.html")
    if pg.is_visible("#tut"):
        pg.click("#tut-skip")
    pg.click("#start")
    wait_running(pg)
    press(pg, q(pg)["answer"])
    pg.wait_for_timeout(100)
    check("localStorage が使えなくても動く", ok and pg.inner_text("#score") == "10" and len(page_errors) == before, page_errors[before:])
    ctx.close()


def test_widths(browser, base):
    print("[6] 幅 320 / 390 / 430 ではみ出さない")
    for w, h in ((320, 568), (390, 844), (430, 932)):
        ctx, pg = new_page(browser, base, width=w, height=h, storage=json.dumps({"tutorial": {"stroop": True}, "games": {"stroop": {"extra": {"hardOpen": True}}}}))
        pg.goto(base + "index.html")
        a = no_overflow(pg)
        pg.goto(base + "games/stroop.html")
        b = no_overflow(pg)
        pg.click("#show-tut")
        pg.wait_for_selector("#tut-actions:not([hidden])", timeout=9000)
        tbox = pg.evaluate("(function(){var r=document.querySelector('.tut-box').getBoundingClientRect();return r.top>=0&&r.bottom<=innerHeight+1&&r.right<=innerWidth})()")
        pg.click("#tut-skip")
        pg.click('[data-mode="hard"]')
        pg.click("#start")
        wait_running(pg)
        c = no_overflow(pg)
        fits = pg.evaluate("""(function(){var r=document.querySelector('#pad').getBoundingClientRect();
            var bs=[].slice.call(document.querySelectorAll('#pad .cbtn')).every(function(b){var x=b.getBoundingClientRect();return x.height>=56&&x.bottom<=innerHeight+1});
            return r.bottom<=innerHeight+1 && bs})()""")
        word_fit = pg.evaluate("(function(){var c=document.querySelector('#wordcard').getBoundingClientRect(),w=document.querySelector('#word').getBoundingClientRect();return w.right<=c.right+1&&w.left>=c.left-1})()")
        pg.click("#quit")
        check("幅%d：はみ出しなし（トップ/準備/プレイ）・ボタンが画面内・お手本が画面内" % w, a and b and c and fits and word_fit and tbox,
              dict(top=a, ready=b, play=c, pad=fits, word=word_fit, tut=tbox))
        ctx.close()


def test_pwa_assets(browser, base):
    print("[7] ホーム画面用のアイコン・manifest・meta")
    ctx, pg = new_page(browser, base)
    pg.goto(base + "index.html")
    man = pg.evaluate("fetch('manifest.webmanifest').then(r=>r.json())")
    sizes = sorted(i["sizes"] for i in man["icons"])
    check("manifest（standalone・192・512）", man["display"] == "standalone" and "192x192" in sizes and "512x512" in sizes)
    for n in (180, 192, 512):
        st = pg.evaluate("fetch('icons/icon-%d.png').then(r=>r.status)" % n)
        check("icon-%d.png" % n, st == 200)
    check("apple-touch-icon 180", pg.get_attribute('link[rel="apple-touch-icon"]', "sizes") == "180x180")
    check("全画面 meta", pg.locator('meta[name="apple-mobile-web-app-capable"][content="yes"]').count() == 1)
    check("viewport-fit=cover（safe-area）", "viewport-fit=cover" in pg.get_attribute('meta[name="viewport"]', "content"))
    ctx.close()


def main():
    srv, base = start_server()
    t0 = time.time()
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for fn in (test_top_and_first_play, test_seeded_history_unlock_hard, test_challenge,
                   test_settings, test_broken_storage, test_widths, test_pwa_assets):
            only = [a for a in sys.argv[1:] if not a.startswith("--")]
            if only and not any(o in fn.__name__ for o in only):
                continue
            try:
                fn(browser, base)
            except Exception as e:  # テストそのものが落ちたら NG として続ける
                check(fn.__name__ + " が途中で止まった", False, repr(e))
        browser.close()
    srv.shutdown()
    check("ページエラー 0", not page_errors, page_errors[:5])
    ng = [r for r in results if not r[1]]
    print("\n%d 件中 %d 件 OK（%.0f 秒）" % (len(results), len(results) - len(ng), time.time() - t0))
    sys.exit(1 if ng else 0)


if __name__ == "__main__":
    main()
