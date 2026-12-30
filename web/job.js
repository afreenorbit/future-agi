'use strict';
/* A job for the agent: the officer writes it in their own words, sees who is meant, and presses Start. Omega does the rest. */
const JOB = { timer: 0, was: '', words: '', only: null };
const JOB_CHIP = p => p.status === 'ready' ? `<span class="chip ${p.advice}">${CHIP[p.advice]}</span>` : { decided: '<span class="chip keep">Decided</span>', visit: '<span class="chip visit">Visit sent</span>', new: '<span class="chip">Not started</span>', open: '<span class="chip call">Next to phone</span>', waiting: '<span class="chip">Call later</span>' }[p.status];
const ASK = ['Check everyone on this list', 'Check the women in Khedi and Bhojpura', 'The three who have gone longest without money', 'Everyone except Ramesh Singh', 'Only check the records of the people over 80, do not phone anyone'];

function jobForm(note) {
  return `<h2>What should the agent do?</h2><p class="lead">Say it in your own words. You will see who is meant before anything starts.</p>${note ? `<p class="until" style="margin-top:16px">${esc(note)}</p>` : ''}
  <form class="job-form"><label>The job<textarea name="words" rows="2" maxlength="600" required placeholder="${ASK[0]}">${esc(JOB.words)}</textarea></label>
  ${JOB.only ? `<p class="small soft">Only the ${JOB.only.length} people you just added. <button type="button" class="link" id="all-people">Use the whole list</button></p>` : ''}
  <div class="ideas">${ASK.slice(1).map(t => `<button type="button" class="idea">${t}</button>`).join('')}</div><div><button>Give the agent this job</button></div></form>`;
}
function jobPeople(j) {
  return `<ul class="job-people">${j.people.map(p => `<li class="${j.on_the_phone?.case === p.id ? 'busy' : ''}"><a href="#/desk/${encodeURIComponent(p.id)}">${esc(p.name)}</a><span class="small soft">${esc(p.village || '')}</span>${j.on_the_phone?.case === p.id ? '<span class="chip call">On the phone</span>' : j.status === 'ready' ? '' : JOB_CHIP(p)}</li>`).join('')}</ul>`;
}
/* What we were not sure about. The officer answers by ticking below. */
function jobDoubts(j) {
  const doubts = [...j.doubts, ...(j.unused.length ? [`I did not use ${j.unused.length === 1 ? 'this word' : 'these words'}: ${j.unused.join(', ')}. Please check the names below.`] : [])];
  return doubts.length ? `<div class="until doubts">${doubts.map(x => `<p>${esc(x)}</p>`).join('')}</div>` : '';
}
/* Before the start the officer can take people off, add others, and choose whether to phone. */
function jobTicks(j) {
  const on = new Set(j.people.map(p => p.id)), more = state.cases.filter(c => !on.has(c.id) && !['decided', 'visit'].includes(c.status));
  return `<label class="tick phone-too"><input type="checkbox" id="phone-too" ${j.calls ? 'checked' : ''}><span>Phone the families too</span></label><h3>Not quite right? Take somebody off, or add somebody.</h3><ul class="job-people ticks">${j.people.map(p => `<li><label class="tick"><input type="checkbox" checked data-person="${esc(p.id)}"><span><b>${esc(p.name)}</b> <span class="small soft">${esc(p.id)}, ${esc(p.village || '')}</span></span></label></li>`).join('')}</ul>
    ${more.length ? `<label class="add">Add a person<select id="add-person"><option value="">Choose…</option>${more.map(c => `<option value="${esc(c.id)}">${esc(c.name)}, ${esc(c.id)}, ${esc(c.village || '')}</option>`).join('')}</select></label>` : ''}`;
}
function jobNow(j) {
  const t = j.on_the_phone;
  if (t) return `<div class="job-talk"><h3>${t.ringing ? 'Ringing' : 'On the phone with'} ${esc(t.who)}, about ${esc(t.name)}</h3><p class="small soft">${t.practice ? 'Practice. The computer plays the family.' : 'The family is on the phone page.'} ${t.lines} line${t.lines === 1 ? '' : 's'} so far, each one saved.</p><div class="lines">${t.last.map(x => `<p class="t ${x.who === 'family' ? 'family' : ''}">${esc(x.text) || '…'}${x.english ? `<small lang="en">${esc(x.english)}</small>` : ''}</p>`).join('')}</div></div>`;
  if (j.needs_phone) return '<p class="until">These are real people, so a real phone has to ring. <a href="/phone" target="_blank">Open the phone page</a> on a second screen and the agent goes on by itself.</p>';
  return `<p class="soft">${j.checking ? '' : 'Working through the list…'}</p>`;
}
const moments = j => j.moments.length ? `<h3>What happened</h3><ul class="history">${j.moments.map(m => `<li><span class="soft">${new Date(m.at).toLocaleTimeString('en-GB')}</span><span>${esc(m.text)}</span></li>`).join('')}</ul>` : '';
function jobHtml(d) {
  const j = d.job;
  if (!j) return jobForm() + (d.works ? '' : jobOff(d));
  if (j.status === 'reading') return `<h2>Reading your words…</h2><p class="lead">“${esc(j.words)}”</p>${d.works ? '' : jobOff(d)}`;
  if (j.status === 'unclear') { JOB.words = JOB.words || j.words; return jobForm(j.problem); }
  const bar = `<div class="job-bar" role="progressbar" aria-valuemin="0" aria-valuemax="${j.people.length}" aria-valuenow="${j.done}"><i style="width:${100 * j.done / Math.max(1, j.people.length)}%"></i></div>`;
  if (j.status === 'ready') return `<h2>Is this what you mean?</h2><p class="lead">${esc(j.sentence)}</p><p class="soft">You wrote: “${esc(j.words)}”</p>${jobDoubts(j)}
    <div class="row" style="margin-top:22px"><button data-job="start" ${j.people.length ? '' : 'disabled'}>Start with ${j.people.length === 1 ? 'this person' : `these ${j.people.length} people`}</button><button class="plain" data-job="again">Change the words</button></div>${jobTicks(j)}`;
  if (j.status === 'done') return `<h2>${j.calls ? `Done. ${j.people.length} case file${j.people.length === 1 ? ' is' : 's are'} ready for you.` : `Done. The records of ${j.people.length === 1 ? 'one person are' : `${j.people.length} people are`} checked.`}</h2><p class="lead">${j.calls ? '' : 'Nobody was phoned, as you asked. '}The agent only gives advice. You decide about every pension.</p><div class="row" style="margin-top:20px"><a class="button" href="/api/job/${j.id}/report" target="_blank">Open the report</a><button class="plain" data-job="new">Give a new job</button></div>${jobPeople(j)}${moments(j)}`;
  return `<h2>${j.status === 'paused' ? 'Paused. ' : ''}${j.done} of ${j.people.length} files are ready</h2><p class="soft">“${esc(j.words)}”</p>${bar}<div class="row"><button class="plain" data-job="${j.status === 'paused' ? 'start' : 'pause'}">${j.status === 'paused' ? 'Go on' : 'Pause'}</button>${j.status === 'paused' ? '<button class="plain" data-job="put_away">Put this job away</button>' : ''}</div>
    ${j.status === 'paused' ? '' : jobNow(j)}${j.checking ? `<p class="soft" style="margin-top:12px">A second agent is reading the finished call about ${esc(j.checking)} once more.</p>` : ''}${moments(j)}${jobPeople(j)}${d.works ? '' : jobOff(d)}`;
}
const jobOff = d => d.process ? '<p class="soft" style="margin-top:20px">Omega, which runs the job, is starting. This takes a few seconds.</p>' : '<p class="until" style="margin-top:20px">Omega is not running, and it does the work of a job. It needs Node 22.18 or newer: run <b>python get_ready.py --omega</b> once and start again. Each person on the left can still be checked by hand.</p>';

function drawJob(d) {
  const box = $('#job'), strip = $('#job-strip'), j = d.job;
  if (strip) { const on = j && ['running', 'paused'].includes(j.status); strip.hidden = !on; strip.className = ''; if (on) strip.innerHTML = `<a href="#/desk">${j.status === 'paused' ? 'The job is paused' : 'The agent is at work'}: ${j.done} of ${j.people.length} ready</a>${j.on_the_phone ? `<span class="soft">On the phone about ${esc(j.on_the_phone.name)}</span>` : ''}`; }
  if (!box) return;
  const html = jobHtml(d); if (html === JOB.was && box.innerHTML) return;                    // nothing new: leave the page alone, somebody may be typing
  if ($('.job-form', box) && html.includes('job-form') && document.activeElement?.name === 'words') return;
  JOB.was = html; box.innerHTML = html;
  const form = $('.job-form', box);
  if (form) {
    form.words.oninput = () => { JOB.words = form.words.value; };
    form.words.onkeydown = e => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); form.requestSubmit(); } };
    box.querySelectorAll('.idea').forEach(b => b.onclick = () => { form.words.value = JOB.words = b.textContent; form.words.focus(); });
    const all = $('#all-people', box); if (all) all.onclick = () => { JOB.only = null; JOB.was = ''; drawJob(d); };
    form.onsubmit = guard(async e => { e.preventDefault(); JOB.was = ''; const r = await api('/api/job', { words: form.words.value, only: JOB.only }); document.activeElement?.blur(); JOB.words = ''; drawJob(r); });
  }
  const put = guard(async (people, calls = j.calls) => { JOB.was = ''; drawJob(await api(`/api/job/${j.id}/people`, { cases: people, calls })); });
  const phoneToo = $('#phone-too', box); if (phoneToo) phoneToo.onchange = () => put(j.people.map(p => p.id), phoneToo.checked);
  box.querySelectorAll('[data-person]').forEach(t => t.onchange = () => put(j.people.map(p => p.id).filter(id => id !== t.dataset.person)));
  const add = $('#add-person', box); if (add) add.onchange = () => add.value && put([...j.people.map(p => p.id), add.value]);
  box.querySelectorAll('[data-job]').forEach(b => b.onclick = guard(async () => {
    const what = b.dataset.job; b.disabled = true; JOB.was = '';
    if (what === 'again' || what === 'new') { if (what === 'again') { JOB.words = j.words; await api(`/api/job/${j.id}/put_away`, {}); } JOB.fresh = what === 'new' ? j.id : 0; drawJob({ ...d, job: null }); } else drawJob(await api(`/api/job/${j.id}/${what}`, {}));
  }));
}
/* The page asks once a second. When the program was stopped it says so, and goes on by itself when it is back. */
async function followJob(open = JOB.open) {
  JOB.open = open;
  clearTimeout(JOB.timer);
  if (!location.hash.startsWith('#/desk')) return;
  if (!document.hidden && !phone.open) try {
    const d = await api('/api/job');
    if (JOB.away) { JOB.away = false; JOB.was = ''; toast('It is back, and goes on.'); }
    if (d.job && d.job.id === JOB.fresh && d.job.status === 'done') d.job = null;
    drawJob(d);
    const mark = JSON.stringify([d.job?.people, d.job?.on_the_phone?.case]); if (JOB.mark !== undefined && JOB.mark !== mark) { await drawQueue(); if (open && !['INPUT', 'TEXTAREA'].includes(document.activeElement?.tagName) && !$('form.decide')) show(await api('/api/cases/' + encodeURIComponent(open))); }
    JOB.mark = mark;
  } catch (e) { if (!(e instanceof TypeError)) throw e; JOB.away = true; const b = $('#job-strip'); if (b) { b.hidden = false; b.className = 'away'; b.innerHTML = '<b>The program has stopped.</b> <span>Start it again and the agent goes on where it was.</span>'; } }
  JOB.timer = setTimeout(followJob, 1000);
}
/* An office's own list. Only for made-up people may the computer play the families, so it asks. */
async function bringList(file) {
  const text = await file.text(), box = $('#job') || $('#file-view');
  JOB.was = ''; clearTimeout(JOB.timer);
  box.innerHTML = `<h2>Are the people on this list real?</h2><p class="lead">${esc(file.name)}</p><div class="row" style="margin-top:20px"><button data-real="0">Real people</button><button class="plain" data-real="1">Made up, for practice</button></div><p class="soft" style="margin-top:14px">For made-up people the computer can play the families. For real people it never does.</p>`;
  box.querySelectorAll('[data-real]').forEach(b => b.onclick = guard(async () => {
    try { const r = await api(`/api/import?practice=${b.dataset.real === '1'}`, text); toast(`${r.added} added${r.already_here ? `, ${r.already_here} already here` : ''}.`); if (r.cases.length) { JOB.only = r.cases; JOB.words = 'Check everyone on this list'; } JOB.fresh = -1; }
    finally { location.hash === '#/desk' ? desk() : location.hash = '#/desk'; }
  }));
}
