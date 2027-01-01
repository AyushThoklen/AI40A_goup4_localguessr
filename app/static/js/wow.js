(() => {
  const $ = s => document.querySelector(s), all = s => [...document.querySelectorAll(s)];
  const calm = matchMedia('(prefers-reduced-motion: reduce)').matches, hues = [12, 165, 45, 265, 200, 330];
  const el = (tag, cls, text) => { const e = document.createElement(tag); e.className = cls; if (text !== undefined) e.textContent = text; return e; };
  const hue = (e, i) => { e.style.setProperty('--h', hues[i % hues.length]); e.style.setProperty('--i', i % 12); return e; };

  const icons = { play: '🎮', dashboard: '🧭', history: '📜', analytics: '📊', leaderboard: '🏆', friends: '🤝', maps: '🗺️', admin: '🛠️', moderation: '🚩' };
  all('.topbar nav a').forEach((a, i) => { const k = a.pathname.split('/')[1]; if (icons[k]) a.prepend(hue(el('i', 'ico', icons[k]), i)); });
  all('.grid > .card, .stat').forEach(hue);

  // 3D globe with a diving pin, shown while the first round is prepared.
  function globe(host) {
    const c = el('canvas', 'globe'), g = c.getContext('2d'); c.width = c.height = 600; host.prepend(c);
    const dots = Array.from({ length: 1100 }, (_, i) => { const y = 1 - i / 549.5, r = Math.sqrt(1 - y * y); return [r * Math.cos(i * 2.39996), y, r * Math.sin(i * 2.39996)]; });
    (function frame(now = 0) {
      if (!c.isConnected) return;
      if (now && now - (c.last || 0) < 15.5) { requestAnimationFrame(frame); return; }   // cap at 60fps
      c.last = now;
      if (!calm) requestAnimationFrame(frame);
      if (!calm && !c.getClientRects().length) return;
      const t = now / 1000; g.clearRect(0, 0, 600, 600);
      const sea = g.createRadialGradient(230, 220, 20, 300, 300, 230);
      sea.addColorStop(0, '#6fe3ff'); sea.addColorStop(1, '#0b3b7a');
      g.fillStyle = sea; g.beginPath(); g.arc(300, 300, 215, 0, 7); g.fill();
      for (const [x, y, z] of dots) {
        const X = x * Math.cos(t) + z * Math.sin(t), Z = z * Math.cos(t) - x * Math.sin(t);
        if (Z < 0) continue;
        const land = Math.sin(x * 5) + Math.sin(y * 6 + 1) + Math.sin(z * 4 + x * 3) > .5;
        g.fillStyle = land ? `rgba(120,240,140,${.4 + Z * .6})` : `rgba(255,255,255,${Z * .2})`;
        g.beginPath(); g.arc(300 + X * 215, 300 - y * 215, land ? 3 + Z * 4 : 2, 0, 7); g.fill();
      }
      ['#ff6a4d', '#f2c14e', '#c77dff'].forEach((col, k) => {
        const a = t * (1 + k * .3) + k * 2;
        g.strokeStyle = col; g.lineWidth = 4; g.beginPath(); g.ellipse(300, 300, 280, 70 + k * 25, k - 1, a, a + 2); g.stroke();
      });
      const p = (t % 2) / 2, drop = Math.min(1, p * 2);
      g.font = `${60 + 60 * (1 - drop)}px serif`; g.textAlign = 'center'; g.fillText('📍', 300, 60 + drop * drop * 250);
      if (drop === 1) { g.strokeStyle = `rgba(255,255,255,${2 - p * 2})`; g.beginPath(); g.ellipse(300, 310, (p - .5) * 300, (p - .5) * 100, 0, 0, 7); g.stroke(); }
    })();
  }
  window.lgGlobe = globe;
  const prep = $('.preparing-globe'); if (prep) { prep.textContent = ''; globe(prep); }
  const wait = $('#overlay-wait'); if (wait) globe(wait);

  if ($('#guessmap')) $('#guessmap').append(el('div', 'radar'));

  // After a guess: each straight line becomes a flight arc with a plane flying to the answer.
  if (window.L) L.Polyline.addInitHook(function () {
    if (this.options.className !== 'distance-line' || calm) return;
    this.once('add', () => {
      const [a, b] = this.getLatLngs(), map = this._map, lift = (b.lng - a.lng) * .25;
      const path = Array.from({ length: 81 }, (_, i) => {
        const t = i / 80, k = 4 * t * (1 - t);
        return L.latLng(Math.max(-84, Math.min(84, a.lat + (b.lat - a.lat) * t + Math.abs(lift) * k)), a.lng + (b.lng - a.lng) * t);
      });
      const plane = L.marker(a, { interactive: false, icon: L.divIcon({ className: '', html: '<span style="font-size:24px">✈️</span>', iconSize: [24, 24] }) }).addTo(map);
      let start;
      const fly = now => {
        if (!this._map) return plane.remove();
        start = start || now;
        const n = Math.min(80, Math.floor((now - start) / 20));
        this.setLatLngs(path.slice(0, n + 1)); plane.setLatLng(path[n]);
        if (n < 80) requestAnimationFrame(fly); else plane.remove();
      };
      requestAnimationFrame(fly);
    });
  });

  // History: rows become medal cards with a score bar.
  const table = location.pathname === '/history' && $('.container table');
  if (table) {
    const rows = [...table.rows].slice(1).map(r => [...r.cells]), num = c => parseInt(c.textContent.replace(/\D/g, ''), 10) || 0;
    const best = Math.max(1, ...rows.map(c => num(c[5]))), list = el('div', 'h-list');
    rows.forEach((c, i) => {
      const place = parseInt(c[4].textContent, 10), card = hue(el('a', 'h-card'), i), mid = el('div', ''), bar = el('div', 'bar');
      card.href = c[0].querySelector('a').href;
      bar.style.width = `${num(c[5]) / best * 100}%`;
      mid.append(el('strong', '', `${c[1].textContent.trim()} game ${c[0].textContent.trim()}`),
        el('div', 'muted', `${c[2].textContent.trim()} rounds, ${c[3].textContent.trim()} players, ${c[6].textContent.trim()}`), bar);
      card.append(el('span', 'medal', ['🥇', '🥈', '🥉'][place - 1] || `#${place}`), mid, el('h3', '', `${num(c[5]).toLocaleString()} pts`));
      list.append(card);
    });
    table.replaceWith(list);
  }

  // Analytics: plain-words summary and a 3D score skyline.
  if (window.ANALYTICS_URL) {
    window.Chart?.register({ id: 'depth', beforeDatasetDraw: c => { c.ctx.save(); c.ctx.shadowColor = 'rgba(0,0,0,.55)'; c.ctx.shadowOffsetX = c.ctx.shadowOffsetY = 8; c.ctx.shadowBlur = 6; }, afterDatasetDraw: c => c.ctx.restore() });
    fetch(window.ANALYTICS_URL).then(r => r.json()).then(d => {
      const s = d.timeline.scores; if (!s.length) return;
      const top = Math.max(1, ...s), avg = Math.round(s.reduce((a, b) => a + b, 0) / s.length), sky = el('div', 'card sky');
      s.forEach((v, i) => { const t = hue(el('div', 'tower'), i); t.style.height = `${Math.max(4, v / top * 100)}%`; t.title = `${d.timeline.labels[i]}: ${v.toLocaleString()} points`; sky.append(t); });
      $('#charts').before(el('h3', '', `Best game ${top.toLocaleString()} points, average ${avg.toLocaleString()}. Each tower is one game.`), sky);
    });
  }
})();
