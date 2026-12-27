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
