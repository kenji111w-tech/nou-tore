"""4本のつながりのテスト（Playwright / python）
nou-tore・kioku-no-heya・keisan-domino・hitofude を同じ親フォルダに並べ、
127.0.0.1 の1つのサーバーで /nou-tore/ /kioku-no-heya/ … として配る（本番と同じ「同じオリジン」）。
使い方:  python3 tests/test_link.py [--no-shots] [名前の一部]"""
import json
import sys
import time

from playwright.sync_api import sync_playwright
from helpers import check, new_page, page_errors, shot, start_server, stored, summary


# ---- 各ゲームを自動で遊ぶ ----
def play_stroop(pg):
    pg.click("#start")
    pg.wait_for_function("window.__stroop && __stroop.running()", timeout=8000)
    while pg.evaluate("__stroop.running()"):
        cur = pg.evaluate("__stroop.question()")
        if not cur:
            break
        try:
            pg.locator('#pad [data-color="%s"]' % cur["answer"]).dispatch_event("pointerdown")
        except Exception:
            break
        pg.wait_for_timeout(300)
    pg.wait_for_selector("#scr-result:not([hidden])", timeout=8000)


def play_memory(pg, wrong_at=(3,)):
    pg.click("#start")
    for i in range(10):
        pg.wait_for_function("__memory.phase()==='ask'", timeout=12000)
        cur = pg.evaluate("__memory.question()")
        if i in wrong_at:
            bad = set(c for ch in cur["changes"] for c in ch["cells"])
            cells = [[c for c in range(16) if c not in bad][0]]
        else:
            cells = [ch["cells"][0] for ch in cur["changes"]]
        for c in cells:
            pg.locator('#board [data-cell="%d"]' % c).dispatch_event("pointerdown")
        pg.wait_for_function("__memory.phase()!=='ask'", timeout=5000)
    pg.wait_for_selector("#scr-result:not([hidden])", timeout=8000)


def play_domino(pg, n=6):
    pg.click("#start")
    for i in range(n + 2):
        pg.wait_for_function("__domino.phase()==='ask'", timeout=12000)
        cur = pg.evaluate("__domino.question()")
        ans = str(cur["ans"]) if i < n else ("0" if cur["ans"] >= 10 else "1" if cur["ans"] != 1 else "2")
        for ch in ans:
            pg.locator('#pad [data-k="%s"]' % ch).dispatch_event("pointerdown")
        if len(ans) < len(str(cur["ans"])):
            pg.locator('#pad [data-k="OK"]').dispatch_event("pointerdown")
        pg.wait_for_function("__domino.phase()!=='ask'", timeout=5000)
    pg.wait_for_selector("#scr-result:not([hidden])", timeout=15000)


def play_hitofude(pg, daily=False):
    pg.click("#daily" if daily else "#start")
    p = pg.evaluate("__hitofude.puzzle()")
    for n in p["path"]:
        x, y = pg.evaluate("__hitofude.nodeXY(%d)" % n)
        pg.mouse.click(x, y)
    pg.wait_for_selector("#scr-result:not([hidden])", timeout=6000)


SEEN = json.dumps({"tutorial": {"stroop": True, "memory": True, "domino": True, "hitofude": True}, "settings": {"se": False, "bgm": False}})


def test_shared_records(browser, base):
    print("[1] 記録・スタンプ・設定が 別のURLのゲームと つながる")
    ctx, pg = new_page(browser, base, storage=SEEN, touch=False)
    pg.goto(base + "keisan-domino/")
    play_domino(pg, 4)
    pg.goto(base + "hitofude/")
    play_hitofude(pg)
    today = pg.evaluate("NT.today()")
    pg.goto(base + "nou-tore/")
    cards = {g: pg.inner_text('a[data-game="%s"]' % g) for g in ("domino", "hitofude", "memory")}
    check("nou-tore トップに ③④ のベスト（②は はじめて）", "ベスト 4枚" in cards["domino"] and "ベスト" in cards["hitofude"] and "はじめて" in cards["memory"], cards)
    st = stored(pg)
    check("スタンプは1つの形式で共有（同じ日に ③④）", sorted(st["stamps"][today]) == ["domino", "hitofude"], st["stamps"])
    check("トップのスタンプ数", pg.inner_text("#stamp-mini") == "今月 1日")
    pg.click("#open-settings")
    pg.locator('#settings [data-setting="se"]').click()  # OFF→ON
    pg.click("#settings [data-close]")
    pg.goto(base + "kioku-no-heya/")
    pg.click("#open-stamps")
    check("②のスタンプカードにも同じ日のはんこ", pg.locator("#stampcard .cal-cell.stamped").count() == 1)
    pg.click("#stampcard [data-close]")
    pg.click("#open-settings")
    check("トップで変えた設定が ②にも", pg.locator('#settings [data-setting="se"]').inner_text() == "ON")
    pg.click("#settings [data-close]")
    play_memory(pg)
    pg.goto(base + "nou-tore/")
    check("②で遊ぶと トップの②にベスト", "ベスト" in pg.inner_text('a[data-game="memory"]'))
    pg.wait_for_timeout(300)
    shot(pg, "top-4games.png")
    hrefs = [pg.get_attribute('a[data-game="%s"]' % g, "href") for g in ("stroop", "memory", "domino", "hitofude")]
    check("トップの4本リンク", hrefs == ["games/stroop.html", "../kioku-no-heya/", "../keisan-domino/", "../hitofude/"], hrefs)
    for g, path in (("memory", "kioku-no-heya/"), ("domino", "keisan-domino/"), ("hitofude", "hitofude/")):
        pg.goto(base + "nou-tore/")
        pg.click('a[data-game="%s"]' % g)
        pg.wait_for_load_state()
        check("トップから %s へ移動できる" % path, pg.url.endswith("/" + path) and pg.locator("#scr-ready").is_visible())
        back = pg.get_attribute("#home-link", "href")
        check("%s から トップへ戻るリンク" % path, back == "../nou-tore/", back)
    ctx.close()


def test_cvd(browser, base):
    print("[2] 色の見分けサポート（初期オフ）")
    ctx, pg = new_page(browser, base, storage=SEEN, touch=False)
    pg.goto(base + "nou-tore/")
    pg.click("#open-settings")
    sw = pg.locator('#settings [data-setting="cvd"]')
    check("設定に「色の 見分け サポート」初期オフ", "色の 見分け サポート" in pg.inner_text("#settings") and sw.inner_text() == "OFF")
    pg.click("#settings [data-close]")
    pg.goto(base + "nou-tore/games/stroop.html")
    pg.click("#start")
    pg.wait_for_function("__stroop.running()", timeout=8000)
    off = pg.evaluate("[document.querySelector('#wshape').offsetParent===null, [].every.call(document.querySelectorAll('#pad .cbtn .shape'),function(s){return getComputedStyle(s).display==='none'})]")
    check("オフ：①に形のしるしを出さない", off == [True, True], off)
    pg.click("#quit")
    pg.click("#open-settings")
    pg.locator('#settings [data-setting="cvd"]').click()
    pg.click("#settings [data-close]")
    pg.click("#start")
    pg.wait_for_function("__stroop.running()", timeout=8000)
    on = pg.evaluate("[document.querySelector('#wshape svg.shape').getBoundingClientRect().width>20, [].every.call(document.querySelectorAll('#pad .cbtn .shape'),function(s){return getComputedStyle(s).display!=='none'})]")
    check("オン：①の文字とボタンに形のしるし", on == [True, True], on)
    pg.wait_for_timeout(400)
    shot(pg, "stroop-cvd-on.png")
    pg.click("#quit")
    pg.goto(base + "nou-tore/")
    pg.click("#open-settings")
    check("オンが保存され トップにも", pg.locator('#settings [data-setting="cvd"]').inner_text() == "ON" and stored(pg)["settings"]["cvd"] is True)
    ctx.close()


def test_challenge_flow(browser, base):
    print("[3] 今日のチャレンジ：①→②→③→④ と続けて、さいごに合計と共有")
    ctx, pg = new_page(browser, base, storage=SEEN, touch=False)
    pg.goto(base + "nou-tore/")
    check("トップのチャレンジに4本", pg.locator("#ch-games span").count() == 4)
    pg.click("#challenge")
    pg.wait_for_load_state()
    check("①から始まる", "stroop.html?challenge=1" in pg.url)
    play_stroop(pg)
    pg.click("#ch-next")
    pg.wait_for_load_state()
    check("①の結果「つぎの ゲームへ」→ ②（チャレンジ）", pg.url.endswith("/kioku-no-heya/?challenge=1") and pg.is_visible("#ch-banner"), pg.url)
    play_memory(pg)
    pg.click("#ch-next")
    pg.wait_for_load_state()
    check("② → ③", pg.url.endswith("/keisan-domino/?challenge=1"), pg.url)
    play_domino(pg, 5)
    pg.click("#ch-next")
    pg.wait_for_load_state()
    check("③ → ④", pg.url.endswith("/hitofude/?challenge=1"), pg.url)
    play_hitofude(pg)
    cs = pg.evaluate("NT.challengeStatus()")
    check("4本とも記録・ごうけい", cs["complete"] and cs["total"] == sum(v * (50 if k == "domino" else 1) for k, v in cs["scores"].items()) and str(cs["total"]) in pg.inner_text("#ch-total"), cs["scores"])
    text = pg.inner_text("#share-text")
    check("さいごの共有文（絵文字・ごうけい・ネタバレなし）", text.count("✅") == 4 and ("ごうけい %d点" % cs["total"]) in text and "/nou-tore/" in text, text)
    pg.evaluate("document.querySelector('#ch-panel').scrollIntoView({block:'start'})")
    pg.wait_for_timeout(300)
    shot(pg, "challenge-final.png")
    shot(pg, "challenge-final-full.png", full=True)
    pg.click("#ch-home")
    pg.wait_for_load_state()
    check("トップでチャレンジ クリア表示", "クリア" in pg.inner_text("#ch-state") and str(cs["total"]) in pg.inner_text("#ch-state"), pg.inner_text("#ch-state"))
    pg.click("#challenge")
    pg.wait_for_load_state()
    check("クリア後のリンクは ④の記録ずみ画面（合計・共有）", "/hitofude/?challenge=1" in pg.url and "きろくずみ" in pg.inner_text("#ch-banner") and pg.locator("#ch-total").count() == 1)
    # 単体で開いたときは ふつうに遊べる（チャレンジ表示なし）
    pg.goto(base + "keisan-domino/")
    check("単体で開くと チャレンジではない", pg.is_hidden("#ch-banner") and pg.is_visible("#modes"))
    ctx.close()


def main():
    srv, base = start_server()
    t0 = time.time()
    only = [a for a in sys.argv[1:] if not a.startswith("--")]
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for fn in (test_shared_records, test_cvd, test_challenge_flow):
            if only and not any(o in fn.__name__ for o in only):
                continue
            try:
                fn(browser, base)
            except Exception as e:
                check(fn.__name__ + " が途中で止まった", False, repr(e)[:300])
        browser.close()
    srv.shutdown()
    sys.exit(summary(t0))


if __name__ == "__main__":
    main()
