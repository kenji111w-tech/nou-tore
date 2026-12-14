"""結果を画像で保存の確かめ（Playwright / python）。① 逆ストループの ぜんぶの けっか画面（ふつう・上級・今日のチャレンジ）
使い方:  python3 tests/test_card.py （kioku-no-heya などと同じ親フォルダに置く。30秒のゲームを3回遊ぶ）
  C1 ふつうの結果に「けっかを 画像で 保存」：720x960 の PNG（点・キュッポのしるし）・保存（共有が使えないときは ダウンロード）
  C2 上級・今日のチャレンジの結果にも 同じボタンと画像（モードの名前入り）
  C3 画像の保存ボタンと 右下の刻印が 重ならない（320x568 / 375x667 / 390x844）
写真：/home/claude/ui-refresh/shots/daily-nou-tore.png（390x844 の結果）・daily-nou-tore-card-*.png（画像）"""
import base64
import json
import os
import pathlib
import sys
import time

from playwright.sync_api import sync_playwright
from helpers import check, new_page, start_server, summary

R = "nou-tore/games/stroop.html"
OUT = pathlib.Path(os.environ.get("DAILY_SHOTS", "/home/claude/ui-refresh/shots"))
OUT.mkdir(parents=True, exist_ok=True)
TODAY = "2026-12-20"
SEED = {"tutorial": {"stroop": True}, "settings": {"se": False, "bgm": False}, "games": {"stroop": {"extra": {"hardOpen": True}}}}


def play(pg, mode=None):
    if mode:
        pg.click('[data-mode="%s"]' % mode)
    pg.click("#start")
    pg.wait_for_function("window.__stroop && __stroop.running()", timeout=8000)
    while pg.evaluate("__stroop.running()"):
        cur = pg.evaluate("__stroop.question()")
        if cur is None:
            break
        try:
            pg.locator('#pad [data-color="%s"]' % cur["answer"]).dispatch_event("pointerdown")
        except Exception:
            break
        pg.wait_for_timeout(400)
    pg.wait_for_selector("#scr-result:not([hidden])", timeout=10000)
    pg.wait_for_timeout(600)


def page(browser, base, path="", w=390, h=844):
    ctx, pg = new_page(browser, base, w, h, storage=json.dumps(SEED), init="window.NT={_fakeToday:'%s'};" % TODAY)
    ctx.set_default_timeout(10000)
    pg.goto(base + R + path)
    pg.wait_for_timeout(400)
    return ctx, pg


def card_info(pg):
    return pg.evaluate("""(()=>{const c=__stroop.makeCard();const g=c.getContext('2d');const px=g.getImageData(142,856,1,1).data;
      return {w:c.width,h:c.height,url:c.toDataURL('image/png'),mark:[px[0],px[1],px[2]]}})()""")


def save_png(info, name):
    open(OUT / name, "wb").write(base64.b64decode(info["url"].split(",")[1]))


def stamp_hit(pg):
    pg.locator("#res-card").scroll_into_view_if_needed()
    pg.wait_for_timeout(250)
    return pg.evaluate("""(()=>{const R=e=>e&&e.getClientRects().length?e.getBoundingClientRect():null;
      const s=R(document.querySelector('.kyb-stamp')), b=R(document.getElementById('res-card'));
      return {hit: !!(s&&b&&!(s.right<=b.left||s.left>=b.right||s.bottom<=b.top||s.top>=b.bottom)), stamp: !!s}})()""")


def test_normal(browser, base):
    print("[C1・C3] ふつう")
    ctx, pg = page(browser, base)
    play(pg, "normal")
    check("C1 結果に「けっかを 画像で 保存」", pg.is_visible("#res-card"))
    info = card_info(pg)
    save_png(info, "daily-nou-tore-card-normal.png")
    check("C1 720x960 の PNG（キュッポのしるし入り）", info["w"] == 720 and info["h"] == 960 and len(info["url"]) > 20000 and info["mark"][0] > 200 and info["mark"][2] < 120,
          (info["w"], info["h"], len(info["url"]), info["mark"]))
    pg.locator("#res-card").scroll_into_view_if_needed()
    with pg.expect_download() as dl:
        pg.click("#res-card")
    name = dl.value.suggested_filename
    check("C1 保存（共有が使えないときは ダウンロード）・ファイル名に 日付", name.startswith("nou-tore-") and name.endswith(".png") and TODAY in name, name)
    for w, h in ((320, 568), (375, 667), (390, 844)):
        pg.set_viewport_size({"width": w, "height": h})
        pg.wait_for_timeout(250)
        r = stamp_hit(pg)
        check("C3 %dx%d：画像の保存ボタンと 刻印が 重ならない" % (w, h), not r["hit"], r)
    pg.screenshot(path=str(OUT / "daily-nou-tore.png"))
    ctx.close()


def other(browser, base, label, path, mode, fname):
    print("[C2] " + label)
    ctx, pg = page(browser, base, path)
    play(pg, mode)
    check("C2 %s の結果にも 画像の保存" % label, pg.is_visible("#res-card"))
    info = card_info(pg)
    save_png(info, fname)
    check("C2 %s の画像（720x960）" % label, info["w"] == 720 and info["h"] == 960 and len(info["url"]) > 20000)
    for w, h in ((320, 568), (375, 667)):
        pg.set_viewport_size({"width": w, "height": h})
        pg.wait_for_timeout(250)
        r = stamp_hit(pg)
        check("C3 %s %dx%d：刻印と 重ならない" % (label, w, h), not r["hit"], r)
    ctx.close()


def main():
    srv, base = start_server()
    t0 = time.time()
    with sync_playwright() as p:
        browser = p.chromium.launch()
        test_normal(browser, base)
        other(browser, base, "上級", "", "hard", "daily-nou-tore-card-hard.png")
        other(browser, base, "今日のチャレンジ", "?challenge=1", None, "daily-nou-tore-card-challenge.png")
        browser.close()
    srv.shutdown()
    sys.exit(summary(t0))


if __name__ == "__main__":
    main()
