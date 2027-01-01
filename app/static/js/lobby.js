(function () {
  const cfg = window.LOBBY;
  const socket = io({ transports: ['polling'] });
  let state = null;

  const $ = id => document.getElementById(id);
  const playersEl = $('players'), chatEl = $('chat'), statusEl = $('status');

  function notice(text) {
    statusEl.textContent = text;
    statusEl.style.display = text ? 'block' : 'none';
  }

  function avatar(emoji, color) {
    const span = document.createElement('span');
    span.className = 'avatar';
    span.style.background = color;
    span.textContent = emoji;
    return span;
  }

  // ── Render lobby state ──────────────────────────────────
  function render(s) {
    state = s;
    const isHost = s.host_id === cfg.userId;
    const me = s.players.find(p => p.id === cfg.userId);

    $('count').textContent = `(${s.players.length}/${s.settings.max_players})`;
    playersEl.replaceChildren(...s.players.map(p => {
      const row = document.createElement('div');
      row.className = 'player';
      const name = document.createElement('span');
      name.className = 'name';
      name.textContent = p.name + (p.id === cfg.userId ? ' (you)' : '');
      const badge = document.createElement('span');
      badge.className = 'badge ' + (p.ready ? 'green' : '');
      badge.textContent = p.is_host ? '👑 Host' : (p.ready ? 'Ready' : 'Not ready');
      row.append(avatar(p.emoji, p.color), name, badge);
      if (isHost && !p.is_host) {
        const kick = document.createElement('button');
        kick.className = 'btn danger small';
        kick.type = 'button';
        kick.textContent = 'Kick';
        kick.onclick = () => emitAck('kick_player', { user_id: p.id });
        row.append(kick);
      }
      return row;
    }));

    // Ready system: players toggle ready, the host starts when everyone is.
    const readyBtn = $('ready-btn'), startBtn = $('start-btn'), note = $('wait-note');
    readyBtn.style.display = isHost ? 'none' : 'block';
    startBtn.style.display = isHost ? 'block' : 'none';
    note.style.display = 'block';
    if (me && !isHost) {
      readyBtn.textContent = me.ready ? 'Not ready' : "I'm ready";
      readyBtn.className = 'btn block ' + (me.ready ? 'secondary' : 'green');
    }
    startBtn.disabled = !s.can_start;
    if (isHost) {
      note.textContent = s.can_start
        ? (s.players.length === 1 ? 'Starting solo - or wait for friends to join.' : 'Everyone is ready!')
        : 'Waiting for everyone to get ready…';
    } else {
      note.textContent = s.mode === 'public'
        ? 'The match starts automatically when everyone is ready.'
        : 'Waiting for the host to start…';
    }

    // Host settings panel: editable for the host, read-only for everyone else.
    $('s-rounds').value = document.activeElement === $('s-rounds') ? $('s-rounds').value : s.settings.rounds;
    $('s-time').value = document.activeElement === $('s-time') ? $('s-time').value : s.settings.time_limit;
    $('s-max').value = document.activeElement === $('s-max') ? $('s-max').value : s.settings.max_players;
    ['s-rounds', 's-time', 's-max'].forEach(id => { $(id).disabled = !isHost; });
    $('settings-save').style.display = isHost ? 'block' : 'none';
    $('settings-note').textContent = isHost
      ? 'You are the host. Changing settings makes everyone confirm they are ready again.'
      : 'Only the host can change these.';
  }

  function emitAck(event, payload) {
    socket.emit(event, Object.assign({ code: cfg.code }, payload || {}), resp => {
      if (resp && !resp.ok && resp.error) notice(resp.error);
      else notice('');
    });
  }

  // ── Chat ────────────────────────────────────────────────
  function addMessage(m) {
    const line = document.createElement('div');
    line.className = 'msg';
    const who = document.createElement('b');
    who.textContent = `${m.emoji} ${m.name}: `;
    line.append(who, document.createTextNode(m.message));   // textContent: no HTML injection
    const stick = chatEl.scrollTop + chatEl.clientHeight >= chatEl.scrollHeight - 30;
    chatEl.append(line);
    if (stick) chatEl.scrollTop = chatEl.scrollHeight;
  }

  $('chat-form').addEventListener('submit', e => {
    e.preventDefault();
    const input = $('chat-input');
    const text = input.value.trim();
    if (!text) return;
    emitAck('chat_message', { message: text });
    input.value = '';
  });

  // ── Controls ────────────────────────────────────────────
  $('ready-btn').onclick = () => {
    const me = state && state.players.find(p => p.id === cfg.userId);
    emitAck('set_ready', { ready: !(me && me.ready) });
  };
  $('start-btn').onclick = () => emitAck('start_game');
  $('settings-form').addEventListener('submit', e => {
    e.preventDefault();
    emitAck('update_settings', {
      rounds: $('s-rounds').value, time_limit: $('s-time').value, max_players: $('s-max').value,
    });
  });
  $('copy-code').onclick = () => {
    if (navigator.clipboard) navigator.clipboard.writeText(cfg.code);
    $('copy-code').textContent = 'Copied!';
    setTimeout(() => { $('copy-code').textContent = 'Copy'; }, 1500);
  };

  // ── Socket events ───────────────────────────────────────
  socket.on('connect', () => {
    socket.emit('join_lobby', { code: cfg.code }, resp => {
      if (resp && resp.status === 'playing') { location.href = `/game/${cfg.code}`; }
      else if (resp && !resp.ok) { notice(resp.error || 'Could not join the lobby.'); }
    });
  });
  socket.on('connect_error', () => notice('Could not connect. Are you still logged in?'));
  socket.on('disconnect', () => notice('Connection lost - reconnecting…'));
  socket.on('lobby_state', render);
  socket.on('chat_history', d => { chatEl.replaceChildren(); d.messages.forEach(addMessage); chatEl.scrollTop = chatEl.scrollHeight; });
  socket.on('chat_message', addMessage);

  // ── Game preparation experience ─────────────────────────
  const preparingOverlay = $('game-preparing-overlay');
  const preparingTip = $('preparing-tip');

  const preparationTips = [
    '🧭 Every destination has a story. Can you find it?',
    '🌍 Explore carefully. Small clues can reveal an entire country.',
    '🏙️ Architecture, roads and signs can help identify your location.',
    '🌐 Your next challenge could be anywhere in the world.',
    '👀 Look at the landscape. Nature can give away your location.',
    '📍 Trust your observations and make every guess count.'
  ];

  let preparationTimer = null;
  let preparationTipIndex = 0;

  function showPreparing() {
    if (!preparingOverlay) return;

    preparingOverlay.hidden = false;
    preparingTipIndex = 0;
    preparingTip.textContent = preparationTips[0];

    clearInterval(preparationTimer);
    preparationTimer = setInterval(() => {
      preparationTipIndex = (preparationTipIndex + 1) % preparationTips.length;
      preparingTip.textContent = preparationTips[preparationTipIndex];
    }, 3500);
  }

  function hidePreparing() {
    if (!preparingOverlay) return;

    preparingOverlay.hidden = true;
    clearInterval(preparationTimer);
    preparationTimer = null;
  }

  socket.on('game_preparing', () => {
    showPreparing();
    notice('');
  });

  socket.on('game_preparation_failed', data => {
    hidePreparing();
    notice(
      data && data.message
        ? data.message
        : 'Could not prepare the game. Please try again.'
    );
  });

  socket.on('game_started', () => { location.href = `/game/${cfg.code}`; });
  socket.on('game_started', hidePreparing);
  socket.on('kicked', () => { location.href = '/play'; });
  socket.on('lobby_closed', () => { location.href = '/play'; });
})();
