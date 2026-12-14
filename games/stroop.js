/* ① 逆ストループ */
(function () {
  'use strict';
  var $ = NT.$;
  var GAME = 'stroop';
  var DURATION = 30000;     // 30秒
  var PENALTY = 2000;       // 不正解で −2秒
  var HARD_OPEN = 300;      // ふつうのベストがこの点以上で上級が開く

  /* 色覚にやさしい配色（Okabe-Ito 系）＋色ごとの形 */
  var COLORS = {
    aka:     { name: 'あか',   hex: '#D55E00', shape: 'circle' },
    ao:      { name: 'あお',   hex: '#0072B2', shape: 'square' },
    midori:  { name: 'みどり', hex: '#009E73', shape: 'triangle' },
    kiiro:   { name: 'きいろ', hex: '#F0E442', shape: 'diamond' },
    kuro:    { name: 'くろ',   hex: '#1B1B1B', shape: 'cross' },
    mizuiro: { name: 'みずいろ', hex: '#56B4E9', shape: 'star' }
  };
  var SET = {
    normal: ['aka', 'ao', 'midori', 'kiiro'],
    hard: ['aka', 'ao', 'midori', 'kiiro', 'kuro', 'mizuiro']
  };
  var RULES = {
    imi: { label: 'いみ', sub: '文字の いみで こたえる', icon: 'book' },
    iro: { label: 'いろ', sub: '文字の いろで こたえる', icon: 'palette' }
  };

  /* むずかしさ（記録に合わせて 1 ずつ上下） */
  var LV_MAX = 5;
  var UP = { normal: [0, 250, 350, 450, 550], hard: [0, 200, 280, 360, 440] }; // UP[mode][L] 以上で L+1 へ
  function lvParams(L) {
    return {
      pStart: 0.15 + 0.05 * L,                 // 切りかえの確率（はじめ）
      pEnd: 0.40 + 0.08 * L,                   // 切りかえの確率（おわり）
      holdStart: Math.max(3, 7 - L),           // 同じお題が続く最大数（はじめ）
      holdEnd: Math.max(2, 4 - Math.floor(L / 2)) // 同じお題が続く最大数（おわり）
    };
  }
  function getLevel(mode) { return Math.max(1, Math.min(LV_MAX, Math.floor(NT.store.getExtra(GAME, 'lv_' + mode, 1)) || 1)); }
  function adjustLevel(mode, score) {
    var L = getLevel(mode), low = NT.store.getExtra(GAME, 'low_' + mode, 0) || 0, msg = null;
    if (L < LV_MAX && score >= UP[mode][L]) {
      L++; low = 0; msg = 'むずかしさが Lv.' + L + ' に あがりました';
    } else if (L > 1 && score < UP[mode][L - 1] - 100) {
      low++;
      if (low >= 2) { L--; low = 0; msg = 'むずかしさを Lv.' + L + ' に もどしました'; }
    } else low = 0;
    NT.store.setExtra(GAME, 'lv_' + mode, L);
    NT.store.setExtra(GAME, 'low_' + mode, low);
    return msg;
  }
  function hardOpen() { return !!NT.store.getExtra(GAME, 'hardOpen', false); }

  /* ---------- 問題を作る ---------- */
  function Generator(rng, mode, L, byIndexOnly) {
    this.rng = rng; this.keys = SET[mode]; this.shuffle = mode === 'hard';
    this.p = lvParams(L); this.byIndexOnly = byIndexOnly;
    this.rule = null; this.hold = 0; this.prev = null; this.order = this.keys.slice();
  }
  Generator.prototype.pick = function (arr) { return arr[Math.floor(this.rng() * arr.length)]; };
  Generator.prototype.next = function (i, elapsed) {
    var r = this.byIndexOnly ? Math.min(1, i / 26) : Math.min(1, Math.max(i / 28, elapsed / DURATION));
    var p = this.p.pStart + (this.p.pEnd - this.p.pStart) * r;
    var maxHold = Math.round(this.p.holdStart + (this.p.holdEnd - this.p.holdStart) * r);
    var rule;
    if (this.rule === null) rule = 'imi';
    else if (this.hold >= maxHold || this.rng() < p) rule = this.rule === 'imi' ? 'iro' : 'imi';
    else rule = this.rule;
    this.hold = rule === this.rule ? this.hold + 1 : 1;
    var swapped = this.rule !== null && rule !== this.rule;
    this.rule = rule;
    var meaning, ink, tries = 0;
    do {
      meaning = this.pick(this.keys);
      ink = this.pick(this.keys);
      tries++;
    } while ((meaning === ink || (this.prev && this.prev.meaning === meaning && this.prev.ink === ink)) && tries < 50);
    if (this.shuffle) {
      var o = this.keys.slice(), same = true, k = 0;
      while (same && k < 10) {
        for (var j = o.length - 1; j > 0; j--) { var x = Math.floor(this.rng() * (j + 1)); var t = o[j]; o[j] = o[x]; o[x] = t; }
        same = o.join() === this.order.join(); k++;
      }
      this.order = o;
    }
    var q = { rule: rule, meaning: meaning, ink: ink, answer: rule === 'imi' ? meaning : ink, order: this.order.slice(), swapped: swapped };
    this.prev = q;
    return q;
  }

  /* ---------- 画面部品 ---------- */
  function ruleHTML(rule) {
    var R = RULES[rule];
    return NT.icon[R.icon] + '<div><span class="rtext">' + R.label + '</span><span class="rsub">' + R.sub + '</span></div><span class="swaptag">きりかえ！</span>';
  }
  function padHTML(order) {
    return order.map(function (k) {
      var c = COLORS[k];
      return '<button class="cbtn" data-color="' + k + '" style="background:' + c.hex + '" aria-label="' + c.name + '">' +
        NT.shapeSVG(c.shape) + '<span class="cname">' + c.name + '</span></button>';
    }).join('');
  }
  function paintWord(q, wordEl, shapeEl, cardEl) {
    var c = COLORS[q.ink];
    wordEl.textContent = COLORS[q.meaning].name;
    wordEl.style.color = c.hex;
    wordEl.setAttribute('data-meaning', q.meaning);
    wordEl.setAttribute('data-ink', q.ink);
    wordEl.setAttribute('aria-label', '「' + COLORS[q.meaning].name + '」の文字。いろは ' + c.name);
    shapeEl.innerHTML = NT.shapeSVG(c.shape, 'wshape');
    shapeEl.querySelector('svg').style.fill = c.hex;
    cardEl.setAttribute('data-rule', q.rule);
  }

  /* ---------- 状態 ---------- */
  var params = new URLSearchParams(location.search);
  var isChallenge = params.get('challenge') === '1';
  var mode = 'normal';
  var S = null; // プレイ中の状態

  $('#to-top').innerHTML = NT.icon.back;
  $('#open-settings').innerHTML = NT.icon.speaker;
  $('#modals').innerHTML = NT.settingsHTML({ cvd: true }) + NT.stampCardHTML();
  NT.bindSettings();
  var paintCal = NT.bindStampCard();
  $('#open-settings').addEventListener('click', function () { NT.openModal('settings'); });

  // 遊び方の小さな見本
  (function () {
    var w = '<span class="w" style="color:#0072B2;-webkit-text-stroke:3px #1b1b1b;paint-order:stroke fill">あか</span>';
    $('#howto').innerHTML =
      '<div class="ex imi">' + NT.icon.book + '<span class="big">いみ</span>' + w + '<span class="ans">→ あか を おす</span></div>' +
      '<div class="ex iro">' + NT.icon.palette + '<span class="big">いろ</span>' + w + '<span class="ans">→ あお を おす</span></div>';
  })();

  function paintReady() {
    var open = hardOpen();
    var hb = document.querySelector('[data-mode="hard"]');
    if (isChallenge) {
      mode = 'normal';
      $('#modes').hidden = true;
    }
    if (!open && mode === 'hard') mode = 'normal';
    hb.classList.toggle('locked', !open);
    hb.setAttribute('aria-disabled', open ? 'false' : 'true');
    $('#hard-sub').textContent = open ? '6色・毎回 ならびが かわる' : 'ふつうで ' + HARD_OPEN + '点 とると ひらく';
    document.querySelectorAll('.mode-btn').forEach(function (b) {
      b.setAttribute('aria-pressed', b.getAttribute('data-mode') === mode ? 'true' : 'false');
    });
    var L = isChallenge ? 3 : getLevel(mode);
    $('#lv-label').innerHTML = isChallenge ? 'きょうの問題（みんな同じ）' : 'むずかしさ Lv.' + L + ' <span class="lv-dots" aria-hidden="true">' + new Array(L + 1).join('●') + new Array(LV_MAX - L + 1).join('○') + '</span>';
    var st = NT.store.modeStats(GAME, mode);
    $('#best-label').textContent = st.best === null ? '' : 'ベスト ' + st.best + '点';
    if (isChallenge) {
      var cs = NT.challengeStatus();
      var b = $('#ch-banner');
      b.hidden = false;
      var mine = cs.scores[GAME];
      if (mine !== undefined) {
        b.innerHTML = '今日のチャレンジ：<b>' + mine + '点</b>で きろくずみ。<br>もう一度 あそべますが、きろくは 1回目の点です。';
        var txt = NT.challengeShareText();
        $('#ch-share').innerHTML = '<div style="margin-top:12px">' + NT.shareBlockHTML(txt) + '</div>';
        NT.bindShare(txt);
      } else {
        b.innerHTML = '今日のチャレンジ ' + NT.shortDate(NT.today()) + '：きょうの問題は みんな同じです';
      }
    }
  }
  document.querySelectorAll('.mode-btn').forEach(function (b) {
    b.addEventListener('click', function () {
      var m = b.getAttribute('data-mode');
      if (m === 'hard' && !hardOpen()) { NT.toast('ふつうで ' + HARD_OPEN + '点 とると ひらきます'); return; }
      mode = m; NT.sound.play('tap'); paintReady();
    });
  });

  function show(id) {
    ['scr-ready', 'scr-play', 'scr-result'].forEach(function (s) { $('#' + s).hidden = s !== id; });
    window.scrollTo(0, 0);
  }

  /* ---------- プレイ ---------- */
  function start() {
    NT.sound.play('tap');
    var L = isChallenge ? 3 : getLevel(mode);
    var rng = isChallenge ? NT.rng(NT.challengeSeed(GAME)) : NT.rng((Math.random() * 4294967296) >>> 0);
    S = {
      mode: mode, level: L, gen: new Generator(rng, mode, L, isChallenge),
      i: 0, score: 0, combo: 0, maxCombo: 0, correct: 0, wrong: 0, times: [],
      penalty: 0, startAt: 0, qAt: 0, q: null, running: false, raf: 0, lastTick: 99
    };
    $('#pad').className = 'pad' + (mode === 'hard' ? ' six' : '');
    $('#pad').innerHTML = padHTML(SET[mode]);
    $('#score').textContent = '0';
    $('#combo').innerHTML = '';
    $('#timefill').style.transform = 'scaleX(1)';
    $('#timenum').textContent = '30.0';
    $('#timebar').classList.remove('low');
    S.q = S.gen.next(0, 0);
    paintQuestion(true);
    show('scr-play');
    countdown(function () {
      S.running = true;
      S.startAt = S.qAt = performance.now();
      NT.sound.bgmStart();
      loop();
    });
  }
  function countdown(done) {
    var el = $('#countdown'), n = 3;
    el.hidden = false;
    (function step() {
      if (!S) return;
      if (n === 0) {
        el.innerHTML = '<span>スタート</span>'; el.style.fontSize = '56px';
        NT.sound.play('go');
        setTimeout(function () { el.hidden = true; el.style.fontSize = ''; if (S) done(); }, 350);
        return;
      }
      el.innerHTML = '<span>' + n + '</span>';
      NT.sound.play('tick');
      n--;
      setTimeout(step, 600);
    })();
  }
  function paintQuestion(first) {
    var q = S.q;
    var rule = $('#rule');
    rule.setAttribute('data-rule', q.rule);
    rule.innerHTML = ruleHTML(q.rule);
    if (q.swapped && !first) {
      rule.classList.remove('swap'); void rule.offsetWidth; rule.classList.add('swap');
      NT.sound.play('swap');
    }
    paintWord(q, $('#word'), $('#wshape'), $('#wordcard'));
    if (S.mode === 'hard') $('#pad').innerHTML = padHTML(q.order);
  }
  function remaining(now) { return DURATION - (now - S.startAt) - S.penalty; }
  function loop() {
    if (!S || !S.running) return;
    var now = performance.now();
    var rem = Math.max(0, remaining(now));
    $('#timefill').style.transform = 'scaleX(' + (rem / DURATION).toFixed(4) + ')';
    $('#timenum').textContent = (rem / 1000).toFixed(1);
    $('#timebar').classList.toggle('low', rem <= 5000);
    var sec = Math.ceil(rem / 1000);
    if (sec <= 5 && sec < S.lastTick && rem > 0) { S.lastTick = sec; NT.sound.play('tick'); }
    if (rem <= 0) { finish(); return; }
    S.raf = requestAnimationFrame(loop);
  }
  function floatText(text, cls) {
    var f = document.createElement('div');
    f.className = 'float ' + cls; f.textContent = text;
    $('#wordcard').appendChild(f);
    setTimeout(function () { f.remove(); }, 800);
  }
  function answer(key, btn) {
    if (!S || !S.running) return;
    var now = performance.now();
    S.times.push(now - S.qAt);
    var q = S.q, mark = $('#mark');
    if (key === q.answer) {
      var mult = Math.min(5, 1 + Math.floor(S.combo / 5));
      var pts = 10 * mult;
      S.score += pts; S.combo++; S.correct++;
      if (S.combo > S.maxCombo) S.maxCombo = S.combo;
      var card = $('#wordcard');
      card.classList.remove('flash'); void card.offsetWidth; card.classList.add('flash');
      mark.className = 'mark'; void mark.offsetWidth; mark.className = 'mark ok'; mark.textContent = '○';
      floatText('+' + pts, 'plus');
      NT.sound.play(S.combo % 5 === 0 ? 'combo' : 'pon', S.combo);
    } else {
      S.combo = 0; S.wrong++;
      S.penalty += PENALTY;
      var play = $('#scr-play');
      play.classList.remove('shake'); void play.offsetWidth; play.classList.add('shake');
      mark.className = 'mark'; void mark.offsetWidth; mark.className = 'mark ng'; mark.textContent = '×';
      floatText('−2びょう', 'minus');
      NT.sound.play('miss');
    }
    $('#score').textContent = S.score;
    var nextMult = Math.min(5, 1 + Math.floor(S.combo / 5));
    $('#combo').innerHTML = S.combo >= 2 ? 'コンボ ' + S.combo + (nextMult > 1 ? '<span class="mult">×' + nextMult + '</span>' : '') : '';
    if (remaining(now) <= 0) { finish(); return; }
    S.i++;
    S.q = S.gen.next(S.i, now - S.startAt);
    S.qAt = now;
    paintQuestion(false);
  }
  $('#pad').addEventListener('pointerdown', function (e) {
    var b = e.target.closest('.cbtn');
    if (!b) return;
    e.preventDefault();
    answer(b.getAttribute('data-color'), b);
  });
  // キーボード操作（Enter/Space で押したとき）
  $('#pad').addEventListener('click', function (e) {
    if (e.detail !== 0) return; // マウス/タッチは pointerdown で処理ずみ
    var b = e.target.closest('.cbtn');
    if (b) answer(b.getAttribute('data-color'), b);
  });

  // 画面を離れていた間は時間を止める
  var hiddenAt = 0;
  document.addEventListener('visibilitychange', function () {
    if (!S || !S.running) return;
    if (document.hidden) hiddenAt = performance.now();
    else if (hiddenAt) { var d = performance.now() - hiddenAt; S.startAt += d; S.qAt += d; hiddenAt = 0; }
  });

  $('#quit').addEventListener('click', function () {
    if (!S) return;
    S.running = false; cancelAnimationFrame(S.raf); S = null;
    NT.sound.bgmStop();
    $('#countdown').hidden = true;
    paintReady(); show('scr-ready');
  });

  /* ---------- けっか ---------- */
  function finish() {
    S.running = false;
    cancelAnimationFrame(S.raf);
    NT.sound.bgmStop();
    NT.sound.play('end');
    var total = S.correct + S.wrong;
    var acc = total ? S.correct / total : 0;
    var avg = S.times.length ? S.times.reduce(function (a, b) { return a + b; }, 0) / S.times.length : 0;
    var rec = { score: S.score, correct: S.correct, total: total, acc: Math.round(acc * 1000) / 1000, avg: Math.round(avg), combo: S.maxCombo, lv: S.level };
    var hadStamp = !!(NT.store.stamps()[NT.today()] || []).length;
    var cmp = NT.store.recordPlay(GAME, S.mode, rec);
    var notes = [];
    if (!isChallenge) { var m = adjustLevel(S.mode, S.score); if (m) notes.push(m); }
    if (S.mode === 'normal' && !hardOpen() && NT.store.modeStats(GAME, 'normal').best >= HARD_OPEN) {
      NT.store.setExtra(GAME, 'hardOpen', true);
      notes.push('上級モードが ひらきました！');
    }
    var chFirst = false;
    if (isChallenge) chFirst = NT.store.recordChallenge(GAME, S.score, { acc: rec.acc, avg: rec.avg, combo: rec.combo });
    renderResult(rec, cmp, notes, !hadStamp, chFirst, S.mode);
    S = null;
  }

  function diffHTML(now, before) {
    if (before === null || before === undefined) return '<b>—</b><em>はじめて</em>';
    var d = now - before;
    var cls = d > 0 ? 'up' : d < 0 ? 'down' : '';
    var arrow = d > 0 ? '▲+' + d : d < 0 ? '▼' + d : '±0';
    return '<b>' + before + '</b><em class="' + cls + '">' + arrow + '</em>';
  }
  function shareTextFor(rec, m, cmp) {
    var lines = ['あたまの たいそう ' + NT.shortDate(NT.today()), '① 逆ストループ（' + (m === 'hard' ? '上級' : 'ふつう') + '）',
      '🏅 ' + rec.score + '点' + (cmp.isBest ? ' ベスト更新！' : ''),
      '🎯 ' + NT.bar(rec.acc, 10) + ' ' + Math.round(rec.acc * 100) + '%',
      '🔥 最大コンボ ' + rec.combo];
    var u = NT.shareURL(); if (u) lines.push(u);
    return lines.join('\n');
  }

  /* 結果を画像で保存（../js/kyu-daily.js：このゲームの中だけで 完結）。ふつう・上級・今日のチャレンジ どれでも */
  var lastCard = null;
  function bindCard(rec, cmp, m) {
    var KD = window.KyuDaily, btn = $('#res-card');
    var info = {
      game: '逆ストループ', mode: isChallenge ? '今日のチャレンジ' : (m === 'hard' ? '上級' : 'ふつう') + ' Lv.' + rec.lv, date: NT.today(),
      score: rec.score, unit: '点', newBest: !!(cmp.isBest && !cmp.firstTime),
      lines: ['正答率 ' + Math.round(rec.acc * 100) + '%（' + rec.correct + '/' + rec.total + '）', '平均 回答時間 ' + (rec.avg / 1000).toFixed(2) + '秒', '最大コンボ ' + rec.combo]
    };
    lastCard = function () { return KD ? KD.card(info) : null; };
    btn.hidden = !KD;
    btn.addEventListener('click', function () {
      var c = lastCard(); if (!c) return;
      NT.sound.play('tap');
      KD.save(c, 'nou-tore-stroop-' + info.date + '-' + rec.score + '.png', 'あたまの たいそう 逆ストループ', '逆ストループ ' + rec.score + '点');
    });
  }

  function renderResult(rec, cmp, notes, newStamp, chFirst, m) {
    var el = $('#scr-result');
    var series = NT.store.dailySeries(GAME, m, 14);
    var h = '<div class="bar"><a class="iconbtn" href="../index.html" aria-label="トップへ">' + NT.icon.back + '</a><h1>けっか</h1></div>';
    h += '<div class="res-score" id="res-score"><div class="modetag">① 逆ストループ・' + (isChallenge ? '今日のチャレンジ' : (m === 'hard' ? '上級' : 'ふつう') + ' Lv.' + rec.lv) + '</div>' +
      '<div class="num" id="res-num">' + rec.score + '<small>点</small></div>' +
      (cmp.isBest ? '<span class="newbest">ベスト こうしん！</span>' : cmp.firstTime ? '<span class="newbest">はじめての きろく</span>' : '') + '</div>';
    h += '<div class="stats">' +
      '<div><b id="res-acc">' + Math.round(rec.acc * 100) + '%</b><span>正答率 ' + rec.correct + '/' + rec.total + '</span></div>' +
      '<div><b id="res-avg">' + (rec.avg / 1000).toFixed(2) + '<small>秒</small></b><span>平均 回答時間</span></div>' +
      '<div><b>' + rec.combo + '</b><span>最大コンボ</span></div></div>';
    h += '<div class="cmp" id="res-cmp">' +
      '<div><span>これまでの ベスト</span>' + diffHTML(rec.score, cmp.prevBest) + '</div>' +
      '<div><span>前回</span>' + diffHTML(rec.score, cmp.prevLast ? cmp.prevLast.score : null) + '</div></div>';
    notes.forEach(function (n) { h += '<div class="notice">' + NT.esc(n) + '</div>'; });
    h += '<div class="panel"><h3>この2週間（日ごとの いちばん いい点）</h3><div id="res-graph">' + NT.sparkline(series, { label: '直近14日の記録' }) + '</div></div>';
    h += '<div class="panel stamp-row"><span class="stamp-big' + (newStamp ? ' anim' : '') + '">' + NT.stampSVG(NT.parseDate(NT.today()).d) + '</span>' +
      '<div><p>' + (newStamp ? 'きょうの スタンプを おしました！' : 'きょうの スタンプは おしてあります') + '</p>' +
      '<p style="font-size:15px;color:var(--ink-2)">れんぞく ' + NT.store.streak() + '日</p>' +
      '<button class="btn small" id="res-stamps" style="margin-top:4px">スタンプカード</button></div></div>';
    var shareText;
    if (isChallenge) {
      var cs = NT.challengeStatus();
      h += '<div class="panel"><h3>今日のチャレンジ ' + NT.shortDate(NT.today()) + '</h3>' +
        '<p style="margin:0;font-weight:800">' + (chFirst ? 'きょうの きろく：' + rec.score + '点' : 'きょうの きろくは 1回目の ' + cs.scores[GAME] + '点 です') + '</p>' +
        (cs.complete ? '<p style="margin:4px 0 0;font-size:20px;font-weight:900" id="ch-total">ごうけい ' + cs.total + '点</p>' : '') + '</div>';
      shareText = NT.challengeShareText();
    } else {
      shareText = shareTextFor(rec, m, cmp);
    }
    h += '<div class="panel"><h3>けっかを おくる（問題の中身は 入りません）</h3>' + NT.shareBlockHTML(shareText) +
      '<button class="btn wide card-btn" id="res-card">けっかを 画像で 保存</button></div>';
    var cs2 = isChallenge ? NT.challengeStatus() : null;
    if (cs2) cs2.next = NT.challengeNext(GAME);
    h += '<div class="res-actions">' +
      (cs2 ? NT.challengeNextHTML(GAME) : '<button class="btn primary" id="again">もう一度</button>') +
      '<a class="btn" href="../index.html">トップへ</a>' +
      '<button class="btn" id="res-ready">' + (isChallenge ? 'もどる' : 'モードを えらぶ') + '</button></div>';
    el.innerHTML = h;
    NT.bindShare(shareText);
    bindCard(rec, cmp, m);
    $('#res-stamps').addEventListener('click', function () { paintCal(); NT.openModal('stampcard'); });
    var ag = $('#again'); if (ag) ag.addEventListener('click', start);
    $('#res-ready').addEventListener('click', function () { paintReady(); show('scr-ready'); });
    show('scr-result');
    kyuSay(cmp.isBest && !cmp.firstTime ? 'ベスト こうしん！ すごい！' : 'おつかれさま！ 切りかえ、じょうずだったよ');
    if (newStamp) setTimeout(function () { NT.sound.play('stamp'); }, 350);
  }

  /* ---------- お手本（最初の1回） ---------- */
  var tutTimers = [];
  function tutAt(ms, fn) { tutTimers.push(setTimeout(fn, ms)); }
  function tutClear() { tutTimers.forEach(clearTimeout); tutTimers = []; }
  function moveHand(hand, btn) {
    var pad = $('#tut-pad');
    var pr = pad.getBoundingClientRect(), br = btn.getBoundingClientRect();
    hand.style.left = (br.left - pr.left + br.width / 2 + 8) + 'px';
    hand.style.top = (br.top - pr.top + br.height / 2 - 26) + 'px';
  }
  function runTutorial() {
    tutClear();
    var q = { rule: 'imi', meaning: 'aka', ink: 'ao' };
    $('#tut-pad').innerHTML = padHTML(SET.normal) + '<div class="tut-hand" id="tut-hand">' + NT.icon.hand + '</div>';
    $('#tut-actions').hidden = true;
    var hand = $('#tut-hand');
    function setRule(rule) {
      q.rule = rule;
      $('#tut-rule').setAttribute('data-rule', rule);
      $('#tut-rule').innerHTML = ruleHTML(rule);
      paintWord(q, $('#tut-word'), $('#tut-wshape'), $('#tut-card'));
    }
    function press(key) {
      var b = $('#tut-pad [data-color="' + key + '"]');
      moveHand(hand, b);
      tutAt(800, function () { hand.classList.add('tap'); b.classList.add('pressed', 'hint'); NT.sound.play('pon'); var mk = $('#tut-mark'); mk.className = 'mark'; void mk.offsetWidth; mk.className = 'mark ok'; mk.textContent = '○'; });
      tutAt(1050, function () { hand.classList.remove('tap'); b.classList.remove('pressed'); });
      tutAt(1900, function () { b.classList.remove('hint'); });
    }
    setRule('imi');
    $('#tut-cap').innerHTML = 'お題が <em>いみ</em> のときは<br>文字の いみ「あか」を おします';
    tutAt(900, function () { press('aka'); });
    tutAt(3200, function () {
      setRule('iro');
      var r = $('#tut-rule'); r.classList.remove('swap'); void r.offsetWidth; r.classList.add('swap');
      $('#tut-cap').innerHTML = 'お題が <em>いろ</em> に かわったら<br>文字の いろ「あお」を おします';
    });
    tutAt(4200, function () { press('ao'); });
    tutAt(6500, function () {
      $('#tut-cap').innerHTML = '30びょうで たくさん正解！<br>まちがえると −2びょう';
      $('#tut-actions').hidden = false;
    });
  }
  function openTutorial() {
    $('#tut').hidden = false;
    runTutorial();
    kyuSay('上の 合図を 見て、「いみ」か「いろ」で 答えてね');
  }
  function closeTutorial() {
    tutClear();
    $('#tut').hidden = true;
    NT.store.setTutorialSeen(GAME, true);
  }
  $('#tut-again').addEventListener('click', runTutorial);
  $('#tut-skip').addEventListener('click', closeTutorial);
  $('#tut-start').addEventListener('click', function () { closeTutorial(); start(); });
  $('#show-tut').addEventListener('click', openTutorial);

  $('#start').addEventListener('click', function () {
    if (!NT.store.tutorialSeen(GAME)) { openTutorial(); return; }
    start();
  });

  paintReady();
  show('scr-ready');
  if (!NT.store.tutorialSeen(GAME)) openTutorial();

  /* キュッポ工房キット（https://kenji111w-tech.github.io/kit/）。一覧の「▶ チュートリアル」（?tutorial=1）から来たら、最初に お手本 */
  function kyuSay(t) { try { var k = window.KyuppoBrand; if (k && k.say && t) k.say(t); } catch (e) {} }
  var KB = window.KyuppoBrand = window.KyuppoBrand || {};
  KB.onTutorial = function () { if ($('#tut').hidden) openTutorial(); };
  if (/[?&]tutorial=1(&|$)/.test(location.search)) window.addEventListener('load', function () { if (!KB.ready && $('#tut').hidden) openTutorial(); });

  // テスト・確認用に答えだけ見られるようにする（遊びには影響しない）
  window.__stroop = {
    makeCard: function () { return lastCard ? lastCard() : null; },
    question: function () { return S && S.q ? { rule: S.q.rule, meaning: S.q.meaning, ink: S.q.ink, answer: S.q.answer } : null; },
    running: function () { return !!(S && S.running); }
  };
})();
