// Visual layer only: terrain, transitions, compass, tilt, timer ring, stamp, confetti.
(() => {
  const $ = s => document.querySelector(s), calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const make = (tag, id) => { const e = document.createElement(tag); e.id = id; document.body.append(e); return e; };
  const watch = (el, fn) => el && new MutationObserver(fn).observe(el, { childList: true, characterData: true, subtree: true, attributes: true, attributeFilter: ['class'] });
  let mx = -999, my = -999; const ripples = [];
  addEventListener('pointermove', e => {
    mx = e.clientX; my = e.clientY;
    const n = $('#compass i');
    if (n) { const r = n.parentNode.getBoundingClientRect(); n.style.transform = `rotate(${Math.atan2(mx - r.x - 60, r.y + 60 - my)}rad)`; }
  });
  addEventListener('pointerdown', e => ripples.push({ x: e.clientX, y: e.clientY, t: performance.now() }));

  // Play-page cards lean towards the pointer.
  if (!calm) document.querySelectorAll('.grid.cols-3 > .card').forEach(card => {
    card.classList.add('tilt');
    card.onpointermove = e => {
      const r = card.getBoundingClientRect();
      card.style.transform = `perspective(800px) rotateX(${(.5 - (e.clientY - r.y) / r.height) * 6}deg) rotateY(${((e.clientX - r.x) / r.width - .5) * 6}deg)`;
    };
    card.onpointerleave = () => card.style.transform = '';
  });

  // Timer ring drains as the round runs.
  const timer = $('#hud-timer'); let max = 0;
  watch($('#hud-round'), () => max = 0);
  if (timer) new MutationObserver(() => {
    const [m, s] = timer.textContent.split(':').map(Number), left = m * 60 + s;
    if (Number.isFinite(left)) { max = Math.max(max, left); timer.style.setProperty('--p', max ? left / max : 0); }
  }).observe(timer, { childList: true, characterData: true, subtree: true });

  // Passport stamp slams onto each round result.
  const title = $('#res-title');
  if (title) new MutationObserver(() => {
    document.querySelector('.stamp')?.remove();
    const s = document.createElement('div');
    s.className = 'stamp'; s.textContent = title.textContent.split(': ').slice(1).join(': ');
    if (s.textContent) title.parentNode.append(s);
  }).observe(title, { childList: true });

  // Confetti when the match ends.
  const end = $('#overlay-final'); let done = false;
  watch(end, () => {
    if (done || calm || !end.classList.contains('show')) return;
    done = true;
    const c = make('canvas', 'confetti'), g = c.getContext('2d');
    c.width = innerWidth; c.height = innerHeight;
    const bits = Array.from({ length: 160 }, () => ({ x: c.width / 2, y: c.height * .7, vx: Math.random() * 18 - 9, vy: -Math.random() * 20 - 6,
      col: ['#ff6a4d', '#4fd1b5', '#f2c14e', '#eef8f5'][Math.random() * 4 | 0] }));
    let n = 0, last = 0;
    (function step(now = 0) {
      if (now && now - last < 15.5) return requestAnimationFrame(step);   // cap at 60fps
      last = now;
      g.clearRect(0, 0, c.width, c.height);
      bits.forEach(b => { b.x += b.vx; b.y += b.vy; b.vy += .45; g.fillStyle = b.col; g.fillRect(b.x, b.y, 9, 5 + 6 * Math.abs(Math.sin(b.y / 30))); });
      if (++n < 150) requestAnimationFrame(step); else c.remove();
    })();
  });
})();
