/* トップ画面 */
(function () {
  'use strict';
  var $ = NT.$;

  $('#modals').innerHTML = NT.settingsHTML({ cvd: true,
    extra: '<div class="setting-row"><span>お手本</span><button class="btn small" id="reset-tut">もう一度 見る</button></div>' +
      '<div class="setting-row"><span>記録</span><button class="btn small" id="clear-all">ぜんぶ けす</button></div>'
  }) + NT.stampCardHTML() +
    '<div class="modal" id="howto-top" hidden role="dialog" aria-modal="true" aria-labelledby="howto-top-title"><div class="sheet">' +
    '<h2 id="howto-top-title">あそびかた</h2>' +
    '<ol class="howto-top">' +
    '<li>「ゲームを えらぶ」から すきな ゲームを えらぶ（1回 30秒から）</li>' +
    '<li>はじめての ゲームは、さいしょに お手本が 出ます</li>' +
    '<li>「今日のチャレンジ」は みんな同じ問題。4つの ごうけい点で きそおう</li>' +
    '<li>あそんだ日は スタンプが たまります</li></ol>' +
    '<a class="btn primary wide" id="howto-try" href="games/stroop.html?tutorial=1">① 逆ストループの お手本を 見る</a>' +
    '<button class="btn wide" data-close style="margin-top:8px">とじる</button>' +
    '</div></div>';

  $('#open-settings').innerHTML = NT.icon.gear;
  $('#gear-ico').innerHTML = NT.icon.gear;
  $('#stamp-ico').innerHTML = NT.icon.stamp;

  NT.bindSettings();
  var paintCal = NT.bindStampCard();

  /* キュッポ工房キット（https://kenji111w-tech.github.io/kit/）。一覧の「▶ チュートリアル」（?tutorial=1）から来たら、あそびかた */
  function openHowto() {
    NT.openModal('howto-top');
    try { var k = window.KyuppoBrand; if (k && k.say) k.say('すきな ゲームを えらんでね。1回 30秒から だよ', { pos: 'top' }); } catch (e) {}
  }
  var KB = window.KyuppoBrand = window.KyuppoBrand || {};
  KB.onTutorial = function () { if ($('#howto-top').hidden) openHowto(); };
  if (/[?&]tutorial=1(&|$)/.test(location.search)) window.addEventListener('load', function () { if (!KB.ready && $('#howto-top').hidden) openHowto(); });

  function openSettings() { NT.sound.play('tap'); NT.openModal('settings'); }
  $('#open-settings').addEventListener('click', openSettings);
  $('#open-settings2').addEventListener('click', openSettings);
  $('#open-stamps').addEventListener('click', function () { NT.sound.play('tap'); paintCal(); NT.openModal('stampcard'); });

  $('#reset-tut').addEventListener('click', function () {
    NT.store.resetTutorials();
    NT.toast('次に あそぶとき お手本が でます');
  });
  var clearArmed = false;
  $('#clear-all').addEventListener('click', function (e) {
    var b = e.currentTarget;
    if (!clearArmed) { clearArmed = true; b.textContent = 'ほんとうに けす'; b.classList.add('primary'); return; }
    NT.store.clearAll();
    clearArmed = false; b.textContent = 'ぜんぶ けす'; b.classList.remove('primary');
    NT.toast('記録を けしました');
    render();
  });

  var SHAPES = ['circle', 'square', 'triangle', 'diamond'];
  function render() {
    // ゲームカード
    $('#cards').innerHTML = NT.GAMES.map(function (g) {
      if (!g.ready) {
        return '<div class="card-link soon" aria-disabled="true"><span class="no">' + g.no + '</span><h3>' + NT.esc(g.title) + '</h3>' +
          '<p>' + NT.esc(g.sub) + '</p><span class="badge">じゅんびちゅう</span></div>';
      }
      var st = NT.store.modeStats(g.id, g.mode);
      var art = g.id === 'stroop' ? '<span class="art">' + SHAPES.map(function (s, i) {
        return '<span style="color:' + ['#D55E00', '#0072B2', '#009E73', '#F0E442'][i] + '">' + NT.shapeSVG(s) + '</span>';
      }).join('') + '</span>' : '<span class="art"><img src="' + NT.esc(NT.urlFor(g, 'icons/icon-192.png')) + '" alt="" width="44" height="44" loading="lazy"></span>';
      return '<a class="card-link" href="' + NT.esc(NT.urlFor(g)) + '" data-game="' + g.id + '">' + art + '<span class="no">' + g.no + '</span><h3>' + NT.esc(g.title) + '</h3>' +
        '<p>' + NT.esc(g.sub) + '</p><span class="best">' + (st.best === null ? 'はじめて' : 'ベスト ' + st.best + g.unit) + '</span></a>';
    }).join('');

    // 今日のチャレンジ
    var cs = NT.challengeStatus();
    $('#ch-date').textContent = NT.shortDate(NT.today()) + ' の問題';
    $('#ch-games').innerHTML = cs.games.map(function (g) {
      var s = cs.scores[g.id];
      return '<span class="' + (s !== undefined ? 'done' : '') + '">' + g.no + ' ' + (s !== undefined ? s + g.unit : g.title) + '</span>';
    }).join('');
    var a = $('#challenge');
    if (cs.complete) {
      $('#ch-state').textContent = 'クリア！ ごうけい ' + cs.total + '点';
      $('#ch-arrow').textContent = 'けっか ›';
      a.href = NT.urlFor(cs.games[cs.games.length - 1], '?challenge=1&view=1');
    } else {
      $('#ch-state').textContent = cs.done ? (cs.done + '/' + cs.count + ' おわり') : 'まだ あそんでいません';
      $('#ch-arrow').textContent = cs.done ? 'つづき ›' : 'はじめる ›';
      a.href = NT.urlFor(cs.next, '?challenge=1');
    }
    // スタンプ
    var t = NT.parseDate(NT.today());
    var n = 0, stamps = NT.store.stamps();
    for (var d in stamps) { var p = NT.parseDate(d); if (p.y === t.y && p.m === t.m && stamps[d].length) n++; }
    $('#stamp-mini').textContent = '今月 ' + n + '日';
  }
  render();
  // 戻るボタンで戻ってきたときも最新に
  window.addEventListener('pageshow', function () { NT.store.reload(); render(); });
})();
