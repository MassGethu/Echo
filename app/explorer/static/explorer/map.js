// Draws the survey sheet from the map points: species are hills, noise is water,
// and a case nobody has confirmed is left as blank paper.
(() => {
  const data = JSON.parse(document.getElementById('picture').textContent);
  const box = document.getElementById('map'), canvas = box.querySelector('canvas');
  const labels = document.getElementById('labels'), tip = document.getElementById('tip');
  const ink = '#20241f', blank = '#fdfdfb', red = '#c8342b';
  const BLANK_LEVEL = 0.16, WATER_LEVEL = 0.3;
  if (!data.points.length) return;

  // Map units -> 0..1, with room around the edge.
  const range = key => {
    const v = data.points.map(p => p[key]), low = Math.min(...v), high = Math.max(...v), pad = (high - low || 1) * 0.16;
    return [low - pad, high + pad];
  };
  const [x0, x1] = range('x'), [y0, y1] = range('y');
  data.points.forEach(p => { p.u = (p.x - x0) / (x1 - x0); p.v = 1 - (p.y - y0) / (y1 - y0); });
  const groupBy = (points, key) => points.reduce((m, p) => p[key] ? m.set(p[key], [...(m.get(p[key]) || []), p]) : m, new Map());
  const species = groupBy(data.points.filter(p => p.category === 'KNOWN'), 'species');
  const cases = groupBy(data.points.filter(p => p.case), 'case');
  const noise = data.points.filter(p => p.category === 'NOISE');

  let W, H, nx, ny, cell, terrain, water, patches;

  // Density of some points on the grid, scaled so its highest place is 1.
  function density(points) {
    let grid = new Float32Array(nx * ny);
    for (const p of points) grid[Math.round(p.v * (ny - 1)) * nx + Math.round(p.u * (nx - 1))] += 1;
    for (const [sigma, step, length] of [[nx * 0.045, 1, nx], [ny * 0.06, nx, ny]]) {
      const reach = Math.ceil(sigma * 3), out = new Float32Array(nx * ny);
      const weight = Array.from({ length: reach + 1 }, (_, i) => Math.exp(-i * i / (2 * sigma * sigma)));
      for (let k = 0; k < nx * ny; k++) {
        if (!grid[k]) continue;
        const at = step === 1 ? k % nx : Math.floor(k / nx);
        for (let d = -reach; d <= reach; d++) if (at + d >= 0 && at + d < length) out[k + d * step] += grid[k] * weight[Math.abs(d)];
      }
      grid = out;
    }
    const top = grid.reduce((a, b) => Math.max(a, b), 0) || 1;
    return grid.map(v => v / top);
  }

  function layout() {
    const r = box.getBoundingClientRect(), dpr = Math.min(devicePixelRatio || 1, 2);
    [W, H] = [r.width, r.height];
    canvas.width = W * dpr; canvas.height = H * dpr;
    canvas.getContext('2d').setTransform(dpr, 0, 0, dpr, 0, 0);
    cell = Math.max(5, W / 170); nx = Math.ceil(W / cell) + 1; ny = Math.ceil(H / cell) + 1;
    const most = Math.max(1, ...[...species.values()].map(p => p.length));
    terrain = new Float32Array(nx * ny);
    for (const points of species.values()) {
      const height = 0.55 + 0.45 * points.length / most;
      density(points).forEach((v, i) => { terrain[i] += v * height; });
    }
    water = noise.length ? density(noise) : null;
    patches = data.cases.map(c => ({ ...c, points: cases.get(c.id) || [], field: density(cases.get(c.id) || []) }));
  }

  // Where a level crosses the grid, joined into continuous lines so dashes stay even.
  function contour(F, level) {
    const ends = new Map(), lines = [];
    const add = (a, b) => {
      const ka = a.join(), kb = b.join();
      let l = ends.get(ka), m = ends.get(kb);
      if (l && m && l !== m) {
        if (l[0].join() === ka) l.reverse();
        if (m[0].join() !== kb) m.reverse();
        ends.delete(ka); ends.delete(kb); lines.splice(lines.indexOf(m), 1); l.push(...m); ends.set(l.at(-1).join(), l);
      } else if (l && m) { l.push(l[0]); ends.delete(ka); ends.delete(kb); }
      else if (l) { l[0].join() === ka ? l.unshift(b) : l.push(b); ends.delete(ka); ends.set(kb, l); }
      else if (m) { m[0].join() === kb ? m.unshift(a) : m.push(a); ends.delete(kb); ends.set(ka, m); }
      else { l = [a, b]; lines.push(l); ends.set(ka, l); ends.set(kb, l); }
    };
    for (let j = 0; j < ny - 1; j++) for (let i = 0; i < nx - 1; i++) {
      const a = F[j * nx + i], b = F[j * nx + i + 1], c = F[(j + 1) * nx + i + 1], d = F[(j + 1) * nx + i], P = [];
      if (a < level !== b < level) P.push([i + (level - a) / (b - a), j]);
      if (b < level !== c < level) P.push([i + 1, j + (level - b) / (c - b)]);
      if (d < level !== c < level) P.push([i + (level - d) / (c - d), j + 1]);
      if (a < level !== d < level) P.push([i, j + (level - a) / (d - a)]);
      for (let k = 0; k + 1 < P.length; k += 2) if (P[k].join() !== P[k + 1].join()) add(P[k], P[k + 1]);
    }
    return lines;
  }
  function line(g, F, level) {
    g.beginPath();
    for (const l of contour(F, level)) l.forEach((p, i) => g[i ? 'lineTo' : 'moveTo'](p[0] * cell, p[1] * cell));
    g.stroke();
  }
  function fill(g, F, level, colour) {
    g.fillStyle = g.strokeStyle = colour; g.lineWidth = 0.6; g.beginPath();
    for (let j = 0; j < ny - 1; j++) for (let i = 0; i < nx - 1; i++) {
      const q = [[i, j, F[j * nx + i]], [i + 1, j, F[j * nx + i + 1]], [i + 1, j + 1, F[(j + 1) * nx + i + 1]], [i, j + 1, F[(j + 1) * nx + i]]];
      let started = false;
      const to = (x, y) => { g[started ? 'lineTo' : 'moveTo'](x * cell, y * cell); started = true; };
      q.forEach((a, k) => {
        const b = q[(k + 1) % 4];
        if (a[2] >= level) to(a[0], a[1]);
        if (a[2] < level !== b[2] < level) { const t = (level - a[2]) / (b[2] - a[2]); to(a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])); }
      });
      if (started) g.closePath();
    }
    g.fill(); g.stroke();
  }

  // surveyed: 0..1 for a case that has just been confirmed, 1 for the others.
  function draw(surveyed = 1) {
    const g = canvas.getContext('2d'), F = terrain.slice();
    const amount = c => !c.confirmed ? 0 : data.justConfirmed && c.id === data.chosen ? surveyed : 1;
    for (const c of patches) if (amount(c)) c.field.forEach((v, i) => { F[i] += v * 0.85 * amount(c); });
    g.fillStyle = '#f1f5e6'; g.fillRect(0, 0, W, H);
    [[0.14, '#e0ebcd'], [0.42, '#c9dcae'], [0.74, '#b3cd92']].forEach(([l, colour]) => fill(g, F, l, colour));
    g.strokeStyle = '#a35a2a';
    for (let n = 1; n < 22; n++) { g.lineWidth = n % 5 ? 0.7 : 1.6; line(g, F, n * 0.065); }
    if (water) { fill(g, water, WATER_LEVEL, '#a9cbe4'); g.strokeStyle = '#2c6fa8'; g.lineWidth = 1.4; line(g, water, WATER_LEVEL); }
    for (const c of patches) {
      if (c.rejected || amount(c) >= 1) continue;
      const level = BLANK_LEVEL + (1 - BLANK_LEVEL) * amount(c);
      fill(g, c.field, level, blank);
      g.strokeStyle = ink; g.lineWidth = c.id === data.chosen ? 2.2 : 1.3; g.setLineDash([9, 6]); line(g, c.field, level); g.setLineDash([]);
    }
    const square = Math.max(W / 7, 96);
    g.strokeStyle = 'rgba(200,52,43,.4)'; g.lineWidth = 1; g.fillStyle = red; g.font = '700 14px "Alegreya Sans","Gill Sans",sans-serif';
    for (let i = 0; i * square < W; i++) { g.beginPath(); g.moveTo(i * square, 0); g.lineTo(i * square, H); g.stroke(); g.fillText(String.fromCharCode(65 + i), i * square + 5, 16); }
    for (let i = 0; i * square < H; i++) { g.beginPath(); g.moveTo(0, i * square); g.lineTo(W, i * square); g.stroke(); g.fillText(i + 1, 5, i * square + (i ? 18 : 34)); }
    // The open case is drawn last, in full colour, so it stands out from the others.
    for (const p of [...data.points].sort((a, b) => (a.case === data.chosen) - (b.case === data.chosen))) {
      const found = p.category === 'UNFAMILIAR';
      g.fillStyle = !found ? 'rgba(32,36,31,.45)' : !data.chosen || p.case === data.chosen ? red : 'rgba(200,52,43,.22)'; g.beginPath(); g.arc(p.u * W, p.v * H, found ? 4 : 1.8, 0, 7); g.fill();
    }
    for (const c of patches) {
      const tag = [...document.querySelectorAll('.square')].find(s => s.dataset.case === c.id), m = middle(c.points);
      if (tag && m) tag.textContent = String.fromCharCode(65 + Math.floor(m.u * W / square)) + (Math.floor(m.v * H / square) + 1);
    }
  }

  const middle = points => points.length && { u: points.reduce((s, p) => s + p.u, 0) / points.length, v: points.reduce((s, p) => s + p.v, 0) / points.length };
  function name() {
    labels.replaceChildren();
    const placed = [];  // a label that would cover an earlier one is left out
    const put = (points, text, kind = '', lift = 0) => {
      const m = middle(points); if (!m) return;
      const e = document.createElement('div');
      e.className = 'label ' + kind; e.textContent = text; e.style.left = m.u * 100 + '%'; e.style.top = Math.max(m.v * H - lift, 34) + 'px'; labels.append(e);
      const r = e.getBoundingClientRect();
      if (placed.some(q => r.left < q.right && q.left < r.right && r.top < q.bottom && q.top < r.bottom)) e.remove(); else placed.push(r);
    };
    const blankCase = c => { if (!c.rejected && !c.confirmed) put(c.points, c.id, 'blank', Math.min(54, H * 0.09)); };
    patches.filter(c => c.id === data.chosen).forEach(blankCase);
    patches.forEach(c => { if (!c.rejected && c.confirmed) put(c.points, c.name); });
    species.forEach((points, text) => put(points, text));
    if (noise.length) put(noise, 'Noise', 'water');
    patches.filter(c => c.id !== data.chosen).forEach(blankCase);
  }

  // Point at a dot to see what it is; click to open it.
  const find = e => {
    const r = canvas.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top;
    let best = null, nearest = 14;
    for (const p of data.points) { const d = Math.hypot(p.u * W - x, p.v * H - y); if (d < nearest) [best, nearest] = [p, d]; }
    return best;
  };
  canvas.onpointermove = e => {
    const p = find(e); tip.hidden = !p; canvas.style.cursor = p ? 'pointer' : '';
    if (!p) return;
    tip.textContent = p.category === 'KNOWN' ? p.species : { UNFAMILIAR: 'Unfamiliar', NOISE: 'Noise', AMBIGUOUS: 'Unclear' }[p.category] || 'No decision';
    tip.style.left = p.u * W + 'px'; tip.style.top = p.v * H + 'px';
  };
  canvas.onpointerleave = () => { tip.hidden = true; };
  canvas.onclick = e => { const p = find(e); if (p) location.href = data.unitUrl.replace('UNIT', encodeURIComponent(p.id)); };

  const show = () => { layout(); draw(); name(); };
  const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
  if (data.justConfirmed && !still) {
    layout(); draw(0);
    const start = performance.now();
    requestAnimationFrame(function step(now) {
      const t = Math.min(1, Math.max(0, (now - start) / 900));
      draw(1 - (1 - t) ** 3);
      if (t < 1) requestAnimationFrame(step); else name();
    });
  } else show();
  if (data.justConfirmed) { const u = new URL(location); u.searchParams.delete('new'); history.replaceState(null, '', u); } // don't replay on reload
  document.fonts?.ready.then(() => { if (!data.justConfirmed) show(); });
  let wait; addEventListener('resize', () => { clearTimeout(wait); wait = setTimeout(show, 120); });
})();
