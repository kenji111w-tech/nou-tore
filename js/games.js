/* ゲームの一覧と「今日のチャレンジ」のつなぎ。
 * ②〜④ができたら ready:true にするだけでトップとチャレンジに加わる。 */
(function () {
  'use strict';
  var NT = (window.NT = window.NT || {});

  NT.GAMES = [
    { id: 'stroop', no: '①', title: '逆ストループ', sub: 'いみ？ いろ？ 切りかえて答える', url: 'games/stroop.html', ready: true, mode: 'normal', unit: '点' },
    { id: 'memory', no: '②', title: '記憶の部屋', sub: 'へやの 変化を さがす', url: 'games/memory.html', ready: false, mode: 'normal', unit: '点' },
    { id: 'domino', no: '③', title: '計算ドミノ', sub: '答えが つぎの 問題に', url: 'games/domino.html', ready: false, mode: 'normal', unit: '枚' },
    { id: 'hitofude', no: '④', title: '一筆書きパズル', sub: 'すべての線を 1回ずつ', url: 'games/hitofude.html', ready: false, mode: 'normal', unit: '点' }
  ];

  NT.gameById = function (id) {
    for (var i = 0; i < NT.GAMES.length; i++) if (NT.GAMES[i].id === id) return NT.GAMES[i];
    return null;
  };

  NT.challengeGames = function () {
    return NT.GAMES.filter(function (g) { return g.ready; });
  };

  /* 今日のチャレンジ用の乱数（JSTの日付＋ゲームIDから。同じ日なら誰でも同じ） */
  NT.challengeSeed = function (gameId, date) {
    return NT.hash('atama-challenge|' + (date || NT.today()) + '|' + gameId);
  };

  /* 今日のチャレンジの進みぐあい */
  NT.challengeStatus = function () {
    var games = NT.challengeGames();
    var ch = NT.store.challenge() || { scores: {}, detail: {} };
    var total = 0, done = 0, next = null;
    games.forEach(function (g) {
      if (ch.scores[g.id] !== undefined) { total += ch.scores[g.id]; done++; }
      else if (!next) next = g;
    });
    return { games: games, scores: ch.scores, detail: ch.detail, total: total, done: done, count: games.length, complete: done === games.length, next: next };
  };
})();
