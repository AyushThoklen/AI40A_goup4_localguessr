(function () {
  const cfg = window.GAME;
  const socket = io();
  const $ = id => document.getElementById(id);

  let clockOffset = 0;            // serverTime - clientTime, in seconds
  let timerHandle = null, nextHandle = null;
  let round = null;               // payload of the round being played
  let locked = false;             // true once my guess is submitted / round over
  let myMarker = null;
  let guessMap, resultMap, resultLayer, fallbackMap;
  let panorama, mapsReady = false, mapsLoading = false, viewToken = 0;
  const mapsWaiting = [];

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

    // The minimap grows while hovered / touched so precise pins are easy.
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

  // ── HD Street View viewer ───────────────────────────────
  // Google's script is loaded only when a round actually has a Street View
  // panorama, so rounds that use the free aerial view never touch Google.
  function loadGoogleMaps(done) {
    if (mapsReady) { done(true); return; }
    mapsWaiting.push(done);
    if (mapsLoading) return;
    mapsLoading = true;
    window.onMapsReady = function () {
      mapsReady = true;
      mapsWaiting.splice(0).forEach(fn => fn(true));
    };
    const script = document.createElement('script');
    script.async = true;
    script.src = 'https://maps.googleapis.com/maps/api/js?key=' +
      encodeURIComponent(cfg.mapsKey) + '&callback=onMapsReady';
    script.onerror = function () {
      mapsLoading = false;
      mapsWaiting.splice(0).forEach(fn => fn(false));
    };
    document.head.appendChild(script);
  }

  function showFallback(lat, lng) {
    $('pano').style.display = 'none';
    $('pano-fallback').style.display = 'block';
    $('fallback-note').style.display = 'block';
    if (!fallbackMap) {
      fallbackMap = L.map('pano-fallback', {
        zoomControl: false, dragging: false, scrollWheelZoom: false, doubleClickZoom: false,
        boxZoom: false, keyboard: false, touchZoom: false, attributionControl: false,
      });
      L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
        { maxZoom: 18 }).addTo(fallbackMap);
    }
    fallbackMap.setView([lat, lng], 16);
    fallbackMap.invalidateSize();
  }

  // The server already picked and verified the panorama (r.pano). With no
  // panorama - no key, no coverage, or monthly budget used - show the free view.
  function showLocation(r) {
    if (!r.pano || !cfg.mapsKey) { showFallback(r.lat, r.lng); return; }
    const token = ++viewToken;          // ignore a slow load if a newer round began
    loadGoogleMaps(ok => {
      if (token !== viewToken) return;
      if (!ok) { showFallback(r.lat, r.lng); return; }
      if (!panorama) {
        panorama = new google.maps.StreetViewPanorama($('pano'), {
          visible: false, addressControl: false, showRoadLabels: false, fullscreenControl: false,
          enableCloseButton: false, motionTracking: false, motionTrackingControl: false,
          zoomControl: true, panControl: true,
        });
        // Every new panorama you walk to is another billed load. Unless the
        // server allows movement, snap back to the round's panorama.
        panorama.addListener('pano_changed', () => {
          if (round && !round.allow_move && round.pano && panorama.getPano() !== round.pano) {
            panorama.setPano(round.pano);
          }
        });
      }
      panorama.setOptions({ clickToGo: !!r.allow_move, linksControl: !!r.allow_move });
      $('pano').style.display = 'block';
      $('pano-fallback').style.display = 'none';
      $('fallback-note').style.display = 'none';
      panorama.setPano(r.pano);
      panorama.setPov({ heading: Math.random() * 360, pitch: 0 });
      panorama.setZoom(0);
      panorama.setVisible(true);
    });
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
        if (!locked && myMarker) submitGuess();     // auto-submit a placed pin
      }
    };
    tick();
    timerHandle = setInterval(tick, 250);
  }

  // ── Screens ─────────────────────────────────────────────
  function show(id, on) { $(id).classList.toggle('show', on); }

  function startRound(r, guessedIds, myGuess) {
    round = r;
    if (r.server_now) clockOffset = r.server_now - Date.now() / 1000;
    locked = false;
    show('overlay-wait', false); show('overlay-result', false); show('overlay-final', false);
    $('guess-box').style.display = 'block';
    $('hud-round').textContent = `Round ${r.number} / ${r.total}`;
    updateGuessed(guessedIds ? guessedIds.length : 0, null);
    resetGuessMap();
    guessMap.invalidateSize();
    showLocation(r);
    startTimer(r.ends_at);
    if (myGuess) {                      // reconnecting after I already guessed
      myMarker = L.marker([myGuess.lat, myGuess.lng], { icon: pin('📍', '#f46a6a') }).addTo(guessMap);
      lock();
    }
  }

  function updateGuessed(count, total) {
    $('hud-guessed').textContent = total ? `${count}/${total} guessed` : (count ? `${count} guessed` : '');
  }

  function renderScoreboard(rows) {
    const me = rows.find(p => p.user_id === cfg.userId);
    if (me) $('hud-score').textContent = `${me.total_score.toLocaleString()} pts`;
  }

  function cell(tr, text) { const td = document.createElement('td'); td.textContent = text; tr.append(td); return td; }

  function showResult(res) {
    clearInterval(timerHandle);
    locked = true;
    $('guess-box').style.display = 'none';
    show('overlay-wait', false); show('overlay-final', false);
    show('overlay-result', true);
    renderScoreboard(res.scoreboard);

    $('res-title').textContent =
      `Round ${res.round_number}/${res.total_rounds}: ${res.answer.name}, ${res.answer.country}`;

    const totals = Object.fromEntries(res.scoreboard.map(p => [p.user_id, p.total_score]));
    $('res-body').replaceChildren(...res.results.map(r => {
      const tr = document.createElement('tr');
      if (r.user_id === cfg.userId) tr.style.background = 'var(--panel-2)';
      cell(tr, `${r.emoji} ${r.name}`);
      cell(tr, r.distance_km === null ? 'no guess' : `${r.distance_km.toLocaleString()} km`);
      cell(tr, `+${r.score.toLocaleString()}`);
      cell(tr, (totals[r.user_id] || 0).toLocaleString());
      return tr;
    }));

    // Result map: the answer, every guess, and a line from each guess to the answer.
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
      L.polyline([[r.lat, r.lng], answer], { color: '#f1b44c', weight: 2, dashArray: '6 6' }).addTo(resultLayer);
      L.marker([r.lat, r.lng], { icon: pin(r.emoji, r.color) }).addTo(resultLayer).bindTooltip(r.name);
      bounds.push([r.lat, r.lng]);
    });
    resultMap.invalidateSize();
    resultMap.fitBounds(bounds, { padding: [40, 40], maxZoom: 8 });

    // Countdown to the next round.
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
    clearInterval(timerHandle); clearInterval(nextHandle);
    $('guess-box').style.display = 'none';
    show('overlay-wait', false); show('overlay-result', false); show('overlay-final', true);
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
