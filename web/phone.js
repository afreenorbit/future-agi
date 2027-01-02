'use strict';
/* The family's phone: it rings, speaks, listens and has buttons. Open it on a second screen, or on an Android phone with a cable. */
const screen_ = document.querySelector('#screen');
let shown = '', ringing, call = null;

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
