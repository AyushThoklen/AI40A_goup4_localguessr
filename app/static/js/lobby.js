(function () {
  const cfg = window.LOBBY;
  const socket = io();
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
