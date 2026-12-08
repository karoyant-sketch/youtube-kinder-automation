/* ============================================================
   game_templates.js — extra adu-motion-video scenes for the ApeZone long videos.
   Loaded after templates.js. Same conventions: absolute seconds, *word* = accent colour,
   every state is computed from t (frames can be rendered in any order).

   Media: every scene takes `image` (still) and/or `video` = {dir, n, fps} (gameplay moment
   extracted to sc/<dir>/f_0001.jpg ...). Video wins when both are given.
   Captions: window.CAPTIONS = [{t0, t1, words: [[word, start, end], ...]}] -> small 3D
   karaoke captions at the bottom (drawn in the overlay layer).
   ============================================================ */
(() => {
  const css = `
  .tag.tc span{display:none}
  .apz-cap{position:absolute;left:50%;bottom:64px;transform:translateX(-50%);perspective:700px;display:flex;gap:14px;
    font:900 46px 'Adu Sans','PingFang SC',sans-serif;letter-spacing:.5px;white-space:nowrap;pointer-events:none}
  .apz-cap b{display:inline-block;color:#fff;transform-origin:50% 100%;
    text-shadow:0 1px 0 #bbb,0 2px 0 #999,0 3px 0 #777,0 4px 0 #555,0 6px 12px rgba(0,0,0,.85);
    -webkit-text-stroke:2px rgba(0,0,0,.55);paint-order:stroke fill}
  .apz-cap b.on{color:#FFC531;text-shadow:0 1px 0 #d9a100,0 2px 0 #b98700,0 3px 0 #946b00,0 4px 0 #6e5000,0 8px 18px rgba(0,0,0,.9)}
  .apz-sweep{position:absolute;inset:0;background:linear-gradient(105deg,transparent 35%,rgba(255,255,255,.22) 50%,transparent 65%);mix-blend-mode:screen}
  .apz-bar{position:absolute;left:0;top:0;height:6px;background:#FFC531;transform-origin:0 50%}
  `;
  const st = document.createElement('style'); st.textContent = css; document.head.appendChild(st);
  const FONT = "'Adu Sans','PingFang SC',sans-serif";
  const ACC = s => String(s || '').replace(/\*(.+?)\*/g, '<span style="color:#FFC531">$1</span>');
  const esc = s => String(s || '').replace(/&/g, '&amp;').replace(/</g, '&lt;');
  const A = s => ACC(esc(s));

  /* ---------- media (still or gameplay clip) ---------- */
  function media(parent, o, w, h, x, y, filter = '') {
    const src = o.video ? seqSrc(o.video.dir, 1, o.video.n) : o.image;
    const e = mk(parent, `<div style="width:${w}px;height:${h}px;overflow:hidden;background:#000"><img src="${src}" style="width:100%;height:100%;object-fit:cover;display:block;${filter}"></div>`, x, y, { ax: .5, ay: .5 });
    e._img = e.querySelector('img');
    e.tick = t => { if (o.video) setFrame(e._img, seqAt(o.video.dir, o.video.n, o.video.fps, t, o.t0, false)); };
    return e;
  }
  const bgMedia = (sc, o, blur = 0, dim = 0) => media(sc.el, o, 1920, 1080, 960, 540, blur || dim ? `filter:blur(${blur}px) brightness(${1 - dim})` : '');
  const kb = (t, o, seed = 0, amt = 1) => {     // Ken Burns push + drift (lighter on clips)
    const p = EZ.inout(pr(t, o.t0, o.t1)), k = o.video ? .45 * amt : amt;
    const dir = hash(seed) > .5 ? 1 : -1;
    return { s: 1.03 + .10 * k * p + (o.video ? .02 : 0), x: 960 + dir * 40 * k * (p - .5), y: 540 - 18 * k * (p - .5) };
  };
  const punch = (t, at, amt = .06) => 1 + amt * Math.max(0, 1 - pr(t, at, at + .5)) * (pr(t, at - .05, at) > 0 ? 1 : 0);
  const shade = (sc, css) => { const d = mk(sc.el, `<div style="width:1920px;height:1080px;background:${css}"></div>`, 0, 0); place(d, { o: 1 }); return d; };
  const sweep = sc => { const d = mk(sc.el, '<div class="apz-sweep" style="width:1920px;height:1080px"></div>', 0, 0); return t0 => t => place(d, { x: lerp(-1900, 1900, EZ.inout(pr(t, t0, t0 + .9))), y: 0, o: pr(t, t0, t0 + .1) * (1 - pr(t, t0 + .8, t0 + .9)) }); };
  const brand = sc => mk(sc.el, `<div style="font:800 26px ${FONT};color:#fff;letter-spacing:3px;opacity:.85">${esc(CONFIG.brand)}</div>`, 1840, 52, { ax: 1 });
  const tagline = (sc, s) => s ? mk(sc.el, `<div style="font:800 26px ${FONT};color:#111;background:#FFC531;padding:8px 20px;border-radius:8px;letter-spacing:2px;box-shadow:0 8px 24px rgba(0,0,0,.4)">${esc(s).toUpperCase()}</div>`, 120, 96) : null;
  const underline = (sc, x, y, w) => { const d = mk(sc.el, `<div style="width:${w}px;height:10px;border-radius:5px;background:#FFC531"></div>`, x, y); return at => t => place(d, { sx: EZ.out5(pr(t, at, at + .45)), o: pr(t, at, at + .05) }); };
  const textBox = (sc, html, x, y, w, opt = {}) => mk(sc.el, `<div style="white-space:normal;width:${w}px;${opt.style || ''}">${html}</div>`, x, y, opt);

  /* ---------- full-bleed moment with lower third ---------- */
  TPL.shot = o => {
    const sc = new Scene(o.t0, o.t1, '#000', { trans: o.trans === undefined ? 'flash' : o.trans, fa: .35 });
    const bg = bgMedia(sc, o);
    shade(sc, 'linear-gradient(180deg,rgba(0,0,0,.45) 0%,rgba(0,0,0,0) 26%,rgba(0,0,0,0) 50%,rgba(0,0,0,.88) 100%)');
    const sw = sweep(sc)(o.t0 + .3);
    const kick = tagline(sc, o.kicker);
    const title = o.title ? textBox(sc, A(o.title), 120, 780, 1500, { ay: 1, style: `font:900 88px/1.04 ${FONT};color:#fff;letter-spacing:-1px;text-shadow:0 6px 30px rgba(0,0,0,.6)` }) : null;
    const ul = o.title ? underline(sc, 124, 800, 260)(o.t0 + .6) : null;
    const cap = o.caption ? textBox(sc, A(o.caption), 120, 830, 1500, { style: `font:600 40px/1.3 ${FONT};color:#eee` }) : null;
    const credit = o.credit ? mk(sc.el, `<div style="font:500 20px ${FONT};color:rgba(255,255,255,.6)">${esc(o.credit)}</div>`, 1840, 1040, { ax: 1, ay: 1 }) : null;
    const br = brand(sc);
    sc.update = t => {
      bg.tick(t); const k = kb(t, o, o.t0); place(bg, { ...k, s: k.s * punch(t, o.t0 + .35, .04) });
      sw(t);
      if (kick) show(kick, t, o.t0 + .2, { k: 'left', out: o.t1 - .3 });
      if (title) show(title, t, o.t0 + .35, { k: 'mask', out: o.t1 - .3 });
      if (ul) ul(t);
      if (cap) show(cap, t, o.t0 + .7, { k: 'up', out: o.t1 - .3 });
      if (credit) show(credit, t, o.t0 + .5, {});
      show(br, t, o.t0, {});
    };
    if (o.title) S(o.t0 + .35, 'swipe', .35);
  };

  /* ---------- game title card ---------- */
  TPL.gameTitle = o => {
    const sc = new Scene(o.t0, o.t1, '#000', { trans: o.trans === undefined ? 'circle' : o.trans, tc: '#FFC531' });
    const bg = bgMedia(sc, o, 22, .45);
    const card = mk(sc.el, `<div style="width:760px;border-radius:26px;overflow:hidden;box-shadow:0 40px 120px rgba(0,0,0,.7),0 0 0 2px rgba(255,255,255,.14)"><img src="${o.cover || o.image || ''}" style="width:100%;height:auto;display:block"></div>`, 1440, 540, { ax: .5, ay: .5 });
    const cardV = !o.cover && o.video ? media(sc.el, o, 760, 428, 1440, 540) : null;
    if (cardV) { card.style.display = 'none'; cardV.firstChild.style.borderRadius = '26px'; cardV.firstChild.style.boxShadow = '0 40px 120px rgba(0,0,0,.7)'; }
    const C = cardV || card;
    const kick = tagline(sc, o.kicker);
    const title = textBox(sc, A(o.title), 120, 300, 880, { style: `font:900 100px/1.0 ${FONT};color:#fff;letter-spacing:-2px;text-shadow:0 10px 40px rgba(0,0,0,.5)` });
    const sub = o.sub ? textBox(sc, A(o.sub), 120, 0, 780, { style: `font:600 40px/1.3 ${FONT};color:#ddd` }) : null;
    const chips = (o.chips || []).map(c => mk(sc.el, `<div style="font:800 30px ${FONT};color:#111;background:#fff;padding:12px 26px;border-radius:40px;display:inline-block">${esc(c)}</div>`, 0, 900));
    const layChips = () => { let cx = 120; chips.forEach(c => { c._x = cx; cx += c.offsetWidth + 18; }); };
    const sw = sweep(sc)(o.t0 + .9);
    const br = brand(sc);
    sc.update = t => {
      bg.tick(t); if (cardV) cardV.tick(t);
      place(bg, kb(t, o, 7));
      const rx = 18 * (1 - EZ.out5(pr(t, o.t0 + .25, o.t0 + 1.1)));
      show(C, t, o.t0 + .25, { k: 'zoom', out: o.t1 - .3, s: 1 + .03 * pr(t, o.t0, o.t1), r: -2 + 2 * EZ.out(pr(t, o.t0, o.t0 + 1)) });
      C.style.transform += ` perspective(900px) rotateY(${-rx.toFixed(2)}deg)`;
      if (kick) show(kick, t, o.t0 + .15, { k: 'left', out: o.t1 - .3 });
      show(title, t, o.t0 + .3, { k: 'slam', out: o.t1 - .3 });
      if (sub) { sub._y = 300 + title.offsetHeight + 30; show(sub, t, o.t0 + .8, { k: 'up', out: o.t1 - .3 }); }
      layChips(); chips.forEach((c, i) => show(c, t, o.t0 + 1.1 + i * .2, { k: 'pop', out: o.t1 - .3 }));
      sw(t); show(br, t, o.t0, {});
    };
    S(o.t0 + .3, 'hit', .7); (o.chips || []).forEach((c, i) => S(o.t0 + 1.1 + i * .2, 'pop', .35));
  };

  /* ---------- moment card left + bullet facts right ---------- */
  TPL.facts = o => {
    const sc = new Scene(o.t0, o.t1, '#0B0B0F', { grid: 'gridD', trans: o.trans === undefined ? 'wipe' : o.trans, tc: '#FFC531' });
    const bg = bgMedia(sc, o, 40, .72);
    const card = media(sc.el, o, 900, 506, 560, 600);
    card.firstChild.style.borderRadius = '22px'; card.firstChild.style.boxShadow = '0 30px 90px rgba(0,0,0,.6)';
    const title = mk(sc.el, `<div style="font:900 66px ${FONT};color:#fff">${A(o.title)}</div>`, 110, 120);
    const ul = underline(sc, 112, 205, 200)(o.t0 + .5);
    const n = (o.items || []).length;
    const rows = (o.items || []).map(([s], i) => mk(sc.el, `<div style="display:flex;align-items:flex-start;gap:24px;width:780px"><div style="flex:none;width:58px;height:58px;border-radius:14px;background:#FFC531;color:#111;display:flex;align-items:center;justify-content:center;font:900 32px ${FONT}">${i + 1}</div><div style="font:700 40px/1.25 ${FONT};color:#fff;white-space:normal">${A(s)}</div></div>`, 1080, 600 - (n * 150) / 2 + i * 150 + 20));
    const br = brand(sc);
    sc.update = t => {
      bg.tick(t); card.tick(t);
      place(bg, kb(t, o, 3));
      show(title, t, o.t0 + .15, { k: 'up', out: o.t1 - .3 }); ul(t);
      const rx = 14 * (1 - EZ.out5(pr(t, o.t0 + .3, o.t0 + 1.2)));
      show(card, t, o.t0 + .3, { k: 'left', out: o.t1 - .3, s: (1 + .03 * pr(t, o.t0, o.t1)) * punch(t, (o.items[0] || [0, o.t0])[1], .02) });
      card.style.transform += ` perspective(1000px) rotateY(${rx.toFixed(2)}deg)`;
      rows.forEach((r, i) => show(r, t, o.items[i][1], { k: 'right', out: o.t1 - .3 }));
      show(br, t, o.t0, {});
    };
    (o.items || []).forEach(([, at], i) => S(at, 'card', .45, .3, { n: i }));
  };

  /* ---------- countdown rank ---------- */
  TPL.rank = o => {
    const sc = new Scene(o.t0, o.t1, '#000', { trans: o.trans === undefined ? 'flash' : o.trans });
    const bg = bgMedia(sc, o);
    shade(sc, 'linear-gradient(90deg,rgba(0,0,0,.88) 0%,rgba(0,0,0,.55) 45%,rgba(0,0,0,0) 75%)');
    const num = mk(sc.el, `<div style="font:900 380px/1 ${FONT};color:#FFC531;letter-spacing:-12px;text-shadow:0 2px 0 #c99700,0 5px 0 #a07800,0 9px 0 #6e5200,0 24px 60px rgba(0,0,0,.6)">#${esc(o.n)}</div>`, 110, 140);
    const title = textBox(sc, A(o.title), 120, 560, 1000, { style: `font:900 90px/1.04 ${FONT};color:#fff` });
    const sub = o.sub ? textBox(sc, A(o.sub), 120, 0, 980, { style: `font:600 40px/1.3 ${FONT};color:#ddd` }) : null;
    const credit = o.credit ? mk(sc.el, `<div style="font:500 20px ${FONT};color:rgba(255,255,255,.6)">${esc(o.credit)}</div>`, 1840, 1040, { ax: 1, ay: 1 }) : null;
    const br = brand(sc);
    sc.update = t => {
      bg.tick(t); place(bg, kb(t, o, o.n));
      show(num, t, o.t0 + .15, { k: 'slam', out: o.t1 - .3 });
      num.style.transform += ` perspective(800px) rotateX(${(25 * (1 - EZ.out5(pr(t, o.t0 + .15, o.t0 + .8)))).toFixed(2)}deg)`;
      show(title, t, o.t0 + .45, { k: 'mask', out: o.t1 - .3 });
      if (sub) { sub._y = 560 + title.offsetHeight + 24; show(sub, t, o.t0 + .8, { k: 'up', out: o.t1 - .3 }); }
      if (credit) show(credit, t, o.t0 + .5, {});
      show(br, t, o.t0, {});
    };
    sc.cam = t => { const [sx, sy] = shake(t, o.t0 + .15, .3, 14); return { x: 960, y: 540, sx, sy }; };
    S(o.t0 + .15, 'hit', .9);
  };

  /* ---------- big statement ---------- */
  TPL.statement = o => {
    const sc = new Scene(o.t0, o.t1, '#000', { trans: o.trans === undefined ? 'blur' : o.trans });
    const bg = (o.image || o.video) ? bgMedia(sc, o, 6, .62) : null;
    const q = textBox(sc, A(o.text), 960, 520, 1600, { ax: .5, ay: .5, style: `font:900 112px/1.08 ${FONT};color:#fff;letter-spacing:-3px;text-align:center;text-shadow:0 3px 0 #999,0 6px 0 #555,0 18px 50px rgba(0,0,0,.7)` });
    const br = brand(sc);
    sc.update = t => {
      if (bg) { bg.tick(t); place(bg, kb(t, o, 11)); }
      show(q, t, o.t0 + .25, { k: 'slam', d: .45, s: 1 + .04 * pr(t, o.t0, o.t1), out: o.t1 - .3 });
      q.style.transform += ` perspective(900px) rotateX(${(20 * (1 - EZ.out5(pr(t, o.t0 + .25, o.t0 + .9)))).toFixed(2)}deg)`;
      show(br, t, o.t0, {});
    };
    sc.cam = t => { const [sx, sy] = shake(t, o.t0 + .3, .3, 10); return { x: 960, y: 540, sx, sy }; };
    S(o.t0 + .25, 'hit', .8);
  };

  /* ---------- chapter card: stripes + number + title ---------- */
  TPL.chapter = o => {
    const sc = new Scene(o.t0, o.t1, '#0B0B0F', { trans: o.trans === undefined ? 'wipe' : o.trans, tc: '#FFC531' });
    const bg = (o.image || o.video) ? bgMedia(sc, o, 10, .55) : null;
    const stripes = [0, 1, 2].map(i => mk(sc.el, `<div style="width:2400px;height:${[120, 40, 16][i]}px;background:${['#FFC531', '#fff', '#FFC531'][i]}"></div>`, -240, 640 + [0, 150, 220][i], { }));
    const num = mk(sc.el, `<div style="font:900 64px ${FONT};color:#111;letter-spacing:6px;background:#FFC531;padding:4px 18px;border-radius:8px">${esc(o.label || 'PART ' + (o.n || ''))}</div>`, 140, 548);
    const title = textBox(sc, A(o.title), 140, 520, 1600, { ay: 1, style: `font:900 120px/1.0 ${FONT};color:#fff;letter-spacing:-3px;text-shadow:0 4px 0 #666,0 20px 50px rgba(0,0,0,.6)` });
    const br = brand(sc);
    sc.update = t => {
      if (bg) { bg.tick(t); place(bg, kb(t, o, 5)); }
      stripes.forEach((s, i) => { const p = EZ.out5(pr(t, o.t0 + .1 + i * .08, o.t0 + .6 + i * .08)); const q = EZ.in(pr(t, o.t1 - .4, o.t1)); place(s, { x: -2400 + 2160 * p + 2400 * q, r: -4, o: 1 }); });
      show(num, t, o.t0 + .45, { k: 'left', out: o.t1 - .35 });
      show(title, t, o.t0 + .3, { k: 'mask', out: o.t1 - .35 });
      show(br, t, o.t0, {});
    };
    S(o.t0 + .1, 'whoosh', .6); S(o.t0 + .45, 'hit', .6);
  };

  /* ---------- 3D karaoke captions (overlay, bottom) ---------- */
  const CAPS = window.CAPTIONS || [];
  if (CAPS.length) {
    const box = document.createElement('div'); box.className = 'apz-cap'; document.getElementById('stage').appendChild(box);
    let cur = null;
    const prev = window.OVERLAY;
    window.OVERLAY = t => {
      if (prev) prev(t);
      const g = CAPS.find(c => t >= c.t0 && t < c.t1);
      if (g !== cur) { cur = g; box.innerHTML = g ? g.words.map(w => `<b>${esc(w[0])}</b>`).join('') : ''; }
      if (!g) { box.style.opacity = 0; return; }
      box.style.opacity = Math.min(1, (t - g.t0) / .08, (g.t1 - t) / .08).toFixed(3);
      [...box.children].forEach((el, i) => {
        const [, s] = g.words[i]; const p = pr(t, s - .04, s + .18), on = t >= s - .02;
        const pop = 1 + .22 * Math.sin(Math.PI * clamp(p)) ;
        el.className = on && (i === g.words.length - 1 || t < g.words[i + 1][1]) ? 'on' : '';
        el.style.transform = `translateY(${((1 - EZ.out(pr(t, g.t0 + i * .02, g.t0 + .2 + i * .02))) * 30).toFixed(1)}px) rotateX(${((1 - EZ.out(p)) * (on ? 0 : 0) + (on ? 0 : 20)).toFixed(1)}deg) scale(${(on ? pop : .96).toFixed(3)})`;
      });
    };
  }

  /* thin progress bar at the very top */
  const bar = document.createElement('div'); bar.className = 'apz-bar'; bar.style.width = '1920px'; document.getElementById('stage').appendChild(bar);
  const prev2 = window.OVERLAY;
  window.OVERLAY = t => { if (prev2) prev2(t); bar.style.transform = `scaleX(${(t / (window.END || CONFIG.end)).toFixed(4)})`; };
})();
