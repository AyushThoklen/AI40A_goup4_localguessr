// Voice chat: peer-to-peer WebRTC, signalled over Socket.IO. Waits for Socket.IO to load.
addEventListener('DOMContentLoaded', () => {
  const room = document.body.dataset.room, $ = id => document.getElementById(id);
  const btn = $('voice-toggle');
  if (!room || !btn || typeof io === 'undefined') return;
  const peers = {}; let track = null;
  const socket = io({ transports: ['polling'] });
  const state = () => {
    $('voice-label').textContent = track?.enabled ? 'Mic on' : 'Mic off';
    $('voice-label').dataset.friends = Object.values(peers).filter(p => p.pc.connectionState === 'connected').length;
    if (track) sessionStorage.mic = track.enabled ? '1' : '';
    document.dispatchEvent(new Event('voice-state'));
  };
  const send = (to, data) => socket.emit('voice_signal', { to, data });
  function peer(id) {
    const pc = new RTCPeerConnection({ iceServers: [{ urls: 'stun:stun.l.google.com:19302' }] });
    pc.onconnectionstatechange = state;
    pc.onicecandidate = e => e.candidate && send(id, { candidate: e.candidate });
    pc.ontrack = e => {
      let a = $('voice-' + id);
      if (!a) { a = document.createElement('audio'); a.id = 'voice-' + id; a.autoplay = true; $('voice-sinks').append(a); }
      a.srcObject = new MediaStream([e.track]);
      a.play().catch(() => addEventListener('click', () => a.play(), { once: true }));
    };
    return peers[id] = { pc, queue: [] };
  }
  const drop = id => { peers[id]?.pc.close(); delete peers[id]; $('voice-' + id)?.remove(); state(); };
  socket.on('connect', () => { Object.keys(peers).forEach(drop); socket.emit('voice_join', { room }); });
  socket.on('voice_peer_joined', async ({ id }) => {
    const { pc } = peer(id);
    pc.addTransceiver(track || 'audio', { direction: 'sendrecv' });
    await pc.setLocalDescription(await pc.createOffer());
    send(id, { sdp: pc.localDescription });
  });
  socket.on('voice_signal', async ({ from, data }) => {
    const p = peers[from] || peer(from), { pc } = p;
    if (data.candidate) return pc.remoteDescription ? pc.addIceCandidate(data.candidate).catch(() => {}) : p.queue.push(data.candidate);
    await pc.setRemoteDescription(data.sdp);
    if (data.sdp.type === 'offer') {
      const tx = pc.getTransceivers()[0];
      tx.direction = 'sendrecv';
      if (track) await tx.sender.replaceTrack(track);
      await pc.setLocalDescription(await pc.createAnswer());
      send(from, { sdp: pc.localDescription });
    }
    p.queue.splice(0).forEach(c => pc.addIceCandidate(c).catch(() => {}));
  });
  socket.on('voice_peer_left', ({ id }) => drop(id));
  btn.onclick = async () => {
    if (track) track.enabled = !track.enabled;
    else {
      try { track = (await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } })).getAudioTracks()[0]; }
      catch (e) { return alert('Microphone blocked or unavailable. Allow it for this site and open the game on http://localhost.'); }
      Object.values(peers).forEach(p => p.pc.getTransceivers()[0]?.sender.replaceTrack(track));
    }
    state();
  };
  if (sessionStorage.mic === '1') setTimeout(btn.onclick);   // stay on from lobby to match
  addEventListener('pagehide', () => socket.emit('voice_leave', { room }));
});
