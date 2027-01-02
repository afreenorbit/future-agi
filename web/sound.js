'use strict';
/* Sound, the microphone, and patience when the computer is away. Used by the family's phone and by the practice page. */
const wait = ms => new Promise(r => setTimeout(r, ms));
const esc = v => String(v ?? '').replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
const ask = async (path, body, raw) => { const r = await fetch(path, body === undefined ? {} : { method: 'POST', headers: { 'Content-Type': raw ? 'audio/wav' : 'application/json' }, body: raw ? body : JSON.stringify(body) }), d = await r.json().catch(() => ({})); if (!r.ok) throw new Error(d.detail || 'The line dropped.'); return d; };
/* When the computer stops in the middle of a call, the phone waits. The reply goes out again when it is back: the computer knows which lines it has already heard. */
const patient = async (go, wanted = () => true) => {
  let was = null;
  for (; ;) try { const got = await go(), now = document.querySelector('.now'); if (was !== null && now) now.textContent = was; return got; }
  catch (e) {
    if (!(e instanceof TypeError) || !wanted()) throw e;
    const now = document.querySelector('.now'); if (now) { was ??= now.textContent; now.textContent = 'One moment, the line is coming back…'; now.className = 'now'; } await wait(1000);
  }
};
const api = (...a) => patient(() => ask(...a));
let audio, mic, status = {}, turn = 0, CALLS = '/api/calls';

/* ---- sound ---- */
function ringTone() {                                       // the double ring of an Indian phone, made here so that no file is needed
  let on = true; const beat = async () => { while (on) { for (const gap of [200, 2000]) { if (!on) return; tone(.4); navigator.vibrate?.(400); await wait(400 + gap); } } }; beat();
  return () => { on = false; navigator.vibrate?.(0); };
}
function tone(s) {
  if (!audio) return; const g = audio.createGain(), t = audio.currentTime; g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(.16, t + .02); g.gain.setValueAtTime(.16, t + s - .03); g.gain.linearRampToValueAtTime(0, t + s); g.connect(audio.destination);
  for (const hz of [400, 425]) { const o = audio.createOscillator(); o.frequency.value = hz; o.connect(g); o.start(t); o.stop(t + s); }
}
let playing;
async function speak(id, n, text, mine) {
  if (!status.voice) return new Promise(r => { if (!window.speechSynthesis) return r(); const u = new SpeechSynthesisUtterance(text); u.lang = 'hi-IN'; u.onend = u.onerror = r; speechSynthesis.cancel(); speechSynthesis.speak(u); setTimeout(r, 2500 + text.length * 110); });
  const part = k => patient(async () => { const r = await fetch(`${CALLS}/${id}/voice/${n}/${k}`); return r.status === 200 ? audio.decodeAudioData(await r.arrayBuffer()) : null; }, () => turn === mine).catch(() => null);
  let next = part(0);
  for (let k = 1; ; k++) {
    const sound = await next; if (!sound || turn !== mine) return; next = part(k);
    await new Promise(r => { playing = audio.createBufferSource(); playing.buffer = sound; playing.connect(audio.destination); playing.onended = r; playing.start(); });
    await wait(140);
  }
}
const hush = () => { try { playing?.stop(); } catch { /* it had already finished */ } window.speechSynthesis?.cancel(); };

/* ---- the microphone: wait for a voice, stop after a pause, and give back 16,000 samples a second ---- */
const ignore = () => {};                                    // without this, old sound piles up and is heard all at once later
async function openMic() {
  const stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true, channelCount: 1 } });
  await audio.audioWorklet.addModule(URL.createObjectURL(new Blob([`registerProcessor('take', class extends AudioWorkletProcessor { process(i) { if (i[0][0]) this.port.postMessage(i[0][0].slice()); return true; } })`], { type: 'text/javascript' })));
  const node = new AudioWorkletNode(audio, 'take'); audio.createMediaStreamSource(stream).connect(node); node.port.onmessage = ignore; return node;
}
function listen(mine, onLevel) {
  return new Promise(done => {
    const rate = audio.sampleRate, kept = []; let floor = .004, voice = 0, quiet = 0, started = false, total = 0, before = 0;
    const end = keep => { mic.port.onmessage = ignore; done(keep ? wav(kept, rate) : null); };
    mic.port.onmessage = ({ data }) => {
      if (turn !== mine) return end(false);
      const s = data.length / rate, loud = Math.sqrt(data.reduce((a, x) => a + x * x, 0) / data.length); total += s; onLevel(Math.min(1, loud * 9));
      const talking = loud > Math.max(.009, floor * 3); if (!talking) floor = floor * .97 + loud * .03;
      kept.push(data);
      if (!started) { voice = talking ? voice + s : Math.max(0, voice - s / 2); before += s; while (before > .5 && voice < .02) { before -= kept[0].length / rate; kept.shift(); } if (voice > .12) started = true; else if (total > 9) return end(false); }
      else { quiet = talking ? 0 : quiet + s; if (quiet > 1 || total > 20) end(true); }
    };
  });
}
function wav(chunks, rate) {
  const all = new Float32Array(chunks.reduce((a, c) => a + c.length, 0)); let at = 0; for (const c of chunks) { all.set(c, at); at += c.length; }
  const step = rate / 16000, n = Math.floor(all.length / step), out = new DataView(new ArrayBuffer(44 + n * 2)), txt = (o, s) => [...s].forEach((c, i) => out.setUint8(o + i, c.charCodeAt(0)));
  txt(0, 'RIFF'); out.setUint32(4, 36 + n * 2, true); txt(8, 'WAVEfmt '); out.setUint32(16, 16, true); out.setUint16(20, 1, true); out.setUint16(22, 1, true); out.setUint32(24, 16000, true); out.setUint32(28, 32000, true); out.setUint16(32, 2, true); out.setUint16(34, 16, true); txt(36, 'data'); out.setUint32(40, n * 2, true);
  for (let i = 0; i < n; i++) { let sum = 0, a = Math.floor(i * step), b = Math.max(a + 1, Math.floor((i + 1) * step)); for (let j = a; j < b; j++) sum += all[j] || 0; out.setInt16(44 + i * 2, Math.max(-1, Math.min(1, sum / (b - a))) * 32767, true); }
  return out.buffer;
}
