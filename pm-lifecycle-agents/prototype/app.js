'use strict';
const el = id => document.getElementById(id);
const state = { agents: [], slug: null, drafts: new Map(), examples: new Map(), outputs: new Map(), activeRuns: new Set(), panel: 'intake' };
const panels = ['intake', 'result', 'history'];
function node(tag, text, cls) {
  const element = document.createElement(tag);
  if (text !== undefined) element.textContent = text;
  if (cls) element.className = cls;
  return element;
}
async function api(path, options = {}) {
  const response = await fetch(path, options);
  let data;
  try { data = await response.json(); } catch { throw new Error('The server did not return a JSON response.'); }
  if (!response.ok) throw new Error(data.error || 'Unable to complete request.');
  return data;
}
const post = (path, data) => api(path, {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(data)});
const docPath = (slug, type) => '/api/agents/' + encodeURIComponent(slug) + '/' + type;
const spec = () => state.agents.find(agent => agent.slug === state.slug);
function message(text = '') { el('status').textContent = text; el('status').hidden = !text; }
function asDate(time) {
  if (!time) return '';
  const date = new Date(time);
  return Number.isNaN(date.valueOf()) ? time : date.toLocaleString();
}
function format(data) { return JSON.stringify(data, null, 2); }
function draft() {
  try { return JSON.parse(el('casejson').value); } catch { throw new Error('The case file contains invalid JSON. Correct it before continuing.'); }
}
function switchPanel(panel, focus = false) {
  state.panel = panel;
  panels.forEach(key => {
    const active = key === panel, tab = el('tab-' + key);
    el(key + 'panel').hidden = !active;
    tab.setAttribute('aria-selected', active);
    tab.tabIndex = active ? 0 : -1;
    if (active && focus) tab.focus();
  });
  if (panel === 'history') refreshHistory();
}
async function loadExample(slug) {
  if (!state.examples.has(slug)) state.examples.set(slug, await api(docPath(slug,'example')));
  return state.examples.get(slug);
}
function syncRunning() {
  const pending = state.activeRuns.has(state.slug);
  el('run').disabled = pending || !el('casejson').value;
  el('busy').hidden = !pending;
}
async function selectAgent(slug) {
  if (!state.agents.some(a=>a.slug===slug)) return;
  state.slug = slug;
  const agent = spec(); message(); switchPanel('intake');
  for (const button of el('agentnav').children) button.setAttribute('aria-current', button.dataset.slug === slug);
  el('agentname').textContent = agent.name;
  el('description').textContent = agent.summary;
  el('guide').href = docPath(slug, 'readme');
  el('guide').setAttribute('aria-label', 'Read guide for ' + agent.name);
  el('expected').replaceChildren(...agent.fields.map(f => node('li', f.label + ' — ' + f.description)));
  el('destination').replaceChildren(...state.agents.filter(a=>a.slug!==slug).map(a=>new Option(a.name,a.slug)));
  el('casejson').value = state.drafts.get(slug) || '';
  el('loadsample').disabled = false;
  drawGuided(); drawOutput(); syncRunning();
  try {
    const example = await loadExample(slug);
    if (!state.drafts.has(slug)) state.drafts.set(slug,format(example));
    if (state.slug === slug) { el('casejson').value=state.drafts.get(slug); drawGuided(); syncRunning(); }
  } catch (e) { if(state.slug===slug)message(e.message); }
}
function writeCase(input) {
  const text = format(input);
  el('casejson').value = text;
  state.drafts.set(state.slug, text);
  syncRunning();
}
function humanName(key) {
  return key.replace(/_/g, ' ').replace(/^./, c => c.toUpperCase());
}
function editScalar(parent, label, value, change) {
  const wrap = node('label', label);
  let input;
  if (typeof value === 'boolean') {
    input = node('input');
    input.type = 'checkbox';
    input.checked = value;
    input.addEventListener('change', () => change(input.checked));
  } else if (typeof value === 'number') {
    input = node('input');
    input.type = 'number';
    input.step = 'any';
    input.value = value;
    input.addEventListener('input', () => change(input.value === '' ? null : Number(input.value)));
  } else {
    input = node('input');
    input.value = value ?? '';
    input.addEventListener('input', () => change(input.value || (value === null ? null : '')));
  }
  wrap.append(input);
  parent.append(wrap);
}
function drawGuided() {
  let input;
  try { input = draft(); } catch { el('guided').hidden = true; return; }
  if (!input || typeof input.brief !== 'string' || !Array.isArray(input.evidence) ||
      !input.facts || typeof input.facts !== 'object' || Array.isArray(input.facts)) {
    el('guided').hidden = true; return;
  }
  el('guided').hidden = false;
  el('brief').value = input.brief;
  el('brief').oninput = () => { input.brief = el('brief').value; writeCase(input); };
  el('sourcecount').textContent = 'Source evidence · ' + input.evidence.length + ' records';
  el('factcount').textContent = 'Decision facts · ' + Object.keys(input.facts).length + ' fields';
  const sourcefields = el('sourcefields'); sourcefields.replaceChildren();
  input.evidence.forEach((entry, i) => {
    if (!entry || typeof entry !== 'object') return;
    const group = node('fieldset'); group.append(node('legend', entry.id || 'New evidence'));
    editScalar(group, 'Evidence ID', entry.id, value => { entry.id = value; writeCase(input); });
    const wrap = node('label', 'Source text'), area = node('textarea',undefined,'humaninput');
    area.value = entry.text || '';
    area.addEventListener('input', () => { entry.text = area.value; writeCase(input); });
    wrap.append(area); group.append(wrap);
    const remove = node('button', 'Remove record', 'remove'); remove.type='button';
    remove.onclick = () => { input.evidence.splice(i,1); writeCase(input); drawGuided(); };
    group.append(remove); sourcefields.append(group);
  });
  el('addsource').onclick = () => {
    if (input.evidence.length >= 60) { message('A case can contain up to 60 evidence records.'); return; }
    let i = input.evidence.length + 1;
    while (input.evidence.some(item => item?.id === 'E' + i)) i++;
    input.evidence.push({id:'E' + i,text:''});
    writeCase(input); drawGuided(); el('sourcefields').lastElementChild.querySelector('textarea')?.focus();
  };
  const factfields = el('factfields'); factfields.replaceChildren();
  for (const [key,value] of Object.entries(input.facts)) {
    if (!Array.isArray(value) && (value === null || typeof value !== 'object')) {
      editScalar(factfields,humanName(key),value,v=>{input.facts[key]=v;writeCase(input);});
      continue;
    }
    if (Array.isArray(value) && value.every(item => item && typeof item === 'object' && !Array.isArray(item))) {
      const list = node('div',undefined,'recordset'); list.append(node('strong',humanName(key)));
      value.forEach((record,idx) => {
        const group=node('fieldset');
        group.append(node('legend',String(record.name || record.id || (humanName(key)+' '+(idx+1)))));
        for (const [field,val] of Object.entries(record)) {
          if (val !== null && typeof val === 'object') continue;
          editScalar(group,humanName(field),val,v=>{record[field]=v;writeCase(input);});
        }
        list.append(group);
      });
      factfields.append(list);
    }
  }
}
function appendSource(source) {
  const input = draft();
  if (!input || !Array.isArray(input.evidence)) throw new Error('Add an evidence array to the case file first.');
  if (input.evidence.some(item => item.id === source.id)) throw new Error('This evidence ID is already in the case file.');
  if (input.evidence.length >= 60) throw new Error('A case can contain up to 60 evidence records.');
  input.evidence.push(source);
  el('casejson').value = format(input);
  state.drafts.set(state.slug,el('casejson').value); drawGuided(); syncRunning();
}
function drawOutput() {
  const view=state.outputs.get(state.slug);
  el('resultempty').hidden=Boolean(view); el('resultcontent').hidden=!view;
  el('artifact').removeAttribute('srcdoc');
  if (!view) return;
  const record = view.record, result = record.result;
  el('origin').textContent = view.source;
  el('decision').textContent = result?.decision || 'Verified run receipt';
  el('runmeta').textContent=[record.provider,record.model,asDate(record.created_at),record.id].filter(Boolean).join(' · ');
  const hasHTML=typeof record.artifact==='string' && record.artifact.length>0;
  el('artifactregion').hidden=!hasHTML;el('downloadhtml').hidden=!hasHTML;
  if (hasHTML) el('artifact').srcdoc=record.artifact;
  el('handoffregion').hidden=!(record.handoff && el('destination').options.length);
  const sections=el('sections'); sections.replaceChildren();
  if (!result) { sections.append(node('pre',format(record))); el('questions').replaceChildren(); return; }
  const evidence = new Map((record.case?.evidence || []).map(item=>[item.id,item.text]));
  for (const [key,items] of Object.entries(result.sections||{})) {
    const section=node('div',undefined,'section'), list=node('ul');
    section.append(node('h3',spec().fields.find(f=>f.key===key)?.label || key));
    for (const item of items) {
      const row=node('li',item.text);
      for (const id of item.evidence_ids||[]) {
        const cite=node('span',id,'cite'); if(evidence.has(id)) cite.title=evidence.get(id); row.append(cite);
      }
      list.append(row);
    }
    section.append(list); sections.append(section);
  }
  if (evidence.size) {
    const sourceList=node('details',undefined,'sourceset'), items=node('ul');
    sourceList.append(node('summary','Source evidence'));
    for (const [id,text] of evidence) items.append(node('li',id+' · '+text));
    sourceList.append(items); sections.append(sourceList);
  }
  const questions=el('questions'); questions.replaceChildren();
  if (result.open_questions?.length) {
    const section=node('div',undefined,'section'),list=node('ul');
    section.append(node('h3','Open questions')); for(const q of result.open_questions)list.append(node('li',q));
    section.append(list);questions.append(section);
  }
}
function showResult(record, source) { state.outputs.set(state.slug,{record,source});drawOutput();switchPanel('result'); }
async function refreshHistory() {
  const slug=state.slug;
  try {
    const runs=(await api('/api/runs')).filter(r=>r.agent===slug);
    if(slug!==state.slug)return;
    const region=el('history');region.replaceChildren();
    if(!runs.length){region.append(node('p','No completed runs for this agent in local history.'));return;}
    for(const run of runs) {
      const button=node('button',undefined,'historyrow');button.type='button';
      button.append(node('span',asDate(run.created_at)),node('small',[run.provider,run.model].filter(Boolean).join(' · ')));
      button.addEventListener('click',async()=>{try{const rec=await api('/api/runs/'+encodeURIComponent(run.id));if(state.slug===slug){message();showResult(rec,'Local history');}}catch(e){message(e.message);}});
      region.append(button);
    }
  }catch(e){if(slug===state.slug)message(e.message);}
}
function download(content,type,ext) {
  const a=node('a');const url=URL.createObjectURL(new Blob([content],{type}));a.href=url;
  a.download=state.slug+'-'+(state.outputs.get(state.slug)?.record.id||'example')+'.'+ext;
  document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);
}
async function init() {
  state.agents=await api('/api/agents');
  if(!state.agents.length){message('No agent specifications were found.');return;}
  for(const a of state.agents){const b=node('button',a.name);b.type='button';b.dataset.slug=a.slug;b.addEventListener('click',()=>selectAgent(a.slug));el('agentnav').append(b);}
  await selectAgent(state.agents[0].slug);
}
for(const [i,key] of panels.entries()){
  const tab=el('tab-'+key);tab.addEventListener('click',()=>switchPanel(key));
  tab.addEventListener('keydown',e=>{if(['ArrowLeft','ArrowRight','Home','End'].includes(e.key)){e.preventDefault();const pos=e.key==='Home'?0:e.key==='End'?panels.length-1:(i+(e.key==='ArrowLeft'?-1:1)+panels.length)%panels.length;switchPanel(panels[pos],true);}});
}
el('casejson').addEventListener('input',()=>{state.drafts.set(state.slug,el('casejson').value);drawGuided();syncRunning();});
el('resetcase').addEventListener('click',async()=>{const slug=state.slug;try{const example=await loadExample(slug);if(state.slug===slug){el('casejson').value=format(example);state.drafts.set(slug,el('casejson').value);drawGuided();syncRunning();message();}}catch(e){message(e.message);}});
el('run').addEventListener('click',async()=>{
  const slug=state.slug;if(state.activeRuns.has(slug))return;
  try{
    const input=draft();state.activeRuns.add(slug);syncRunning();message();
    const record=await post('/api/runs',{agent:slug,case:input,provider:el('provider').value,model:el('model').value.trim()||null});
    state.outputs.set(slug,{record,source:'Completed run'});
    if(state.slug===slug){drawOutput();switchPanel('result');message();}
  }catch(e){if(state.slug===slug)message(e.message);}finally{state.activeRuns.delete(slug);syncRunning();}
});
el('loadsample').addEventListener('click',async()=>{const slug=state.slug;try{const saved=await api(docPath(slug,'verification'));if(state.slug===slug){showResult(saved,'Saved acceptance run');message();}}catch(e){if(state.slug===slug)message(e.message);}});
el('importform').addEventListener('submit',async e=>{e.preventDefault();const slug=state.slug;try{draft();el('import').disabled=true;const source=await post('/api/import-issue',{url:el('issueurl').value.trim()});if(state.slug===slug){appendSource(source);el('issueurl').value='';message('Issue added to this case.');}}catch(error){message(error.message);}finally{el('import').disabled=false;}});
el('attach').addEventListener('click',async()=>{const source=state.outputs.get(state.slug)?.record.handoff,target=el('destination').value;if(!source||!target)return;try{await selectAgent(target);if(state.slug!==target)return;appendSource(source);message('Prior recommendation added to this case. Review the brief and facts before running it.');}catch(e){message(e.message);}});
el('refresh').addEventListener('click',refreshHistory);
el('download').addEventListener('click',()=>download(format(state.outputs.get(state.slug).record),'application/json','json'));
el('downloadhtml').addEventListener('click',()=>download(state.outputs.get(state.slug).record.artifact,'text/html','html'));
init().catch(e=>message(e.message));
