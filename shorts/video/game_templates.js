/* ============================================================
   game_templates.js — extra adu-motion-video scenes for the ApeZone long videos.
   Loaded after templates.js. Same conventions: absolute seconds, *word* = accent colour,
   every state is computed from t (frames can be rendered in any order).
   ============================================================ */
(() => {
  // hide the base templates' running timecode HUD (keep brand)
  const st = document.createElement('style'); st.textContent = '.tag.tc span{display:none}'; document.head.appendChild(st);
  const FONT = "'Adu Sans','PingFang SC',sans-serif";
  const ACC = s => String(s || '').replace(/\*(.+?)\*/g, '<span style="color:#FFC531">$1</span>');
  const esc = s => String(s || '').replace(/&/g, '&amp;').replace(/</g, '&lt;');
  const A = s => ACC(esc(s));

  function bgImage(sc, src, blur = 0, dim = .0) {
    const w = mk(sc.el, `<div style="width:1920px;height:1080px;overflow:hidden;background:#000"><img src="${src}" style="width:100%;height:100%;object-fit:cover;display:block;${blur ? `filter:blur(${blur}px) brightness(${1 - dim})` : ''}"></div>`, 960, 540, { ax: .5, ay: .5 });
    return w;
  }
  const kb = (t, t0, t1, seed = 0) => {          // slow Ken Burns push + drift
    const p = EZ.inout(pr(t, t0, t1));
    const dir = hash(seed) > .5 ? 1 : -1;
    return { s: 1.04 + .10 * p, x: 960 + dir * 40 * (p - .5), y: 540 - 18 * (p - .5) };
  };
  const shade = (sc, css) => { const d = mk(sc.el, `<div style="width:1920px;height:1080px;background:${css}"></div>`, 0, 0); place(d, { o: 1 }); return d; };
  const brand = sc => mk(sc.el, `<div style="font:800 26px ${FONT};color:#fff;letter-spacing:3px;opacity:.85">${esc(CONFIG.brand)}</div>`, 1780, 52, { ax: 1 });
  const tagline = (sc, s) => s ? mk(sc.el, `<div style="font:700 24px ${FONT};color:#111;background:#FFC531;padding:8px 18px;border-radius:8px;letter-spacing:2px">${esc(s).toUpperCase()}</div>`, 120, 96) : null;

  /* full-bleed screenshot with lower third */
  TPL.shot = o => {
    const sc = new Scene(o.t0, o.t1, '#000', { trans: o.trans === undefined ? 'flash' : o.trans, fa: .35 });
    const bg = bgImage(sc, o.image);
    shade(sc, 'linear-gradient(180deg,rgba(0,0,0,.45) 0%,rgba(0,0,0,0) 28%,rgba(0,0,0,0) 52%,rgba(0,0,0,.85) 100%)');
    const kick = tagline(sc, o.kicker);
    const title = o.title ? mk(sc.el, `<div style="font:800 84px/1.05 ${FONT};color:#fff;letter-spacing:-1px;white-space:normal;width:1500px;text-shadow:0 6px 30px rgba(0,0,0,.6)">${A(o.title)}</div>`, 120, 800, { ay: 1 }) : null;
    const cap = o.caption ? mk(sc.el, `<div style="font:500 40px/1.3 ${FONT};color:#e8e8e8;white-space:normal;width:1500px">${A(o.caption)}</div>`, 120, 830) : null;
    const credit = o.credit ? mk(sc.el, `<div style="font:500 20px ${FONT};color:rgba(255,255,255,.6)">${esc(o.credit)}</div>`, 1800, 1040, { ax: 1, ay: 1 }) : null;
    const br = brand(sc);
    sc.update = t => {
      place(bg, kb(t, o.t0, o.t1, o.t0));
      bg;
      if (kick) show(kick, t, o.t0 + .2, { k: 'left', out: o.t1 - .3 });
      if (title) show(title, t, o.t0 + .35, { k: 'up', out: o.t1 - .3 });
      if (cap) show(cap, t, o.t0 + .7, { k: 'up', out: o.t1 - .3 });
      if (credit) show(credit, t, o.t0 + .5, {});
      show(br, t, o.t0, {});
    };
    if (o.title) S(o.t0 + .35, 'swipe', .35);
  };

  /* game title card: blurred key art + sharp cover + release chip */
  TPL.gameTitle = o => {
    const sc = new Scene(o.t0, o.t1, '#000', { trans: o.trans === undefined ? 'circle' : o.trans, tc: '#FFC531' });
    const bg = bgImage(sc, o.image, 28, .45);
    const card = mk(sc.el, `<div style="width:760px;border-radius:26px;overflow:hidden;box-shadow:0 40px 120px rgba(0,0,0,.7),0 0 0 2px rgba(255,255,255,.12)"><img src="${o.cover || o.image}" style="width:100%;height:auto;display:block"></div>`, 1440, 540, { ax: .5, ay: .5 });
    const kick = tagline(sc, o.kicker);
    const title = mk(sc.el, `<div style="font:900 96px/1.02 ${FONT};color:#fff;letter-spacing:-2px;white-space:normal;width:880px">${A(o.title)}</div>`, 120, 300);
    const sub = o.sub ? mk(sc.el, `<div style="font:500 40px/1.3 ${FONT};color:#ddd;white-space:normal;width:780px">${A(o.sub)}</div>`, 120, 0) : null;
    const chips = (o.chips || []).map(c => mk(sc.el, `<div style="font:700 30px ${FONT};color:#111;background:#fff;padding:12px 26px;border-radius:40px;display:inline-block">${esc(c)}</div>`, 0, 900));
    const layChips = () => { let cx = 120; chips.forEach(c => { c._x = cx; cx += c.offsetWidth + 18; }); };
    const br = brand(sc);
    sc.update = t => {
      place(bg, kb(t, o.t0, o.t1, 7)); bg;
      show(card, t, o.t0 + .25, { k: 'zoom', out: o.t1 - .3, s: 1 + .03 * pr(t, o.t0, o.t1), r: -2 + 2 * EZ.out(pr(t, o.t0, o.t0 + 1)) });
      if (kick) show(kick, t, o.t0 + .15, { k: 'left', out: o.t1 - .3 });
      show(title, t, o.t0 + .3, { k: 'slam', out: o.t1 - .3 });
      if (sub) { sub._y = 300 + title.offsetHeight + 30; show(sub, t, o.t0 + .8, { k: 'up', out: o.t1 - .3 }); }
      layChips(); chips.forEach((c, i) => show(c, t, o.t0 + 1.1 + i * .2, { k: 'pop', out: o.t1 - .3 }));
      show(br, t, o.t0, {});
    };
    S(o.t0 + .3, 'hit', .7);
  };

  /* screenshot card left + bullet facts right */
  TPL.facts = o => {
    const sc = new Scene(o.t0, o.t1, '#0B0B0F', { grid: 'gridD', trans: o.trans === undefined ? 'wipe' : o.trans, tc: '#FFC531' });
    const bg = bgImage(sc, o.image, 40, .7);
    const card = mk(sc.el, `<div style="width:900px;height:506px;border-radius:22px;overflow:hidden;box-shadow:0 30px 90px rgba(0,0,0,.6)"><img src="${o.image}" style="width:100%;height:100%;object-fit:cover;display:block"></div>`, 560, 600, { ax: .5, ay: .5 });
    const title = mk(sc.el, `<div style="font:800 64px ${FONT};color:#fff">${A(o.title)}</div>`, 110, 120);
    const n = (o.items || []).length;
    const rows = (o.items || []).map(([s], i) => mk(sc.el, `<div style="display:flex;align-items:flex-start;gap:24px;width:780px"><div style="flex:none;width:54px;height:54px;border-radius:14px;background:#FFC531;color:#111;display:flex;align-items:center;justify-content:center;font:800 30px ${FONT}">${i + 1}</div><div style="font:600 40px/1.25 ${FONT};color:#fff;white-space:normal">${A(s)}</div></div>`, 1080, 600 - (n * 150) / 2 + i * 150 + 20));
    const br = brand(sc);
    sc.update = t => {
      place(bg, kb(t, o.t0, o.t1, 3)); bg;
      show(title, t, o.t0 + .15, { k: 'up', out: o.t1 - .3 });
      show(card, t, o.t0 + .3, { k: 'left', out: o.t1 - .3, s: 1 + .03 * pr(t, o.t0, o.t1) });
      rows.forEach((r, i) => show(r, t, o.items[i][1], { k: 'right', out: o.t1 - .3 }));
      show(br, t, o.t0, {});
    };
    (o.items || []).forEach(([, at], i) => S(at, 'card', .45, .3, { n: i }));
  };

  /* countdown rank: huge number over screenshot */
  TPL.rank = o => {
    const sc = new Scene(o.t0, o.t1, '#000', { trans: o.trans === undefined ? 'flash' : o.trans });
    const bg = bgImage(sc, o.image);
    shade(sc, 'linear-gradient(90deg,rgba(0,0,0,.88) 0%,rgba(0,0,0,.55) 45%,rgba(0,0,0,0) 75%)');
    const num = mk(sc.el, `<div style="font:900 380px/1 ${FONT};color:#FFC531;letter-spacing:-12px;text-shadow:0 20px 60px rgba(0,0,0,.5)">#${esc(o.n)}</div>`, 110, 140);
    const title = mk(sc.el, `<div style="font:800 90px/1.05 ${FONT};color:#fff;white-space:normal;width:1000px">${A(o.title)}</div>`, 120, 560);
    const sub = o.sub ? mk(sc.el, `<div style="font:500 40px/1.3 ${FONT};color:#ddd;white-space:normal;width:980px">${A(o.sub)}</div>`, 120, 0) : null;
    const credit = o.credit ? mk(sc.el, `<div style="font:500 20px ${FONT};color:rgba(255,255,255,.6)">${esc(o.credit)}</div>`, 1800, 1040, { ax: 1, ay: 1 }) : null;
    const br = brand(sc);
    sc.update = t => {
      place(bg, kb(t, o.t0, o.t1, o.n)); bg;
      show(num, t, o.t0 + .15, { k: 'slam', out: o.t1 - .3 });
      show(title, t, o.t0 + .45, { k: 'up', out: o.t1 - .3 });
      if (sub) { sub._y = 560 + title.offsetHeight + 24; show(sub, t, o.t0 + .8, { k: 'up', out: o.t1 - .3 }); }
      if (credit) show(credit, t, o.t0 + .5, {});
      show(br, t, o.t0, {});
    };
    sc.cam = t => { const [sx, sy] = shake(t, o.t0 + .15, .3, 14); return { x: 960, y: 540, sx, sy }; };
    S(o.t0 + .15, 'hit', .9);
  };

  /* big statement over darkened screenshot */
  TPL.statement = o => {
    const sc = new Scene(o.t0, o.t1, '#000', { trans: o.trans === undefined ? 'blur' : o.trans });
    const bg = o.image ? bgImage(sc, o.image, 6, .6) : null; if (bg) { }
    const q = mk(sc.el, `<div style="font:900 110px/1.1 ${FONT};color:#fff;letter-spacing:-3px;text-align:center;white-space:normal;width:1600px">${A(o.text)}</div>`, 960, 520, { ax: .5, ay: .5 });
    const br = brand(sc);
    sc.update = t => {
      if (bg) { place(bg, kb(t, o.t0, o.t1, 11)); }
      show(q, t, o.t0 + .25, { k: 'slam', d: .45, s: 1 + .04 * pr(t, o.t0, o.t1), out: o.t1 - .3 });
      show(br, t, o.t0, {});
    };
    S(o.t0 + .25, 'hit', .8);
  };
})();
