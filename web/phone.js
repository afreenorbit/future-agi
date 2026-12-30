'use strict';
/* The family's phone: it rings, speaks, listens and has buttons. Open it on a second screen, or on an Android phone with a cable. */
const screen_ = document.querySelector('#screen'), wait = ms => new Promise(r => setTimeout(r, ms));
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
let audio, mic, status = {}, shown = '', ringing, call = null, turn = 0;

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
  const part = k => patient(async () => { const r = await fetch(`/api/calls/${id}/voice/${n}/${k}`); return r.status === 200 ? audio.decodeAudioData(await r.arrayBuffer()) : null; }, () => turn === mine).catch(() => null);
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

/* ---- screens ---- */
function draw(name, html) { if (shown === name) return false; shown = name; screen_.className = name; screen_.innerHTML = html; return true; }
function idle(note = '') {
  draw('idle' + note, `<div class="calling"><h1>Family phone</h1><p class="soft">This screen plays the family’s phone.</p></div><p style="align-self:center;font-size:21px">${note ? esc(note) + '<br><br>' : ''}Waiting for a call from the pension office…</p><p class="soft">Leave this page open. On the case desk, press “Ring the phone”.</p>`);
}
function first() {
  draw('first', `<div class="calling"><h1>Family phone</h1><p class="soft">This screen plays the family’s phone.</p></div><p style="align-self:center;font-size:20px">It needs sound, and the microphone if you want to answer by voice. ${status.ears ? 'What you say is written down on the office’s computer and the sound is not kept.' : 'Listening is not set up here, so use the buttons or type.'}</p><button class="start">Turn this phone on</button>`);
  screen_.querySelector('.start').onclick = async e => { e.target.disabled = true; audio = new AudioContext(); await audio.resume(); if (status.ears) try { mic = await openMic(); } catch { mic = null; } try { await navigator.wakeLock?.request('screen'); } catch { /* the screen may dim */ } shown = ''; idle(status.ears && !mic ? 'No microphone. You can use the buttons or type.' : ''); };
}
function incoming() {
  if (!draw('ringing', `<div class="calling"><p class="soft">Incoming call</p><p class="who">पेंशन कार्यालय</p><p>Pension office</p></div><span></span><div class="pick"><button class="no">Decline</button><button class="yes">Answer</button></div>`)) return;
  ringing?.(); ringing = ringTone(); const id = status.call, since = Date.now();
  screen_.querySelector('.yes').onclick = async () => { ringing(); try { talk(await api('/api/phone/answer', {})); } catch { idle(); } };
  const no = async () => { ringing(); try { await api(`/api/calls/${id}/no-answer`, {}); } catch { /* the desk hung up first */ } idle(); };
  screen_.querySelector('.no').onclick = no; (async () => { while (shown === 'ringing' && Date.now() - since < 40000) await wait(500); if (shown === 'ringing') no(); })();
}
async function talk(v) {
  call = v; draw('talking', `<div class="calling"><p class="soft">पेंशन कार्यालय · Pension office</p></div><div class="talk"><p class="now"></p><div class="level"><i></i></div><p class="words"></p><p class="heard" hidden></p></div><div class="pad"><div class="keys">${[1, 2, 3].map(k => `<button>${k}</button>`).join('')}</div>${mic ? '' : '<form class="type"><input aria-label="Your reply" placeholder="Type your reply" maxlength="600" autocomplete="off"><button>Send</button></form>'}<button class="no">Hang up</button></div>`);
  const at = s => screen_.querySelector(s), now = (t, m) => { at('.now').textContent = t; at('.now').className = m ? 'now mic' : 'now'; };
  let over = false;
  const take = async (p) => { turn++; hush(); now('…'); try { call = await p; } catch (e) { over = true; ended(e.message); return; } round(); };
  const say = text => take(api(`/api/calls/${call.call}/reply`, { text, seen: call.turns.length }));
  screen_.querySelectorAll('.keys button').forEach(b => b.onclick = () => say(b.textContent));
  at('.no').onclick = async () => { over = true; turn++; hush(); try { await api(`/api/calls/${call.call}/no-answer`, {}); } catch { /* it had ended */ } ended('You hung up.'); };
  const form = at('.type'); if (form) form.onsubmit = e => { e.preventDefault(); const i = form.querySelector('input'); if (i.value.trim()) say(i.value); i.value = ''; };
  const ended = t => { call = null; idle(t); };
  async function round() {
    if (over) return; const mine = ++turn, n = call.turns.length - 1, last = call.turns[n], said = call.turns.findLast(t => t.who === 'family');
    at('.words').innerHTML = `${esc(last.text)}${last.english ? `<small lang="en">${esc(last.english)}</small>` : ''}`;
    at('.heard').hidden = !said; at('.heard').textContent = said ? `${/^[123]$/.test(said.text) ? 'You pressed' : 'You said'}: ${said.text || '(nothing heard)'}` : '';
    screen_.querySelectorAll('.keys button').forEach(b => b.disabled = !(call.buttons || '').includes(b.textContent));
    now('Speaking'); await speak(call.call, n, last.text, mine); if (turn !== mine || over) return;
    if (call.done) { over = true; await wait(1200); return ended('The call has ended.'); }
    if (!mic) return now('Your turn');
    now('Listening. Please speak', true); const bar = at('.level i'), sound = await listen(mine, x => bar.style.width = x * 100 + '%'); bar.style.width = 0; if (turn !== mine || over) return;
    now('Writing down what you said…'); const p = sound ? api(`/api/calls/${call.call}/heard?seen=${call.turns.length}`, sound, true) : api(`/api/calls/${call.call}/reply`, { text: '', seen: call.turns.length });
    let got; try { got = await p; } catch (e) { if (turn === mine) { over = true; ended(e.message); } return; } if (turn !== mine) return; call = got; round();
  }
  round();
}
(async () => {
  for (; ; await wait(1000)) {
    try { status = await ask('/api/phone'); } catch { if (shown !== 'talking') { ringing?.(); draw('lost', '<div></div><p style="align-self:center;font-size:21px">Still Here is not running on the computer.</p><div></div>'); } continue; }
    if (!audio) first(); else if (status.call && !status.answered && shown !== 'talking') incoming(); else if (status.call && status.answered && shown !== 'talking') { ringing?.(); talk(await api(`/api/calls/${status.call}`)); } else if (shown === 'ringing' && !status.call) { ringing(); idle(); } else if (shown === 'lost' || !shown) idle();
    else if (shown === 'talking' && call && !status.call && !call.done) { turn++; hush(); call = null; idle('The office hung up.'); }
  }
})();
