(() => {
  const $ = s => document.querySelector(s);
  const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text) e.textContent = text; return e; };

  // Central main menu, built from the links the player already has.
  const links = [...document.querySelectorAll('.topbar nav a')];
  if (['/', '/dashboard'].includes(location.pathname) && links.some(a => a.pathname === '/play')) {
    const info = { play: ['🎮', 12, 'Jump into a match'], dashboard: ['🚀', 205, 'Your performance'], history: ['📜', 32, 'Past matches'],
      analytics: ['📊', 268, 'Score graphs'], leaderboard: ['🏆', 45, 'Ranks and badges'], friends: ['🤝', 160, 'Invite and play'],
      maps: ['🗺️', 105, 'Build your own'], admin: ['🛠️', 220, 'Manage places'], moderation: ['🚩', 340, 'Player reports'] };
    const hub = el('nav', 'hub'); hub.setAttribute('aria-label', 'Main menu');
    links.forEach((a, n) => {
      const key = a.pathname.split('/')[1], [icon, hue, note] = info[key] || ['✨', 190, ''];
      const t = el('a', key === 'play' ? 'tile play' : 'tile');
      t.href = a.href; t.style.setProperty('--h', hue); t.style.setProperty('--i', n);
      const name = [...a.childNodes].filter(c => c.nodeType === 3).map(c => c.textContent).join('').trim();
      t.append(el('i', '', icon), el('b', '', name), el('span', '', note));
      t.onpointermove = e => {
        const r = t.getBoundingClientRect();
        t.style.transform = `rotateX(${(.5 - (e.clientY - r.y) / r.height) * 12}deg) rotateY(${((e.clientX - r.x) / r.width - .5) * 12}deg) translateY(-6px)`;
      };
      t.onpointerleave = () => t.style.transform = '';
      key === 'play' ? hub.prepend(t) : hub.append(t);
    });
    $('main').prepend(hub);
    const play = hub.querySelector('.play'); if (play) window.lgGlobe?.(play);
    document.body.classList.add('hubbed');
  }

  // Three-dots settings menu, on every page.
  const game = !!$('#guessmap');
  if (game) document.body.classList.add('playing');
  const gear = el('button', '', '⋮'), menu = el('div'), card = el('div', 'card');
  gear.id = 'gear'; gear.type = 'button'; gear.setAttribute('aria-label', 'Settings'); menu.id = 'gmenu';
  const toggle = () => menu.classList.toggle('open');
  const button = (text, run, cls = 'secondary') => { const b = el('button', `btn ${cls}`, text); b.type = 'button'; b.onclick = () => run(b); card.append(b); return b; };
  card.append(el('h2', '', 'Settings'));
  if (game) card.append(el('p', 'muted', 'The round timer keeps running while this is open.'));
  button(game ? 'Resume' : 'Close', toggle, 'green');
  button('Music on / off', () => $('#music-toggle')?.click());
  const volume = $('#music-volume');
  if (volume) {
    const slider = volume.cloneNode(); slider.id = 'menu-volume'; slider.setAttribute('aria-label', 'Music volume'); slider.value = volume.value;
    slider.oninput = () => { volume.value = slider.value; volume.dispatchEvent(new Event('input')); };
    card.append(slider);
  }
  if ($('#voice-toggle') && document.body.dataset.room) {
    const mic = button('🔇 Mic off (tap to talk)', () => $('#voice-toggle').click());
    document.addEventListener('voice-state', () => mic.textContent = $('#voice-label').textContent === 'Mic on' ? '🎙️ Mic on (tap to mute)' : '🔇 Mic off (tap to talk)');
  }
  button('Light / dark', () => $('#theme-toggle')?.click());
  button('Full screen', () => document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen?.());
  if (game) {
  const help = el('p', '', 'Look around, click the small map to drop your pin, then lock it in. Closer guesses score more.');
  help.hidden = true;
  button('How to play', () => help.hidden = !help.hidden); card.append(help);
  const leave = (to, question) => {
    if (!confirm(question)) return;
    const form = el('form'); form.method = 'post'; form.action = `/play/restart/${document.body.dataset.room}`;
    [['csrf_token', $('meta[name=csrf-token]').content], ['to', to]].forEach(([n, v]) => { const i = el('input'); i.type = 'hidden'; i.name = n; i.value = v; form.append(i); });
    document.body.append(form); form.submit();
  };
  button('Find a new match', () => leave('match', 'Leave this match and find a new one?'));
  button('Quit to main menu', () => leave('menu', 'Leave this match?'), 'danger');
  }
  gear.onclick = toggle;
  menu.onclick = e => e.target === menu && toggle();
  addEventListener('keydown', e => e.key === 'Escape' && toggle());
  menu.append(card); document.body.append(gear, menu);
})();
