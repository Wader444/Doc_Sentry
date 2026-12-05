'use strict';
const $ = id => document.getElementById(id);
const modes = document.querySelectorAll('[data-mode]');
let report = null;
let busy = false;
function command() {
  const mode = $('mode').value;
  let args = '--' + mode;
  if (mode === 'github') args += ' ' + ($('repo').value || 'owner/repository') + ' --head ' + ($('head').value || 'HEAD') + ($('base').value ? ' --base ' + $('base').value : '');
  if (mode === 'github' && $('path').value) args += ' --path ' + $('path').value;
  if (mode === 'python') args += ' input.py';
  if (mode === 'zip') args += ' repository.zip';
  $('cmd').textContent = '$ python -m docsentry.web.cli ' + args;
  modes.forEach(panel => { panel.hidden = panel.dataset.mode !== mode; });
}
$('runform').addEventListener('input',command);
$('pyfile').addEventListener('change',async () => {
  const file = $('pyfile').files[0];
  if (!file) return;
  if (file.size > 524288) { $('log').textContent = 'Choose a Python file under 512 KiB.'; return; }
  $('code').value = await file.text();
});
fetch('/api/config').then(r=>r.json()).then(cfg=>{
  $('engine').textContent = cfg.model;
  if(cfg.provider === 'groq') $('log').textContent = 'Groq enabled. Running analysis sends symbol excerpts to the configured model.';
}).catch(()=>{$('engine').textContent='Service unavailable';});
function node(tag, text) {
  const el = document.createElement(tag);
  el.textContent = text;
  return el;
}
function section(parent, title, value) {
  if (value) parent.append(node('h3', title), node('pre', value));
}
function render(data) {
  const summary = $('summary');
  summary.replaceChildren(node('strong', data.name));
  summary.append(node('div', data.files+' parsed files · '+data.symbols+' current symbols · '+data.rows.length+' of '+data.total+' findings · '+data.seconds+' s'));
  summary.append(node('div', data.comparison ? 'Revision comparison' : 'Single snapshot inventory'));
  if (data.skipped.length) section(summary,'Skipped inputs',data.skipped.join('\n'));
  if (!data.rows.length) summary.append(node('div',data.comparison ? 'No changed symbols in the parsed files.' : 'No top-level classes, functions, or methods found.'));
  const fragment = document.createDocumentFragment();
  for (const row of data.rows) {
    const box = node('details','');
    const title = node('summary',row.symbol);
    title.append(node('span',row.status));
    box.append(title, node('p',row.file+':'+row.line+' · '+row.kind+' · '+row.changes.join(', ')));
    section(box,'Before',row.previous);
    section(box,'Current signature',row.signature);
    section(box,'Source docstring',row.original);
    section(box,'Documentation draft',row.draft);
    section(box,'Structural checks',row.checks.map(c=>(c.passed?'PASS':'REVIEW')+'  '+c.message).join('\n'));
    if(row.status==='Pending') box.append(node('p','Beyond this run’s model call budget.'));
    fragment.append(box);
  }
  $('results').replaceChildren(fragment);
}
$('runform').addEventListener('submit',async event=>{
  event.preventDefault();
  if (busy) return;
  const mode = $('mode').value;
  const query = new URLSearchParams({mode});
  let body;
  if (mode==='github') {
    if (!$('repo').value.trim()) { $('repo').focus(); $('log').textContent='Enter a public repository.'; return; }
    for (const key of ['repo','head','base','path']) query.set(key,$(key).value.trim());
  } else if (mode==='python') body=$('code').value;
  else if (mode==='zip') {
    body=$('zip').files[0];
    if (!body) { $('log').textContent='Choose a ZIP file first.'; return; }
  }
  busy=true; report=null; $('download').disabled=true;
  Array.from($('runform').elements).forEach(el=>el.disabled=true);
  $('log').textContent=mode==='github'?'Fetching repository and analyzing Python…':'Parsing source and checking documentation…';
  $('submit').textContent='Analyzing…';
  $('results').replaceChildren();
  $('summary').textContent='Analysis in progress.';
  try {
    const response=await fetch('/api/run?'+query,{method:'POST',headers:{'X-DocSentry':'workbench'},body});
    const data=await response.json();
    if(!response.ok) throw Error(data.detail || 'Analysis failed.');
    report=data; render(data);
    $('log').textContent=['Parsed '+data.files+' files.',data.total+' findings · '+data.provider+' provider.',data.rows.filter(r=>r.status==='Checked').length+' drafts passed structural checks.','Report ready in '+data.seconds+' s.'].join('\n');
    $('download').disabled=false;
    $('report').scrollIntoView({block:'start'});
  } catch(error) {
    $('log').textContent='Run failed. '+error.message;
    $('summary').textContent='No report produced for this run.';
  } finally {
    busy=false; Array.from($('runform').elements).forEach(el=>el.disabled=false);
    $('submit').textContent='Run analysis';
  }
});
function block(value) { return String(value).split('\n').map(s=>'    '+s).join('\n'); }
$('download').addEventListener('click',()=>{
  if (!report) return;
  const parts=['# DocSentry run report',block(report.name),report.files+' files · '+report.symbols+' symbols · '+report.rows.length+' of '+report.total+' findings · '+report.provider];
  for(const row of report.rows) parts.push('## '+row.symbol,block(row.file+':'+row.line),row.status,block(row.changes.join(', ')),block([row.previous,row.signature].filter(Boolean).join('\n')),block(row.draft),block(row.checks.map(c=>(c.passed?'PASS ':'REVIEW ')+c.message).join('\n')));
  if(report.skipped.length) parts.push('## Skipped inputs',block(report.skipped.join('\n')));
  const url=URL.createObjectURL(new Blob([parts.join('\n\n')],{type:'text/markdown'}));
  const link=node('a',''); link.href=url; link.download='docsentry-report.md'; link.click(); setTimeout(()=>URL.revokeObjectURL(url),1000);
});
command();
