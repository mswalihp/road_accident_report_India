/* Road Accidents in India: dashboard. Plain JavaScript, no libraries.
   Reads data/dashboard/dashboard_data.json (built by scripts/build_dashboard_data.py). */
(function () {
  'use strict';

  /* ------------------------------------------------------------------ helpers */
  const $ = (s, r) => (r || document).querySelector(s);
  const NS = 'http://www.w3.org/2000/svg';

  function h(tag, props, kids) {
    const e = document.createElement(tag);
    props = props || {};
    for (const k in props) {
      const v = props[k];
      if (v == null || v === false) continue;
      if (k === 'class') e.className = v;
      else if (k === 'text') e.textContent = v;
      else if (k === 'style') e.setAttribute('style', v);
      else if (k.startsWith('on')) e.addEventListener(k.slice(2), v);
      else e.setAttribute(k, v === true ? '' : v);
    }
    (kids || []).forEach(c => { if (c != null) e.appendChild(typeof c === 'string' ? document.createTextNode(c) : c); });
    return e;
  }
  function svg(tag, attrs, parent) {
    const e = document.createElementNS(NS, tag);
    for (const k in (attrs || {})) e.setAttribute(k, attrs[k]);
    if (parent) parent.appendChild(e);
    return e;
  }
  const clear = el => { while (el.firstChild) el.removeChild(el.firstChild); };
  const isNum = v => typeof v === 'number' && isFinite(v);
  const fmtN = n => isNum(n) ? Math.round(n).toLocaleString('en-IN') : '–';
  const trim0 = s => s.replace(/\.0+$/, '');
  function fmtRate(v) {
    if (!isNum(v)) return '–';
    if (v >= 100) return Math.round(v).toLocaleString('en-IN');
    if (v >= 1) return v.toFixed(1);
    return v.toFixed(2);
  }
  function fmtAxis(v) {
    const a = Math.abs(v);
    if (a >= 1e7) return trim0((v / 1e7).toFixed(1)) + ' cr';
    if (a >= 1e5) return trim0((v / 1e5).toFixed(1)) + ' lakh';
    if (a >= 1000) return v.toLocaleString('en-IN');
    return trim0(String(Math.round(v * 100) / 100));
  }
  const fmtPct = v => isNum(v) ? (v >= 10 ? v.toFixed(0) : v.toFixed(1)) + '%' : '–';
  function niceMax(v) {
    if (!(v > 0)) return 1;
    const p = Math.pow(10, Math.floor(Math.log10(v)));
    const f = v / p;
    const n = f <= 1 ? 1 : f <= 2 ? 2 : f <= 2.5 ? 2.5 : f <= 5 ? 5 : 10;
    return n * p;
  }
  function debounce(fn, ms) { let t; return function () { clearTimeout(t); t = setTimeout(fn, ms); }; }

  /* ------------------------------------------------------------------ theme + colour */
  const THEMES = ['auto', 'light', 'dark'];
  let themeMode = 'auto';
  try { const t = localStorage.getItem('rai-theme'); if (THEMES.includes(t)) themeMode = t; } catch (e) { /* ignore */ }
  function applyTheme() {
    const r = document.documentElement;
    if (themeMode === 'auto') r.removeAttribute('data-theme'); else r.setAttribute('data-theme', themeMode);
    const b = $('#themeBtn'); if (b) b.textContent = 'Theme: ' + themeMode;
  }
  function isDark() {
    const t = document.documentElement.getAttribute('data-theme');
    if (t) return t === 'dark';
    return window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches;
  }
  const RAMP = ['#cce3fd', '#9dc8f7', '#6aabf1', '#338ced', '#2370cd', '#1757ac', '#0e3d7e'];
  function hex2rgb(x) { return [1, 3, 5].map(i => parseInt(x.slice(i, i + 2), 16)); }
  function rampStops() { return isDark() ? RAMP.slice().reverse() : RAMP; }
  function rampColor(t) {
    const st = rampStops();
    t = Math.max(0, Math.min(1, t));
    const x = t * (st.length - 1), i = Math.min(st.length - 2, Math.floor(x)), f = x - i;
    const a = hex2rgb(st[i]), b = hex2rgb(st[i + 1]);
    const c = a.map((v, k) => Math.round(v + (b[k] - v) * f));
    const lum = (0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]) / 255;
    return { bg: 'rgb(' + c.join(',') + ')', fg: lum > 0.55 ? '#191919' : '#ffffff' };
  }
  const css = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim();

  /* ------------------------------------------------------------------ tooltip */
  const tip = $('#tip');
  function showTip(evt, nodes) {
    clear(tip);
    nodes.forEach(n => tip.appendChild(n));
    tip.hidden = false;
    const pad = 14, w = tip.offsetWidth, hgt = tip.offsetHeight;
    let x = evt.clientX + pad, y = evt.clientY + pad;
    if (x + w > window.innerWidth - 8) x = evt.clientX - w - pad;
    if (y + hgt > window.innerHeight - 8) y = evt.clientY - hgt - pad;
    tip.style.left = Math.max(8, x) + 'px';
    tip.style.top = Math.max(8, y) + 'px';
  }
  const hideTip = () => { tip.hidden = true; };
  const tv = t => h('div', { class: 'tv', text: t });
  const tl = t => h('div', { class: 'tl', text: t });

  /* ------------------------------------------------------------------ generic table-view helper */
  function tableView(host, headers, rows, title) {
    clear(host);
    const t = h('table', { class: 'data' }, [
      h('thead', {}, [h('tr', {}, headers.map(x => h('th', { text: x })))]),
      h('tbody', {}, rows.map(r => h('tr', {}, r.map(c => h('td', { class: 'num', text: c })))))
    ]);
    host.appendChild(h('details', { class: 'tbl' }, [h('summary', { text: title || 'View as table' }), h('div', { class: 'table-wrap' }, [t])]));
  }

  /* ------------------------------------------------------------------ charts */
  function lineChart(el, o) {
    clear(el);
    const W = Math.max(280, el.clientWidth || 600);
    const H = o.height || (W < 480 ? 250 : 320);
    const m = { l: o.yTitle ? 60 : 52, r: o.endLabels ? (W < 480 ? 70 : 120) : 16, t: 14, b: 30 };
    const all = [].concat.apply([], o.series.map(s => s.pts)).filter(p => isNum(p[1]));
    if (!all.length) { el.appendChild(h('p', { class: 'note', text: 'No data for this selection.' })); return; }
    const xs = all.map(p => p[0]);
    const x0 = Math.min.apply(null, xs), x1 = Math.max.apply(null, xs);
    const yMax = niceMax(Math.max.apply(null, all.map(p => p[1])) * 1.04);
    const yMin = o.yMin != null ? o.yMin : 0;
    const X = x => m.l + (x1 === x0 ? 0.5 : (x - x0) / (x1 - x0)) * (W - m.l - m.r);
    const Y = y => H - m.b - (y - yMin) / (yMax - yMin) * (H - m.t - m.b);
    const s = svg('svg', { viewBox: '0 0 ' + W + ' ' + H, width: W, height: H });
    el.appendChild(s);
    // grid + y ticks
    const ny = 4;
    for (let i = 0; i <= ny; i++) {
      const v = yMin + (yMax - yMin) * i / ny;
      svg('line', { x1: m.l, x2: W - m.r, y1: Y(v), y2: Y(v), class: i === 0 ? 'axis' : 'grid' }, s);
      const t = svg('text', { x: m.l - 8, y: Y(v) + 4, 'text-anchor': 'end' }, s); t.textContent = (o.yFmt || fmtAxis)(v);
    }
    // x ticks
    const span = x1 - x0, steps = [1, 2, 5, 10, 20, 25];
    let step = steps.find(st => span / st <= (W < 480 ? 5 : 8)) || 25;
    let start = Math.ceil(x0 / step) * step;
    for (let x = start; x <= x1; x += step) {
      const t = svg('text', { x: X(x), y: H - 8, 'text-anchor': 'middle' }, s); t.textContent = o.xFmt ? o.xFmt(x) : x;
    }
    if (o.yTitle) { const t = svg('text', { x: 0, y: 10, 'text-anchor': 'start' }, s); t.textContent = o.yTitle; t.setAttribute('class', 'lbl-strong'); }
    // series
    const surface = css('--surface');
    o.series.forEach(se => {
      const pts = se.pts.filter(p => isNum(p[1]));
      if (!pts.length) return;
      const d = pts.map((p, i) => (i ? 'L' : 'M') + X(p[0]).toFixed(1) + ' ' + Y(p[1]).toFixed(1)).join('');
      svg('path', { d: d, fill: 'none', stroke: se.color, 'stroke-width': 2, 'stroke-linejoin': 'round', 'stroke-linecap': 'round' }, s);
      const last = pts[pts.length - 1];
      svg('circle', { cx: X(last[0]), cy: Y(last[1]), r: 4, fill: se.color, stroke: surface, 'stroke-width': 2 }, s);
    });
    if (o.endLabels) {
      const items = o.series.map(se => { const pts = se.pts.filter(p => isNum(p[1])); const l = pts[pts.length - 1]; return l ? { se: se, y: Y(l[1]), l: l } : null; }).filter(Boolean).sort((a, b) => a.y - b.y);
      for (let i = 1; i < items.length; i++) if (items[i].y - items[i - 1].y < 16) items[i].y = items[i - 1].y + 16;
      items.forEach(it => {
        const t = svg('text', { x: X(it.l[0]) + 10, y: it.y + 4 }, s);
        t.setAttribute('class', 'lbl-strong');
        t.textContent = (o.yFmt || fmtAxis)(it.l[1]) + (o.series.length > 1 ? ' ' + it.se.name : '');
      });
    }
    // interaction: crosshair + one tooltip with every series
    const xsU = Array.from(new Set(xs)).sort((a, b) => a - b);
    const cross = svg('line', { y1: m.t, y2: H - m.b, class: 'cross', visibility: 'hidden' }, s);
    const dots = o.series.map(se => svg('circle', { r: 4, fill: se.color, stroke: surface, 'stroke-width': 2, visibility: 'hidden' }, s));
    const hit = svg('rect', { x: m.l, y: m.t, width: W - m.l - m.r, height: H - m.t - m.b, fill: 'transparent', tabindex: 0, 'aria-label': 'Chart values, use left and right arrow keys' }, s);
    hit.style.cursor = 'crosshair';
    let idx = null;
    function at(i, evt) {
      idx = Math.max(0, Math.min(xsU.length - 1, i));
      const xv = xsU[idx];
      cross.setAttribute('x1', X(xv)); cross.setAttribute('x2', X(xv)); cross.setAttribute('visibility', 'visible');
      const rows = [tl(o.xFmt ? o.xFmt(xv) : String(xv))];
      o.series.forEach((se, k) => {
        const p = se.pts.find(q => q[0] === xv && isNum(q[1]));
        if (p) {
          dots[k].setAttribute('cx', X(xv)); dots[k].setAttribute('cy', Y(p[1])); dots[k].setAttribute('visibility', 'visible');
          rows.push(h('div', { class: 'tr' }, [h('i', { style: 'background:' + se.color }), h('span', { class: 'tv', text: (o.tipFmt || o.yFmt || fmtN)(p[1]) }), h('span', { class: 'tl', text: se.name })]));
        } else dots[k].setAttribute('visibility', 'hidden');
      });
      const r = hit.getBoundingClientRect();
      showTip(evt || { clientX: r.left + (X(xv) - m.l) / (W - m.l - m.r) * r.width, clientY: r.top + 20 }, rows);
    }
    function off() { cross.setAttribute('visibility', 'hidden'); dots.forEach(d => d.setAttribute('visibility', 'hidden')); hideTip(); }
    hit.addEventListener('pointermove', e => {
      const r = hit.getBoundingClientRect();
      const frac = (e.clientX - r.left) / r.width, xv = x0 + frac * (x1 - x0);
      let best = 0, bd = Infinity; xsU.forEach((v, i) => { const dd = Math.abs(v - xv); if (dd < bd) { bd = dd; best = i; } });
      at(best, e);
    });
    hit.addEventListener('pointerleave', off);
    hit.addEventListener('blur', off);
    hit.addEventListener('focus', () => at(xsU.length - 1));
    hit.addEventListener('keydown', e => {
      if (e.key === 'ArrowLeft') { at((idx == null ? xsU.length - 1 : idx) - 1); e.preventDefault(); }
      if (e.key === 'ArrowRight') { at((idx == null ? xsU.length - 1 : idx) + 1); e.preventDefault(); }
    });
  }

  function columnChart(el, items, o) {
    clear(el);
    o = o || {};
    const W = Math.max(280, el.clientWidth || 500), H = o.height || 240;
    const m = { l: 46, r: 8, t: 20, b: 34 };
    const max = niceMax(Math.max.apply(null, items.map(i => i.value || 0)) * 1.05) || 1;
    const s = svg('svg', { viewBox: '0 0 ' + W + ' ' + H, width: W, height: H });
    el.appendChild(s);
    const Y = v => H - m.b - v / max * (H - m.t - m.b);
    for (let i = 0; i <= 4; i++) {
      const v = max * i / 4;
      svg('line', { x1: m.l, x2: W - m.r, y1: Y(v), y2: Y(v), class: i === 0 ? 'axis' : 'grid' }, s);
      const t = svg('text', { x: m.l - 6, y: Y(v) + 4, 'text-anchor': 'end' }, s); t.textContent = fmtAxis(v);
    }
    const n = items.length, slot = (W - m.l - m.r) / n, bw = Math.min(34, slot - 4);
    const peak = items.reduce((a, b, i) => (b.value > items[a].value ? i : a), 0);
    items.forEach((it, i) => {
      const x = m.l + slot * i + (slot - bw) / 2, y = Y(it.value || 0), bh = Math.max(0, H - m.b - y);
      const r = Math.min(4, bw / 2, bh);
      const d = 'M' + x + ' ' + (H - m.b) + 'V' + (y + r) + 'Q' + x + ' ' + y + ' ' + (x + r) + ' ' + y + 'H' + (x + bw - r) + 'Q' + (x + bw) + ' ' + y + ' ' + (x + bw) + ' ' + (y + r) + 'V' + (H - m.b) + 'Z';
      const bar = svg('path', { d: d, fill: css('--s1') }, s);
      if (i !== peak) bar.setAttribute('fill-opacity', '0.55');
      const t = svg('text', { x: x + bw / 2, y: H - 14, 'text-anchor': 'middle' }, s); t.textContent = it.label;
      if (i === peak) { const lv = svg('text', { x: x + bw / 2, y: y - 6, 'text-anchor': 'middle' }, s); lv.setAttribute('class', 'lbl-strong'); lv.textContent = fmtN(it.value); }
      const hit = svg('rect', { x: m.l + slot * i, y: m.t, width: slot, height: H - m.t - m.b, fill: 'transparent', tabindex: 0, 'aria-label': it.label + ': ' + fmtN(it.value) }, s);
      const on = e => { bar.setAttribute('fill-opacity', '1'); showTip(e, [tv(fmtN(it.value)), tl(it.tip || it.label)]); };
      const offf = () => { bar.setAttribute('fill-opacity', i === peak ? '1' : '0.55'); hideTip(); };
      hit.addEventListener('pointermove', on); hit.addEventListener('pointerleave', offf);
      hit.addEventListener('focus', () => { const r = hit.getBoundingClientRect(); on({ clientX: r.left + r.width / 2, clientY: r.top + 20 }); });
      hit.addEventListener('blur', offf);
    });
  }

  function scatter(el, pts, o) {
    clear(el);
    const W = Math.max(300, el.clientWidth || 560), H = Math.max(300, Math.min(460, W * 0.8));
    const m = { l: 52, r: 14, t: 14, b: 44 };
    const xMax = niceMax(Math.max.apply(null, pts.map(p => p.x)) * 1.05), yMax = niceMax(Math.max.apply(null, pts.map(p => p.y)) * 1.05);
    const X = v => m.l + v / xMax * (W - m.l - m.r), Y = v => H - m.b - v / yMax * (H - m.t - m.b);
    const s = svg('svg', { viewBox: '0 0 ' + W + ' ' + H, width: W, height: H });
    el.appendChild(s);
    for (let i = 0; i <= 4; i++) {
      const v = yMax * i / 4;
      svg('line', { x1: m.l, x2: W - m.r, y1: Y(v), y2: Y(v), class: i === 0 ? 'axis' : 'grid' }, s);
      const t = svg('text', { x: m.l - 6, y: Y(v) + 4, 'text-anchor': 'end' }, s); t.textContent = fmtAxis(v);
      const vx = xMax * i / 4;
      const tx = svg('text', { x: X(vx), y: H - m.b + 16, 'text-anchor': 'middle' }, s); tx.textContent = fmtAxis(vx);
    }
    const xt = svg('text', { x: (m.l + W - m.r) / 2, y: H - 6, 'text-anchor': 'middle' }, s); xt.textContent = o.xTitle;
    const yt = svg('text', { x: 0, y: 10 }, s); yt.textContent = o.yTitle; yt.setAttribute('class', 'lbl-strong');
    if (o.refX != null) {
      svg('line', { x1: X(o.refX), x2: X(o.refX), y1: m.t, y2: H - m.b, stroke: css('--ink2'), 'stroke-width': 1 }, s);
      const t = svg('text', { x: X(o.refX) + 4, y: m.t + 10 }, s); t.textContent = o.refLabel;
    }
    const surface = css('--surface');
    const placed = [];
    const draw = pts.slice().sort((a, b) => (a.sel ? 1 : 0) - (b.sel ? 1 : 0));
    draw.forEach(p => {
      const c = svg('circle', { cx: X(p.x), cy: Y(p.y), r: p.sel ? 7 : 5, fill: p.hollow ? 'none' : p.color, stroke: p.hollow ? p.color : surface, 'stroke-width': p.hollow ? 1.5 : 2 }, s);
      if (p.sel) c.setAttribute('stroke', css('--ink'));
      placed.push({ x: X(p.x) - 6, y: Y(p.y) - 6, w: 12, h: 12 });
    });
    // direct labels, greedy placement away from points and other labels
    const offs = [[8, 4], [-8, 4], [0, -9], [0, 15], [8, -7], [-8, -7], [8, 13], [-8, 13]];
    pts.slice().sort((a, b) => (b.sel ? 1 : 0) - (a.sel ? 1 : 0) || b.weight - a.weight).forEach(p => {
      const tw = p.label.length * 6.4 + 2;
      for (const [dx, dy] of offs) {
        const anchorEnd = dx < 0, x = X(p.x) + dx - (anchorEnd ? tw : 0), y = Y(p.y) + dy - 10;
        if (x < 0 || x + tw > W || y < 0 || y + 12 > H - m.b + 10) continue;
        const clash = placed.some(q => x < q.x + q.w && x + tw > q.x && y < q.y + q.h && y + 12 > q.y);
        if (!clash) {
          const t = svg('text', { x: X(p.x) + dx, y: Y(p.y) + dy, 'text-anchor': anchorEnd ? 'end' : 'start' }, s);
          t.textContent = p.label; if (p.sel) t.setAttribute('class', 'lbl-strong');
          placed.push({ x: x, y: y, w: tw, h: 12 });
          break;
        }
      }
    });
    // nearest-point hit layer
    const hit = svg('rect', { x: 0, y: 0, width: W, height: H, fill: 'transparent' }, s);
    function near(e) {
      const r = hit.getBoundingClientRect(), sx = W / r.width;
      const px = (e.clientX - r.left) * sx, py = (e.clientY - r.top) * sx;
      let best = null, bd = 30 * 30; pts.forEach(p => { const dd = Math.pow(X(p.x) - px, 2) + Math.pow(Y(p.y) - py, 2); if (dd < bd) { bd = dd; best = p; } });
      return best;
    }
    hit.addEventListener('pointermove', e => { const p = near(e); if (p) { showTip(e, p.tip); hit.style.cursor = 'pointer'; } else { hideTip(); hit.style.cursor = 'default'; } });
    hit.addEventListener('pointerleave', hideTip);
    hit.addEventListener('click', e => { const p = near(e); if (p && o.onPick) o.onPick(p.geo); });
  }

  /* ------------------------------------------------------------------ data + state */
  let D, IN, STATES = [], NAME = {}, BD = {}, XT = {}, CITY = {};
  const S = { measure: 'killed', norm: 'pop', sel: 'IN', rq: 'KA', area: 'IN', view: 'causes' };
  const TIER_LEVEL = { 'Fuller reporting pattern': 3, 'Partial reporting pattern': 2, 'Mainly serious crashes recorded': 1, 'Too few deaths to assess': 0 };
  const TILES = { LA: [3, 0], JK: [2, 1], HP: [3, 1], PB: [2, 2], CH: [3, 2], UK: [4, 2], RJ: [1, 3], HR: [2, 3], DL: [3, 3], UP: [4, 3], BR: [5, 3], SK: [6, 3], AR: [8, 3], GJ: [1, 4], MP: [3, 4], CG: [4, 4], JH: [5, 4], WB: [6, 4], AS: [7, 4], NL: [8, 4], DH: [1, 5], MH: [2, 5], TS: [3, 5], OD: [4, 5], ML: [7, 5], MN: [8, 5], GA: [2, 6], KA: [3, 6], AP: [4, 6], TR: [7, 6], MZ: [8, 6], KL: [3, 7], TN: [4, 7], PY: [5, 7], LD: [1, 7], AN: [8, 8] };
  const MEASURES = {
    killed: { label: 'Deaths', key: 'killed' },
    accidents: { label: 'Accidents', key: 'accidents' },
    injured: { label: 'People injured', key: 'injured' },
    fatal: { label: 'Fatal accidents', key: 'fatal_accidents' },
    ksi: { label: 'Killed or seriously injured (standardised)', key: 'ksi_standardised' }
  };
  const NORMS = {
    count: { label: 'Total (no adjustment)', short: '', fn: (v, s) => v, note: 'Totals mostly rank states by size, not by risk.' },
    pop: { label: '1 lakh (100,000) people', short: 'per lakh people', fn: (v, s) => s.population ? v / s.population * 1e5 : null, note: 'Per 1 lakh residents, using the 2024 population.' },
    veh: { label: '10,000 registered vehicles', short: 'per 10,000 vehicles', fn: (v, s) => s.vehicles_2022 ? v / s.vehicles_2022 * 1e4 : null, note: 'Per 10,000 registered vehicles (2022, the latest in the report). Vehicles are counted where they are registered, so Delhi, Chandigarh and Puducherry look safer than they are.' },
    km: { label: '1,000 km of road', short: 'per 1,000 km of road', fn: (v, s) => s.road_km_2022 ? v / s.road_km_2022 * 1e3 : null, note: 'Per 1,000 km of road network (2022). Dense urban territories look high because their roads are short.' }
  };
  const val = (s, key) => { const v = s[key]; return isNum(v) ? v : null; };
  function measureValue(s) {
    const raw = val(s, MEASURES[S.measure].key);
    if (raw == null) return null;
    return NORMS[S.norm].fn(raw, s);
  }
  const fmtMeasure = v => S.norm === 'count' ? fmtN(v) : fmtRate(v);

  function sigIcon(level) {
    if (level == null) return null;
    const s = svg('svg', { class: 'sig', width: 14, height: 11, viewBox: '0 0 14 11', 'aria-hidden': 'true' });
    [4, 7, 10].forEach((hh, i) => svg('rect', { x: i * 5, y: 11 - hh, width: 4, height: hh, rx: 1, class: i < level ? '' : 'off' }, s));
    return s;
  }
  const tierLevel = s => s.reporting_tier in TIER_LEVEL ? TIER_LEVEL[s.reporting_tier] : null;
  const tierText = s => s.reporting_tier || '';

  /* ------------------------------------------------------------------ hero countdown */
  const LANES = [];
  function buildHero() {
    const nat = D.national[D.national.length - 1], prev = D.national[D.national.length - 2];
    const year = Math.round(nat.year);
    const days = (year % 4 === 0 && (year % 100 !== 0 || year % 400 === 0)) ? 366 : 365, secs = days * 86400;
    const spec = [
      { k: 'killed', label: 'A person is killed', unit: 'deaths' },
      { k: 'injured', label: 'A person is injured', unit: 'injured' },
      { k: 'accidents', label: 'An accident is recorded', unit: 'accidents' }
    ];
    const box = $('#lanes'); clear(box);
    spec.forEach(sp => {
      const iv = secs / nat[sp.k];
      const lane = h('div', { class: 'lane' }, [
        h('div', { class: 'lane-top' }, [
          h('div', {}, [h('span', { class: 'lane-label', text: sp.label }), h('span', { class: 'lane-every', text: ' every ' + fmtInterval(iv) })]),
          h('div', { class: 'lane-next' }, ['next in ', h('b', { text: '--:--' })])
        ]),
        h('div', { class: 'road', 'aria-hidden': 'true' }, [h('i')]),
        h('div', { class: 'lane-today' }, ['Counted so far today: ', h('b', { text: '0' }), ' ' + sp.unit])
      ]);
      box.appendChild(lane);
      LANES.push({ iv: iv, el: lane, bar: $('i', lane), next: $('.lane-next b', lane), today: $('.lane-today b', lane), last: 0 });
    });
    const perDay = nat.killed / days;
    $('#heroEvery').textContent = fmtInterval(secs / nat.killed, true);
    $('#heroSub').textContent = fmtN(nat.killed) + ' people were killed and ' + fmtN(nat.injured) + ' injured in ' + fmtN(nat.accidents) + ' road accidents recorded by police in ' + year + '. That is about ' + fmtN(perDay) + ' deaths every day.';
    $('#heroNote').textContent = 'Averages at ' + year + ' rates, counted from midnight India time. This describes how often events happen on average, not when the next one will.';
    tick();
    setInterval(tick, 1000);
  }
  function fmtInterval(s, words) {
    if (s < 120) return Math.round(s) + (words ? ' seconds' : ' seconds');
    const m = Math.floor(s / 60), r = Math.round(s - m * 60);
    return words ? Math.round(s / 60) + ' minutes' : m + ' min ' + r + ' s';
  }
  function tick() {
    const ist = Date.now() + 5.5 * 3600e3, sod = (ist / 1000) % 86400;
    LANES.forEach(L => {
      const el = sod % L.iv, rem = Math.ceil(L.iv - el);
      L.next.textContent = String(Math.floor(rem / 60)).padStart(2, '0') + ':' + String(rem % 60).padStart(2, '0');
      L.today.textContent = fmtN(Math.floor(sod / L.iv));
      const frac = Math.min(1, (el + 1) / L.iv);
      if (el < L.last) {
        L.bar.style.transition = 'none'; L.bar.style.width = '0%'; void L.bar.offsetWidth; L.bar.style.transition = '';
        L.el.classList.add('flash'); setTimeout(() => L.el.classList.remove('flash'), 1200);
      }
      L.bar.style.width = (frac * 100).toFixed(2) + '%';
      L.last = el;
    });
  }

  /* ------------------------------------------------------------------ overview */
  const TREND = {
    killed: { label: 'Deaths', get: n => n.killed, fmt: fmtN },
    accidents: { label: 'Accidents', get: n => n.accidents, fmt: fmtN },
    injured: { label: 'People injured', get: n => n.injured, fmt: fmtN },
    killed_per_lakh_pop: { label: 'Deaths per 1 lakh people', get: n => n.killed_per_lakh_pop, fmt: fmtRate },
    accidents_per_lakh_pop: { label: 'Accidents per 1 lakh people', get: n => n.accidents_per_lakh_pop, fmt: fmtRate },
    severity: { label: 'Deaths per 100 accidents', get: n => n.accidents ? n.killed / n.accidents * 100 : null, fmt: fmtRate },
    killed_per_10k_vehicles: { label: 'Deaths per 10,000 registered vehicles', get: n => n.killed_per_10k_vehicles, fmt: fmtRate, note: 'Vehicle counts are published only up to 2022.' }
  };
  function buildOverview() {
    const nat = D.national[D.national.length - 1], prev = D.national[D.national.length - 2], year = Math.round(nat.year);
    $('#overviewLede').textContent = 'Deaths on India’s roads have risen from ' + fmtN(D.national[0].killed) + ' in ' + Math.round(D.national[0].year) + ' to ' + fmtN(nat.killed) + ' in ' + year + '. Population and traffic grew too, so the rate per person and the share of crashes that kill are the better measures of whether roads are getting safer.';
    const chg = (a, b) => { const c = (a - b) / b * 100; return (c >= 0 ? '+' : '−') + Math.abs(c).toFixed(1) + '% on ' + Math.round(prev.year); };
    const k = [
      ['Accidents', fmtN(nat.accidents), chg(nat.accidents, prev.accidents)],
      ['Deaths', fmtN(nat.killed), chg(nat.killed, prev.killed)],
      ['People injured', fmtN(nat.injured), chg(nat.injured, prev.injured)],
      ['Deaths per 1 lakh people', fmtRate(nat.killed_per_lakh_pop), 'was ' + fmtRate(prev.killed_per_lakh_pop) + ' in ' + Math.round(prev.year)]
    ];
    const box = $('#kpis'); clear(box);
    k.forEach(x => box.appendChild(h('div', { class: 'kpi' }, [h('div', { class: 'v', text: x[1] }), h('div', { class: 'l', text: x[0] + ', ' + year }), h('div', { class: 'd', text: x[2] })])));
    const sel = $('#trendMeasure'); clear(sel);
    Object.keys(TREND).forEach(key => sel.appendChild(h('option', { value: key, text: TREND[key].label })));
    sel.value = 'killed';
    sel.onchange = renderTrend; $('#trendRange').onchange = renderTrend;
    renderTrend();
  }
  function renderTrend() {
    const key = $('#trendMeasure').value, rng = $('#trendRange').value, T = TREND[key];
    const last = D.national[D.national.length - 1].year;
    let rows = D.national.filter(n => rng === 'all' || n.year > last - Number(rng));
    const pts = rows.map(n => [Math.round(n.year), T.get(n)]).filter(p => isNum(p[1]));
    $('#trendTitle').textContent = T.label + ', India, ' + pts[0][0] + ' to ' + pts[pts.length - 1][0];
    lineChart($('#trendChart'), { series: [{ name: T.label, color: css('--s1'), pts: pts }], yFmt: key.includes('per') || key === 'severity' ? fmtRate : fmtAxis, tipFmt: T.fmt, endLabels: true, yMin: 0 });
    const notes = [];
    if (T.note) notes.push(T.note);
    if (pts.some(p => p[0] === 2020)) notes.push('2020 fell sharply during the COVID-19 lockdowns.');
    $('#trendNote').textContent = notes.join(' ');
    tableView($('#trendTable'), ['Year', T.label], pts.slice().reverse().map(p => [String(p[0]), T.fmt(p[1])]));
  }

  /* ------------------------------------------------------------------ states: tile map, ranking, profile */
  function buildStates() {
    const ms = $('#stMeasure'), ns = $('#stNorm');
    Object.keys(MEASURES).forEach(k => ms.appendChild(h('option', { value: k, text: MEASURES[k].label })));
    Object.keys(NORMS).forEach(k => ns.appendChild(h('option', { value: k, text: k === 'count' ? NORMS[k].label : 'per ' + NORMS[k].label })));
    ms.value = S.measure; ns.value = S.norm;
    ms.onchange = () => { S.measure = ms.value; renderStates(); };
    ns.onchange = () => { S.norm = ns.value; renderStates(); };
    const ps = $('#profileSel');
    [IN].concat(STATES.slice().sort((a, b) => a.geo_name.localeCompare(b.geo_name))).forEach(s => ps.appendChild(h('option', { value: s.geo, text: s.geo === 'IN' ? 'India (national)' : s.geo_name })));
    ps.onchange = () => { S.sel = ps.value; renderStates(); renderProfile(); };
    // tile map skeleton
    const tm = $('#tilemap'); tm.style.gridTemplateColumns = 'repeat(9, minmax(0, 1fr))';
    renderStates(); renderProfile();
  }
  function renderStates() {
    $('#stNormNote').textContent = NORMS[S.norm].note + (S.measure === 'ksi' ? ' Standardised: deaths plus the national share of injuries counted as serious, so states that classify injuries differently stay comparable.' : '');
    const rows = STATES.map(s => ({ s: s, v: measureValue(s) }));
    const vals = rows.map(r => r.v).filter(isNum).sort((a, b) => a - b);
    const cap = vals.length ? vals[Math.min(vals.length - 1, Math.floor(vals.length * 0.95))] : 1, lo = 0;
    const scale = v => cap > lo ? (v - lo) / (cap - lo) : 0;
    const mLabel = MEASURES[S.measure].label, nShort = NORMS[S.norm].short;
    $('#rankTitle').textContent = mLabel + (nShort ? ' ' + nShort : '') + ', 2024';
    // tiles
    const tm = $('#tilemap'); clear(tm);
    rows.forEach(r => {
      const pos = TILES[r.s.geo]; if (!pos) return;
      const has = isNum(r.v);
      const c = has ? rampColor(scale(r.v)) : null;
      const b = h('button', { class: 'tile' + (has ? '' : ' na'), type: 'button', 'aria-pressed': String(S.sel === r.s.geo), 'aria-label': r.s.geo_name + ': ' + (has ? fmtMeasure(r.v) : 'no data'), style: 'grid-column:' + (pos[0] + 1) + ';grid-row:' + (pos[1] + 1) + (c ? ';background:' + c.bg + ';color:' + c.fg : '') }, [
        h('b', { text: r.s.geo }), h('small', { text: has ? fmtMeasure(r.v) : '–' })
      ]);
      const ic = sigIcon(tierLevel(r.s)); if (ic) { ic.classList.add('sig'); b.appendChild(ic); }
      b.addEventListener('click', () => { S.sel = r.s.geo; $('#profileSel').value = S.sel; renderStates(); renderProfile(); });
      const tipf = e => showTip(e, stateTip(r.s, has ? fmtMeasure(r.v) + (nShort ? ' ' + nShort : '') : 'No data'));
      b.addEventListener('pointermove', tipf); b.addEventListener('pointerleave', hideTip);
      b.addEventListener('focus', () => { const q = b.getBoundingClientRect(); tipf({ clientX: q.right, clientY: q.top }); }); b.addEventListener('blur', hideTip);
      tm.appendChild(b);
    });
    // legend
    const lg = $('#mapLegend'); clear(lg);
    const rs = rampStops();
    lg.appendChild(h('div', { class: 'ramp' }, [
      h('span', { text: S.norm === 'count' ? '0' : '0' }),
      h('span', { class: 'bar', style: 'background:linear-gradient(90deg,' + rs.join(',') + ')' }),
      h('span', { text: (vals.length && vals[vals.length - 1] > cap ? '≥ ' : '') + fmtMeasure(cap) }),
      h('span', { class: 'na' }, [h('i'), 'no data']),
      h('span', { class: 'na' }, [sigIcon(3) || '', ' recording signal (3 bars fullest)'])
    ]));
    // ranking
    const list = $('#rankList'); clear(list);
    const sorted = rows.slice().sort((a, b) => (isNum(b.v) ? b.v : -1) - (isNum(a.v) ? a.v : -1));
    const mx = vals.length ? vals[vals.length - 1] : 1;
    sorted.forEach((r, i) => {
      const has = isNum(r.v);
      const row = h('button', { class: 'rank-row' + (has ? '' : ' nodata'), type: 'button', 'aria-pressed': String(S.sel === r.s.geo) }, [
        h('span', { class: 'rank-n', text: has ? String(i + 1) : '' }),
        h('span', { class: 'rank-main' }, [
          h('span', { class: 'rank-name' }, [h('span', { text: r.s.geo_name }), sigIcon(tierLevel(r.s)) || '']),
          h('span', { class: 'rank-track' }, [has ? h('i', { style: 'width:' + (mx ? Math.max(0.5, r.v / mx * 100) : 0) + '%' }) : null])
        ]),
        h('span', { class: 'rank-v', text: has ? fmtMeasure(r.v) : 'no data' })
      ]);
      row.addEventListener('click', () => { S.sel = r.s.geo; $('#profileSel').value = S.sel; renderStates(); renderProfile(); });
      row.addEventListener('pointermove', e => showTip(e, stateTip(r.s, has ? fmtMeasure(r.v) + (nShort ? ' ' + nShort : '') : 'No data')));
      row.addEventListener('pointerleave', hideTip);
      list.appendChild(row);
    });
  }
  function stateTip(s, valueText) {
    const rows = [tv(valueText), tl(s.geo_name)];
    if (s.reporting_tier && s.reporting_tier !== 'National reference') rows.push(tl('Recording signal: ' + s.reporting_tier.toLowerCase()));
    return rows;
  }

  const FACTS = [
    ['Deaths', 'killed', fmtN],
    ['Deaths per 1 lakh people', 'killed_per_lakh_pop', fmtRate],
    ['Deaths per 10,000 vehicles (2022 fleet)', 'killed_per_10k_vehicles', fmtRate],
    ['Deaths per 1,000 km of road', 'killed_per_1000km_road', fmtRate],
    ['Deaths per 100 accidents', 'severity', fmtRate],
    ['Killed or seriously injured per lakh (standardised)', 'ksi_standardised_per_lakh_pop', fmtRate],
    ['Deaths of pedestrians, cyclists and two-wheeler riders', 'vru_share_of_deaths_pct', fmtPct],
    ['Deaths on National Highways', 'nh_share_of_deaths_pct', fmtPct],
    ['Deaths in rural areas', 'rural_share_of_deaths_pct', fmtPct],
    ['Deaths blamed on over-speeding', 'overspeed_share_of_deaths_pct', fmtPct],
    ['Women among those killed', 'female_share_of_deaths_pct', fmtPct]
  ];
  function renderProfile() {
    const s = S.sel === 'IN' ? IN : STATES.find(x => x.geo === S.sel);
    const sig = $('#profileSignal'); clear(sig);
    const lv = tierLevel(s);
    if (lv != null) { sig.appendChild(sigIcon(lv)); sig.appendChild(h('span', { text: 'Recording signal: ' + tierText(s).toLowerCase() })); }
    else if (s.geo === 'IN') sig.appendChild(h('span', { text: 'National figures' }));
    const f = $('#profileFacts'); clear(f);
    f.appendChild(h('div', { class: 'fact head' }, [h('span', { text: '2024' }), h('span', { class: 'fv', text: s.geo === 'IN' ? '' : s.geo_name }), h('span', { class: 'fi', text: s.geo === 'IN' ? 'India' : 'India' })]));
    FACTS.forEach(fa => {
      const v = val(s, fa[1]), iv = val(IN, fa[1]);
      f.appendChild(h('div', { class: 'fact' }, [h('span', { text: fa[0] }), h('span', { class: 'fv', text: v == null ? '–' : fa[2](v) }), h('span', { class: 'fi', text: s.geo === 'IN' ? '' : (iv == null ? '–' : fa[2](iv)) })]));
    });
    // trend 2021 to 2024: deaths per lakh, state vs India
    const natPts = D.national.filter(n => n.year >= 2021).map(n => [Math.round(n.year), n.killed_per_lakh_pop]);
    const series = [];
    if (s.geo !== 'IN') {
      const pts = D.state_core.filter(r => r.geo === s.geo && r.road_category === 'All roads').sort((a, b) => a.year - b.year).map(r => [Math.round(r.year), r.population ? r.killed / r.population * 1e5 : null]);
      series.push({ name: s.geo_name, color: css('--s1'), pts: pts });
      series.push({ name: 'India', color: css('--neutral'), pts: natPts });
    } else series.push({ name: 'India', color: css('--s1'), pts: natPts });
    $('#profileTrendTitle').textContent = 'Deaths per 1 lakh people, 2021 to 2024';
    lineChart($('#profileTrend'), { series: series, endLabels: true, yFmt: fmtRate, tipFmt: fmtRate, height: 250 });
    tableView($('#profileTrendTable'), ['Year'].concat(series.map(x => x.name)), natPts.map((p, i) => [String(p[0])].concat(series.map(x => fmtRate(x.pts[i] ? x.pts[i][1] : null)))));
  }

  /* ------------------------------------------------------------------ reporting quality */
  const TIER_COLOR = { 'Fuller reporting pattern': '--s1', 'Partial reporting pattern': '--s3', 'Mainly serious crashes recorded': '--s2' };
  function buildReporting() {
    const sel = $('#rqSel');
    STATES.filter(s => s.reporting_completeness_score != null || s.killed >= 20).slice().sort((a, b) => a.geo_name.localeCompare(b.geo_name)).forEach(s => sel.appendChild(h('option', { value: s.geo, text: s.geo_name })));
    sel.value = S.rq; sel.onchange = () => { S.rq = sel.value; renderRqPerDeath(); renderRqScatter(); };
    renderRqScatter(); renderRqPerDeath(); renderRqTable();
  }
  function renderRqScatter() {
    const pts = STATES.filter(s => isNum(s.injured_per_death) && isNum(s.severity)).map(s => {
      const scored = s.reporting_completeness_score != null;
      const col = scored ? css(TIER_COLOR[s.reporting_tier] || '--neutral') : css('--neutral');
      return { geo: s.geo, x: s.injured_per_death, y: s.severity, label: s.geo, color: col, hollow: !scored, sel: s.geo === S.rq, weight: s.killed,
        tip: [tv(s.geo_name), tl(fmtRate(s.injured_per_death) + ' injured per death'), tl(fmtRate(s.severity) + ' deaths per 100 accidents'), tl(tierText(s))] };
    });
    const bench = IN.benchmark_injured_per_death;
    scatter($('#rqScatter'), pts, { xTitle: 'Injured people recorded per death (higher = fuller recording)', yTitle: 'Deaths per 100 accidents', refX: isNum(bench) ? bench : null, refLabel: 'benchmark ' + fmtRate(bench), onPick: g => { S.rq = g; $('#rqSel').value = g; renderRqPerDeath(); renderRqScatter(); } });
    const lg = $('#rqLegend'); clear(lg);
    [['Fuller reporting pattern', css('--s1'), false], ['Partial reporting pattern', css('--s3'), false], ['Mainly serious crashes recorded', css('--s2'), false], ['Fewer than 100 deaths, not scored', css('--neutral'), true]].forEach(x => {
      const i = h('i', { style: x[2] ? 'background:transparent;border:1.5px solid ' + x[1] : 'background:' + x[1] });
      lg.appendChild(h('span', {}, [i, x[0]]));
    });
  }
  function renderRqPerDeath() {
    const s = STATES.find(x => x.geo === S.rq);
    $('#rqPerDeathTitle').textContent = s.geo_name + ': what is recorded for every death';
    const box = $('#rqPerDeath'); clear(box);
    const rows = [
      ['Injured people', 'injured_per_death', 'Injured people recorded per death', IN.benchmark_injured_per_death, 'benchmark'],
      ['Accidents', 'accidents_per_death', 'Accidents recorded per death', null, null],
      ['Damage-only crashes', 'non_injury_acc_share_pct', 'Share of recorded accidents with no injury (%)', null, null]
    ];
    const wrap = h('div', { class: 'perdeath' });
    rows.forEach(r => {
      const v = val(s, r[1]), iv = val(IN, r[1]);
      const mx = Math.max(v || 0, iv || 0, r[3] || 0) * 1.15 || 1;
      const trk = h('div', { class: 'pd-track' }, [
        h('i', { style: 'width:' + ((v || 0) / mx * 100) + '%' }),
        iv != null ? h('u', { style: 'left:' + (iv / mx * 100) + '%', title: 'India ' + fmtRate(iv) }) : null
      ]);
      const key = ['bar = ' + s.geo_name, 'line = India ' + fmtRate(iv)]; if (r[3]) key.push('benchmark ' + fmtRate(r[3]));
      wrap.appendChild(h('div', { class: 'pd' }, [h('div', { class: 'pd-top' }, [h('span', { text: r[2] }), h('b', { text: v == null ? '–' : fmtRate(v) })]), trk, h('div', { class: 'pd-key', text: key.join('   ·   ') })]));
    });
    box.appendChild(wrap);
    const bits = [];
    if (s.reporting_completeness_score != null) bits.push('Recording score ' + s.reporting_completeness_score + ' of 100 among scored States and UTs (' + tierText(s).toLowerCase() + ').');
    else bits.push('Fewer than 100 deaths, so not scored.');
    if (isNum(s.implied_unrecorded_injuries) && s.implied_unrecorded_injuries > 0 && isNum(IN.benchmark_injured_per_death) && s.reporting_completeness_score != null) bits.push('At the benchmark of ' + fmtRate(IN.benchmark_injured_per_death) + ' injured per death (median of the best-recording quarter of states), about ' + fmtN(s.implied_unrecorded_injuries) + ' more injuries would be on record. This is an order of magnitude, not a count.');
    $('#rqPerDeathNote').textContent = bits.join(' ');
    const extra = [];
    if (s.context_flag) extra.push(s.context_flag + '.');
    if (s.injury_classification_flag) extra.push(s.injury_classification_flag + ' (' + fmtPct(s.grievous_share_of_injured_pct) + ' of injuries), so serious-injury counts are not comparable with other states.');
    const old = $('.flagline', $('#rqPerDeath').parentNode); if (old) old.remove();
    if (extra.length) $('#rqPerDeath').parentNode.insertBefore(h('div', { class: 'flagline', text: extra.join(' ') }), $('#rqPerDeathNote'));
  }
  const RQ_COLS = [
    ['State', s => s.geo_name, null, true],
    ['Deaths', s => s.killed, fmtN],
    ['Accidents per death', s => s.accidents_per_death, fmtRate],
    ['Injured per death', s => s.injured_per_death, fmtRate],
    ['Deaths per 100 accidents', s => s.severity, fmtRate],
    ['Damage-only crashes %', s => s.non_injury_acc_share_pct, fmtPct],
    ['Grievous share of injuries', s => s.grievous_share_of_injured_pct, fmtPct],
    ['Recording signal', s => s.reporting_completeness_score, v => v == null ? 'not scored' : String(v)]
  ];
  let rqSort = { i: 1, dir: -1 };
  function renderRqTable() {
    const t = $('#rqTable'); clear(t);
    const tr = h('tr');
    RQ_COLS.forEach((c, i) => {
      const th = h('th', { text: c[0], tabindex: 0, role: 'button' });
      if (rqSort.i === i) th.setAttribute('aria-sort', rqSort.dir < 0 ? 'descending' : 'ascending');
      const go = () => { rqSort = { i: i, dir: rqSort.i === i ? -rqSort.dir : (i === 0 ? 1 : -1) }; renderRqTable(); };
      th.addEventListener('click', go); th.addEventListener('keydown', e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); go(); } });
      tr.appendChild(th);
    });
    t.appendChild(h('thead', {}, [tr]));
    const c = RQ_COLS[rqSort.i];
    const rows = STATES.slice().sort((a, b) => {
      const x = c[1](a), y = c[1](b);
      if (typeof x === 'string') return rqSort.dir * x.localeCompare(y);
      return rqSort.dir * ((isNum(x) ? x : -Infinity) - (isNum(y) ? y : -Infinity));
    });
    const body = h('tbody');
    rows.forEach(s => {
      const r = h('tr');
      RQ_COLS.forEach((c2, i) => {
        const v = c2[1](s);
        const td = h('td', { class: i === 0 ? '' : 'num' });
        if (i === 0) { const lv = tierLevel(s); td.appendChild(h('span', { text: v + ' ' })); }
        else if (i === RQ_COLS.length - 1) { const ic = sigIcon(tierLevel(s)); if (ic) td.appendChild(ic); td.appendChild(document.createTextNode(' ' + c2[2](v))); td.style.textAlign = 'left'; }
        else td.textContent = c2[2](v);
        r.appendChild(td);
      });
      body.appendChild(r);
    });
    t.appendChild(body);
  }

  /* ------------------------------------------------------------------ explore */
  const DIMS = {
    traffic_violation: { label: 'Traffic violation recorded', note: 'The main violation police recorded for each crash. “Others” covers crashes with no specific violation noted.' },
    impacting_vehicle: { label: 'Impacting vehicle or object', note: 'The vehicle or object that hit the victim.' },
    victim_road_user: { label: 'Who was killed (road-user type)', note: 'Only deaths are published for this breakdown.' },
    collision_type: { label: 'Type of collision' },
    road_feature: { label: 'Road feature at the crash site' },
    road_environment: { label: 'Neighbourhood' },
    weather: { label: 'Weather' },
    junction_type: { label: 'Junction type' },
    traffic_control: { label: 'Traffic control at the junction' },
    vehicle_age: { label: 'Age of the impacting vehicle', ordinal: true },
    load_condition: { label: 'Load on the vehicle' },
    driver_licence: { label: 'Driver’s licence', note: 'Only accident counts are published for this breakdown.' },
    age_group: { label: 'Age of people killed', ordinal: true, note: 'Only deaths are published for this breakdown. Both sexes combined.' },
    area: { label: 'Urban or rural' }
  };
  const LAST_RX = /^(others?|not known|age not known|unknown)/i;
  function buildExplore() {
    const as = $('#exArea'); as.appendChild(h('option', { value: 'IN', text: 'India' }));
    STATES.slice().sort((a, b) => a.geo_name.localeCompare(b.geo_name)).forEach(s => as.appendChild(h('option', { value: s.geo, text: s.geo_name })));
    as.value = S.area; as.onchange = () => { S.area = as.value; renderExplore(); };
    const ds = $('#exDim'); Object.keys(DIMS).forEach(k => ds.appendChild(h('option', { value: k, text: DIMS[k].label }))); ds.value = 'traffic_violation';
    ds.onchange = renderCauses; $('#exMeasure').onchange = renderCauses; $('#xtMode').onchange = renderVictims;
    document.querySelectorAll('#exTabs button').forEach(b => b.addEventListener('click', () => {
      S.view = b.dataset.view;
      document.querySelectorAll('#exTabs button').forEach(x => x.setAttribute('aria-selected', String(x === b)));
      renderExplore();
    }));
    renderExplore();
  }
  const areaName = () => S.area === 'IN' ? 'India' : NAME[S.area];
  const areaRow = () => S.area === 'IN' ? IN : STATES.find(s => s.geo === S.area);
  function renderExplore() {
    $('#viewCauses').hidden = S.view !== 'causes'; $('#viewVictims').hidden = S.view !== 'victims'; $('#viewWhen').hidden = S.view !== 'when';
    renderStats();
    if (S.view === 'causes') renderCauses(); else if (S.view === 'victims') renderVictims(); else renderWhen();
  }
  function renderStats() {
    const s = areaRow(), box = $('#exStats'); clear(box);
    const helm = val(s, 'no_helmet_share_of_tw_deaths_pct'), belt = val(s, 'no_seatbelt_share_of_4w_deaths_pct');
    const items = [
      [fmtPct(val(s, 'overspeed_share_of_deaths_pct')), 'of deaths blamed on over-speeding', 'The main violation police recorded'],
      [fmtPct(val(s, 'drunk_share_of_deaths_pct')), 'of deaths blamed on drunk driving', 'Widely believed to be under-recorded'],
      [helm == null ? '–' : helm > 100 ? 'unreliable' : fmtPct(helm), 'two-wheeler deaths with no helmet', helm > 100 ? 'Recorded helmet-less deaths exceed two-wheeler deaths' : 'Helmet-less deaths as a share of two-wheeler deaths'],
      [belt == null ? '–' : belt > 100 ? 'unreliable' : fmtPct(belt), 'car, truck and bus deaths with no seat belt', belt > 100 ? 'Recorded belt-less deaths exceed occupant deaths' : 'As a share of occupant deaths']
    ];
    items.forEach(x => box.appendChild(h('div', { class: 'stat' }, [h('div', { class: 'v', text: x[0] }), h('div', { class: 'l', text: x[1] }), h('div', { class: 'c', text: x[2] })])));
  }
  function breakdown(dim, geo) { return (BD[geo || S.area] || {})[dim] || []; }
  function renderCauses() {
    const dim = $('#exDim').value; let meas = $('#exMeasure').value;
    const rows = breakdown(dim).slice();
    const has = k => rows.some(r => isNum(r[k]));
    const notes = [DIMS[dim].note || ''];
    if (meas === 'accidents' && !has('accidents')) { meas = 'killed'; notes.push('Accident counts are not published for this breakdown, so deaths are shown.'); }
    if ((meas === 'severity') && !(has('accidents') && has('killed'))) { meas = 'killed'; notes.push('Deaths per 100 accidents needs both counts, which this breakdown does not have. Deaths are shown.'); }
    if (meas === 'ksi' && !has('grievous')) { meas = 'killed'; notes.push('Serious-injury counts are not published for this breakdown, so deaths are shown.'); }
    if (meas === 'killed' && !has('killed')) { meas = 'accidents'; notes.push('Deaths are not published for this breakdown, so accidents are shown.'); }
    const get = r => meas === 'killed' ? r.killed : meas === 'accidents' ? r.accidents : meas === 'ksi' ? (isNum(r.killed) && isNum(r.grievous) ? r.killed + r.grievous : null) : (r.accidents ? r.killed / r.accidents * 100 : null);
    let list = rows.map(r => ({ r: r, v: get(r) })).filter(x => isNum(x.v));
    if (!DIMS[dim].ordinal) list.sort((a, b) => (LAST_RX.test(a.r.cat) - LAST_RX.test(b.r.cat)) || b.v - a.v);
    const mLab = { killed: 'Deaths', accidents: 'Accidents', ksi: 'Killed or seriously injured', severity: 'Deaths per 100 accidents' }[meas];
    $('#exTitle').textContent = mLab + ' by ' + DIMS[dim].label.toLowerCase() + ', ' + areaName() + ', 2024';
    const box = $('#exBars'); clear(box);
    if (!list.length) { box.appendChild(h('p', { class: 'note', text: 'No data for this selection.' })); return; }
    const sum = list.reduce((a, x) => a + x.v, 0), mx = Math.max.apply(null, list.map(x => x.v));
    const avg = meas === 'severity' ? val(areaRow(), 'severity') : null;
    const scaleMax = Math.max(mx, avg || 0);
    list.forEach(x => {
      const share = meas === 'severity' ? null : x.v / sum * 100;
      const row = h('div', { class: 'hb', tabindex: 0 }, [
        h('span', { class: 'hb-l', text: x.r.cat, title: x.r.cat }),
        h('span', { class: 'hb-t' }, [h('i', { style: 'width:' + (x.v / scaleMax * 100) + '%' }), avg != null ? h('u', { style: 'left:' + (avg / scaleMax * 100) + '%' }) : null]),
        h('span', { class: 'hb-v' }, [meas === 'severity' ? fmtRate(x.v) : fmtN(x.v), share != null ? h('small', { text: fmtPct(share) }) : null])
      ]);
      const tipf = e => {
        const t = [tv(meas === 'severity' ? fmtRate(x.v) : fmtN(x.v)), tl(x.r.cat)];
        if (isNum(x.r.accidents)) t.push(tl(fmtN(x.r.accidents) + ' accidents'));
        if (isNum(x.r.killed)) t.push(tl(fmtN(x.r.killed) + ' deaths'));
        if (isNum(x.r.grievous)) t.push(tl(fmtN(x.r.grievous) + ' grievously injured'));
        showTip(e, t);
      };
      row.addEventListener('pointermove', tipf); row.addEventListener('pointerleave', hideTip);
      row.addEventListener('focus', () => { const q = row.getBoundingClientRect(); tipf({ clientX: q.left + q.width / 2, clientY: q.top }); }); row.addEventListener('blur', hideTip);
      box.appendChild(row);
    });
    if (avg != null) notes.push('The dark line marks the average for ' + areaName() + ' (' + fmtRate(avg) + '). Bars longer than the line are deadlier than average.');
    if (S.area !== 'IN') notes.push('State-level counts for small categories can be very low, so read single bars with care.');
    $('#exNote').textContent = notes.filter(Boolean).join(' ');
  }
  const VICTIM_ORDER = ['Pedestrians', 'Bicycles', 'Two Wheelers', 'Auto Rickshaws', 'Cars, Taxis, Vans & LMV', 'Trucks/Lorries', 'Buses', 'Other Non-Motorised Vehicles (incl. E-rickshaw)', 'Others'];
  const VEH_ORDER = ['Bicycles', 'Two Wheelers', 'Auto Rickshaws', 'Cars, Taxis, Vans & LMV', 'Trucks/Lorries', 'Buses', 'Other Non-Motorised Vehicles (incl. E-rickshaw)', 'Others'];
  const SHORT = { 'Cars, Taxis, Vans & LMV': 'Cars, taxis, vans', 'Other Non-Motorised Vehicles (incl. E-rickshaw)': 'Other non-motorised (incl. e-rickshaw)', 'Trucks/Lorries': 'Trucks', 'Two Wheelers': 'Two-wheelers', 'Auto Rickshaws': 'Auto rickshaws', 'Bicycles': 'Bicycles', 'Pedestrians': 'Pedestrians', 'Buses': 'Buses', 'Others': 'Others' };
  function renderVictims() {
    const mode = $('#xtMode').value, g = XT[S.area] || {};
    const t = $('#xtTable'); clear(t);
    $('#xtTitle').textContent = 'Deaths by who was killed (rows) and what hit them (columns), ' + areaName() + ', 2024';
    const head = h('tr', {}, [h('th', { class: 'rh', text: 'Who was killed' })].concat(VEH_ORDER.map(v => h('th', { text: SHORT[v] }))).concat([h('th', { text: 'All' })]));
    t.appendChild(h('thead', {}, [head]));
    let maxC = 0; VICTIM_ORDER.forEach(v => VEH_ORDER.forEach(c => { maxC = Math.max(maxC, (g[v] || {})[c] || 0); }));
    const body = h('tbody'); let top = null;
    VICTIM_ORDER.forEach(v => {
      const row = g[v] || {}, tot = row['Total'] || 0;
      const tr = h('tr', {}, [h('th', { class: 'rh', text: SHORT[v] })]);
      VEH_ORDER.forEach(c => {
        const n = row[c];
        const share = tot ? (n || 0) / tot * 100 : 0;
        const t01 = mode === 'count' ? Math.pow((n || 0) / (maxC || 1), 0.55) : Math.min(1, share / 60);
        const col = rampColor(n ? 0.05 + 0.95 * t01 : 0);
        const td = h('td', { text: n == null ? '–' : (mode === 'count' ? fmtN(n) : (share < 10 ? share.toFixed(1) : share.toFixed(0)) + '%'), style: n ? 'background:' + col.bg + ';color:' + col.fg : 'color:var(--ink2)', tabindex: 0 });
        const tipf = e => showTip(e, [tv(fmtN(n) + ' deaths'), tl(SHORT[v] + ' killed, hit by ' + SHORT[c].toLowerCase()), tl(share.toFixed(1) + '% of all ' + SHORT[v].toLowerCase() + ' killed')]);
        td.addEventListener('pointermove', tipf); td.addEventListener('pointerleave', hideTip); td.addEventListener('blur', hideTip);
        td.addEventListener('focus', () => { const q = td.getBoundingClientRect(); tipf({ clientX: q.left + q.width / 2, clientY: q.top }); });
        tr.appendChild(td);
        if (n && (!top || n > top.n)) top = { n: n, v: v, c: c, share: share };
      });
      tr.appendChild(h('td', { class: 'tot', text: fmtN(tot) }));
      body.appendChild(tr);
    });
    t.appendChild(body);
    const all = Object.keys(g).reduce((a, v) => a + ((g[v] || {})['Total'] || 0), 0);
    $('#xtNote').textContent = top ? 'Largest single group: ' + SHORT[top.v].toLowerCase() + ' killed after being hit by ' + SHORT[top.c].toLowerCase() + ' (' + fmtN(top.n) + ' deaths, ' + (top.n / all * 100).toFixed(1) + '% of all deaths in ' + areaName() + '). Pedestrians cannot be the impacting party, so they have no column. In the share view, each row adds up to about 100%.' : 'No data.';
  }
  const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
  const SLOT = { '06-09 (day)': '6–9 am', '09-12 (day)': '9–12', '12-15 (day)': '12–3 pm', '15-18 (day)': '3–6 pm', '18-21 (night)': '6–9 pm', '21-24 (night)': '9–12 pm', '00-03 (night)': '12–3 am', '03-06 (night)': '3–6 am', 'Unknown': 'Unknown' };
  function renderWhen() {
    const mo = breakdown('month').filter(r => MONTHS.includes(r.cat)).sort((a, b) => MONTHS.indexOf(a.cat) - MONTHS.indexOf(b.cat));
    $('#moTitle').textContent = 'Deaths by month, ' + areaName() + ', 2024';
    columnChart($('#moChart'), mo.map(r => ({ label: r.cat.slice(0, 3), value: r.killed, tip: r.cat + ', ' + fmtN(r.accidents) + ' accidents' })));
    tableView($('#moTable'), ['Month', 'Deaths', 'Accidents'], mo.map(r => [r.cat, fmtN(r.killed), fmtN(r.accidents)]));
    const hr = breakdown('time_of_day');
    $('#hrTitle').textContent = 'Accidents by time of day, ' + areaName() + ', 2024';
    columnChart($('#hrChart'), hr.map(r => ({ label: SLOT[r.cat] || r.cat, value: r.accidents, tip: (SLOT[r.cat] || r.cat) })));
    tableView($('#hrTable'), ['Time slot', 'Accidents'], hr.map(r => [SLOT[r.cat] || r.cat, fmtN(r.accidents)]));
  }

  /* ------------------------------------------------------------------ cities */
  let citySort = { i: 2, dir: -1 };
  function buildCities() {
    const years = Array.from(new Set(D.cities.map(c => Math.round(c.year)))).sort(), y1 = years[years.length - 1], y0 = years[years.length - 2];
    const byCity = {};
    D.cities.forEach(c => { (byCity[c.city] = byCity[c.city] || { city: c.city, state: c.state_code })[Math.round(c.year)] = c; });
    const rows = Object.values(byCity).map(c => {
      const a = c[y1] || {}, b = c[y0] || {};
      return { city: c.city, state: c.state, killed: a.killed, accidents: a.accidents, injured: a.injured, sev: a.accidents ? a.killed / a.accidents * 100 : null, chg: b.killed ? (a.killed - b.killed) / b.killed * 100 : null };
    });
    const COLS = [
      ['City', r => r.city, null], ['State', r => NAME[r.state] || r.state, null], ['Deaths ' + y1, r => r.killed, fmtN], ['Accidents ' + y1, r => r.accidents, fmtN],
      ['Injured ' + y1, r => r.injured, fmtN], ['Deaths per 100 accidents', r => r.sev, fmtRate], ['Change in deaths on ' + y0, r => r.chg, v => v == null ? '–' : (v >= 0 ? '+' : '−') + Math.abs(v).toFixed(1) + '%']
    ];
    const t = $('#cityTable');
    function draw() {
      clear(t);
      const tr = h('tr');
      COLS.forEach((c, i) => {
        const th = h('th', { text: c[0], tabindex: 0, role: 'button' });
        if (citySort.i === i) th.setAttribute('aria-sort', citySort.dir < 0 ? 'descending' : 'ascending');
        const go = () => { citySort = { i: i, dir: citySort.i === i ? -citySort.dir : (i < 2 ? 1 : -1) }; draw(); };
        th.addEventListener('click', go); th.addEventListener('keydown', e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); go(); } });
        tr.appendChild(th);
      });
      t.appendChild(h('thead', {}, [tr]));
      const c = COLS[citySort.i];
      const sorted = rows.slice().sort((a, b) => { const x = c[1](a), y = c[1](b); if (typeof x === 'string') return citySort.dir * x.localeCompare(y); return citySort.dir * ((isNum(x) ? x : -Infinity) - (isNum(y) ? y : -Infinity)); });
      const mx = Math.max.apply(null, rows.map(r => r.killed || 0));
      const body = h('tbody');
      sorted.forEach(r => {
        const tr2 = h('tr');
        COLS.forEach((c2, i) => {
          const v = c2[1](r), td = h('td', { class: i < 2 ? '' : 'num' });
          if (i === 2) { td.appendChild(h('span', { class: 'cellbar', style: 'width:' + Math.max(2, (v || 0) / mx * 70) + 'px' })); td.appendChild(document.createTextNode(fmtN(v))); }
          else td.textContent = c2[2] ? c2[2](v) : v;
          tr2.appendChild(td);
        });
        body.appendChild(tr2);
      });
      t.appendChild(body);
    }
    draw();
  }

  /* ------------------------------------------------------------------ method / links */
  function repoBase() {
    const host = location.hostname;
    if (host.endsWith('github.io')) { const user = host.split('.')[0], repo = location.pathname.split('/')[1]; if (repo) return 'https://github.com/' + user + '/' + repo; }
    return null;
  }
  function buildLinks() {
    const base = repoBase();
    document.querySelectorAll('[data-doc]').forEach(a => { const p = a.getAttribute('data-doc'); a.href = base ? base + '/blob/main/' + p : p; });
    const L = [['All extracted values (facts_long.csv)', 'data/processed/facts_long.csv'], ['State indicators (state_indicators_2024.csv)', 'data/processed/state_indicators_2024.csv'], ['Recording-quality checks (reporting_quality_2024.csv)', 'data/processed/reporting_quality_2024.csv'], ['India 1970 to latest (national_timeseries.csv)', 'data/processed/national_timeseries.csv'], ['Million-plus cities (city_totals.csv)', 'data/processed/city_totals.csv']];
    const ul = $('#dataLinks'); clear(ul);
    L.forEach(x => ul.appendChild(h('li', {}, [h('a', { href: x[1], text: x[0] })])));
    ul.appendChild(h('li', {}, [h('a', { href: base ? base + '/blob/main/docs/data_dictionary.md' : 'docs/data_dictionary.md', text: 'Data dictionary' })]));
    ul.appendChild(h('li', {}, [h('a', { href: base ? base + '/blob/main/docs/indicator_plan.md' : 'docs/indicator_plan.md', text: 'Method note: indicators and the recording check' })]));
    if (base) ul.appendChild(h('li', {}, [h('a', { href: base, text: 'Code and README on GitHub' })]));
  }

  /* ------------------------------------------------------------------ boot */
  function indexData() {
    IN = D.states.find(s => s.geo === 'IN');
    STATES = D.states.filter(s => s.geo !== 'IN');
    D.states.forEach(s => { NAME[s.geo] = s.geo_name; });
    D.breakdowns.forEach(r => {
      const g = BD[r[0]] = BD[r[0]] || {}, d = g[r[1]] = g[r[1]] || [];
      d.push({ cat: r[2], accidents: r[3], killed: r[4], grievous: r[5], minor: r[6] });
    });
    D.crosstab.forEach(r => { const g = XT[r[0]] = XT[r[0]] || {}; (g[r[1]] = g[r[1]] || {})[r[2]] = r[3]; });
    const ed = String(D.meta.edition);
    $('#mEdition').textContent = ed; $('#fEdition').textContent = ed;
  }
  function renderAll() {
    renderTrend(); renderStates(); renderProfile(); renderRqScatter(); renderRqPerDeath();
    renderExplore();
  }
  function initNav() {
    const links = Array.from(document.querySelectorAll('#nav a'));
    const secs = links.map(a => $(a.getAttribute('href'))).filter(Boolean);
    if (!('IntersectionObserver' in window)) return;
    const io = new IntersectionObserver(es => {
      es.forEach(e => { if (e.isIntersecting) links.forEach(a => a.classList.toggle('on', a.getAttribute('href') === '#' + e.target.id)); });
    }, { rootMargin: '-45% 0px -50% 0px' });
    secs.forEach(s => io.observe(s));
  }
  function init() {
    applyTheme();
    $('#themeBtn').addEventListener('click', () => {
      themeMode = THEMES[(THEMES.indexOf(themeMode) + 1) % THEMES.length];
      try { localStorage.setItem('rai-theme', themeMode); } catch (e) { /* ignore */ }
      applyTheme(); if (D) renderAll();
    });
    if (window.matchMedia) window.matchMedia('(prefers-color-scheme: dark)').addEventListener('change', () => { if (D && themeMode === 'auto') renderAll(); });
    fetch('data/dashboard/dashboard_data.json').then(r => { if (!r.ok) throw new Error(r.status); return r.json(); }).then(d => {
      D = d; indexData(); buildHero(); buildOverview(); buildStates(); buildReporting(); buildExplore(); buildCities(); buildLinks(); initNav();
      let lastW = window.innerWidth;
      window.addEventListener('resize', debounce(() => { if (window.innerWidth !== lastW) { lastW = window.innerWidth; renderTrend(); renderProfile(); renderRqScatter(); if (S.view === 'when') renderWhen(); } }, 150));
    }).catch(err => {
      $('#heroSub').textContent = 'The data file could not be loaded (' + err.message + '). If you opened index.html directly from a folder, view it through GitHub Pages or a local web server instead.';
    });
  }
  init();
})();
