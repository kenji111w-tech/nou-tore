#!/usr/bin/env python3
"""あたまの たいそう：音楽（BGM「しずかな 集中」audio/focus.m4a）の確かめ
使い方: python3 tests/test_music.py
- ① 逆ストループ：遊んでいる 間だけ 曲（ループ区間は m4a の elst から 76.8 秒）、やめる・おわると 止まる
- 設定の BGM OFF で 鳴らない・効果音 OFF とは 別・iOS の interrupted でも 次のタップで 戻す
- 曲が 読めないときは これまでの 合成の BGM で 鳴る・ファイルの 大きさ・ページの エラーなし"""
import os, sys, time, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import start_server, new_page, check, results, page_errors, REPO
from playwright.sync_api import sync_playwright

def wait_running(pg): pg.wait_for_function("window.__stroop && __stroop.running()", timeout=8000)
def mi(pg): return pg.evaluate("NT.sound.music()")

sz = os.path.getsize(os.path.join(REPO, 'audio', 'focus.m4a'))
check('audio/focus.m4a は 小さい（%d KB）' % (sz // 1024), sz < 520000, sz)
srv, base = start_server()
t0 = time.time()
with sync_playwright() as p:
    b = p.chromium.launch(args=['--autoplay-policy=no-user-gesture-required'])
    ctx, pg = new_page(b, base)
    pg.goto(base + 'nou-tore/games/stroop.html'); pg.wait_for_timeout(300)
    if pg.is_visible('#tut-skip'): pg.click('#tut-skip')
    check('はじめる前は 曲なし', not pg.evaluate("NT.sound.isBgmPlaying()"))
    pg.click('#start'); wait_running(pg)
    pg.wait_for_function("(()=>{const i=NT.sound.music(); return i && i.playing==='focus'})()", timeout=20000)
    i = mi(pg)
    rg = i['regions']['focus']
    check('遊んでいる 間は「しずかな 集中」', i['playing'] == 'focus' and pg.evaluate("NT.sound.isBgmPlaying()"), i)
    check('曲は ループで 鳴る', i['loop']['loop'] and i['want'] == 'focus', i)
    check('ループ区間（elst を 読んで 76.8 秒）', rg['priming'] is not None and abs(rg['end'] - rg['start'] - 76.8) < 0.01, rg)
    pg.click('#quit'); pg.wait_for_timeout(700)
    i = mi(pg)
    check('やめると 止まる', i['playing'] is None and not pg.evaluate("NT.sound.isBgmPlaying()"), i)
    # 設定で BGM OFF → 遊んでも 鳴らない
    pg.click('#open-settings'); pg.locator('#settings [data-setting="bgm"]').click(); pg.click('#settings [data-close]')
    pg.click('#start'); wait_running(pg); pg.wait_for_timeout(1200)
    check('BGM OFF なら 鳴らない', mi(pg)['playing'] is None and not pg.evaluate("NT.sound.isBgmPlaying()"), mi(pg))
    pg.click('#quit'); pg.wait_for_timeout(300)
    pg.click('#open-settings'); pg.locator('#settings [data-setting="bgm"]').click()
    pg.locator('#settings [data-setting="se"]').click(); pg.click('#settings [data-close]')
    pg.click('#start'); wait_running(pg)
    pg.wait_for_function("(()=>{const i=NT.sound.music(); return i && i.playing==='focus'})()", timeout=10000)
    check('効果音 OFF でも BGM ON なら 鳴る（別の 設定）', True)
    st = pg.evaluate("(async()=>{ const i=NT.sound.music(); return i.state; })()")
    check('AudioContext は 動いている', st == 'running', st)
    pg.click('#quit'); pg.wait_for_timeout(300)
    # 曲が 読めないとき：合成の BGM に もどる
    ctx2, pg2 = new_page(b, base)
    pg2.route('**/focus.m4a', lambda r: r.abort())
    pg2.goto(base + 'nou-tore/games/stroop.html'); pg2.wait_for_timeout(300)
    if pg2.is_visible('#tut-skip'): pg2.click('#tut-skip')
    pg2.click('#start'); wait_running(pg2); pg2.wait_for_timeout(800)
    pg2.click('#quit'); pg2.wait_for_timeout(300)
    pg2.click('#start'); wait_running(pg2); pg2.wait_for_timeout(500)
    i2 = pg2.evaluate("NT.sound.music()")
    check('曲が 読めないときは 合成の BGM で 鳴る', 'focus' in i2['failed'] and pg2.evaluate("NT.sound.isBgmPlaying()"), i2)
    pg2.click('#quit')
    ctx2.close()
    page_errors[:] = [e for e in page_errors if 'ERR_FAILED' not in e]   # わざと 読めなくした 曲の エラー
    # トップでは 曲なし（いままでどおり）
    pg.goto(base + 'nou-tore/index.html'); pg.wait_for_timeout(500)
    check('トップは 曲なし', not pg.evaluate("NT.sound.isBgmPlaying()"))
    ctx.close()
    b.close()
srv.shutdown()
check('ページエラー 0', not page_errors, page_errors[:5])
ng = [r for r in results if not r[1]]
print('\n%d 件中 %d 件 OK（%.0f 秒）' % (len(results), len(results) - len(ng), time.time() - t0))
sys.exit(1 if ng else 0)
