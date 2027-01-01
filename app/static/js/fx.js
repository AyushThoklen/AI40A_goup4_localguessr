(() => {
  const $ = s => document.querySelector(s);
  const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text !== undefined) e.textContent = text; return e; };
  const root = document.documentElement;

  // Liquid glass: clear to tinted, for the whole interface.
  root.style.setProperty('--tint', localStorage.getItem('lg_tint') || .4);
  const slider = el('input'); Object.assign(slider, { type: 'range', min: .02, max: .9, step: .02, value: localStorage.getItem('lg_tint') || .4 });
  slider.oninput = () => { root.style.setProperty('--tint', slider.value); localStorage.setItem('lg_tint', slider.value); };
  $('#gmenu > .card')?.append(el('p', '', 'Glass: clear to tinted'), slider);

  // Play page as a mode select, with solo play.
  const grid = location.pathname === '/play' && $('.grid.cols-3');
  const create = grid && grid.querySelector('form[action$="/play/create"]');
  if (create) {
    const solo = el('div', 'card'), form = create.cloneNode(true);
    form.querySelectorAll('[id]').forEach(i => i.id = 'solo-' + i.id);
    form.querySelectorAll('label').forEach(l => l.htmlFor = 'solo-' + l.htmlFor);
    form.querySelector('label[for="solo-max_players"]')?.remove();
    const max = form.querySelector('[name=max_players]'); if (max) { max.type = 'hidden'; max.value = 1; }
    const go = form.querySelector('button'); go.textContent = 'Play solo'; go.className = 'btn block';
    form.onsubmit = () => sessionStorage.solo = '1';
    solo.append(el('h3', '', 'Solo'), el('p', 'muted', 'Just you against the map. Starts right away.'), form);
    grid.prepend(solo);
    grid.classList.add('modes');
    [...grid.children].forEach((card, i) => {
      card.dataset.icon = ['🧍', '🌍', '🛡️', '🔑'][i];
      const h = card.querySelector('h3'); if (h && i) h.textContent = h.textContent.replace(/^[^A-Za-z]+/, '').replace('Private lobby', 'Team lobby');
    });
  }
  if (sessionStorage.solo && location.pathname.startsWith('/lobby/')) {
    sessionStorage.removeItem('solo');
    let tries = 0;
    const timer = setInterval(() => {
      const ready = $('#ready-btn'), start = $('#start-btn');
      if (++tries > 30) return clearInterval(timer);
      if ($('#count')?.textContent.trim() !== '(1/1)') return;
      if (start?.offsetParent && !start.disabled) { start.click(); clearInterval(timer); }
      else if (ready?.offsetParent && /^I.m ready/.test(ready.textContent.trim())) ready.click();
    }, 500);
  }

  // A mic button you can always see in the lobby and match.
  if (document.body.dataset.room && $('#voice-toggle')) {
    const fab = el('button', '', '🔇 Talk'); fab.id = 'micfab'; fab.type = 'button';
    fab.onclick = () => $('#voice-toggle').click();
    document.addEventListener('voice-state', () => {
      const label = $('#voice-label'), on = label.textContent === 'Mic on';
      fab.classList.toggle('on', on);
      fab.textContent = `${on ? '🎙️ Mic on' : '🔇 Talk'}, ${label.dataset.friends || 0} connected`;
    });
    document.body.append(fab);
  }

  // 3D break in the last two seconds of each round result.
  const next = $('#res-next'); let shown = '';
  if (next) new MutationObserver(() => {
    const left = Number(next.textContent.match(/\d+/)?.[0]);
    const [now, total] = ($('#hud-round').textContent.match(/\d+/g) || []).map(Number);
    if (!(left <= 2 && left > 0) || shown === `${now}`) return;
    shown = `${now}`;
    const scene = el('div'); scene.id = 'inter';
    scene.append(el('i'), el('i'), el('i'), el('b', '', now < total ? `Round ${now + 1}` : 'Results!'));
    document.body.append(scene);
    setTimeout(() => scene.remove(), 2200);
  }).observe(next, { childList: true, characterData: true, subtree: true });

  // Final results: a 3D podium above the table.
  const body = $('#final-body');
  if (body) new MutationObserver(() => {
    $('#podium')?.remove();
    const rows = [...body.rows].slice(0, 3).map(r => [...r.cells].map(c => c.textContent.trim()));
    const podium = el('div'); podium.id = 'podium';
    [1, 0, 2].filter(i => rows[i]).forEach(i => {
      const step = el('div', 'step'), block = el('div');
      step.style.cssText = `--h:${[170, 125, 95][i]}px;--c:${['#ffc83d', '#8fb4ff', '#ff8a5c'][i]};--d:${[.9, .6, .3][i]}s`;
      block.append(el('span', '', rows[i][2]));
      step.append(el('em', '', ['🏆', '🥈', '🥉'][i]), el('strong', '', rows[i][1]), block);
      podium.append(step);
    });
    body.closest('table').before(podium);
  }).observe(body, { childList: true });
})();
