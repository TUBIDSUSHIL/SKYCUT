/* StyleCut web app: one page, five steps, the user approves each step. No build step. */
const $ = (s, r = document) => r.querySelector(s);
const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const clone = o => JSON.parse(JSON.stringify(o));
const fmt = t => `${Math.floor(t / 60)}:${(t % 60).toFixed(1).padStart(4, '0')}`;
let ME = null, PROJECT = null, TEMPLATES = {}, JOBS = {}, S = null, PL = null, STILLS = [];

const STEPS = [
  ['refs', 'References', 'Videos or a channel'],
  ['style', 'Style profile', 'Review and approve'],
  ['inputs', 'Footage & script', 'Raw video, audio, script'],
  ['plan', 'Brief & plan', 'Review every edit'],
  ['render', 'Render', 'Export the video'],
];

// ------------------------------------------------------------------ plumbing
async function api(method, url, body, isForm) {
  const opt = { method, headers: {} };
  if (body !== undefined) {
    if (isForm) opt.body = body; else { opt.body = JSON.stringify(body); opt.headers['Content-Type'] = 'application/json'; }
  }
  const r = await fetch(url, opt);
  if (r.status === 401 && !url.includes('/auth/')) { ME = null; if (!url.endsWith('/api/me')) authView(); throw new Error('Sign in first'); }
  const data = r.headers.get('content-type')?.includes('json') ? await r.json() : await r.text();
  if (!r.ok) { const m = data?.detail ? (typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail)) : r.statusText; toast(m); throw new Error(m); }
  return data;
}
function toast(m) { const t = $('#toast'); t.textContent = m; t.classList.remove('hidden'); clearTimeout(t._h); t._h = setTimeout(() => t.classList.add('hidden'), 3800); }
function modal(html) { $('#modal-content').innerHTML = html; $('#modal').classList.remove('hidden'); }
function closeModal() { $('#modal').classList.add('hidden'); }
function go(path) { history.pushState({}, '', path); route(); }
window.onpopstate = route;
document.addEventListener('click', e => { const a = e.target.closest('a[data-link]'); if (a) { e.preventDefault(); go(a.getAttribute('href')); } });
const fileUrl = p => `/api/projects/${PROJECT.id}/files/${p}`;

// ------------------------------------------------------------------ jobs
function track(id, label) { if (!id) return; JOBS[id] = { id, label, progress: 0, status: 'queued', stage: '' }; drawJobs(); }
function drawJobs() {
  $('#jobs').innerHTML = Object.values(JOBS).map(j => `<div class="jobchip">${esc(j.label)}${j.stage ? ' · ' + esc(j.stage) : ''}
    <div class="progress"><div style="width:${Math.round(j.progress * 100)}%"></div></div></div>`).join('');
}
setInterval(async () => {
  for (const id of Object.keys(JOBS)) {
    try {
      const j = await api('GET', `/api/jobs/${id}`);
      Object.assign(JOBS[id], j);
      if (j.status === 'done' || j.status === 'error') {
        const label = JOBS[id].label; delete JOBS[id];
        toast(j.status === 'done' ? `${label}: done` : `${label} failed: ${j.error}`);
        if (j.kind === 'preview' && j.status === 'done') STILLS = j.result.stills;
        if (PROJECT && j.project_id === PROJECT.id) await loadProject(PROJECT.id, true);
      }
    } catch (e) { delete JOBS[id]; }
  }
  drawJobs();
}, 1500);
const LABELS = { ingest_reference: 'Reference', resolve_channel: 'Channel', analyze: 'Style analysis', transcribe: 'Transcript', plan: 'Edit plan', preview: 'Preview', render: 'Render' };

// ------------------------------------------------------------------ routing
async function route() {
  if (!ME) { try { ME = await api('GET', '/api/me'); } catch (e) { return authView(); } }
  $('#who').innerHTML = `${esc(ME.email)} <button class="btn small ghost" onclick="logout()">Sign out</button>`;
  if (!Object.keys(TEMPLATES).length) TEMPLATES = await api('GET', '/api/templates');
  const m = location.pathname.match(/^\/app\/p\/([^/]+)(?:\/([a-z]+))?/);
  if (m) return projectView(m[1], m[2] || 'refs');
  PROJECT = null; $('#crumb').textContent = ''; projectsView();
}
async function logout() { await api('POST', '/api/auth/logout'); ME = null; go('/app'); }

// ------------------------------------------------------------------ auth
function authView(mode = 'login') {
  $('#who').innerHTML = ''; $('#crumb').textContent = '';
  $('#view').innerHTML = `<div class="auth card col">
    <h1>${mode === 'login' ? 'Sign in' : 'Create your account'}</h1>
    <p class="sub">Edit raw footage in the style of any reference, with your approval at every step.</p>
    <label class="f">Email<input type="email" id="em" autocomplete="email"></label>
    <label class="f">Password<input type="password" id="pw" autocomplete="${mode === 'login' ? 'current-password' : 'new-password'}"></label>
    <button class="btn primary" id="go">${mode === 'login' ? 'Sign in' : 'Create account'}</button>
    <button class="btn ghost" onclick="authView('${mode === 'login' ? 'register' : 'login'}')">${mode === 'login' ? 'New here? Create an account' : 'Have an account? Sign in'}</button></div>`;
  $('#go').onclick = async () => {
    ME = await api('POST', `/api/auth/${mode === 'login' ? 'login' : 'register'}`, { email: $('#em').value, password: $('#pw').value });
    route();
  };
}

// ------------------------------------------------------------------ projects
async function projectsView() {
  const ps = await api('GET', '/api/projects');
  $('#view').innerHTML = `<div class="row" style="justify-content:space-between;margin-bottom:18px"><div><h1>Projects</h1>
    <p class="sub" style="margin:0">One project = one style + one video to edit.</p></div></div>
    <div class="card col" style="margin-bottom:22px"><h3>New project</h3><div class="grid g2">
      <label class="f">Name<input type="text" id="pn" placeholder="Chris: S&P 500 long-form"></label>
      <label class="f">Audience (shapes pacing and text size)<input type="text" id="pa" placeholder="US investors 50+, prefer minimal captions"></label></div>
      <div><button class="btn primary" id="pc">Create project</button></div></div>
    <div class="projects">${ps.map(p => `<a class="card pcard" data-link href="/app/p/${p.id}">
      <h3>${esc(p.name)}</h3><div class="row small muted">${new Date(p.created).toLocaleDateString()}
      ${p.style_approved ? '<span class="pill ok">Style approved</span>' : ''}${p.plan_approved ? '<span class="pill ok">Plan approved</span>' : ''}</div></a>`).join('') || '<p class="muted">No projects yet.</p>'}</div>`;
  $('#pc').onclick = async () => { const p = await api('POST', '/api/projects', { name: $('#pn').value, audience: $('#pa').value }); go(`/app/p/${p.id}/refs`); };
}

async function loadProject(id, redraw) {
  PROJECT = await api('GET', `/api/projects/${id}`);
  (PROJECT.jobs || []).filter(j => ['queued', 'running'].includes(j.status) && !JOBS[j.id]).forEach(j => track(j.id, LABELS[j.kind] || j.kind));
  if (redraw) { const m = location.pathname.match(/\/app\/p\/[^/]+\/([a-z]+)/); drawStep(m ? m[1] : 'refs', true); }
}

async function projectView(id, step) {
  await loadProject(id);
  $('#crumb').innerHTML = `<a data-link href="/app">Projects</a> / ${esc(PROJECT.name)}`;
  S = null; PL = null;
  drawStep(step);
}

function stepDone(k) {
  const p = PROJECT;
  return { refs: p.references.some(r => ['ready', 'analysed'].includes(r.status)), style: p.style_approved,
           inputs: p.transcribed, plan: p.plan_approved, render: p.renders.some(r => r.status === 'done') }[k];
}

function drawStep(step, fromJob) {
  const editing = fromJob && ((step === 'style' && S && S._dirty) || (step === 'plan' && PL && PL._dirty));
  if (editing) return;  // don't wipe unsaved edits when a job finishes
  if (fromJob) { if (!(S && S._dirty)) S = null; if (!(PL && PL._dirty)) PL = null; }
  $('#view').innerHTML = `<div class="layout"><nav class="steps">${STEPS.map(([k, t, d], i) =>
    `<a data-link href="/app/p/${PROJECT.id}/${k}" class="step ${k === step ? 'on' : ''} ${stepDone(k) ? 'done' : ''}">
     <span class="n">${stepDone(k) ? '✓' : i + 1}</span><span><div class="t">${t}</div><div class="d">${d}</div></span></a>`).join('')}</nav>
    <section id="pane"></section></div>`;
  ({ refs: refsView, style: styleView, inputs: inputsView, plan: planView, render: renderView })[step]();
}

// ------------------------------------------------------------------ step 1: references
function refsView() {
  const p = PROJECT;
  $('#pane').innerHTML = `<h2>1. References</h2><p class="sub">Paste YouTube video links, or a channel (@handle or URL) to use its latest uploads. Or upload files.</p>
  <div class="card col"><label class="f">Links or channels, one per line<textarea id="urls" placeholder="https://youtu.be/...\n@channelhandle"></textarea></label>
    <div class="row"><label class="f" style="flex-direction:row;align-items:center;gap:8px">Videos per channel
      <select id="lim">${[1, 2, 3, 4, 5].map(n => `<option ${n === 3 ? 'selected' : ''}>${n}</option>`).join('')}</select></label>
      <button class="btn primary" id="add">Add references</button>
      <label class="btn">Upload a file<input type="file" accept="video/*" id="up" hidden></label></div>
    <div class="note">Use references you have the right to study. Videos are downloaded at 720p or lower, only to sample frames and captions.</div></div>
  <h3 style="margin:24px 0 10px">Your references</h3>
  <div class="refs">${p.references.map(r => `<div class="card ref"><div class="col" style="gap:8px">
      <div class="row"><b>${esc(r.title || r.source)}</b>${pill(r.status)}${r.analysed ? '<span class="pill ok">analysed</span>' : ''}</div>
      <div class="small muted">${esc(r.source)}</div>${r.error ? `<div class="flag">${esc(r.error)}</div>` : ''}
      <div class="sheets">${r.sheets.map(s => `<img src="/api/references/${r.id}/sheet/${s.n}" onclick="modal('<img src=&quot;/api/references/${r.id}/sheet/${s.n}&quot;>')" title="${s.times.map(fmt).join(', ')}">`).join('')}</div></div>
    <div class="col" style="align-items:flex-end"><label class="small"><input type="checkbox" ${r.include ? 'checked' : ''} onchange="refPatch('${r.id}',{include:this.checked})"> Use in profile</label>
      <button class="btn small ghost" onclick="refDelete('${r.id}')">Remove</button></div></div>`).join('') || '<p class="muted">None yet.</p>'}</div>
  <div class="row" style="margin-top:22px"><button class="btn accent" id="an" ${stepDone('refs') ? '' : 'disabled'}>Analyse references → style profile</button>
    <label class="small"><input type="checkbox" id="refresh"> Re-analyse already analysed videos</label></div>`;
  $('#add').onclick = async () => {
    const urls = $('#urls').value.split('\n').map(s => s.trim()).filter(Boolean);
    if (!urls.length) return toast('Paste at least one link');
    const r = await api('POST', `/api/projects/${p.id}/references`, { urls, limit: +$('#lim').value });
    r.jobs.forEach(j => track(j, 'Reference')); PROJECT = r.project; refsView();
  };
  $('#up').onchange = async e => {
    const fd = new FormData(); fd.append('file', e.target.files[0]);
    const r = await api('POST', `/api/projects/${p.id}/references/upload`, fd, true); r.jobs.forEach(j => track(j, 'Reference')); PROJECT = r.project; refsView();
  };
  $('#an').onclick = async () => { const r = await api('POST', `/api/projects/${p.id}/analyze`, { refresh: $('#refresh').checked }); track(r.job, 'Style analysis'); toast('Analysing. You can watch progress at the top.'); };
}
const pill = s => `<span class="pill ${s === 'ready' || s === 'analysed' || s === 'done' ? 'ok' : s === 'error' ? 'err' : 'run'}">${esc(s)}</span>`;
async function refPatch(id, body) { PROJECT = await api('PATCH', `/api/references/${id}`, body); }
async function refDelete(id) { PROJECT = await api('DELETE', `/api/references/${id}`); refsView(); }

// ------------------------------------------------------------------ step 2: style profile
function styleView() {
  const p = PROJECT;
  if (!p.style_profile) { $('#pane').innerHTML = `<h2>2. Style profile</h2><div class="card"><p>No profile yet. Add references and run the analysis in step 1.</p></div>`; return; }
  if (!S || S._pid !== p.id) { S = clone(p.style_profile); S._pid = p.id; }
  const refName = id => (p.references.find(r => r.id === id) || {}).title || id;
  const refLink = m => { const r = p.references.find(x => x.id === m.reference_id); if (!r) return fmt(m.t);
    return r.kind === 'youtube' ? `<a target="_blank" href="${esc(r.source)}${r.source.includes('?') ? '&' : '?'}t=${Math.floor(m.t)}">${esc(refName(m.reference_id))} @ ${fmt(m.t)}</a>` : `${esc(refName(m.reference_id))} @ ${fmt(m.t)}`; };
  $('#pane').innerHTML = `<div class="row" style="justify-content:space-between"><div><h2>2. Style profile</h2>
    <p class="sub">What the references look like. Change anything, then approve. ${p.style_approved ? '<span class="pill ok">Approved</span>' : '<span class="pill run">Waiting for approval</span>'}</p></div>
    <div class="row"><button class="btn" onclick="saveStyle()">Save</button><button class="btn accent" onclick="approveStyle()">Save & approve</button></div></div>
  <div class="col">
    <div class="card col"><label class="f">Name<input type="text" data-p="name" value="${esc(S.name)}"></label>
      <label class="f">Summary<textarea data-p="summary">${esc(S.summary)}</textarea></label>
      <div class="grid g2"><label class="f">Graphic about every (s)<input type="number" step="1" data-p="pacing_graphic_every_s" value="${S.pacing_graphic_every_s}"></label>
      <label class="f">Minimum hold per graphic (s)<input type="number" step="0.5" data-p="min_hold_s" value="${S.min_hold_s}"></label></div></div>
    <div class="card"><h3>Colours & type</h3><div class="grid g3">${fields(S.tokens, 'tokens')}</div></div>
    <div class="grid g2"><div class="card"><h3>Talking head & zooms</h3><div class="col">${fields(S.talking_head, 'talking_head')}</div></div>
      <div class="card"><h3>Captions</h3><div class="col">${fields(S.captions, 'captions')}</div></div></div>
    <div class="grid g2"><div class="card"><h3>Colour grade</h3><div class="col">${fields(S.grade, 'grade')}</div></div>
      <div class="card"><h3>Audio clean-up</h3><div class="col">${fields(S.audio, 'audio')}</div></div></div>
    <div class="card col"><div class="row" style="justify-content:space-between"><h3>Graphic elements (${S.elements.length})</h3>
      <div class="row"><select id="newel">${Object.keys(TEMPLATES).map(t => `<option>${t}</option>`).join('')}</select><button class="btn small" onclick="addElement()">Add element</button></div></div>
      ${S.elements.map((e, i) => `<div class="el col"><div class="row"><span class="tag">${esc(e.template)}</span>
        <input type="text" data-p="elements.${i}.name" value="${esc(e.name)}" style="max-width:340px"><div class="grow"></div>
        <button class="btn small ghost" onclick="S.elements.splice(${i},1);S._dirty=1;styleView()">Remove</button></div>
        <div class="grid g2"><label class="f">What it looks like<textarea data-p="elements.${i}.description">${esc(e.description)}</textarea></label>
        <label class="f">When to use it<textarea data-p="elements.${i}.when_to_use">${esc(e.when_to_use)}</textarea></label></div>
        <div class="small muted">Seen in: ${(e.references || []).map(refLink).join(' · ') || 'no timestamps'}</div></div>`).join('')}
    </div>
    <div class="card col"><h3>Notes</h3><div class="small">${(S.notes || []).map(n => `<div>• ${esc(n)}</div>`).join('') || '<span class="muted">None</span>'}</div>
      <details><summary class="small">Advanced: edit the raw JSON</summary><textarea class="code" id="sjson">${esc(JSON.stringify(stripPriv(S), null, 1))}</textarea>
      <button class="btn small" onclick="applyJson()">Apply JSON</button></details></div>
  </div>`;
  bindFields($('#pane'), S, styleView);
}
const stripPriv = o => { const c = clone(o); delete c._pid; delete c._dirty; return c; };
function fields(obj, path) {
  return Object.entries(obj).map(([k, v]) => {
    const p = `${path}.${k}`, label = k.replace(/_/g, ' ');
    if (typeof v === 'boolean') return `<label class="small"><input type="checkbox" data-p="${p}" ${v ? 'checked' : ''}> ${label}</label>`;
    if (typeof v === 'number') return `<label class="f">${label}<input type="number" step="any" data-p="${p}" value="${v}"></label>`;
    if (Array.isArray(v)) return `<label class="f">${label} (comma separated)<input type="text" data-p="${p}" data-list="1" value="${esc(v.join(', '))}"></label>`;
    if (typeof v === 'string' && /^#[0-9a-f]{6}$/i.test(v)) return `<label class="f">${label}<span class="swatch"><input type="color" data-p="${p}" value="${v}"><input type="text" data-p="${p}" value="${v}"></span></label>`;
    if (k === 'style' || k === 'zoom_style') {
      const opts = k === 'style' ? ['text_only', 'boxed', 'none'] : ['smooth', 'cut'];
      return `<label class="f">${label}<select data-p="${p}">${opts.map(o => `<option ${o === v ? 'selected' : ''}>${o}</option>`).join('')}</select></label>`;
    }
    return `<label class="f">${label}<input type="text" data-p="${p}" value="${esc(v)}"></label>`;
  }).join('');
}
function bindFields(root, obj, redraw) {
  root.oninput = e => {
    const p = e.target.dataset.p; if (!p) return;
    const keys = p.split('.'), last = keys.pop(); let o = obj; keys.forEach(k => o = o[k]);
    const old = o[last]; let v = e.target.type === 'checkbox' ? e.target.checked : e.target.value;
    if (typeof old === 'number') v = parseFloat(v); if (Number.isNaN(v)) return;
    if (e.target.dataset.list) v = v.split(',').map(s => s.trim()).filter(Boolean).map(x => isNaN(+x) ? x : +x);
    o[last] = v; obj._dirty = 1;
    if (e.target.type === 'color') { const t = e.target.parentNode.querySelector('input[type=text]'); if (t) t.value = v; }
  };
  root.onchange = root.oninput;
}
function addElement() { const t = $('#newel').value; S.elements.push({ template: t, name: t.replace('_', ' '), description: '', when_to_use: '', references: [], defaults: {} }); S._dirty = 1; styleView(); }
function applyJson() { try { const keep = S._pid; S = JSON.parse($('#sjson').value); S._pid = keep; S._dirty = 1; styleView(); } catch (e) { toast('That JSON has an error: ' + e.message); } }
async function saveStyle() { PROJECT = await api('PUT', `/api/projects/${PROJECT.id}/style`, stripPriv(S)); S = null; toast('Style saved'); styleView(); }
async function approveStyle() { await saveStyle(); PROJECT = await api('POST', `/api/projects/${PROJECT.id}/style/approve`); drawStep('style'); toast('Style approved'); }

// ------------------------------------------------------------------ step 3: footage & script
function inputsView() {
  const p = PROJECT;
  $('#pane').innerHTML = `<h2>3. Footage & script</h2><p class="sub">Upload the raw cut (and a separate audio file if you have one), paste the script, add notes for the editor.</p>
  <div class="grid g2"><div class="card col"><h3>Raw video</h3>
      ${p.raw_video ? `<div class="anchor-wrap" id="aw"><video id="rv" src="${fileUrl(p.raw_video)}" controls preload="metadata"></video><div class="anchor-dot" id="ad"></div></div>
        <div class="small muted">Pause on a frame and click the speaker's face: zooms centre on that point. <button class="btn small" id="pick">Set face point</button></div>` : '<p class="muted">No video yet.</p>'}
      <label class="f">Raw video file<input type="file" id="vf" accept="video/*"></label>
      <label class="f">Separate audio (optional)<input type="file" id="af" accept="audio/*,video/*"></label>
      <div class="progress hidden" id="upbar"><div style="width:0"></div></div>
      <button class="btn primary" id="upl">Upload & transcribe</button></div>
    <div class="card col"><h3>Script & notes</h3>
      <label class="f">Script<textarea id="sc" style="min-height:220px">${esc(p.script)}</textarea></label>
      <label class="f">Notes for the editor (facts, numbers with sources, things to avoid)<textarea id="nt">${esc(p.notes)}</textarea></label>
      <button class="btn" id="svs">Save script & notes</button></div></div>
  <div class="card col" style="margin-top:16px"><div class="row" style="justify-content:space-between"><h3>Transcript ${p.transcribed ? '<span class="pill ok">ready</span>' : ''}</h3>
    ${p.raw_video ? '<button class="btn small" id="retr">Transcribe again</button>' : ''}</div>
    <div class="small">${p.transcribed ? esc(p.transcript) : '<span class="muted">Appears after upload.</span>'}</div></div>`;
  $('#svs').onclick = async () => { PROJECT = await api('PATCH', `/api/projects/${p.id}`, { script: $('#sc').value, notes: $('#nt').value }); toast('Saved'); };
  $('#upl').onclick = () => upload();
  if ($('#retr')) $('#retr').onclick = async () => { const r = await api('POST', `/api/projects/${p.id}/transcribe`); track(r.job, 'Transcript'); };
  if (p.raw_video) setupAnchor();
}
function upload() {
  const fd = new FormData(), v = $('#vf').files[0], a = $('#af').files[0];
  if (!v && !a) return toast('Choose a file first');
  if (v) fd.append('video', v); if (a) fd.append('audio', a); fd.append('script', $('#sc').value);
  const xhr = new XMLHttpRequest(), bar = $('#upbar'); bar.classList.remove('hidden');
  xhr.upload.onprogress = e => { bar.firstElementChild.style.width = `${(e.loaded / e.total) * 100}%`; };
  xhr.onload = () => { if (xhr.status >= 300) return toast('Upload failed'); const r = JSON.parse(xhr.responseText); PROJECT = r.project; track(r.job, 'Transcript'); inputsView(); };
  xhr.open('POST', `/api/projects/${PROJECT.id}/inputs`); xhr.send(fd);
}
function setupAnchor() {
  const v = $('#rv'), dot = $('#ad'); let picking = false;
  const place = () => { const r = v.getBoundingClientRect(); dot.style.left = `${PROJECT.anchor[0] / 1920 * r.width}px`; dot.style.top = `${PROJECT.anchor[1] / 1080 * r.height}px`; };
  v.addEventListener('loadedmetadata', place); setTimeout(place, 300);
  $('#pick').onclick = () => { picking = true; v.pause(); toast('Click the face in the video'); };
  $('#aw').addEventListener('click', async e => {
    if (!picking) return; e.preventDefault(); picking = false;
    const r = v.getBoundingClientRect(); const x = (e.clientX - r.left) / r.width * 1920, y = (e.clientY - r.top) / r.height * 1080;
    PROJECT = await api('PATCH', `/api/projects/${PROJECT.id}`, { anchor: [Math.round(x), Math.round(y)] }); place(); toast('Face point saved');
  }, true);
}

// ------------------------------------------------------------------ step 4: brief & plan
function ease(u) { u = Math.min(Math.max(u, 0), 1); return u * u * u * (u * (u * 6 - 15) + 10); }
function camAt(keys, t) {
  const k = [...keys].sort((a, b) => a.t - b.t); if (!k.length) return 1; if (t <= k[0].t) return k[0].z;
  for (let i = 0; i < k.length - 1; i++) { const a = k[i], b = k[i + 1]; if (a.t <= t && t < b.t) return (b.cut || b.mode !== a.mode) ? a.z : a.z + (b.z - a.z) * ease((t - a.t) / (b.t - a.t)); }
  return k.at(-1).z;
}
function md(src) {
  const lines = (src || '').split('\n'); let html = '', i = 0;
  const inline = s => esc(s).replace(/\*\*(.+?)\*\*/g, '<b>$1</b>').replace(/`(.+?)`/g, '<code>$1</code>');
  while (i < lines.length) {
    const l = lines[i];
    if (/^\|/.test(l)) { const rows = []; while (i < lines.length && /^\|/.test(lines[i])) rows.push(lines[i++]);
      const cells = r => r.replace(/^\||\|$/g, '').split('|').map(c => c.trim());
      html += '<table><tr>' + cells(rows[0]).map(c => `<th>${inline(c)}</th>`).join('') + '</tr>' + rows.slice(2).map(r => '<tr>' + cells(r).map(c => `<td>${inline(c)}</td>`).join('') + '</tr>').join('') + '</table>'; continue; }
    const h = l.match(/^(#{1,3})\s+(.*)/); if (h) { html += `<h${h[1].length + 1}>${inline(h[2])}</h${h[1].length + 1}>`; i++; continue; }
    if (/^\s*[-*]\s+/.test(l)) { html += '<ul>'; while (i < lines.length && /^\s*[-*]\s+/.test(lines[i])) html += `<li>${inline(lines[i++].replace(/^\s*[-*]\s+/, ''))}</li>`; html += '</ul>'; continue; }
    if (l.trim()) html += `<p>${inline(l)}</p>`; i++;
  }
  return html;
}
function planView() {
  const p = PROJECT;
  const ready = p.style_approved && p.transcribed;
  const head = `<div class="row" style="justify-content:space-between"><div><h2>4. Brief & plan</h2>
    <p class="sub">The brief for a human editor, and the exact edit the renderer will make. ${p.plan ? (p.plan_approved ? '<span class="pill ok">Approved</span>' : '<span class="pill run">Waiting for approval</span>') : ''}</p></div>
    ${p.plan ? `<div class="row"><button class="btn" onclick="savePlan()">Save</button><button class="btn accent" onclick="approvePlan()">Save & approve</button></div>` : ''}</div>`;
  const gen = `<div class="card col"><label class="f">Instructions for this version (optional)<textarea id="fb" placeholder="e.g. fewer cards, keep the chart longer, no captions in the first 5 seconds">${''}</textarea></label>
    <div><button class="btn primary" id="gen" ${ready ? '' : 'disabled'}>${p.plan ? 'Regenerate plan' : 'Generate brief & plan'}</button>
    ${ready ? '' : '<span class="small muted"> Needs an approved style profile and a transcript.</span>'}</div></div>`;
  if (!p.plan) { $('#pane').innerHTML = head + gen; bindGen(); return; }
  if (!PL || PL._pid !== p.id) { PL = clone(p.plan); PL._pid = p.id; }
  const D = PL.duration || 1;
  const blocks = PL.graphics.map((g, i) => `<div class="blk ${g.template === 'kinetic_card' ? 'k' : ''}" style="left:${g.start / D * 100}%;width:${Math.max((g.end - g.start) / D * 100, 0.6)}%" onclick="editParams(${i})" title="${esc(g.template)} ${fmt(g.start)}-${fmt(g.end)}">${esc(g.id)}</div>`).join('');
  const pts = Array.from({ length: 200 }, (_, i) => { const t = i / 199 * D; return `${i / 199 * 1000},${60 - (camAt(PL.camera, t) - 1) * 130}`; }).join(' ');
  const ticks = Array.from({ length: 7 }, (_, i) => `<span class="tick" style="left:${i / 6 * 100}%">${fmt(i / 6 * D)}</span>`).join('');
  $('#pane').innerHTML = head + `<div class="col">
    ${(PL.flags || []).map(f => `<div class="flag">⚑ ${esc(f)}</div>`).join('')}
    <div class="card col"><div class="row" style="justify-content:space-between"><h3>Editing brief</h3><button class="btn small" onclick="toggleBrief()">Edit text</button></div>
      <div class="md" id="brief">${md(PL.brief_markdown)}</div><textarea id="briefsrc" class="code hidden" data-p="brief_markdown">${esc(PL.brief_markdown)}</textarea></div>
    <div class="card col"><h3>Timeline</h3><div class="timeline">${blocks}
      <svg viewBox="0 0 1000 60" preserveAspectRatio="none" width="100%" height="60"><polyline points="${pts}" fill="none" stroke="#14161a" stroke-width="2"/></svg>${ticks}</div>
      <div class="small muted">Blocks are graphics (click to edit). The line is the zoom level over time.</div></div>
    <div class="card col"><div class="row" style="justify-content:space-between"><h3>Graphics (${PL.graphics.length})</h3>
      <div class="row"><select id="ng">${Object.keys(TEMPLATES).map(t => `<option>${t}</option>`).join('')}</select><button class="btn small" onclick="addGraphic()">Add graphic</button></div></div>
      <table class="t"><tr><th>Start</th><th>End</th><th>Template</th><th>Note</th><th>Hide captions</th><th></th></tr>
      ${PL.graphics.map((g, i) => `<tr><td><input type="number" step="0.01" data-p="graphics.${i}.start" value="${g.start}"></td>
        <td><input type="number" step="0.01" data-p="graphics.${i}.end" value="${g.end}"></td><td><span class="tag">${esc(g.template)}</span></td>
        <td><input type="text" data-p="graphics.${i}.note" value="${esc(g.note)}"></td><td><input type="checkbox" data-p="graphics.${i}.hide_captions" ${g.hide_captions ? 'checked' : ''}></td>
        <td class="row"><button class="btn small" onclick="editParams(${i})">Params</button><button class="btn small" onclick="previewAt([${((g.start + g.end) / 2).toFixed(2)}])">Preview</button>
        <button class="btn small ghost" onclick="PL.graphics.splice(${i},1);PL._dirty=1;planView()">×</button></td></tr>`).join('')}</table></div>
    <div class="grid g2"><div class="card col"><div class="row" style="justify-content:space-between"><h3>Camera keys (${PL.camera.length})</h3><button class="btn small" onclick="addKey()">Add key</button></div>
      <div style="max-height:340px;overflow:auto"><table class="t"><tr><th>Time</th><th>Zoom</th><th>Mode</th><th>Cut</th><th></th></tr>
      ${PL.camera.map((k, i) => `<tr><td><input type="number" step="0.01" data-p="camera.${i}.t" value="${k.t}"></td><td><input type="number" step="0.01" data-p="camera.${i}.z" value="${k.z}"></td>
        <td><select data-p="camera.${i}.mode">${['center', 'shift_right', 'shift_left'].map(m => `<option ${m === k.mode ? 'selected' : ''}>${m}</option>`).join('')}</select></td>
        <td><input type="checkbox" data-p="camera.${i}.cut" ${k.cut ? 'checked' : ''}></td><td><button class="btn small ghost" onclick="PL.camera.splice(${i},1);PL._dirty=1;planView()">×</button></td></tr>`).join('')}</table></div></div>
      <div class="card col"><h3>Captions</h3>${fields(PL.captions, 'captions')}</div></div>
    <div class="card col"><h3>Preview stills</h3><div class="row"><input type="text" id="pt" placeholder="Times in seconds, e.g. 3, 12.5, 40" style="max-width:360px"><button class="btn" onclick="previewAt($('#pt').value.split(',').map(Number).filter(n=>!isNaN(n)))">Render stills</button></div>
      <div class="stills">${STILLS.map(s => `<img src="${fileUrl(s)}" onclick="modal('<img src=&quot;${fileUrl(s)}&quot;>')">`).join('')}</div></div>
    ${gen}</div>`;
  bindFields($('#pane'), PL, planView); bindGen();
}
function bindGen() { const b = $('#gen'); if (b) b.onclick = async () => { const r = await api('POST', `/api/projects/${PROJECT.id}/plan`, { feedback: $('#fb').value }); PL = null; track(r.job, 'Edit plan'); }; }
function toggleBrief() { const s = $('#briefsrc'), b = $('#brief'); s.classList.toggle('hidden'); b.classList.toggle('hidden'); if (s.classList.contains('hidden')) b.innerHTML = md(PL.brief_markdown); }
function addKey() { const last = PL.camera.at(-1); PL.camera.push({ t: last ? +(last.t + 2).toFixed(2) : 0, z: 1, mode: 'center', cut: false }); PL._dirty = 1; planView(); }
function addGraphic() { const t = $('#ng').value, s = PL.graphics.length ? PL.graphics.at(-1).end + 2 : 1; PL.graphics.push({ id: `${t}_${PL.graphics.length + 1}`, template: t, start: s, end: s + 4, params: {}, hide_captions: t === 'kinetic_card', note: '' }); PL._dirty = 1; planView(); }
function editParams(i) {
  const g = PL.graphics[i];
  modal(`<h3>${esc(g.id)} <span class="tag">${esc(g.template)}</span></h3><div class="grid g2" style="min-width:min(1000px,85vw)">
    <label class="f">Params (JSON)<textarea class="code" id="pj" style="min-height:380px">${esc(JSON.stringify(g.params, null, 1))}</textarea></label>
    <div><div class="small muted" style="white-space:pre-wrap;font-family:ui-monospace,monospace;font-size:12px">${esc(TEMPLATES[g.template] || '')}</div></div></div>
    <div class="row" style="margin-top:10px"><button class="btn primary" id="pjs">Apply</button></div>`);
  $('#pjs').onclick = () => { try { g.params = JSON.parse($('#pj').value); PL._dirty = 1; closeModal(); planView(); } catch (e) { toast('JSON error: ' + e.message); } };
}
const stripPL = () => { const c = clone(PL); delete c._pid; delete c._dirty; return c; };
async function savePlan() { PROJECT = await api('PUT', `/api/projects/${PROJECT.id}/plan`, stripPL()); PL = null; toast('Plan saved'); planView(); }
async function approvePlan() { await savePlan(); PROJECT = await api('POST', `/api/projects/${PROJECT.id}/plan/approve`); drawStep('plan'); toast('Plan approved. Render it in step 5.'); }
async function previewAt(times) {
  if (!times.length) return; if (PL && PL._dirty) await savePlan();
  const r = await api('POST', `/api/projects/${PROJECT.id}/preview`, { times }); track(r.job, 'Preview');
}

// ------------------------------------------------------------------ step 5: render
function renderView() {
  const p = PROJECT, running = Object.values(JOBS).find(j => j.kind === 'render' || j.label === 'Render');
  $('#pane').innerHTML = `<h2>5. Render</h2><p class="sub">Renders the approved plan: audio clean-up, graphics, zooms, grade, captions.</p>
  <div class="card col"><div class="row"><button class="btn accent" id="rn" ${p.plan_approved ? '' : 'disabled'}>Render video</button>
    ${p.plan_approved ? '' : '<span class="small muted">Approve the plan in step 4 first.</span>'}
    ${running ? `<span class="small">Rendering: ${esc(running.stage)} ${Math.round(running.progress * 100)}%</span>` : ''}</div></div>
  <div class="grid g2" style="margin-top:16px">${p.renders.map(r => `<div class="card col"><div class="row">${pill(r.status)}<span class="small muted">${new Date(r.created).toLocaleString()}</span></div>
    ${r.status === 'done' ? `<video src="${fileUrl(r.path)}" controls preload="metadata"></video><a class="btn" href="${fileUrl(r.path)}" download>Download MP4</a>` : ''}</div>`).join('')}</div>`;
  $('#rn').onclick = async () => { const r = await api('POST', `/api/projects/${p.id}/render`); track(r.job, 'Render'); toast('Rendering. This takes a few minutes per minute of video.'); };
}

route();
