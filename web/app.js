const $ = id => document.getElementById(id);
const role = () => $('role').value;
const editing = () => !$('library').hidden;
const node = (tag,text) => {
  const element = document.createElement(tag);
  element.textContent = text;
  return element;
};
const updates = new BroadcastChannel('strata-publication');
let docs = [], models = {}, result, selected, current, sequence = 0;

async function request(path,body) {
  const response = await fetch('/api/'+path, body ? {
    method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(body)
  } : {cache:'no-store'});
  const data = await response.json();
  if (!response.ok) throw Error(data.error || 'Request failed. Refresh and try again.');
  return data;
}

function alertUser(message='') {
  $('alert').textContent = message;
  $('alert').hidden = !message;
}

function reset() {
  current = result = null;
  $('empty').hidden = false;
  for (const id of ['reader','response','passages']) $(id).hidden = true;
  for (const id of ['answer','results','lines','files','progress','details','citation','documentTitle','reference','stats','revision','date']) $(id).replaceChildren();
  $('info').close();
  alertUser();
}

const chunkCount = n => n===1 ? '1 chunk' : n+' chunks';
const labels = text => text.replace(/!?\[([^\]\n]+)\]\([^)\n]+\)/g,'$1');

function item(i,title,description,action) {
  const button = node('button','');
  button.className = 'item';
  button.append(node('span',i+1),node('strong',title),node('small',labels(description)));
  button.onclick = action;
  return button;
}

function prose(container,text) {
  const pieces = text.split(/(`[^`]+`)/g);
  container.replaceChildren(...pieces.map((piece,i)=>i%2 ? node('code',piece.slice(1,-1)) : labels(piece)));
}

function markQuote(line,text,answer) {
  const start = text.indexOf(answer);
  if (start < 0) return;
  const mark = node('mark',answer);
  const after = text.slice(start+answer.length);
  if (line.classList.contains('code')) line.replaceChildren(text.slice(0,start),mark,after);
  else {
    const rest = document.createDocumentFragment();
    prose(line,text.slice(0,start));
    prose(mark,answer);
    prose(rest,after);
    line.append(mark,rest);
  }
}

function source(doc,hit) {
  $('empty').hidden = true;
  $('reader').hidden = false;
  const cited = hit && hit===result.hits[0] && !result.abstained;
  $('sourceLabel').textContent = !hit ? 'Published document' : cited ? 'Cited passage' : 'Source preview';
  $('actions').hidden = !!hit || role() !== 'operator';
  $('pager').hidden = !hit;
  $('revision').textContent = 'Revision '+doc.version;
  $('date').textContent = new Date(doc.updated).toLocaleDateString('en-GB',{dateStyle:'medium'});
  $('documentTitle').textContent = doc.title;
  const location = hit && (hit.start===hit.end ? 'Line '+hit.start : 'Lines '+hit.start+'–'+hit.end);
  $('reference').textContent = hit ? [hit.section,'Page '+hit.page,location].join('   /   ') : 'Document key · '+doc.key;
  const stats = [doc.access==='reader' ? 'Readers and operators' : 'Operators only',chunkCount(doc.chunks),doc.masked+' masked',doc.reused+' reused'];
  $('stats').replaceChildren(...stats.map(label=>node('span',label)));
  const lines = $('lines');
  const content = document.createDocumentFragment();
  let code = false;
  doc.text.split('\n').forEach((text,i)=>{
    const line = node('div',text);
    line.className = 'line';
    if (text.trim()) line.dataset.n = i+1;
    const fence = /^```|^~~~/.test(text);
    if (fence || code) line.classList.add('code');
    else if (/^#{1,6}\s/.test(text)) {
      line.classList.add('title');
      prose(line,text.replace(/^#{1,6}\s+/,''));
    }
    else if (text.includes('`') || text.includes('](')) prose(line,text);
    if (fence) code = !code;
    if (hit && i+1>=hit.start && i+1<=hit.end) {
      line.classList.add('found');
      if (cited && !content.querySelector('mark')) markQuote(line,text,result.answer);
    }
    content.append(line);
  });
  lines.replaceChildren(content);
  const match = lines.querySelector('mark') || lines.querySelector('.found');
  lines.scrollTop = match ? Math.max(0,match.getBoundingClientRect().top-lines.getBoundingClientRect().top+lines.scrollTop-lines.clientHeight*.23) : 0;
}

function turnPage(sheet, forward) {
  if (!sheet.animate || matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  const direction = forward ? 1 : -1;
  sheet.style.transformOrigin = forward ? 'left center' : 'right center';
  sheet.animate([
    {transform:'perspective(900px) rotateY(' + direction * 18 + 'deg)',opacity:.62},
    {transform:'perspective(900px) rotateY(0)',opacity:1}
  ], {duration:380,easing:'cubic-bezier(.2,.75,.3,1)'});
  sheet.querySelector('.fold').animate([
    {translate:(-100*direction)+'% 0', opacity:0},
    {opacity:.86, offset:.34},
    {translate:(100*direction)+'% 0', opacity:0}
  ], {duration:510,easing:'ease-out'});
}

function select(index,reveal=false) {
  const sheet = $('lines').parentElement;
  const forward = index >= selected;
  for (const node of [sheet,sheet.querySelector('.fold')]) {
    for (const motion of node.getAnimations()) motion.cancel();
  }
  const library = editing();
  selected = index;
  const buttons = $(library?'files':'results').children;
  Array.from(buttons).forEach((button,i)=>button.setAttribute('aria-pressed',i===index));
  const hit = !library && result.hits[index];
  current = library ? docs[index] : docs.find(doc=>doc.key===hit.key && doc.version===hit.version);
  if (!current) {
    reset();
    alertUser('The source changed. Refresh the library and run the question again.');
    return;
  }
  if (hit) {
    $('position').textContent = index+1+' of '+result.hits.length;
    $('previous').disabled = !index;
    $('next').disabled = index===result.hits.length-1;
  }
  source(current,hit);
  turnPage(sheet,forward);
  if (reveal && matchMedia('(max-width:740px)').matches) $('reader').scrollIntoView({block:'nearest'});
}

function showAnswer(data) {
  result = data;
  const {hits,answer,abstained,ms,mode} = data;
  $('response').hidden = false;
  $('answerHeading').textContent = abstained ? mode : 'Answer';
  prose($('answer'),answer);
  $('timing').textContent = (abstained?'':mode+' · ')+Math.round(ms)+' ms';
  $('citation').hidden = abstained || !hits.length;
  if (!hits.length) return;
  const first = hits[0];
  $('citation').textContent = '[1]   '+first.title+'  ·  p. '+first.page+'  ·  v'+first.version;
  $('passages').hidden = false;
  $('matches').textContent = 'Retrieved passages ('+hits.length+')';
  $('results').replaceChildren(...hits.map((h,i)=>item(i,h.section===h.title?h.title:h.title+' · '+h.section,h.excerpt,()=>select(i,true))));
  select(0);
}

async function refresh(key) {
  const id = ++sequence;
  const library = editing();
  reset();
  docs = [];
  $('total').textContent = '';
  $('submit').disabled = !library;
  $('models').disabled = true;
  $('progress').textContent = 'Opening the library…';
  const question = $('question').value.trim();
  try {
    const search = !library && question;
    if (search) $('progress').textContent = 'Finding and checking supporting passages…';
    const data = search && await request('ask',{role:role(),question});
    if (id!==sequence) return;
    const listing = await request('library?role='+role());
    if (id!==sequence) return;
    docs = listing.documents;
    models = listing.models;
    $('models').disabled = false;
    $('progress').textContent = '';
    $('total').textContent = docs.length;
    if (library) {
      if (!docs.length) $('files').textContent = 'No visible documents.';
      else {
        $('files').replaceChildren(...docs.map((d,i)=>item(i,d.title,'Revision '+d.version+' · '+chunkCount(d.chunks)+' · '+(d.access==='reader'?'Readers and operators':'Operators only'),()=>select(i,true))));
        select(Math.max(0,docs.findIndex(d=>d.key===key)));
      }
    } else if (data) {
      if (data.hits.some(hit=>!docs.some(d=>d.key===hit.key && d.version===hit.version))) throw Error('The library changed during search. Ask again to refresh the sources.');
      showAnswer(data);
    }
  } catch(error) {
    if (id===sequence) {
      $('progress').textContent = '';
      alertUser(error.message);
    }
  } finally {
    if (id===sequence) $('submit').disabled = false;
  }
}

function workspace(library) {
  const key = current?.key;
  $('search').hidden = library;
  $('library').hidden = !library;
  $('create').hidden = role()!=='operator';
  $('askTab').setAttribute('aria-pressed',!library);
  $('libraryTab').setAttribute('aria-pressed',library);
  refresh(key);
}

function movement(hits) {
  const graph = node('div','');
  graph.className = 'movement';
  const before = node('div','Fusion'), after = node('div','Reranked passages');
  const plot = node('div','');
  const chart = document.createElementNS('http://www.w3.org/2000/svg','svg');
  plot.append(chart);
  chart.setAttribute('aria-hidden','true');
  chart.setAttribute('viewBox', '0 0 100 '+hits.length*36);
  chart.setAttribute('preserveAspectRatio','none');
  const fused = [...hits].sort((a,b)=>b.fusion-a.fusion);
  const rank = hit=>1+fused.findIndex(h=>h.fusion===hit.fusion);
  for (const hit of fused) before.append(node('span',rank(hit)));
  hits.forEach((hit,i)=>{
    const start = fused.indexOf(hit)*36+18, end = i*36+18;
    const path = document.createElementNS(chart.namespaceURI,'path');
    path.setAttribute('d',`M0 ${start} C50 ${start} 50 ${end} 100 ${end}`);
    chart.prepend(path);
    const row = node('button','');
    const label = hit.title+' · L'+hit.start;
    row.setAttribute('aria-label',label+', fusion rank '+rank(hit)+', final position '+(i+1)+'. Open passage');
    row.title = label;
    row.append(node('b',i+1),node('span',label));
    row.onclick = ()=>{$('info').close(); select(i,true); $('lines').focus({preventScroll:true})};
    after.append(row);
  });
  graph.append(before,plot,after);
  return graph;
}

function info(scores) {
  $('infoTitle').textContent = scores ? 'Passage ranking' : 'Local models';
  const table = node('table','');
  const row = (cells,tag='td')=>{
    const tr = table.insertRow();
    tr.append(...cells.map(value=>node(tag,value)));
  };
  if (scores) {
    row(['Passage','BM25','Cosine','Fusion','Reranker'],'th');
    result.hits.forEach((h,i)=>row([i+1+'. '+h.title+' · L'+h.start,...[h.keyword,h.vector,h.fusion,h.score].map(v=>Number.isFinite(v)?v.toFixed(4):'N/A')]));
  } else {
    row(['Step','Model'],'th');
    row(['Embedding',models.embed]);
    row(['Reranking',models.rank]);
    row(['Generation',models.generate]);
  }
  if (scores) {
    const caption = node('p','Ranks apply only to the passages shown. Equal fusion scores share a rank.');
    const top = result.hits[0];
    if (top?.sentence_vector != null) caption.textContent += ' Best sentence in passage 1: cosine '+top.sentence_vector.toFixed(4)+', reranker '+top.sentence_score.toFixed(4)+'.';
    const detail = node('div','');
    detail.className = 'tableScroll';
    detail.append(table);
    $('details').replaceChildren(movement(result.hits),caption,detail,node('p','Fusion combines keyword (BM25) and vector (cosine) rankings. The reranker scores each question and passage together. Higher scores indicate stronger matches.'));
  } else {
    $('details').replaceChildren(table,node('p','The selected role controls the document view on this computer. It does not authenticate a user.'));
  }
  $('info').showModal();
}

let draft;
function edit(doc) {
  draft = {key:doc?.key || crypto.randomUUID(),expected:doc?.version || 0};
  $('editTitle').textContent = doc ? 'Edit revision '+doc.version : 'Add document';
  $('title').value = doc?.title || '';
  $('access').value = doc?.access || 'operator';
  $('content').value = doc?.text || '';
  $('file').value = $('editError').textContent = '';
  $('editor').showModal();
}

$('file').onchange = async ()=>{
  const file = $('file').files[0];
  if (!file) return;
  $('editError').textContent = '';
  try {
    if (file.size>200000 || !/\.(md|txt)$/i.test(file.name)) throw Error('Choose a text or Markdown file up to 50,000 characters.');
    const text = await file.text();
    if ($('file').files[0]!==file) return;
    if (text.length>50000) throw Error('The file exceeds 50,000 characters.');
    $('content').value = text;
    if (!$('title').value) $('title').value = file.name.replace(/\.[^.]*$/,'').slice(0,120);
  } catch(error) { $('editError').textContent = error.message; }
};

async function change(deleting) {
  const dialog = $(deleting?'confirm':'editor');
  const problem = $(deleting?'deleteError':'editError');
  const button = $(deleting?'commitDelete':'publish');
  const label = button.textContent;
  button.textContent = deleting?'Deleting…':'Indexing…';
  button.disabled = dialog.querySelector('.close').disabled = true;
  dialog.oncancel = event=>event.preventDefault();
  problem.textContent = '';
  try {
    const body = deleting ? draft : {...draft,title:$('title').value,access:$('access').value,text:$('content').value};
    await request(deleting?'delete':'document',body);
    dialog.close();
    updates.postMessage('changed');
    refresh(body.key);
  } catch(error) {
    problem.textContent = error.message;
  } finally {
    button.textContent = label;
    button.disabled = dialog.querySelector('.close').disabled = false;
    dialog.oncancel = null;
  }
}

updates.onmessage = ()=>{
  if ($('editor').open || $('confirm').open) {
    const error = $('editor').open ? 'editError' : 'deleteError';
    $(error).textContent = 'Another tab changed the library. Close this dialog to check the current revision.';
  }
  refresh(current?.key);
};
$('askTab').onclick = ()=>workspace(false);
$('libraryTab').onclick = ()=>workspace(true);
$('role').onchange = ()=>workspace(editing());
$('reload').onclick = ()=>refresh();
$('question').oninput = ()=>{
  if (result || $('submit').disabled) {
    sequence++;
    reset();
    $('submit').disabled = false;
    $('progress').textContent = 'Submit the new question to see matching passages.';
  }
};
$('questionForm').onsubmit = event=>{event.preventDefault();refresh()};
$('citation').onclick = ()=>select(0,true);
$('previous').onclick = ()=>select(selected-1);
$('next').onclick = ()=>select(selected+1);
$('reader').onkeydown = event=>{
  if (editing() || event.altKey || event.metaKey || event.ctrlKey || event.shiftKey) return;
  const direction = event.key==='ArrowLeft' ? -1 : event.key==='ArrowRight' ? 1 : 0;
  if (direction && result?.hits[selected+direction]) {
    event.preventDefault();
    select(selected+direction);
    $('lines').focus({preventScroll:true});
  }
};
$('models').onclick = ()=>info(false);
$('ranking').onclick = ()=>info(true);
$('create').onclick = ()=>edit(null);
$('revise').onclick = ()=>edit(current);
$('editForm').onsubmit = event=>{event.preventDefault();change(false)};
$('remove').onclick = ()=>{
  draft = {key:current.key,expected:current.version};
  $('warning').textContent = 'Remove '+current.title+' and its indexed passages? This cannot be undone.';
  $('deleteError').textContent = '';
  $('confirm').showModal();
};
$('commitDelete').onclick = ()=>change(true);
for (const close of document.querySelectorAll('.close')) close.onclick = ()=>close.closest('dialog').close();
$('editor').onclose = ()=>$('editForm').reset();
workspace(false);
