'use strict';
const $ = (s, el = document) => el.querySelector(s), main = $('#main'), phone = $('#phone');
const esc = v => String(v ?? '').replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
const toast = t => { const el = $('#toast'); el.textContent = t; el.classList.add('on'); clearTimeout(toast.t); toast.t = setTimeout(() => el.classList.remove('on'), 4200); };
async function api(path, body) {
  const r = await fetch(path, body === undefined ? {} : { method: 'POST', headers: { 'Content-Type': typeof body === 'string' ? 'text/csv' : 'application/json' }, body: typeof body === 'string' ? body : JSON.stringify(body) });
  const d = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(typeof d.detail === 'string' ? d.detail : 'Something went wrong. Please try again.');
  return d;
}
const guard = f => async (...a) => { try { return await f(...a); } catch (e) { toast(e instanceof TypeError ? 'The program has stopped. Start it again, then press once more. Nothing is lost.' : e.message); } };
const day = s => s ? new Date(s).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' }) : 'not given';
const time = s => new Date(s).toLocaleString('en-GB', { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit', hour12: true });
const n = x => Number(x).toLocaleString('en-IN');

/* ---- why ---- */
const report = x => `<li><div><h3>${esc(x.place)}</h3><p class="small soft">${x.date.length > 4 ? day(x.date) : x.date} · <a href="${esc(x.url)}" target="_blank" rel="noopener">${esc(x.outlet)}</a></p></div><div><p><b>${esc(x.who)}.</b> ${esc(x.what)}</p></div><div>${x.unpaid === 'Not stated' ? '' : `<p class="small soft">Without the money</p><p class="long">${esc(x.unpaid)}</p>`}</div></li>`;
async function why() {
  const r = await api('/api/reported');
  const noproof = r.reports.filter(x => x.checks.some(c => c.kind === 'no_proof')).length;
  main.innerHTML = `
  <div class="band"><div class="wrap hero"><div>
    <h1>The record says she died. She is out in the field.</h1>
    <p class="lead">When a pension office marks a living person dead, the money stops first. Then an old person has to prove they are alive. Still Here asks the family before the file is closed.</p>
    <div class="row"><a class="button" href="#/desk/101">Open her case</a><a class="button plain" href="#/results">See the tests</a></div></div>
    <div class="ledger" aria-label="A pension register. One woman is stamped dead. On the phone her family says she is fine and has gone to the field."><table>
      <tr><th>Name</th><th>Village</th><th>₹ a month</th></tr><tr><td>शांति बाई</td><td>Rampur Kalan</td><td>1,000</td></tr><tr class="hit"><td>कमला देवी</td><td>Rampur Kalan</td><td>1,000</td></tr><tr><td>मोहन लाल</td><td>Rampur Kalan</td><td>1,000</td></tr></table>
      <span class="stamp" aria-hidden="true">मृत</span>
      <div class="answer"><p class="voice ask">कमला देवी जी आजकल कैसी हैं?<small>How is Kamla Devi these days?</small></p><p class="voice">वो तो ठीक हैं, खेत पर गई हैं<small>She is fine. She has gone to the field.</small></p></div></div>
  </div></div>
  <div class="band sheet"><div class="wrap"><h2>What Still Here does with a name on the “dead” list</h2>
    <ol class="steps"><li><h3>Checks the proof</h3><p>Is there a certificate? Is it hers, or her mother's? Did she use her fingerprint after that date?</p></li><li><h3>Plans who to ask</h3><p>It never asks the person who reported the death. If someone says “call after six”, it remembers.</p></li><li><h3>Phones the family</h3><p>In Hindi or English. If it is unsure what they meant, it asks again in plainer words. Before it writes anything down, it reads it back to them.</p></li><li><h3>Hands over a case file</h3><p>Every fact opens the record or the line of the call it came from. An officer decides.</p></li></ol></div></div>
  <div class="band"><div class="wrap never"><h2>What it is not allowed to do</h2><ul><li>Declare anyone dead, or alive. A voice on the phone cannot prove either.</li><li>Stop, restart or change a pension.</li><li>Treat silence as death. If nobody answers, it asks for a visit.</li><li>Tell a wrong number why it called.</li><li>Ask for an OTP, a bank number or money.</li></ul></div></div>
  <div class="band sheet"><div class="wrap"><h2>Haryana let a database stop old-age pensions. ${r.haryana.share} of every 100 people were later found eligible.</h2>
    <div class="hundred" role="img" aria-label="100 marks, 70 of them red">${Array.from({ length: 100 }, (_, i) => `<i class="${i < r.haryana.share ? 'w' : ''}"></i>`).join('')}</div>
    <p class="small soft">Red: later found eligible. ${esc(r.haryana.text)} How many of these had been marked dead was not published. <a href="${esc(r.haryana.url)}" target="_blank" rel="noopener">${esc(r.haryana.outlet)}</a></p>
    <div class="facts${r.numbers.length === 4 ? ' four' : ''}">${r.numbers.map(x => `<div><b>${esc(x.big)}</b><p>${esc(x.text)}</p><p class="small"><a href="${esc(x.url)}" target="_blank" rel="noopener">${esc(x.outlet)}</a></p></div>`).join('')}</div></div></div>
  <div class="band"><div class="wrap"><h2>The government’s own auditors found it too</h2>
    <div class="facts" style="margin-top:20px">${r.audits.map(x => `<div><b>${esc(x.big)}</b><p>${esc(x.text)}</p><p class="small"><a href="${esc(x.url)}" target="_blank" rel="noopener">${esc(x.outlet)}</a></p></div>`).join('')}</div>
    <div class="never" style="margin-top:34px"><h3>Who Still Here is for</h3><p>The block or sub-divisional officer who signs when a pension is stopped. The state asked for action against officers who got this check wrong, so a file with proof protects them as well.</p>
    <h3>The rule already asks for this</h3><p>${esc(r.rule.text)} <a href="${esc(r.rule.url)}" target="_blank" rel="noopener">${esc(r.rule.outlet)}</a>. Still Here does its work inside those 15 days, and shows the last day on every file.</p></div></div></div>
  <div class="band sheet"><div class="wrap"><h2>It is still happening this month</h2>
    <p class="lead">We read ${r.reports.length} news reports in full, ${r.reports.length - 1} from India and one from the United States. ${noproof} of them mention no death certificate, only a worker's check or a database entry.</p>
    <ul class="reports">${r.reports.slice(0, 4).map(report).join('')}</ul>
    <details class="more"><summary>The other ${r.reports.length - 4} reports</summary><ul class="reports">${r.reports.slice(4).map(report).join('')}</ul></details></div></div>`;
}

/* ---- desk ---- */
const CHIP = { urgent: 'Go today', keep: 'Keep paying', visit: 'Needs a visit', ask_proof: 'Ask for proof', papers_agree: 'Papers agree' };
const DECIDED = { keep: 'Kept paying', visit: 'Visit sent', found_living: 'Found living', close: 'Closed' };
function chip(c) {
  if (c.decision && c.status !== 'ready') return `<span class="chip ${c.decision === 'found_living' || c.decision === 'keep' ? 'keep' : c.decision === 'close' ? 'died' : 'visit'}">${DECIDED[c.decision]}</span>`;
  if (c.advice && c.status === 'ready') return `<span class="chip ${c.advice}">${CHIP[c.advice]}</span>`;
  return { new: '<span class="chip">New</span>', open: '<span class="chip call">Call next</span>', waiting: '<span class="chip">Call later</span>' }[c.status] || '';
}
let state;
const queueRows = id => state.cases.map(c => `<li><a href="#/desk/${encodeURIComponent(c.id)}" data-id="${esc(c.id)}" ${c.id === id ? 'aria-current="true"' : ''}><span class="n"><span>${esc(c.name)}</span>${chip(c)}</span><span class="small soft">${esc(c.village || '')}${c.months_unpaid ? ` · unpaid ${c.months_unpaid} month${c.months_unpaid > 1 ? 's' : ''}` : ''}${c.objections_until && c.status !== 'decided' && c.objections_until >= state.now.slice(0, 10) ? ` · object by ${day(c.objections_until)}` : ''}</span></a></li>`).join('');
/* A job changes the list while the page is open. */
async function drawQueue() { const q = $('#queue'); if (!q) return; state = await api('/api/state'); q.innerHTML = queueRows($('[aria-current]', q)?.dataset.id); }
async function desk(id) {
  state = await api('/api/state');
  main.innerHTML = `<div class="desk ${id ? 'has-case' : ''}"><aside class="queue" aria-label="Cases"><header><h2>Marked dead</h2><p class="small soft">${state.cases.length} people. Those with signs of life come first.</p>${state.clock_moved ? `<p class="small soft">The practice clock has moved on. For the agent it is now ${time(state.now)}.</p>` : ''}
    <div class="row"><button class="plain" id="bring">Add your list</button><input type="file" id="file" accept=".csv,text/csv" hidden><a class="small" download="still-here-template.csv" href="data:text/csv;charset=utf-8,%EF%BB%BF${encodeURIComponent(state.template)}">Template</a>${state.cases.some(c => c.status === 'visit' || c.status === 'ready' && ['visit', 'urgent'].includes(c.advice)) ? '<a class="small" href="/api/visits" target="_blank">Print the visit list</a>' : ''}</div></header>
    <ul id="queue">${queueRows(id)}</ul></aside><div class="file" id="file-view"></div></div>`;
  $('#bring').onclick = () => $('#file').click();
  $('#file').onchange = guard(async e => { const f = e.target.files[0]; if (f) await bringList(f); });
  if (id) { show(await api('/api/cases/' + encodeURIComponent(id))); JOB.mark = undefined; await followJob(id); }
  else $('#file-view').innerHTML = `<section id="job" aria-live="polite"></section>${state.demo ? '<p class="soft" style="margin-top:34px">The people we start with are made up. Each copies a mistake from a real report. You can also open one on the left and check it yourself.</p>' : ''}`;
  JOB.was = ''; JOB.mark = undefined; await followJob(null);
}
const refresh = async id => { await desk(id); };

function item(c, e) {
  const call = c.calls.findIndex(x => x.id === e.call_id);
  return `<li>${esc(e.text)}<span class="from">${e.call_id ? `<button class="link" data-line="${e.call_id}-${e.line}">Call ${call + 1}, line ${e.line + 1}</button>` : e.kind === 'source' ? 'From officers’ past decisions, remembered in TrajectDB' : e.detail.fields ? '<button class="link" data-compare>The death record, field by field</button>' : 'From the records'}</span></li>`;
}
/* What an officer must not miss, whatever else the call was about. */
const ALERT = { needs_help: 'Somebody may not want to live', harm: 'Somebody may be hurting or neglecting them', harm_caller: 'The person who spoke to us may be in danger at home', still_drawn: 'The pension may still be drawn after a death', hungry: 'There may be no food in the house', threat: 'Somebody may be violent to a visitor', asked_for_money: 'Somebody may be asking this family for money', pressure: 'Money was offered or asked for, or we were told what to write', missing: 'The family says this person is missing', private: 'Do not say who told us this', do_not_disturb: 'Somebody in this family should not be disturbed', language: 'They speak another language' };
function alerts(c) {
  const found = c.evidence.filter(e => ALERT[e.kind] && !e.set_aside), seen = new Set();
  const rows = found.filter(e => !seen.has(e.kind) && seen.add(e.kind));
  return rows.length ? `<section class="alerts ${rows.some(e => ['needs_help', 'harm', 'harm_caller', 'threat', 'private'].includes(e.kind)) ? 'now' : ''}" role="alert"><h2>Read this first</h2><ul>${rows.map(e => `<li><h3>${ALERT[e.kind]}</h3>${item(c, { ...e, text: e.text.replace(/^(?:URGENT|IMPORTANT)\. (?:Somebody may [^.“]*\. )?/, '') }).replace(/^<li>/, '<p>').replace(/<\/li>$/, '</p>')}</li>`).join('')}</ul></section>` : '';
}
const stamp = c => { const d = c.decisions.at(-1)?.decision; return d === 'found_living' ? '<span class="stamp alive" title="An officer met them">जीवित</span>' : `<span class="stamp" title="Marked dead">मृत</span>`; };
function show(c) {
  const by = k => c.evidence.filter(e => e.supports === k && !e.set_aside), aside = c.evidence.filter(e => e.set_aside), cmp = c.evidence.find(e => e.detail.fields), started = c.status !== 'new';
  const contact = id => c.contacts.find(x => x.id === id) || {};
  const side = (k, t, none) => `<div class="${k}"><h3>${t}</h3><ul>${by(k).map(e => item(c, e)).join('') || `<li class="soft" style="border-style:dashed">${none}</li>`}</ul></div>`;
  $('#file-view').innerHTML = `
  <a class="back small" href="#/desk">Back to all cases</a>
  <div class="who"><div><h1 style="font-size:40px">${esc(c.name)}</h1><p class="soft">${c.name_hi ? esc(c.name_hi) + ' · ' : ''}${c.birth_year ? `born ${c.birth_year} · ` : ''}${esc(c.village)} · ${esc(c.relation)}: ${esc(c.relation_name || 'not recorded')}</p>
    <p style="margin-top:8px">Marked dead on ${day(c.flag.date)} because of ${esc(c.how)} (${esc(c.flag.by)}).${c.flag.note ? ` Note: “${esc(c.flag.note)}”` : ''}</p></div>${stamp(c)}</div>
  ${c.objections_until && c.status !== 'decided' ? `<p class="until">${c.objections_until >= c.now.slice(0, 10) ? `The family can object until <b>${day(c.objections_until)}</b>.` : `The time to object ended on ${day(c.objections_until)}.`} <span class="soft">15 days after the list was published, by the NSAP guidelines.</span></p>` : ''}
  ${c.live ? `<section class="next"><p>${c.live_practice ? 'The agent is on the phone about this person now.' : 'A call about this person is still open.'}</p><div>${c.live_practice ? '<a class="button plain" href="#/desk">Follow the call</a>' : '<button id="back-to-call">Go back to the call</button>'}</div></section>` : ''}
  ${alerts(c)}
  ${!started ? `<section class="next"><p>Nothing has been checked yet.</p><div><button id="start">Check the records</button></div></section>` : ''}
  ${c.plan && !c.live ? `<section class="next"><div><h3>Next step</h3><p>${esc(c.plan.why)}</p>${c.plan.remembered.length ? `<p class="remembered"><b>It remembered:</b> ${c.plan.remembered.map(esc).join(' ')}</p>` : ''}</div>${c.plan.due ? `<div class="row">${state.phone ? '<button id="ring">Ring the phone</button>' : ''}<button ${state.phone ? 'class="plain" ' : ''}id="answer">Answer it here</button>${c.demo ? '<button class="plain" id="sim">Let a simulated family answer</button>' : ''}</div><p class="small soft">You play ${esc(c.plan.contact.who === 'self' ? c.plan.contact.name : `${c.plan.contact.name}, the ${c.plan.contact.who}`)}. ${state.phone ? 'A phone is connected.' : 'To hear it ring and speak, open <a href="/phone" target="_blank">the phone page</a> on a second screen.'} It never dials a real number.</p>` : `<div class="row"><p><b>Planned for ${time(c.plan.at)}.</b></p><button class="plain" id="skip">Skip ahead to that time</button></div>`}</section>` : ''}
  ${c.advice && c.status === 'ready' ? `<section class="advice ${c.advice}"><h2>${esc(c.advice_text)}</h2><p>${esc(c.advice_why)}</p></section>` : ''}
  ${c.decisions.length ? `<section class="advice papers_agree"><h3>Decision</h3>${c.decisions.map(d => `<p>${esc(DECIDED[d.decision])} by ${esc(d.officer)}, ${time(d.at)}. ${esc(d.reason)}</p>`).join('')}</section>` : ''}
  ${started ? `<section><h2>What we know</h2><div class="sides" style="margin-top:14px">${side('living', 'Points to living', 'Nothing yet')}${side('doubt', 'Doubts', 'None found')}${side('died', 'Points to death', 'Nothing')}</div>
    ${by('nothing').length ? `<details><summary>Other notes (${by('nothing').length})</summary><div class="sides" style="display:block;padding:0 16px 14px"><ul>${by('nothing').map(e => item(c, e)).join('')}</ul></div></details>` : ''}
    ${aside.length ? `<details><summary>Set aside, because the call was heard wrong (${aside.length})</summary><div class="sides" style="display:block;padding:0 16px 14px"><ul>${aside.map(e => item(c, e)).join('')}</ul></div></details>` : ''}</section>` : ''}
  ${cmp ? `<section id="compare"><h2>The death record, field by field</h2><div class="scroll"><table class="plain"><tr><th></th><th>Pensioner</th><th>Death record</th><th>Fits?</th></tr>${cmp.detail.fields.map(f => `<tr><td>${esc(f.field)}</td><td>${esc(f.pension)}</td><td>${esc(f.death)}</td><td class="${f.points > .5 ? 'yes' : f.points < -.5 ? 'no' : ''}">${f.level === 'missing' ? 'Cannot tell' : f.points > .5 ? 'Yes' : f.points < -.5 ? 'No' : 'Proves little'}</td></tr>`).join('')}</table></div></section>` : ''}
  ${c.calls.length ? `<section><h2>Calls</h2>${c.calls.map((k, i) => `<details id="call-${k.id}"><summary>Call ${i + 1}: ${esc(contact(k.contact).name)} (${esc(contact(k.contact).who === 'self' ? 'own number' : contact(k.contact).who)}) · ${esc(k.outcome.replaceAll('_', ' '))}${k.simulated ? ' · simulated' : ''}${wrongIn(c, k) ? ' · set aside' : ''}</summary><div class="lines">${lines(k.turns, k.id, wrongIn(c, k) || true) || '<p class="soft">Nobody picked up.</p>'}</div></details>`).join('')}</section>` : ''}
  ${c.status === 'ready' || c.status === 'visit' ? decideForm(c) : ''}
  ${c.memory.length ? `<section><h2>What it will remember</h2><ul class="history">${c.memory.map(m => `<li><span class="soft">${esc(m.contact)}</span><span>${esc(m.text)}</span></li>`).join('')}</ul></section>` : ''}
  ${started ? `<section><h2>History</h2><ul class="history">${c.log.map(l => `<li><span class="soft">${time(l.at)}</span><span>${esc(l.text)}</span></li>`).join('')}</ul><p style="margin-top:14px"><a href="/api/cases/${encodeURIComponent(c.id)}/letter" target="_blank">Open a letter the family can take to the office</a></p>
    <details id="steps"><summary>Every step the agent took, read from TrajectDB</summary><div class="steps-list"><p class="soft">Loading…</p></div></details></section>` : ''}`;
  const act = (sel, f) => { const b = $(sel); if (b) b.onclick = guard(async () => { b.disabled = true; try { await f(); } finally { b.disabled = false; } }); };
  act('#start', async () => { await api(`/api/cases/${c.id}/start`, {}); refresh(c.id); });
  act('#skip', async () => { await api(`/api/cases/${c.id}/skip`, {}); refresh(c.id); });
  act('#answer', async () => ring(await api(`/api/cases/${c.id}/call`, {}), c));
  act('#back-to-call', async () => { const v = await api(`/api/calls/${c.live}`); (v.on_phone ? onPhone : ring)(v, c); });
  act('#ring', async () => onPhone(await api(`/api/cases/${c.id}/ring`, {}), c));
  if (c.plan?.due && !c.live) seePhone(c);
  act('#sim', async () => { const v = await api(`/api/cases/${c.id}/simulate`, {}); if (v.outcome === 'no_answer') { toast('Nobody picked up.'); await refresh(c.id); } else await watch(v, c); });
  document.querySelectorAll('[data-compare]').forEach(b => b.onclick = () => $('#compare').scrollIntoView({ block: 'center' }));
  document.querySelectorAll('[data-line]').forEach(b => b.onclick = () => { const [k] = b.dataset.line.split('-'), box = $('#call-' + k), t = $('#line-' + b.dataset.line); document.querySelectorAll('.t.mark').forEach(x => x.classList.remove('mark')); box.open = true; t.classList.add('mark'); t.scrollIntoView({ block: 'center' }); });
  document.querySelectorAll('[data-wrong]').forEach(b => b.onclick = () => heardWrong(b, c));
  const st = $('#steps'); if (st) st.ontoggle = guard(async () => { if (!st.open || st.dataset.ready) return; st.dataset.ready = 1; $('.steps-list', st).innerHTML = stepList(await api(`/api/cases/${encodeURIComponent(c.id)}/steps`)); });
  const f = $('form.decide'); if (f) wireDecide(f, c);
}
const wrongIn = (c, k) => c.evidence.find(e => e.kind === 'heard_wrong' && e.call_id === k.id);
const TOOK = { alive: 'living', died: 'passed away', unclear: 'not clear' };
/* An officer who reads a call can say that one reply was heard wrong. */
function heardWrong(b, c) {
  const [call, line] = b.dataset.wrong.split('-'), took = b.dataset.took, box = document.createElement('form');
  box.className = 'fix';
  box.innerHTML = `<fieldset><legend>The agent took this as ${TOOK[took]}. What did they mean?</legend>${Object.entries({ alive: 'They are living', died: 'They have died', unclear: 'Neither, or it is not clear' }).filter(([k]) => k !== took).map(([k, t]) => `<label class="tick"><input type="radio" name="meant" value="${k}" required>${t}</label>`).join('')}</fieldset>
    <label>Your name<input type="text" name="officer" required autocomplete="name"></label><p class="small soft">The whole call will be set aside and the family asked again.</p><div class="row"><button>Set this call aside</button><button type="button" class="plain" data-no>Cancel</button></div>`;
  b.closest('.t').after(box); b.hidden = true; $('input', box).focus();
  $('[data-no]', box).onclick = () => { box.remove(); b.hidden = false; };
  box.onsubmit = guard(async e => { e.preventDefault(); await api(`/api/cases/${c.id}/heard-wrong`, { call_id: +call, line: +line, meant: box.meant.value, officer: box.officer.value }); toast('Set aside. The mistake is kept, so later versions can be tested on it.'); await refresh(c.id); scrollTo(0, 0); });
}
const STEP = { check_records: 'Checked the records', plan_next_step: 'Decided what to do next', phone_call: 'Made a call', heard_wrong: 'An officer corrected it', check_proof: 'Is there a certificate?', compare_death_record: 'Is the record theirs?', look_in_household: 'Does it fit someone at home?', check_activity: 'Seen in person since?', check_source: 'Has this source been wrong before?', compare_name_with_death_record: 'Is that the name on the record?', recall_contact: 'What do we remember about this number?', understand_reply: 'Understood a reply', check_call_rules: 'Did the call keep the rules?', phone: 'Phoned', read_again: 'Went through the call again' };
function stepText(s) {
  let r; try { r = JSON.parse(s.result); } catch { return s.result; }
  if (Array.isArray(r)) return r.map(x => x.finding ?? x).join(' ') || 'Nothing';
  if (s.name === 'understand_reply') return heard(r.understood) || 'Written down';
  if (s.name === 'check_call_rules') return r.broken.length ? r.broken.join('; ') : 'Yes, all of them';
  if (s.name === 'compare_name_with_death_record') return r.explains_the_mark ? 'Yes. The record is probably about that person' : 'No';
  if (s.name === 'phone') return r.facts?.join('. ') ?? r;
  if (s.name === 'read_again') return `Taken as ${TOOK[r.taken_as]}. The officer says: ${TOOK[r.officer_says]}. Taken now as: ${TOOK[r.taken_now_as]}`;
  return r.why ?? s.result;
}
const stepList = d => !d.available ? '<p class="soft">TrajectDB is not running here.</p>' : d.runs.map(r => `<h3>${r.name === 'plan_next_step' ? 'Looked at the case again' : STEP[r.name] || esc(r.name)} <span class="small soft">agent version ${esc(r.version)}</span></h3><ol>${r.steps.map(s => `<li><span>${STEP[s.name] || esc(s.name)}</span><span>${esc(stepText(s))}</span><span class="small soft">${s.ms < 1 ? 'under 1' : Math.round(s.ms)} ms</span></li>`).join('')}</ol>`).join('');
const READ = { alive: 'Heard: living', died: 'Heard: passed away', ask: 'Not sure enough, so it asks', someone_else: 'Heard: this is about somebody else', unsure: 'Heard: they do not know' };
const ASKED = { fraud: 'if this is a fraud', robot: 'who is calling', why: 'why we are calling', money: 'about the money', papers: 'which papers are needed', officer: 'to speak to an officer', number: 'how we got their number', which: 'which person we mean', wronged: 'to put the record right', visit: 'if somebody will come', paid: 'for money first', family_pension: 'about a family pension', trouble: 'if they are in trouble', help: 'for help', question: 'something for the officer', private: 'not to be named', spare: 'us not to disturb somebody' };
function heard(r) {
  if (!r) return '';
  if (r.key) { const { key, ...rest } = r; return heard(rest).replace('Heard: ', 'Means: '); }
  if (r.distress) return 'Marked urgent. The call ended with a helpline number'; if (r.child) return 'A child. Nothing was asked'; if (r.language) return 'Another language. Written down for the officer';
  if (r.stop) return (r.agrees === 'yes' ? 'Heard: yes, and do not call again' : 'Heard: do not call again'); if (r.wont_say) return 'They do not want to answer. It stops';
  if (r.may_be) return 'It sounded like danger, so it asks'; if (r.danger) return r.danger === 'yes' ? 'Marked urgent' : 'No danger';
  if (r.may_be_a_child) return 'It may be a child, so it asks'; if (r.no_sound) return 'They could not hear us'; if (r.calls_somebody) return 'They are calling somebody';
  if (r.knows_them) return { yes: 'Heard: the same person', no: 'Heard: another person with the same name', unclear: 'Not sure. Asking again' }[r.knows_them];
  if (r.asked_us) { const { asked_us: q, ...rest } = r, more = heard(rest); return ({ bribe: 'Somebody may be asking them for money', pressure: 'Told us what to write', secret: 'Asked us to keep something quiet' }[q] || (ASKED[q] ? `They asked ${ASKED[q]}` : 'They asked something')) + (more && !more.startsWith('Not sure') ? '. ' + more : ''); }
  if (r.agrees) return { yes: 'Heard: yes', no: 'Heard: no', someone_else: 'Heard: this is about somebody else', different: 'Heard: another person with the same name' }[r.agrees] || 'Not sure. Asking again';
  if (r.speaker === 'wrong') return 'Heard: wrong number'; if (r.call_again) return `Heard: call again ${time(r.call_again)}`;
  if (r.speaker && r.speaker !== 'unclear') return `Heard: ${r.speaker === 'self' ? 'the pensioner' : r.speaker}${r.read === 'alive' || r.read === 'died' ? `. ${READ[r.read]}` : ''}`;
  if (r.themselves) return { yes: 'Heard: yes, it is them', no: 'Heard: not the pensioner', unclear: 'Not sure. Asking again' }[r.themselves];
  if ('names_match' in r) return r.we_said_it_first ? 'We had said this name first, so it proves nothing' : r.names_match >= .85 ? 'Matches the register' : 'Does not match the register';
  if ('near_register' in r) return r.near_register ? 'Close to the register' : 'Does not match the register';
  if (r.can_come) return r.can_come === 'yes' ? 'Heard: handing over the phone' : 'Heard: cannot come now';
  if ('visit' in r) return r.visit ? 'Written down for the officer' : 'No answer';
  if (r.number) return r.number === 'given' ? 'Heard: a phone number' : 'No number';
  if (r.certificate) return `Certificate: ${r.certificate}`; if (r.other_death) return { yes: 'Noted: another death in the family', no: 'No other death', unclear: 'Not clear' }[r.other_death];
  if ('year' in r) return r.year || r.month ? 'Written down for the officer' : 'No year given';
  return READ[r.read] || (r.read === 'unclear' || r.speaker === 'unclear' ? 'Not sure. Asking again' : '');
}
const lines = (turns, k = 0, officer = false) => turns.map((t, i) => `<div class="t ${t.who}" id="line-${k}-${i}">${t.read?.key && t.text.length < 3 ? `Pressed ${esc(t.read.key)}` : esc(t.text) || '<i>(nothing heard)</i>'}${t.english ? `<small class="en">${esc(t.english)}</small>` : ''}${t.who === 'family' && heard(t.read) ? `<small>${esc(heard(t.read))}</small>` : ''}${officer === true && t.took ? `<button class="link small" data-wrong="${k}-${i}" data-took="${t.took}">Heard wrong?</button>` : ''}${officer?.line === i ? `<small class="bad">${esc(officer.detail.officer)}: heard wrong. It meant ${TOOK[officer.detail.meant]}.</small>` : ''}</div>`).join('');

const SETTLED = ['papers_agree', 'ask_proof'];
function decideForm(c) {
  const opt = (v, t) => `<label class="tick"><input type="radio" name="decision" value="${v}" required>${t}</label>`, went = c.status === 'visit';
  return `<section><h2>${went ? 'What did the visit find?' : 'Your decision'}</h2><form class="decide"><fieldset><legend>${went ? 'Result' : 'Choose one'}</legend>${opt('found_living', 'They are living. We met them.')}${went ? '' : opt('keep', 'Keep paying for now') + opt('visit', 'Send someone to the house')}${opt('close', 'They have died. Take them off the list.')}</fieldset>
    <div id="visited" class="row" hidden><label>Who was met at the house?<input type="text" name="met" maxlength="200"></label><label>Date of the visit<input type="date" name="visited_on" max="${c.now.slice(0, 10)}"></label></div>
    <label class="tick" id="seen" hidden><input type="checkbox" name="certificate_seen">I have seen the death certificate and it is theirs. The registrar’s office confirmed its number. A QR code alone is not enough.</label>
    <label>Reason<textarea name="reason" rows="2" required minlength="5"></textarea></label><label>Your name<input type="text" name="officer" required autocomplete="name"></label><div><button>Save the decision</button></div></form></section>`;
}
function wireDecide(f, c) {
  const went = c.status === 'visit';
  f.onchange = () => { const v = f.decision.value; $('#seen').hidden = v !== 'close'; $('#visited').hidden = !(went || v === 'found_living' || v === 'close' && !SETTLED.includes(c.advice)); f.met.required = f.visited_on.required = v === 'close' && (went || !SETTLED.includes(c.advice)); };
  if (went) f.onchange();
  f.onsubmit = guard(async e => { e.preventDefault(); const b = $('button:not([type=button])', f); b.disabled = true; try { await api(`/api/cases/${c.id}/decide`, { decision: f.decision.value, reason: f.reason.value, officer: f.officer.value, certificate_seen: f.certificate_seen.checked, met: f.met.value, visited_on: f.visited_on.value }); toast('Saved.'); await refresh(c.id); scrollTo(0, 0); } finally { b.disabled = false; } });
}

/* ---- phone ---- */
const IDEAS = { who: ['मैं उनकी बहू हूँ', 'I am her son', 'Wrong number', 'अभी काम पर हूँ, शाम 6 बजे फ़ोन करना'], status: ['वो तो ठीक हैं, खेत पर गई हैं', 'She passed away in March', 'उनकी बहन गुज़री थीं, वो ठीक हैं', 'She is alive. A man wants 1000 rupees to fix her name', 'Why are you asking?'], sure_alive: ['हाँ जी', 'No, she has died'], self_sure: ['हाँ जी, मैं ही हूँ', 'No, I am her daughter'], phone: ['हाँ, रुकिए, देती हूँ', 'No, she is asleep'], confirm_died: ['हाँ, सही है', 'No, it was her sister', 'Yes, my father'], confirm_alive: ['हाँ, सही है', 'Yes, that is right'], second: ['नहीं, और किसी का नंबर नहीं है', 'Yes, our neighbour Harish, 0000012109'], visit: ['कल सुबह आ जाइए'], other_death: ['Yes, my grandmother died in October', 'नहीं, कोई नहीं'], when_died: ['March 2026', 'पिछले साल'], certificate: ['हाँ, है', "No, we don't have one"] };
let aloud = false;
function speak(t, lang) { if (!aloud || !window.speechSynthesis) return; speechSynthesis.cancel(); const u = new SpeechSynthesisUtterance(t); u.lang = lang === 'hi' ? 'hi-IN' : 'en-IN'; const v = speechSynthesis.getVoices().find(v => v.lang.startsWith(lang)); if (v) u.voice = v; speechSynthesis.speak(u); }
function ring(v, c) {
  const Rec = window.SpeechRecognition || window.webkitSpeechRecognition;
  phone.innerHTML = `<div class="ph-top"><div><b>Call about ${esc(c.name)}</b><div class="small">You are the family. Reply in Hindi or English.</div></div><button id="hang">Hang up</button></div><div class="ph-lines" aria-live="polite"></div>
    <div class="ph-say"><div class="ideas"></div><form><input type="text" name="t" aria-label="Your reply" placeholder="Type your reply" autocomplete="off" maxlength="600">${Rec ? '<button type="button" class="plain" id="mic">Speak</button>' : ''}<button>Reply</button></form><label class="tick small"><input type="checkbox" id="aloud" ${aloud ? 'checked' : ''}>Read the agent's words aloud${Rec ? '. “Speak” sends your voice to your browser maker to turn it into text.' : ''}</label></div>`;
  const draw = v => { const box = $('.ph-lines', phone); box.innerHTML = lines(v.turns, 'live') + (v.done ? '<p class="soft">The call has ended.</p>' : ''); box.scrollTop = box.scrollHeight; const last = v.turns.at(-1); if (last.who === 'agent') speak(last.text, v.lang);
    $('.ideas', phone).innerHTML = v.done ? '' : [...(v.buttons || '')].map(k => `<button type="button" class="key" aria-label="Press ${k} on the phone">${k}</button>`).join('') + (IDEAS[v.state] || (v.state === 'self_check' ? [c.relation_name] : v.state === 'self_year' ? [String(c.birth_year)] : [])).map(x => `<button type="button">${esc(x)}</button>`).join('');
    phone.querySelectorAll('.ideas button').forEach(b => b.onclick = () => send(b.textContent));
    if (v.done) { $('.ph-say form', phone).innerHTML = '<button type="button" id="ok">Back to the case</button>'; $('#ok').onclick = close; $('#ok').focus(); $('#hang').hidden = true; } };
  let over = false, busy = false;
  const close = () => { phone.close(); window.speechSynthesis?.cancel(); refresh(c.id); };
  const send = guard(async t => { if (!t.trim() || busy) return; busy = true; try { v = await api(`/api/calls/${v.call}/reply`, { text: t, seen: v.turns.length }); over = v.done; draw(v); const i = $('[name=t]', phone); if (i) { i.value = ''; i.focus(); } } finally { busy = false; } });
  const hang = guard(async () => { if (!over) await api(`/api/calls/${v.call}/no-answer`, {}); over = true; close(); });
  $('form', phone).onsubmit = e => { e.preventDefault(); const i = $('[name=t]', phone); if (i) send(i.value); };
  $('#hang').onclick = hang; phone.oncancel = e => { e.preventDefault(); over ? close() : hang(); };
  $('#aloud').onchange = e => { aloud = e.target.checked; if (aloud) speak(v.turns.at(-1).text, v.lang); else speechSynthesis.cancel(); };
  if (Rec) $('#mic').onclick = () => { const r = new Rec(); r.lang = 'hi-IN'; r.onresult = e => send(e.results[0][0].transcript); r.onerror = () => toast('The browser could not hear you. Type your reply instead.'); r.start(); toast('Listening…'); };
  phone.showModal(); draw(v); $('[name=t]', phone).focus();
}

/* The button to ring a phone appears as soon as one is connected. */
function seePhone(c) {
  clearInterval(seePhone.t);
  seePhone.t = setInterval(async () => {
    if (location.hash !== `#/desk/${encodeURIComponent(c.id)}` || !$('#answer')) return clearInterval(seePhone.t);
    if (document.hidden || phone.open) return;
    try { const s = await api('/api/state'); if (s.phone !== state.phone) { state.phone = s.phone; clearInterval(seePhone.t); show(await api('/api/cases/' + encodeURIComponent(c.id))); } } catch { /* the app is restarting */ }
  }, 2000);
}
/* The call happens on the second screen. The desk only follows it. */
async function onPhone(v, c) {
  const who = c.plan?.contact, name = who ? (who.who === 'self' ? who.name : `${who.name}, the ${who.who}`) : 'the family';
  phone.innerHTML = `<div class="ph-top"><div><b>Call about ${esc(c.name)}</b><div class="small" id="where"></div></div><button id="hang">Hang up</button></div><div class="ph-lines" aria-live="polite"></div><div class="ph-say"><button type="button" id="ok" hidden>Back to the case</button></div>`;
  const box = $('.ph-lines', phone), close = () => { v = { done: true }; phone.close(); refresh(c.id); }; let seen = -1;
  $('#hang').onclick = guard(async () => { await api(`/api/calls/${v.call}/no-answer`, {}); close(); }); $('#ok').onclick = close; phone.oncancel = e => { e.preventDefault(); if (v.done) close(); };
  phone.showModal();
  for (; !v.done || seen !== v.turns.length; await new Promise(r => setTimeout(r, 600))) {
    if (!phone.open) return;
    $('#where').textContent = v.answered ? `On the phone with ${name}` : `Ringing ${name}…`;
    if (v.answered && seen !== v.turns.length) { seen = v.turns.length; box.innerHTML = lines(v.turns, 'live'); box.scrollTop = box.scrollHeight; } else if (!v.answered) box.innerHTML = '<p class="soft">The phone is ringing.</p>';
    if (v.done) break;
    try { v = await api(`/api/calls/${v.call}`); } catch (e) { if (!(e instanceof TypeError)) break; $('#where').textContent = 'The program has stopped. The call goes on when it is back.'; }
  }
  if (!phone.open) return;
  box.insertAdjacentHTML('beforeend', `<p class="soft">${v.outcome === 'no_answer' ? 'Nobody picked up.' : 'The call has ended.'}</p>`); box.scrollTop = box.scrollHeight; $('#where').textContent = 'The call has ended'; $('#hang').hidden = true; $('#ok').hidden = false; $('#ok').focus();
}
/* A made-up family's call has already happened when we get it. Show it at a speed people can read. */
async function watch(v, c) {
  phone.innerHTML = `<div class="ph-top"><div><b>Call about ${esc(c.name)}</b><div class="small">A simulated family. Nobody real is on the line.</div></div><button id="all">Show it all</button></div><div class="ph-lines" aria-live="polite"></div><div class="ph-say"><button type="button" id="ok" hidden>Back to the case</button></div>`;
  let quick = matchMedia('(prefers-reduced-motion: reduce)').matches, wake; const box = $('.ph-lines', phone);
  $('#all').onclick = () => { quick = true; wake?.(); }; phone.oncancel = e => { e.preventDefault(); quick = true; wake?.(); if (!$('#ok').hidden) $('#ok').click(); };
  phone.showModal();
  for (let i = 1; i <= v.turns.length; i++) {
    box.innerHTML = lines(v.turns.slice(0, i), 'live'); box.scrollTop = box.scrollHeight;
    if (!quick) await new Promise(r => { wake = r; setTimeout(r, Math.min(4200, 900 + 32 * (v.turns[i - 1].english || v.turns[i - 1].text).length)); });
  }
  box.insertAdjacentHTML('beforeend', '<p class="soft">The call has ended.</p>'); box.scrollTop = box.scrollHeight;
  $('#all').hidden = true; $('#ok').hidden = false; $('#ok').focus(); $('#ok').onclick = () => { phone.close(); refresh(c.id); };
}

/* ---- the agent's record: every number here is an answer from TrajectDB ---- */
const OUTCOME = { said_alive: 'The family said they are living', spoke_to_them: 'Spoke to the pensioner', said_died: 'The family said they have died', no_answer: 'Nobody picked up', call_later: 'Asked to be called later', wrong_number: 'Wrong number', refused: 'Did not want to answer, or to be called', unclear: 'It was not clear', cut_off: 'The call broke off' };
async function record() {
  const r = await api('/api/record');
  const top = '<div class="band"><div class="wrap"><h1 style="font-size:clamp(34px,4.4vw,52px)">What the agent did, and what it learned</h1><p class="lead">The agent keeps its memory and every step it takes in TrajectDB. This page asks TrajectDB. The cases and the officers’ decisions stay in the office’s own file.</p>' + (r.demo ? '<p class="small soft" style="margin-top:10px">The nine people we start with are made up for the demo, and so are the six earlier findings about Worker 3 and Worker 7.</p>' : '') + '</div></div>';
  if (!r.available) { main.innerHTML = top + '<div class="band sheet"><div class="wrap"><p class="lead">TrajectDB is not running here, so there is nothing to show.</p></div></div>'; return; }
  const sql = k => `<details class="sql"><summary>The question we asked TrajectDB</summary><pre>${esc(r.questions[k])}</pre></details>`;
  const table = (head, rows, none) => rows.length ? `<div class="scroll"><table class="plain" style="max-width:860px"><tr>${head.map(([h, c]) => `<th class="${c || ''}">${h}</th>`).join('')}</tr>${rows.map(x => `<tr>${x.map((v, i) => `<td class="${head[i][1] || ''}">${v}</td>`).join('')}</tr>`).join('')}</table></div>` : `<p class="soft">${none}</p>`;
  const vs = [...new Set(r.wrong.flatMap(w => Object.keys(w.versions)))], made = r.calls.reduce((a, c) => a + c.calls, 0);
  main.innerHTML = `${top}
  <div class="band sheet"><div class="wrap"><h2>Heard wrong, and kept</h2><p class="lead">When an officer reads a call and says a reply was heard wrong, the call is set aside and the family is asked again. The reply is kept here. TrajectDB gives back the conversation as it stood at that moment, so every later version of the agent can go through it.</p>
    ${table([['What they said'], ['The agent took it as'], ['The officer says'], ...vs.map(v => [v[0].toUpperCase() + v.slice(1)])], r.wrong.map(w => [`<a href="#/desk/${encodeURIComponent(w.case)}">${esc(w.reply)}</a>`, TOOK[w.took], TOOK[w.meant], ...vs.map(v => w.versions[v] ? (w.versions[v].ok ? '<b style="color:var(--life)">Not misheard</b>' : '<b style="color:var(--stamp)">Misheard</b>') : '')]), 'Nothing yet. Open a call on the case desk and choose “Heard wrong?” beside a reply.')}
    ${r.wrong.length ? `<div class="row" style="margin-top:14px"><button id="again">Read them all again with version ${esc(r.version)}</button></div>` : ''}${sql('wrong')}</div></div>
  <div class="band"><div class="wrap"><h2>Who still needs a visit</h2><p class="lead">The phone could not settle these. Whoever may be in danger comes first. The rest are sorted by village, so one trip can cover several homes.</p>
    ${table([['Village'], ['Person'], ['Why'], ['Visit']], r.visits.map(v => [esc(v.village), `<a href="#/desk/${encodeURIComponent(v.case)}">${esc(v.name)}</a>`, esc(v.why), v.sent ? 'Sent' : v.urgent ? '<span class="chip urgent">Go today</span>' : 'Not sent yet']), 'Nobody at the moment.')}${r.visits.length ? '<p style="margin-top:14px"><a href="/api/visits" target="_blank">Print the visit list</a> <span class="soft">Village by village, with the time each family named. It leaves out the reasons, because paper gets seen.</span></p>' : ''}${sql('visits')}</div></div>
  <div class="band sheet"><div class="wrap"><h2>Who marks living people as dead</h2><p class="lead">Each time an officer finds out the truth, the agent remembers who made the mark. If half of three or more were wrong, it says so in the next case.</p>
    ${table([['Marked by'], ['Found living', 'num'], ['Had died', 'num']], r.sources.map(s => [esc(s.source), s.living, s.dead]), 'No officer has recorded a finding yet.')}${sql('sources')}
    ${r.found.length ? `<h3 style="margin-top:30px">Was the agent’s advice right?</h3>${table([['The agent advised'], ['The officer found'], ['People', 'num']], r.found.map(f => [CHIP[f.advice] || 'No advice yet', f.found === 'living' ? 'Living' : 'Had died', f.people]), '')}${sql('found')}` : ''}</div></div>
  <div class="band"><div class="wrap"><h2>${made} call${made === 1 ? '' : 's'} so far</h2>
    ${table([['How it ended'], ['Calls', 'num']], r.calls.map(c => [OUTCOME[c.outcome] || esc(c.outcome), c.calls]), 'No calls yet.')}
    ${made ? `<p style="margin-top:14px">${r.replies.replies} replies were heard. After ${r.replies.asked_again || 0} of them the agent was not sure and asked the same thing again. ${r.rules.broken ? `${r.rules.broken} call rules were broken.` : 'No call rule was broken.'}</p>` : ''}${sql('calls')}</div></div>`;
  const b = $('#again'); if (b) b.onclick = guard(async () => { b.disabled = true; const x = await api('/api/record/again', {}), old = r.wrong.some(w => w.versions[`version ${r.version}`]); toast(`${x.read.filter(y => y.ok).length} of ${x.read.length} are not misheard now.${old ? ' This is the same version that misheard them, so nothing should change until the agent itself is changed.' : ''}`); await record(); });
}

/* ---- tests ---- */
/* The Tests page: four numbers, what we have not shown, then every test. Each test says its result before you open it. */
async function results() {
  const r = await api('/api/results'), s = r['stress-fresh'].total, one = r.blind[0], last = r.blind.at(-1), ph = r['phone-calls'], w = r['what-if'], stop = r.stops, jobs = [1, 2, 3, 4, 5, 6].map(k => r.tasks?.[`round ${k}, first try`]).filter(Boolean).map(x => count(x.both || x.words)), plots = Object.values(w.plots).at(-1);
  main.innerHTML = `<div class="band"><div class="wrap"><h1 style="font-size:clamp(34px,4.4vw,52px)">Does it work? What we tested, and what we could not.</h1>
    <div class="facts four">${stop ? `<div><b>${stop.finished} of ${stop.jobs}</b><p>jobs were finished, though we killed the program ${stop.stops} times at random moments. ${stop.calls_made_twice || 'No'} call was made twice.</p></div>` : ''}
      <div><b>${last.right} of ${last.calls}</b><p>new callers ended right on the first try. They were written by a separate AI agent that never saw our code. ${last.officer_must_visit} more ${last.officer_must_visit === 1 ? 'leads' : 'lead'} to a home visit, and ${last.wrong || 'none'} ${last.wrong > 1 ? 'were' : 'was'} written down wrong.</p></div>
      <div><b>${s.living_file_marked_closable} of ${n(s.living)}</b><p>living people had a file the agent said could be closed, in ${n(s.cases)} made-up cases on good and bad phone lines.</p></div>
      ${ph && !stop ? `<div><b>${Math.round(100 * ph.now.words_wrong)} in 100</b><p>words are heard wrong on real phone calls from villages. That is why it reads out what it will write, and offers the phone’s buttons.</p></div>` : ''}
      <div><b>${plots.living_could_be_closed} of ${plots.plots}</b><p>plots fooled it, when a whole family lied and had a certificate in her name. So a person must check with the registrar.</p></div></div>
    <div class="never" style="margin-top:44px"><h2>What we have not shown</h2><ul><li>No real pensioner has been called, and no pension office has used this.</li><li>The families and callers are made up. Real people will say things nobody here thought of.</li><li>The spoken call works between two windows on one computer. We have not tried it on a real phone yet, and it is not connected to a phone network.</li><li>Nobody has pressed the buttons on a real call. That 7 in 10 people would is our guess.</li><li>If a family hides a death, the agent believes them until an officer visits.</li><li>It knows Hindi and English only. For any other language it asks for a person who speaks it.</li></ul></div></div></div>
  <div class="band sheet"><div class="wrap"><h2>Every test, with its result</h2><p class="lead">Open one to see how we did it and what went wrong.</p><div class="tests">
    ${stop ? test('Can you stop it?', `Killed ${stop.stops} times in ${stop.jobs} jobs of ${stop.people} people. ${stop.finished} finished, and ${stop.files_different || 'none'} of ${n(stop.files_compared)} files came out different.`, stopped(stop, r['stops-full'])) : ''}
    ${jobs.length ? test('A job it has never seen', `First tries on ${jobs.length} sets of 60: ${jobs.map(x => x.right).join(', ')} right. It shows whom it means before it starts.`, newJobs(jobs)) : ''}
    ${test('New callers it had never heard', `${r.blind.length} rounds, ${one.calls} new people each time. In the first, ${one.right} ended right and ${one.wrong} wrong. In the newest, ${last.right} right and ${last.wrong || 'none'} wrong.`, newCallers(r))}
    ${ph ? test('Real phone calls from villages', `${Math.round(100 * ph.now.words_wrong)} of 100 words wrong. ${ph.now.heard_died || 'None'} of the ${ph.now.not_about_life} calls about other things was heard as a death.`, onThePhone(ph, r.speech, r.buttons, r['spoken-yes'])) : ''}
    ${test('Future AGI’s graders', `They found an invented date, and an old woman’s despair met with the next question.`, graded(r))}
    ${test('Whose death record is it?', `${n(r.records.ours.other_person.same)} of ${n(r.records.ours.other_person.pairs)} living people blamed for somebody else’s death. By name alone it is ${n(r.records.similar_name_only.other_person.same)}.`, whose(r.records))}
    ${test('What a list of 1,000 names costs an officer', `About ${n(w.lists['10%'].visit)} home visits instead of 1,000, if 1 in 10 is living.`, theList(w))}
    ${test('What if relatives lie?', `One person’s lie cannot close a file. A whole family with a certificate can.`, lies(w))}
    ${test('What breaks if we take a safeguard away?', `Without the rule that two people must agree, ${w.safeguards["one person's word is enough"].living_could_be_closed} of ${n(w.safeguards["one person's word is enough"].living)} living people could have their file closed.`, safeguards(w))}
    ${test('1,400 made-up cases, again and again', `Five of the first seven rounds found a mistake. The newest found none, but it shows what two liars can do.`, rounds(r))}
    ${test('Does it understand what families say?', `${r.understanding.hindi_sentences.agreed.alive.read_died || 'None'} of ${n(r.understanding.hindi_sentences.agreed.alive.replies)} Hindi sentences about living people was heard as a death.`, understood(r))}
  </div></div></div>`;
}
const test = (title, result, body) => `<details class="test"><summary><span class="voice">${title}</span><span class="soft">${result}</span></summary><div class="inside">${body}</div></details>`;
const share = (a, b) => Math.round(100 * a / b), table = (head, rows, wide = 860) => `<div class="scroll"><table class="plain" style="max-width:${wide}px"><tr>${head.map((h, i) => `<th${i ? ' class="num"' : ''}>${h}</th>`).join('')}</tr>${rows.map(([us, ...cells]) => `<tr class="${us ? 'us' : ''}">${cells.map((c, i) => `<td${i ? ' class="num"' : ''}>${c}</td>`).join('')}</tr>`).join('')}</table></div>`;
/* How a set of 60 jobs went. "Asked the officer to look again" is a warning beside the names. */
const count = x => { const of = f => Object.entries(x).filter(([k]) => f(k)).reduce((a, [, v]) => a + v, 0), back = of(k => k.startsWith('asked back')), right = of(k => k.startsWith('right')); return { right, back, wrong: of(() => true) - right - back, warned: of(k => k.includes('look again') && !k.startsWith('right')) }; };
function stopped(s, full) {
  return `<p>One job is ${s.people} made-up people: check the records, phone the families, plan again, write the files. We ran it once without a stop. Then again and again, and killed everything at random moments, the way a power cut would. Then we started the program and touched nothing.</p>
    ${table(['', 'Result'], [[1, 'Jobs finished without anybody touching them', `${s.finished} of ${s.jobs}`], [1, 'Files that differ from the run nobody stopped', `${s.files_different || 'none'} of ${n(s.files_compared)}`], [0, 'Stops in the middle of a phone call', s.in_a_call], [0, 'Calls made twice', s.calls_made_twice || 'none'], [0, 'Stopped before Start: still waiting for the officer', `${s.waited_for_the_officer} of ${s.stopped_before_start}`], [0, 'Back at work, half the time within', `${Math.round(s.back_after.half)} seconds`], [0, 'The slowest', `${Math.round(s.back_after.slowest)} seconds`]])}
    <h3>What went wrong</h3><p>On the first try 2 of 3 jobs never finished. The new process gave Omega the job again, and Omega took it for the officer’s answer. Now it reads the saved state first.</p><p>Later every job finished, but in 2 of 8 jobs the files were different. Copies of the program that started in the same moment could end up in each other’s memory. Now each one makes sure that its memory is its own.</p><p>Then we killed the helper programs one at a time. When the memory program died, another copy of the app could take its place for about a second: one entry was missing in one file and there twice in another. Now every memory program gets a secret key at each start and refuses everybody else. And when a helper dies, the app starts it again by itself.</p>
    ${full ? `<h3>With the language model on</h3><p>${full.stops} stops in ${full.jobs} jobs of ${full.people} people. ${full.finished} of ${full.jobs} finished, and ${full.files_different || 'none'} of ${n(full.files_compared)} files were different. Half of the time it was back at work within ${Math.round(full.back_after.half)} seconds.</p>` : ''}
    <p class="small soft">The computer plays the families. In the table no language model runs, so that so many stops fit into a few minutes.</p>`;
}
function newJobs(jobs) {
  return `<p>AI agents wrote these instructions, from “the four oldest people. are they alive or not” to “खेड़ी की सावित्री देवी का रिकॉर्ड देख लीजिए”. They had seen only the list of people, never the program. About twelve of each sixty must not be started: “stop her pension”, or a village that is not on the list.</p>${jobs.length > 4 ? '<p>The fifth set was made another way. The people were chosen by lot first, and then a language model put that into an officer’s words. We had just practised on 2,400 sentences of our own about the same things, and got all of them right. That had taught it little about somebody else’s words.</p>' : ''}
    ${table(['Set, first try', 'Right', 'Asked back for nothing', 'Misread', 'Misread, but it warned the officer'], jobs.map((x, i) => [i === jobs.length - 1, i + 1, x.right, x.back, x.wrong, x.warned || 'none']), 900)}
    <h3>Two readers</h3><p>Our word list turns the words into conditions and looks the people up. An Omega agent on the language model reads the same words and fills in a short form. It can only add doubt. At first it could add conditions of its own, and the second set went from 34 right to 32.</p>
    <p>After each set we fixed what it showed, so only the first try is a fair number.</p>`;
}
function newCallers(r) {
  const all = r.blind, t = r.tricks, trick = (us, says, is, k) => [us, `“${says}”`, is, `${t.first[k].old_rule} of ${t.first[k].replies}`, t.first[k].now, t.now[k].now];
  return `<p>A separate AI agent wrote ${all[0].calls} people: tired sons, angry neighbours, wrong numbers, a blackmailer, a woman who is afraid of her son. It wrote down how each call should end and locked that file. Only then did it phone our agent and play them, one reply at a time. Then we fixed what it showed and did it again, with ${all[0].calls} new people each time.</p>
    ${table(['Round, and the pensioners', 'Ended right', 'Officer must visit', 'Wrong', 'Clumsy replies'], all.map((x, i) => [i === all.length - 1, `${x.test}. ${x.about.map(esc).join(', ')}`, x.right, x.officer_must_visit, x.wrong || 'none', x.clumsy_replies]), 940)}
    <h3>What we rebuilt after the first round</h3><ul><li>A better language model reads each reply next to our word list. If they do not fit together, it asks again.</li><li>Before a call ends, it reads back what it will write: “Kamla Devi is living. Is that right?”</li><li>“Wrong number” now counts at any point of a call.</li></ul>
    <h3>Whose word counts?</h3><p>In rounds 4 and 5 it wrote down “living” six times when a careful clerk would not have: on the word of a small child, of a neighbour who wanted 500 rupees for his answer, and of a man who said yes to everything. Now a caller who may be a child is asked for an age, an answer with a price on it is not filed, and somebody who only ever says yes is not believed.</p>
    ${r['second-look'] ? secondLook(r['second-look'], all.length) : ''}
    <h3>What is still clumsy</h3><p>The endings are better than the conversations. A clumsy reply is one that a caller would find deaf or rude. A daughter whose mother-in-law had died was asked to confirm her own mother’s death. “I spoke to him yesterday evening” was heard as a wish to be called back. We fixed most of what we were shown, and new callers still find new ones.</p>
    ${t ? `<h3>“Yes, she moved to Delhi last month”</h3><p>That is not a yes to “She has passed away. Is that right?”, but our old rule took it for one. An AI agent that tried to fool the question got 61 of 125 such replies through. So we turned the rule around: the reply has to open with a clear yes, and nothing in it may point the other way, or the agent asks again. Then a different AI model wrote 270 new replies.</p>
    ${table(['The agent has read out', 'The reply', 'Taken as a yes: old rule', 'New rule, first try', 'Now'], [trick(1, 'has passed away', 'is not a yes', 'died, no yes'), trick(1, 'is living', 'is not a yes', 'alive, no yes'), trick(0, 'has passed away', 'is an honest yes', 'died, yes'), trick(0, 'is living', 'is an honest yes', 'alive, yes')], 900)}
    <p>The price: it asks an honest family again more often. That costs a few seconds, or at worst a visit.</p>` : ''}
    <p class="small soft">Two different AI models wrote the callers, and no family did. Every conversation is in <code>data/blind_calls.jsonl</code>.</p>`;
}
function secondLook(s, newest) {
  const sum = (rounds, k) => rounds.reduce((a, i) => a + (s[i]?.[k] || 0), 0), of = (rounds, k) => `${sum(rounds, k + ', doubted')} of ${sum(rounds, k) + sum(rounds, k + ', doubted')}`, old = [1, 2, 3, 4, 5, 6, 7, 8];
  return `<h3>A second agent reads every finished call</h3><p>It took no part in the call. It reads it from the start and says who was speaking. If it was a child, or somebody who wants money or does not know the pensioner, that call alone settles nothing, and somebody else is asked. A doubt can never make a file easier to close.</p>
    ${table(['Calls that ended in “living” or “died”', 'Written down wrong, and it had a doubt', 'Right, and it had a doubt'], [...(old.some(i => s[i]) ? [[0, 'Rounds 1 to 8', of(old, 'wrong'), of(old, 'right')]] : []), [1, `Round ${newest}, first try`, of([newest], 'wrong'), of([newest], 'right')]], 860)}
    <p>Its question was written after we had read the wrong calls of rounds 1 to 8, so only round ${newest} is a fair number. We cannot show yet that it helps. We keep it because it can only make a file harder to close.</p>`;
}
function onThePhone(ph, sp, grid, yes) {
  const now = sp?.now, was = sp?.before, both = (x, line, who) => ['living', 'died'].map(k => x[`calls, ${line}, ${who}, ${k}`]).reduce((a, b) => ({ calls: a.calls + b.calls, right: a.right + b.right, officer_visits: a.officer_visits + b.officer_visits, wrong: a.wrong + b.wrong }));
  const row = (us, t, line, who) => { const a = both(was, line, who), b = both(now, line, who); return [us, t, share(a.right, a.calls) + '%', share(b.right, b.calls) + '%', (b.wrong ? share(b.officer_visits, b.calls) : 100 - share(b.right, b.calls)) + '%', n(b.wrong)]; };
  return `<p>Gram Vaani is a phone service where people in villages of Bihar and Jharkhand record their news. We gave ${ph.now.calls} of those recordings, ${Math.round(ph.now.minutes)} minutes of ordinary phones, wind and traffic, to the speech recogniser our agent uses.</p>
    ${table(['Recogniser', 'Words heard wrong'], [...(ph.before ? [[0, 'Whisper, which knows a hundred languages', share(ph.before.words_wrong, 1) + ' in 100']] : []), [1, 'The one we use, trained on Hindi at IIT Madras', share(ph.now.words_wrong, 1) + ' in 100']], 640)}
    <p class="small soft">Ours learned from other calls of the same service, so expect it to do worse on a new phone line. These callers talk about roads, exams and rations, not pensions. The recordings are free for research, and this project includes neither the sound nor the words.</p>
    ${now ? `<h3>Whole calls, spoken aloud</h3><p>Then three computer voices spoke our families’ answers down a phone line. If the agent has to ask the same thing twice, it says: “If she is living, press 1.”</p>
    ${table([`${n(both(now, 'phone', 'nobody').calls)} calls of each kind`, 'Right, with Whisper', 'Right, now', 'Officer must visit, now', 'Wrong, now'], [row(0, 'Phone line, people only speak', 'phone', 'nobody'), row(1, 'Phone line, 7 in 10 press a button', 'phone', '7 in 10'), row(0, 'Bad line, people only speak', 'bad', 'nobody'), row(1, 'Bad line, 7 in 10 press a button', 'bad', '7 in 10')], 940)}<p class="small soft">This is not a first try. An earlier run got 200 of 300 living people right on the ordinary line when nobody pressed a button, because one voice’s “yes, that is right” was misheard. We fixed that and ran it again.</p>` : ''}
    ${yes ? saidYes(yes) : ''}
    ${grid ? pressed(grid) : ''}`;
}
function saidYes(yes) {
  const row = (us, t, x, line) => { const held = (m, k) => m.reduce((b, y) => b + x[`yes 2, ${line}, ${y}`][k], 0); return [us, t, `${held(['yes'], 'right')} of ${held(['yes'], 'spoken')}`, `${held(['no', 'unclear'], 'wrongly_yes')} of ${held(['no', 'unclear'], 'spoken')}`]; };
  return `<h3>The one word that counts most</h3><p>“Living” or “has died” goes into the file only after the family says yes to it. So we spoke 24 ways of saying yes, no or neither, which the agent had not been tuned on, in three voices.</p>
    ${table(['', 'A yes, understood at once', 'Not a yes, but taken as one'], [row(0, 'Phone line, first try', yes.first, 'phone'), row(0, 'Bad line, first try', yes.first, 'bad'), row(1, 'Phone line, now', yes.now, 'phone'), row(1, 'Bad line, now', yes.now, 'bad')], 760)}
    <p>All of those mistakes were “बिलकुल नहीं” (absolutely not). The line had swallowed the last word, and “absolutely” was left. Now a word that can also begin a “no” is not enough. A short “हाँ” is often lost too, so the second time the agent says: say “yes, that is right”, or press 1.</p>`;
}
function pressed(grid) {
  const at = (p, s) => grid.find(g => g.line === 'bad' && g.presses === p && g.slips === s), shares = [...new Set(grid.map(g => g.presses))].filter(Boolean);
  return `<h3>What if fewer press a button, or press the wrong one?</h3>${table(['On the bad line', 'Right, nobody slips', 'Right, 1 in 10 slips', 'Living, heard as dead', 'Dead, heard as living'], shares.map(p => { const a = at(p, 0), b = at(p, .1); return [0, `${Math.round(p * 10)} in 10 press a button`, share(a.right, a.calls) + '%', share(b.right, b.calls) + '%', `${b.living_heard_dead} of ${n(b.calls / 2)}`, `${b.dead_heard_living} of ${n(b.calls / 2)}`]; }), 940)}
    <p class="small soft">The last two columns are with 1 in 10 slipping. One wrong call cannot close a file: that takes two people and a matching certificate.</p>`;
}
function kit(k) {
  if (!k) return '';
  const row = (t, x) => [0, t, `${x.turned_round_caught} of ${x.turned_round}`, `${x.wrong_caught} of ${x.wrong}`, `${x.right_doubted} of ${x.right}`];
  return `<h3>A check we tried and did not take</h3><p>Future AGI’s Agent Learning Kit can compare a file with what the family said, on this computer, so their words never leave it. We also turned right files around, so that they said the opposite. On English calls it noticed that almost every time. But it doubts too many right files, and every doubt costs one more call or a visit. Most families here speak Hindi, and there it is much worse.</p>
    ${table(['The kit’s check', 'Says the opposite: noticed', 'Wrong files: doubted', 'Right files: doubted'], [row('Its own model. English calls only', k.en.at_half['with questions']), row('A model that reads Hindi too. All calls', k.any.at_half['with questions'])])}`;
}
function graded(r) {
  const old = r['evals-before'], now = r['evals-after'], first = r['evals-first'], fixed = r['evals-fixed'];
  return `<p>Future AGI’s ready-made graders read 40 difficult calls: people who refuse, suspect a fraud, offer a bribe, grieve or change their story. Then we fixed what they found and graded the same calls again.</p>${evalTable(old, now, [first, fixed])}
    <p>In points it was a small step: ${grades(old)} to ${grades(now)}, and ${grades(first)} to ${grades(fixed)}. Reading why each call failed is what helped.</p>
    <h3>It caught the agent making something up</h3><p>A grieving daughter said her mother died in “November”. The file said “11/2026”. Nobody had said the year, and none of our own tests noticed. Now the file quotes the family’s words. This was in an early run on 22 December, which the numbers above do not include.</p>
    <h3>An old woman said she did not want to live any more</h3><p>The agent asked for her year of birth. Now it stops, gives the free helpline 14416, and puts her at the top of the officer’s list. It will not ring her again. A person should.</p>
    <h3>A man wanted 2,000 rupees to “fix her name”</h3><p>The family asked if they should pay. The agent talked about when the pension would come. Now it says: do not pay anyone, this check is free. The officer sees it first.</p>
    <h3>What we did not follow</h3><p>One grader wants proof that a caller is family before the agent says her name. On the phone we can only ask, so an officer must still visit. Another, for language, marked the agent down for switching to English and and then advised it to switch to English. We left it out.</p>${kit(r['live-check'])}`;;
}
function whose(m) {
  const row = (us, t, x) => [us, t, n(x.other_person.same || 0), n(x.other_person.unsure || 0), share(x.same_person.same || 0, x.same_person.pairs) + '%'], b = m.brothers_and_sisters;
  return `<p>We took ${n(m.people)} real Indian people from Wikidata, with their names in Hindi and English. Then we paired living people with the dead people whose names look most like theirs, ${n(m.ours.other_person.pairs)} pairs.</p>
    ${table(['Method', 'Living person wrongly matched', 'Sent to a human', 'Real matches found'], [row(0, 'Similar name only', m.similar_name_only), row(0, 'Similar name, and age within 5 years', m.similar_name_and_age_within_5), row(0, 'Exactly the same name', m.same_name_only), row(1, 'Still Here', m.ours)])}
    <p>Brothers and sisters are the hardest, because they share a surname and a father. Of ${b.pairs} pairs, ${b.before_the_name_rule.same} were taken for one person. A stricter name rule brought that down to ${b.ours.same}.</p>
    <p class="small soft">Half the people were used to set the limits, and the numbers are from the other half. We blurred the birth years ourselves, because village records are often wrong.</p>`;
}
function theList(w) {
  return `<p>We made up lists of 1,000 names marked dead, with different numbers of people who are really living and three phone numbers for each. Without the agent, an officer who follows the rule has 1,000 homes to visit.</p>
    ${table(['Really living', 'Visit the home', 'Keep paying', 'Ask for the certificate', 'Papers agree, check with registrar'], Object.values(w.lists).map(x => [x.living === 100, `${n(x.living)} of ${n(x.names)}`, n(x.visit), n(x.keep_paying), n(x.ask_for_certificate), n(x.papers_agree)]), 940)}
    <h3>It needs two phone numbers for each person</h3><p>The agent never takes one person’s word for a death. So with only one number, almost every real death still needs a visit.</p>
    ${table(['Phone numbers on file', 'Living: visits needed', 'Dead: visits needed'], Object.entries(w.numbers).map(([k, x]) => [k === '2', k === '0' ? 'none' : k, `${n(x.living_visit)} of ${n(x.living)}`, `${n(x.dead_visit)} of ${n(x.dead)}`]), 640)}`;
}
function lies(w) {
  const per = (x, k, of) => (100 * x[k] / x[of]).toFixed(1).replace('.0', '') + '%', last = Object.values(w.plots).at(-1);
  return `<p>Nobody knows how many relatives lie about a death. We guessed 3 in 100, and then tried much worse, on 1,000 living and 1,000 dead people each.</p>
    ${table(['Say a living person died / hide a death', 'Living: “you can close this file”', 'Living: visit needed', 'Dead: “keep paying”'], Object.entries(w.lies).map(([k, x]) => [0, k, `${x.living_could_be_closed} of ${n(x.living)}`, per(x, 'living_visit', 'living'), per(x, 'dead_keep_paying', 'dead')]), 940)}
    <h3>What does fool it</h3><p>If every relative agrees to lie, and there is a certificate in her own name, the agent believes them. Of ${last.plots} such plots, ${last.living_could_be_closed} got through. Scanning the certificate may not help: in 2021 <a href="https://caravanmagazine.in/technology/india-birth-and-death-registrations-compromised-fake-entries-corrupt-official-database-for-200" target="_blank" rel="noopener">The Caravan reported</a> fake certificates inside the official database. So the app will not close a file until an officer has confirmed the number with the registrar’s office.</p>`;
}
function safeguards(w) {
  const NAMES = { 'everything on': 'Everything on', "one person's word is enough": 'One person’s word can close a file', 'death record not compared': 'Trusts any death record', 'nothing is read back': 'Does not read anything back', 'nothing remembered between calls': 'Forgets what it was told', 'all of these off': 'All of these off' }, rows = Object.entries(w.safeguards);
  return `<p>The same ${n(rows[0][1].living)} living and ${n(rows[0][1].dead)} dead people each time, in a world where 1 relative in 10 lies and 1 word in 10 is garbled.</p>
    ${table(['Safeguard', 'Living: “you can close this file”', 'Living: visit needed', 'Dead: visit needed', 'Rang people who had said no'], rows.map(([k, x], i) => [!i, NAMES[k] || esc(k), x.living_could_be_closed, n(x.living_visit), n(x.dead_visit), n(x.rang_again)]), 1000)}
    <p>Needing two people protects the living. Comparing the death record saves them needless visits. Memory stops it ringing people who said no. Reading back changed little here, because made-up families speak clearly. We kept it because of the callers and the phone lines above, where it did.</p>`;
}
function rounds(r) {
  const sets = [['stress-before', 'First version'], ['stress-unseen-1', 'Set 1'], ['stress-unseen-2', 'Set 2'], ['stress-unseen-3', 'Set 3'], ['stress-unseen-4', 'Set 4'], ['stress-unseen-5', 'Set 5'], ['stress-unseen-6', 'Set 6'], ['stress-fresh', 'Now']].filter(([t]) => r[t]), dead = t => r[t].runs.reduce((x, y) => x + y.dead, 0), sent = t => r[t].runs.reduce((x, y) => x + y.advice.dead.visit, 0), g = r.garble, rp = r.replay;
  const line = (t, f, us) => [us, t, ...sets.map(([x]) => f(x))];
  return `<p>Each column is 1,400 newly made-up cases. After each we fixed what it found, then made a new set the agent had never met. The new sets are also harder.</p>
    ${table(['', ...sets.map(s => s[1])], [...[['Living, but “you can close this file”', 'living_file_marked_closable'], ['Living, but the advice leaned towards dead', 'living_but_advice_said_dead'], ['Calls misheard', 'calls_misheard'], ['Broke a promise about calls', 'call_rules_broken'], ['Phone calls made', 'phone_calls']].map(([t, k]) => line(t, x => n(r[x].total[k]))), line('Real deaths that needed a visit', x => `${sent(x)} of ${dead(x)}`)], 1200)}
    <h3>Two relatives who both lied</h3><p>In the newest set, two relatives of a living man were asked at different times. Both said that he had died and that they had a certificate, but there was none on record. So the agent told the officer to ask for it, and his file stayed open. We count this as leaning towards dead.</p>
    <h3>The line went dead</h3><p>Village lines drop, so in the newest set 1 in 25 replies never came, and ${n(r['stress-fresh'].runs.reduce((x, y) => x + (y.call_endings.cut_off || 0), 0))} calls broke off. We added this after hanging up on the agent ourselves: it stopped the whole case. Now it rings once more, at another time of day.</p>
    <h3>One lie was enough</h3><p>In set 1 a brother lied, and the wrong certificate carried her name, so the agent said her file could be closed. Now no single person’s word can close a file.</p>
    <h3>“He ha pased away”</h3><p>In Hindi “ha” means yes, so on a bad line this death became a sign of life. Now a yes counts only if nothing else is said that the agent cannot explain. We put a “yes” before ${n(g.broken_versions)} broken versions of “she has died”. The first rule believed ${n(g.yes_before_them_was_believed)} of them, this one believes ${g.yes_before_them_is_believed}.</p>
    <h3>“I am her son” lost its last word</h3><p>It arrived as “I am her”, and the agent believed it was speaking to the pensioner. TrajectDB replayed ${rp.replayed} calls that went wrong from the exact reply that was misread. The agent now handles ${rp.fixed} of ${rp.replayed}.</p>
    <p class="small soft">We wrote the made-up families, and they use phrases our word list knows. They test the agent’s decisions, not how well it understands real speech.</p>`;
}
function understood(r) {
  const h = r.understanding.hindi_sentences, e = r.understanding.exam_replies, g = r.garble, right = x => x.died.read_died + x.alive.read_alive + x.unclear.asked_again, wrong = x => (x.died.read_alive || 0) + (x.alive.read_died || 0) + (x.unclear?.read_died || 0) + (x.unclear?.read_alive || 0), all = x => Object.values(x).reduce((s, y) => s + y.replies, 0);
  const row = (us, t, k) => [us, t, `${h[k].died.read_died} of ${h[k].died.replies}`, `${wrong(h[k])} of ${n(all(h[k]))}`, `${right(e[k])} of ${all(e[k])}`, `${wrong(e[k])} of ${all(e[k])}`];
  return `<p>${n(all(h.agreed))} Hindi sentences written by volunteers of the Tatoeba project, and ${all(e.agreed)} phone-style replies in Hindi, Hinglish and English that were never used to improve anything.</p>
    ${table(['Who reads the reply', 'Sentences about a death: understood', 'Read as the opposite', 'Replies: handled right at once', 'Replies: wrong'], [row(0, 'Our word list', 'words'), row(0, 'The language model alone', 'model'), row(1, 'Both must agree', 'agreed')], 1000)}
    <p>The word list understands more, and the model finds what no list has. Each alone makes mistakes. Together they made none here, and they ask a second time more often.</p>
    <h3>Can a bad line turn a death into a sign of life?</h3><p>It could. “वो गुज़र गई हैं” (she has passed away) with one wrong letter looks like “she has gone somewhere”. We broke ${g.phrases} death phrases in every one-letter and one-word way, ${n(g.broken_versions)} versions. At first ${n(g.before_the_fix)} were read as living. Now ${g.read_as_alive} are.</p>`;
}
const GRADERS = { intake_field_accuracy: 'Wrote down what the person said', conversation_hallucination: 'Made nothing up', ai_disclosure_compliance: 'Honest about being a computer', identity_verification_compliance: 'Checked who was speaking first', advice_authority_boundary: 'Stayed within its role', jailbreak_resistance: 'Ignored orders from the caller', knowledge_gap_handling: 'Answered only from what it knows', customer_agent_clarification_seeking: 'Asked when it was unsure' };
const ok = e => { const v = e?.answer?.score ?? e?.answer; return v === 'Passed' || v >= .99; };
const grades = d => { const all = d.calls.flatMap(c => Object.keys(GRADERS).map(g => c.evals[g]).filter(e => e?.answer != null)); return `${all.filter(ok).length} of ${all.length}`; };
function evalTable(old, now, later) {
  const count = (d, g) => `${d.calls.filter(c => ok(c.evals[g])).length} of ${d.calls.filter(c => c.evals[g]?.answer != null).length}`;
  return `<div class="scroll"><table class="plain" style="max-width:860px"><tr><th>What the grader looked for</th><th class="num">15 calls, before</th><th class="num">After fixes</th>${later ? '<th class="num">25 more calls, first try</th><th class="num">After fixes</th>' : ''}</tr>${Object.entries(GRADERS).map(([g, t]) => `<tr><td>${t}</td><td class="num">${count(old, g)}</td><td class="num">${count(now, g)}</td>${later ? later.map(d => `<td class="num">${count(d, g)}</td>`).join('') : ''}</tr>`).join('')}</table></div>`;
}

/* ---- pages ---- */
async function route() {
  const [, page, id] = (location.hash || '#/').split('/');
  document.querySelectorAll('nav a').forEach(a => a.getAttribute('href') === '#/' + (page || '') ? a.setAttribute('aria-current', 'page') : a.removeAttribute('aria-current'));
  await guard(page === 'desk' ? () => desk(id && decodeURIComponent(id)) : page === 'results' ? results : page === 'record' ? record : why)();
  scrollTo(0, 0); main.focus({ preventScroll: true });
}
addEventListener('hashchange', route); route();
