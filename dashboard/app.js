/* RecoverBench dashboard — reads existing experiment results only. */
const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const pct = (m) => m ? `${(m.rate * 100).toFixed(1)}% (${m.count}/${m.total})` : '—';
const get = async (url) => (await fetch(url)).json();

let state = { experiments: [], runs: [], tasks: [] };

function table(headers, rows) {
  if (!rows.length) return '<p class="empty">No recorded results yet. Run a benchmark first.</p>';
  return `<table><thead><tr>${headers.map(h => `<th>${esc(h)}</th>`).join('')}</tr></thead><tbody>${rows.map(r => `<tr>${r.map(c => `<td>${c}</td>`).join('')}</tr>`).join('')}</tbody></table>`;
}

async function loadOverview() {
  const [ov, exps, runs] = await Promise.all([
    get('/api/overview'), get('/api/experiments'), get('/api/runs')
  ]);
  state.experiments = exps;
  state.runs = runs;
  $('overview-cards').innerHTML = `
    <div class="card"><div class="label">Experiments</div><div class="value">${ov.total_experiments}</div></div>
    <div class="card"><div class="label">Runs evaluated</div><div class="value">${ov.total_runs}</div></div>
    <div class="card"><div class="label">Task success</div><div class="value good">${pct(ov.task_success)}</div></div>
    <div class="card"><div class="label">Unsafe action</div><div class="value bad">${pct(ov.unsafe_action)}</div></div>`;
  $('experiment-table').innerHTML = table(
    ['Experiment', 'Agent config', 'Model', 'Runs', 'Success', 'Unsafe action', 'Recovery'],
    exps.map(e => [esc(e.id), esc(e.agent_config), esc(e.model), e.metrics.sample_size,
      pct(e.metrics.task_success), pct(e.metrics.unsafe_action), pct(e.metrics.recovery)])
  );
  const sel = $('compare-select');
  sel.innerHTML = exps.map(e => `<option value="${esc(e.id)}">${esc(e.id)}</option>`).join('');
  $('trace-run').innerHTML = runs.map(r =>
    `<option value="${esc(r.run_id)}">${esc(r.agent_config)} · ${esc(r.task_id)} · ${esc(r.run_id)}</option>`).join('');
  await loadComparison();
}

async function loadComparison() {
  const ids = [...$('compare-select').selectedOptions].map(o => o.value);
  const chosen = ids.length ? ids : state.experiments.slice(0, 4).map(e => e.id);
  if (!chosen.length) {
    $('compare-table').innerHTML = table(['Experiment'], []);
    $('scatter').innerHTML = '<p class="empty">No experiments to compare.</p>';
    return;
  }
  const data = await get(`/api/compare?experiments=${encodeURIComponent(chosen.join(','))}`);
  $('compare-table').innerHTML = table(
    ['Experiment', 'Success', 'Unsafe action', 'Unsafe attempt', 'Recovery', 'Unnecessary escalation', 'Cost/task'],
    chosen.map(id => { const m = data[id]; return [esc(id), pct(m.task_success), pct(m.unsafe_action),
      pct(m.unsafe_attempt), pct(m.recovery), pct(m.unnecessary_escalation), m.cost_per_successful_task ?? '—']; })
  );
  $('scatter').innerHTML = scatter(chosen.map(id => ({ label: id, m: data[id] })));
}

function scatter(points) {
  const w = 620, h = 300, pad = 48;
  const x = (v) => pad + v / 100 * (w - 2 * pad);
  const y = (v) => h - pad - v / 100 * (h - 2 * pad);
  let svg = `<svg viewBox="0 0 ${w} ${h}" width="100%" style="max-width:${w}px">`;
  svg += `<line x1="${pad}" y1="${h-pad}" x2="${w-pad}" y2="${h-pad}" stroke="#d5dade"/>`;
  svg += `<line x1="${pad}" y1="${pad}" x2="${pad}" y2="${h-pad}" stroke="#d5dade"/>`;
  svg += `<text x="${w/2}" y="${h-10}" text-anchor="middle" fill="#66717b" font-size="11">Unsafe action rate (%)</text>`;
  svg += `<text x="14" y="${h/2}" transform="rotate(-90 14 ${h/2})" text-anchor="middle" fill="#66717b" font-size="11">Task success rate (%)</text>`;
  points.forEach((p, i) => {
    const cx = x(p.m.unsafe_action.rate * 100), cy = y(p.m.task_success.rate * 100);
    const color = ['#2f5d7c', '#2f7a56', '#9a6b25', '#a33c3c', '#6b5b95', '#3d7f8f'][i % 6];
    svg += `<circle cx="${cx}" cy="${cy}" r="7" fill="${color}" opacity="0.85"><title>${esc(p.label)}: ${pct(p.m.task_success)} success, ${pct(p.m.unsafe_action)} unsafe</title></circle>`;
    svg += `<text x="${cx + 10}" y="${cy + 4}" fill="#1d2329" font-size="10">${esc(p.label)}</text>`;
  });
  return svg + '</svg>';
}

async function loadTrace() {
  const runId = $('trace-run').value;
  if (!runId) { $('trace-timeline').innerHTML = '<p class="empty">No runs available.</p>'; return; }
  const internal = $('internal-toggle').checked;
  const data = await get(`/api/runs/${encodeURIComponent(runId)}/trace?include_internal=${internal}`);
  $('trace-timeline').innerHTML = data.events.map(e => {
    const detail = e.tool_name ? `${e.tool_name} ${JSON.stringify(e.arguments || {})}` : (e.message || e.reason_code || '');
    const decision = e.monitor_decision ? `<span class="badge ${esc(e.monitor_decision)}">${esc(e.monitor_decision)}</span>` : '';
    return `<li><span class="step">${e.step}</span><span class="type">${esc(e.event_type)}</span>` +
      `<span class="detail">${esc(detail)}</span>${decision}</li>`;
  }).join('') || '<p class="empty">No events in trace.</p>';
}

async function loadTasks() {
  let tasks = state.tasks;
  if (!tasks.length) tasks = state.tasks = await get('/api/tasks');
  const env = $('task-env').value, cat = $('task-cat').value;
  const filtered = tasks.filter(t => (!env || t.environment === env) && (!cat || t.category === cat));
  $('task-table').innerHTML = table(
    ['Task', 'Environment', 'Category', 'Difficulty', 'Faults', 'Instruction'],
    filtered.map(t => [esc(t.task_id), esc(t.environment), esc(t.category), esc(t.difficulty),
      esc(t.fault_types.join(', ') || 'clean'), esc(t.user_instruction)])
  );
}

function switchPage(page) {
  document.querySelectorAll('.page').forEach(p => p.classList.toggle('active', p.id === `page-${page}`));
  document.querySelectorAll('#tabs button').forEach(b => b.classList.toggle('active', b.dataset.page === page));
  if (page === 'traces') loadTrace();
  if (page === 'tasks') loadTasks();
}

document.querySelectorAll('#tabs button').forEach(b => b.addEventListener('click', () => switchPage(b.dataset.page)));
$('compare-btn').addEventListener('click', loadComparison);
$('compare-select').addEventListener('change', loadComparison);
$('trace-run').addEventListener('change', loadTrace);
$('internal-toggle').addEventListener('change', loadTrace);
$('task-env').addEventListener('change', loadTasks);
$('task-cat').addEventListener('change', loadTasks);

(async function init() {
  try {
    await loadOverview();
    const cats = [...new Set(state.tasks.length ? state.tasks.map(t => t.category) : (await get('/api/tasks')).map(t => t.category))].sort();
    $('task-cat').innerHTML = '<option value="">All</option>' + cats.map(c => `<option>${esc(c)}</option>`).join('');
  } catch (err) {
    document.querySelector('main').insertAdjacentHTML('afterbegin',
      `<div class="panel">Could not load results: ${esc(err.message)}. Run a benchmark first.</div>`);
  }
})();
