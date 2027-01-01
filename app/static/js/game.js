
(function () {
  const cfg = window.GAME;
  const socket = io({ transports: ['polling'] });
  const $ = id => document.getElementById(id);

  let clockOffset = 0;
  let timerHandle = null, nextHandle = null;
  let round = null;
  let locked = false;
  let myMarker = null;
  let guessMap, resultMap, resultLayer, fallbackMap;
  let panorama = null, viewToken = 0;

  // ── Interactive guessing canvas (Leaflet) ───────────────
  function pin(emoji, color, cls) {
    return L.divIcon({
      className: '', iconSize: [30, 30], iconAnchor: [15, 15],
      html: `<div class="marker-pin ${cls || ''}" style="background:${color || '#fff'}">${emoji}</div>`,
    });
  }

  function initGuessMap() {
    guessMap = L.map('guessmap', { worldCopyJump: true, minZoom: 1 }).setView([20, 0], 1);
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      maxZoom: 18, attribution: '© OpenStreetMap',
    }).addTo(guessMap);

    guessMap.on('click', e => {
      if (locked || !round) return;
      if (myMarker) myMarker.setLatLng(e.latlng);
      else myMarker = L.marker(e.latlng, { icon: pin('📍', '#f46a6a') }).addTo(guessMap);
      $('guess-btn').disabled = false;
      $('guess-btn').textContent = 'Lock in guess';
    });

    const box = $('guess-box');
    const refresh = () => setTimeout(() => guessMap.invalidateSize(), 230);
    box.addEventListener('mouseenter', refresh);
    box.addEventListener('mouseleave', refresh);
  }

  function resetGuessMap() {
    if (myMarker) { guessMap.removeLayer(myMarker); myMarker = null; }
    guessMap.setView([20, 0], 1);
    $('guess-btn').disabled = true;
    $('guess-btn').textContent = 'Place your pin';
  }

  function submitGuess() {
    if (locked || !myMarker || !round) return;
    const { lat, lng } = myMarker.getLatLng();
    socket.emit('submit_guess', { code: cfg.code, lat, lng }, resp => {
      if (resp && resp.ok) lock('Guess locked ✓');
      else if (resp && resp.error && !/already|over|up/i.test(resp.error)) alert(resp.error);
    });
  }
  $('guess-btn').onclick = submitGuess;

  function lock(label) {
    locked = true;
    $('guess-btn').disabled = true;
    $('guess-btn').textContent = label || 'Guess locked ✓';
  }

  // ── Mapillary 360-degree panorama viewer ────────────────
  function showFallback(lat, lng) {
    $('pano').style.display = 'none';
    $('pano-fallback').style.display = 'block';
    $('fallback-note').style.display = 'block';

    if (!fallbackMap) {
      fallbackMap = L.map('pano-fallback', {
        zoomControl: false, dragging: false, scrollWheelZoom: false,
        doubleClickZoom: false, boxZoom: false, keyboard: false,
        touchZoom: false, attributionControl: false,
      });

      L.tileLayer(
        'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
        { maxZoom: 18 }
      ).addTo(fallbackMap);
    }

    fallbackMap.setView([lat, lng], 16);
    fallbackMap.invalidateSize();
  }

  function showLocation(r) {
    if (!r.pano || !cfg.mapillaryToken || !window.mapillary) {
      showFallback(r.lat, r.lng);
      return;
    }

    const token = ++viewToken;

    $('pano').style.display = 'block';
    $('pano-fallback').style.display = 'none';
    $('fallback-note').style.display = 'none';

    try {
      if (!panorama) {
        panorama = new mapillary.Viewer({
          accessToken: cfg.mapillaryToken,
          container: 'pano',
          component: {
            direction: { distinguishSequence: true },
            sequence: true,
            keyboard: {
              keySequenceNavigation: true,
              keySpatialNavigation: true,
              keyPlay: true,
            },
          },
        });
      }

      panorama.moveTo(r.pano).then(() => {
        if (token !== viewToken) return;
        panorama.resize();

        // Temporary debugging access to the Mapillary viewer.
        window.localguessrPanorama = panorama;
      }).catch(error => {
        console.error('Mapillary viewer failed:', error);
        if (token === viewToken) showFallback(r.lat, r.lng);
      });

    } catch (error) {
      console.error('Mapillary initialization failed:', error);
      if (token === viewToken) showFallback(r.lat, r.lng);
    }
  }

  // ── Timer ───────────────────────────────────────────────
  function startTimer(endsAt) {
    clearInterval(timerHandle);
    const el = $('hud-timer');
    const tick = () => {
      const left = Math.max(0, Math.ceil(endsAt - (Date.now() / 1000 + clockOffset)));
      el.textContent = String(Math.floor(left / 60)).padStart(2, '0') + ':' + String(left % 60).padStart(2, '0');
      el.classList.toggle('low', left <= 10);
      if (left <= 0) {
        clearInterval(timerHandle);
        if (!locked && myMarker) submitGuess();
      }
    };
    tick();
    timerHandle = setInterval(tick, 250);
  }

  // ── Screens ─────────────────────────────────────────────
  function show(id, on) {
    const el = $(id);
    el.classList.toggle('show', on);
    if (on) {
      const panel = el.querySelector('.panel') || el;
      panel.classList.remove('pop-in');
      void panel.offsetWidth;          // force a reflow so the animation replays every time
      panel.classList.add('pop-in');
    }
  }

  function startRound(r, guessedIds, myGuess) {
    round = r;
    if (r.server_now) clockOffset = r.server_now - Date.now() / 1000;
    locked = false;
    show('overlay-wait', false);
    show('overlay-result', false);
    show('overlay-final', false);
    $('guess-box').style.display = 'block';
    $('hud-round').textContent = `Round ${r.number} / ${r.total}`;
    updateGuessed(guessedIds ? guessedIds.length : 0, null);
    resetGuessMap();
    guessMap.invalidateSize();
    showLocation(r);
    startTimer(r.ends_at);

    if (myGuess) {
      myMarker = L.marker([myGuess.lat, myGuess.lng], { icon: pin('📍', '#f46a6a') }).addTo(guessMap);
      lock();
    }
  }

  function updateGuessed(count, total) {
    $('hud-guessed').textContent = total ? `${count}/${total} guessed` : (count ? `${count} guessed` : '');
  }

  function renderScoreboard(rows) {
    const me = rows.find(p => p.user_id === cfg.userId);
    if (me) animateScore($('hud-score'), me.total_score);
  }

  function animateScore(el, to) {
    const from = Number(el.dataset.value || 0);
    el.dataset.value = to;
    if (from === to) { el.textContent = `${to.toLocaleString()} pts`; return; }
    const start = performance.now(), duration = 650;
    (function tick(now) {
      const t = Math.min(1, (now - start) / duration);
      const eased = 1 - Math.pow(1 - t, 3);
      el.textContent = `${Math.round(from + (to - from) * eased).toLocaleString()} pts`;
      if (t < 1) requestAnimationFrame(tick);
    })(start);
  }

  function cell(tr, text) {
    const td = document.createElement('td');
    td.textContent = text;
    tr.append(td);
    return td;
  }

  function showResult(res) {
    clearInterval(timerHandle);
    locked = true;
    $('guess-box').style.display = 'none';
    show('overlay-wait', false);
    show('overlay-final', false);
    show('overlay-result', true);
    renderScoreboard(res.scoreboard);

    $('res-title').textContent =
      `Round ${res.round_number}/${res.total_rounds}: ${res.answer.name}, ${res.answer.country}`;

    const totals = Object.fromEntries(res.scoreboard.map(p => [p.user_id, p.total_score]));
    $('res-body').replaceChildren(...res.results.map((r, i) => {
      const tr = document.createElement('tr');
      tr.className = 'result-row';
      tr.style.animationDelay = `${i * 45}ms`;
      if (r.user_id === cfg.userId) tr.style.background = 'var(--panel-2)';
      cell(tr, `${r.emoji} ${r.name}`);
      cell(tr, r.distance_km === null ? 'no guess' : `${r.distance_km.toLocaleString()} km`);
      cell(tr, `+${r.score.toLocaleString()}`);
      cell(tr, (totals[r.user_id] || 0).toLocaleString());
      return tr;
    }));

    if (!resultMap) {
      resultMap = L.map('result-map', { worldCopyJump: true, minZoom: 1 });
      L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png',
        { maxZoom: 18, attribution: '© OpenStreetMap' }).addTo(resultMap);
      resultLayer = L.layerGroup().addTo(resultMap);
    }

    resultLayer.clearLayers();
    const answer = [res.answer.lat, res.answer.lng];
    L.marker(answer, { icon: pin('🎯', '#fff', 'answer') }).addTo(resultLayer);
    const bounds = [answer];

    res.results.forEach(r => {
      if (r.lat === null) return;
      L.polyline([[r.lat, r.lng], answer], {
        color: '#f1b44c', weight: 2, dashArray: '6 6', className: 'distance-line'
      }).addTo(resultLayer);
      L.marker([r.lat, r.lng], { icon: pin(r.emoji, r.color) }).addTo(resultLayer).bindTooltip(r.name);
      bounds.push([r.lat, r.lng]);
    });

    resultMap.invalidateSize();
    resultMap.fitBounds(bounds, { padding: [40, 40], maxZoom: 8 });

    clearInterval(nextHandle);
    let remaining = res.next_in;
    const next = $('res-next');

    const update = () => {
      next.textContent = res.is_last ? 'Final results coming up…'
        : `Next round in ${Math.max(remaining, 0)}s`;
      remaining -= 1;
    };

    update();
    nextHandle = setInterval(update, 1000);
  }

  function showFinal(standings) {
    clearInterval(timerHandle);
    clearInterval(nextHandle);
    $('guess-box').style.display = 'none';
    show('overlay-wait', false);
    show('overlay-result', false);
    show('overlay-final', true);

    $('final-body').replaceChildren(...standings.map(p => {
      const tr = document.createElement('tr');
      if (p.user_id === cfg.userId) tr.style.background = 'var(--panel-2)';
      cell(tr, p.placement === 1 && standings.length > 1 ? '🏆 1' : String(p.placement));
      cell(tr, `${p.emoji} ${p.name}`);
      cell(tr, p.total_score.toLocaleString());
      return tr;
    }));

    $('final-link').href = `/history/${cfg.code}`;
  }

  function waitingMessage(text) {
    $('wait-msg').textContent = text;
    show('overlay-wait', true);
  }

  // ── Socket events ───────────────────────────────────────
  socket.on('connect', () => {
    socket.emit('join_game', { code: cfg.code }, resp => {
      if (resp && !resp.ok) waitingMessage(resp.error || 'Could not join the game.');
    });
  });

  socket.on('disconnect', () => waitingMessage('Connection lost - reconnecting…'));

  socket.on('game_state', s => {
    if (s.status === 'finished') { location.href = `/history/${cfg.code}`; return; }
    if (s.status === 'waiting') { location.href = `/lobby/${cfg.code}`; return; }
    if (s.status !== 'playing') { waitingMessage('This game was cancelled.'); return; }
    renderScoreboard(s.scoreboard);
    if (!s.round) { waitingMessage('Get ready… the first round is about to start!'); return; }
    startRound(s.round, s.guessed, s.my_guess);
    if (s.result) showResult(s.result);
  });

  socket.on('round_start', r => startRound(r, [], null));
  socket.on('player_guessed', d => updateGuessed(d.count, d.total));
  socket.on('round_result', showResult);
  socket.on('game_over', d => showFinal(d.standings));
  socket.on('game_aborted', d => waitingMessage(d.message || 'The game ended unexpectedly.'));

  initGuessMap();
})();
