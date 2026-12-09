import {groupCandidates} from './candidate_groups.mjs';

const main = document.getElementById('main');
const roleControl = document.getElementById('role');
const pdfDialog = document.getElementById('pdfdialog');
const statusLabels = {editing:'编辑中', submitted:'待审核', returned:'待补证', approved:'待合并', merged:'已合并'};
const stateUrl = '/demo/state';
let sample, state, modelState, version = 0, selected, message = '', work = false;
let pdfRun = 0;
let candidateItem = null;

const h = value => String(value).replace(/[&<>"']/g, c => ({'&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'})[c]);
const button = (label, action, code = '', primary = false, disabled = false) => `<button data-action="${action}" data-code="${h(code)}"${primary ? ' class="primary"' : ''}${disabled ? ' disabled' : ''}>${h(label)}</button>`;
const paper = id => sample.papers.find(item => item.id === id);
const canEdit = () => ['editing','returned'].includes(state.status) && roleControl.value === 'author' && version === 0;
const allowedReview = () => roleControl.value === 'reviewer' && state.status === 'submitted' && !version;

function nextStep() {
  const role = roleControl.value;
  const blocked = Object.values(state.checks).some(items => items.some(item => item.status !== 'verified')) || Object.keys(state.gaps ?? {}).length > 0;
  const missing = state.checks[selected].find(item => item.status === 'missing');
  const pending = state.checks[selected].find(item => item.status === 'pending');
  if (canEdit()) {
    const job = modelState.papers.find(row => row.id === selected);
    if (job.status === 'idle') return button('提取合成报告', 'extract', '', true);
    if (job.status === 'failed') return button('仅重试此篇', 'extract', job.id, true);
    const gap = state.gaps?.[selected];
    const supplement = missing ? button('查看首个缺项的候选证据', 'candidates', missing.id, true) :
      gap ? button('展开候选证据补证', 'candidates', '', true) :
      state.missing.length ? button('查看其他待办', 'work', '', true) : '';
    const submit = button(state.status === 'returned' ? '补证后重新提交' : '提交整批审核', 'submit', '', !supplement);
    return `${supplement}${submit}`;
  }
  if (allowedReview()) {
    const inspect = pending ? button('定位首个待核验项', 'check', pending.id, !missing) :
      !missing && blocked ? button('查看其他待办', 'work', '', true) : '';
    return `${inspect}${button('整批退回', 'return', '', Boolean(missing))}${button('通过整批审核', 'approve', '', !blocked, blocked)}`;
  }
  if (state.status === 'approved' && role === 'owner') return button('确认合并', 'merge', '', true, blocked);
  if (state.status === 'merged' && role === 'author') return button('开始下一轮修订', 'revise', '', true);
  return `<p class="muted">${{submitted:'等待审核人核对原文。', approved:'等待负责人合并。', merged:'可从查看版本回查已合并的证据。', returned:'等待章节成员补证。', editing:'等待章节成员提交。'}[state.status]}</p>`;
}

function workItems() {
  const role = roleControl.value;
  const authorCanAct = role === 'author' && ['editing','returned','merged'].includes(state.status);
  const reviewing = role === 'reviewer' && state.status === 'submitted';
  const tasks = sample.claims.flatMap(claim => {
    const missing = state.checks[claim.id].filter(item => item.status === 'missing');
    const pending = state.checks[claim.id].filter(item => item.status === 'pending');
    const gap = state.gaps?.[claim.id];
    if (authorCanAct && (missing.length || gap)) {
      const action = state.status === 'merged' ? '开始修订并补证' : '补证';
      return [{claim, action, summary: gap || missing.map(item => item.label).join('、')}];
    }
    if (reviewing && (missing.length || pending.length)) {
      return [{claim, action:missing.length ? '检查缺证' : '核验证据',
        summary:missing.length ? missing.map(item => item.label).join('、') : `${pending.length} 项证据待核验`}];
    }
    return [];
  });
  if (tasks.length) return tasks;
  if (role === 'author' && ['editing','returned'].includes(state.status)) {
    return [{claim:sample.claims[0], action:'提交整批审核', summary:'查看本次提交及已绑定证据。'}];
  }
  if (reviewing) return [{claim:sample.claims[0], action:'完成整批审核', summary:'查看论断和整批审核操作。'}];
  if (role === 'owner' && state.status === 'approved') {
    return [{claim:sample.claims[0], action:'确认合并', summary:'审核已通过，可查看本批次证据并合并。'}];
  }
  return [];
}

function workView() {
  const tasks = workItems();
  return `<section class="panel" aria-labelledby="task-heading"><h2 id="task-heading">待办</h2>
    ${tasks.length ? `<ul class="task-list">${tasks.map(({claim, action, summary}) => `<li>
      <a class="task" href="#overview/${h(claim.id)}" aria-label="${h(`${action} · ${claim.title}`)}"><span><strong>${h(claim.title)}</strong><span class="task-description">${h(summary)}</span></span><span class="task-action">${h(action)} →</span></a>
    </li>`).join('')}</ul>` : '<p class="muted empty-state">当前身份暂无待办。可以从项目总览查看论断和证据。</p>'}</section>`;
}

function cardRow(card, linked, checklist) {
  const source = paper(card.paper);
  const table = card.table ? ` · 表 ${card.table.number}` : '';
  const related = checklist?.flatMap(item => item.supports?.includes(card.id) ? [item.label] :
    item.partialSupport?.includes(card.id) ? [`${item.label}（部分）`] : []);
  const support = related ? `<div class="candidate-support"><strong class="metadata">支持的核验项</strong>${related.length ?
    `<ul>${related.map(label => `<li>${h(label)}</li>`).join('')}</ul>` : '<p class="metadata muted">暂无匹配项。</p>'}</div>` : '';
  return `<li class="card"><div class="row"><strong>${h(source.title)} · PDF 第 ${card.page} 页${table}</strong><span class="metadata muted">${h(card.source)}</span>${button('打开并高亮原文','pdf',card.id)}${canEdit() ? button(linked ? '取消绑定' : '确认绑定','bind',card.id) : ''}</div><p class="quote">${h(card.quote)}</p><p class="metadata muted">${h(card.context)} · PDF 版本 ${h(source.sha256.slice(0,12))}</p>${support}</li>`;
}

function itemRow(item, historical) {
  const status = {missing:'缺证据', pending:'待核验', verified:'已核验'}[item.status];
  const evidence = item.bound[0];
  const additions = item.status === 'missing' && !historical && canEdit() ? button('查看候选', 'candidates', item.id) : '';
  const review = !historical && allowedReview() && item.status === 'pending' ? button('核验此项','verify',item.id) : '';
  return `<li class="check-row" id="check-${h(item.id)}" tabindex="-1"><div><span class="metadata muted">${h(item.kind)}</span> <strong>${h(item.label)}</strong></div><div class="check-actions"><span class="check-status ${item.status}">${status}</span>${evidence ? button('看原文','pdf',evidence) : ''}${additions}${review}</div></li>`;
}

function claimStart(claim, checklist) {
  const missing = checklist.filter(item => item.status === 'missing');
  const gap = state.gaps?.[claim.id];
  return `<section class="claim-start" aria-labelledby="claim-next"><h4 id="claim-next">下一步</h4><div class="next">${nextStep()}</div>
    ${missing.length || gap ? `<h4>还缺的证据</h4>${gap ? `<p class="gap-note">审核意见 · ${h(gap)}</p>` : ''}
      ${missing.length ? `<ul class="missing-items">${missing.map(item => `<li><span class="metadata muted">${h(item.kind)}</span> ${h(item.label)}</li>`).join('')}</ul>` : ''}` : '<p class="muted">该论断的必需证据均已绑定。</p>'}</section>`;
}

function candidatePanel(checklist, cards) {
  const item = checklist.find(entry => entry.id === candidateItem);
  const shown = item ? cards.filter(card => item.options.includes(card.id)) : cards;
  const groups = groupCandidates(shown);
  return `<details class="evidence-disclosure" id="candidate-evidence"${item ? ' open' : ''}>
    <summary id="candidate-title">候选证据 <span class="metadata muted">${cards.length} 处</span></summary>
    ${item ? `<div class="panel-head candidate-filter"><p>只看「${h(item.label)}」</p>${button('查看全部候选', 'all-candidates')}</div>` : ''}
    ${groups.length ? `<ul class="cards">${groups.map(group => {
      const [first] = group;
      if (group.length === 1) return cardRow(first, false, checklist);
      const groupId = group.map(card => card.id).sort().join(',');
      return `<li><details class="candidate-group" data-group="${h(groupId)}"><summary>
        ${h(paper(first.paper).title)} · PDF 第 ${first.page} 页 · 表 ${first.table.number}
        <span class="metadata muted">${group.length} 条重叠或重复摘录</span></summary>
        <ul class="cards">${group.map(card => cardRow(card, false, checklist)).join('')}</ul></details></li>`;
    }).join('')}</ul>` : `<p class="muted empty-state">${item ? '该项暂无可直接绑定的候选证据。' : '暂无未绑定的候选证据。'}</p>`}</details>`;
}

function historyPanel() {
  return `<details class="panel" id="review-history"><summary>改动与审核记录 <span class="metadata muted">${state.log.length} 条</span></summary><ol class="log">${state.log.map(event => `<li><time>${h(event.time.slice(0,16).replace('T',' '))}</time><strong>${h(event.actor)} · ${h(event.label)}</strong>${event.detail ? ` · ${h(event.detail)}` : ''}</li>`).join('') || '<li>项目暂无改动记录</li>'}</ol></details>`;
}

function modelPanel() {
  const labels = {idle:'待提取', complete:'已完成', failed:'提取失败'};
  const pending = modelState.papers.some(row => row.status === 'idle');
  return `<details class="panel extraction"${modelState.papers.some(row => row.status === 'failed') ? ' open' : ''}>
    <summary>逐篇提取 <span class="metadata muted">${modelState.papers.filter(row => row.status === 'complete').length} / ${modelState.papers.length} 篇完成</span></summary>
    <p class="metadata muted">${h(modelState.provider)}</p>${pending && canEdit() ? button('提取合成报告','extract') : ''}
    <ul class="checks">${modelState.papers.map(row => `<li class="check-row"><div><strong>${h(row.title)}</strong><p class="metadata muted">${labels[row.status]} · ${row.count} 处摘录 · ${row.attempts} 次尝试${row.error ? ` · ${h(row.error)}` : ''}</p></div>${row.status === 'failed' && canEdit() ? button('仅重试此篇','extract',row.id) : ''}</li>`).join('')}</ul></details>`;
}

async function readDemo() {
  const response = await fetch(stateUrl, {cache: 'no-store'});
  if (!response.ok) throw new Error('无法读取演示状态。');
  ({sample,state,modelState} = await response.json());
}

function versionDiff(edition, claim) {
  const previous = state.versions.find(item => item.number === edition.number - 1);
  if (!previous) return '';
  const old = previous.bindings[claim.id] ?? [];
  const current = edition.bindings[claim.id] ?? [];
  const revisions = [
    ...old.filter(id => !current.includes(id)).map(id => ({id, tag: 'del', label: '移除'})),
    ...current.filter(id => !old.includes(id)).map(id => ({id, tag: 'ins', label: '新增'})),
  ];
  return `<details class="evidence-disclosure"><summary>与 v${previous.number} 对比</summary>${
    revisions.length ? `<ul class="cards">${revisions.map(({id, tag, label}) => {
      const card = sample.cards.find(entry => entry.id === id);
      return `<li class="card"><strong>${label}</strong><${tag} class="quote">${h(card.quote)}</${tag}>${button('打开并高亮原文', 'pdf', id)}</li>`;
    }).join('')}</ul>` : '<p class="muted">这条论断的证据绑定与上一版一致。</p>'
  }</details>`;
}

function render(preserve = true) {
  const disclosures = ['#candidate-evidence','#review-history','#model-panel details'];
  const opened = preserve ? disclosures.map(selector => main.querySelector(selector)?.open) : [];
  const openedGroups = preserve ? new Set([...main.querySelectorAll('.candidate-group[open]')].map(group => group.dataset.group)) : new Set();
  const historical = state.versions.find(item => item.number === version);
  const intro = `<section class="intro"><div class="title"><h1>${work ? '我的工作' : '项目总览'}</h1><span class="status">${historical ? `v${version} · 已合并` : statusLabels[state.status]}</span></div><p class="muted">3.2.1 合成材料示例 · 3 篇报告</p></section>`;
  if (work) {
    main.innerHTML = intro + workView();
    return;
  }
  const bindings = historical?.bindings ?? state.bindings;
  const claim = sample.claims.find(item => item.id === selected);
  const selection = bindings[claim.id] ?? [];
  const checklist = historical ? historical.checks?.[claim.id] : state.checks[claim.id];
  const cards = sample.cards.filter(card => card.claim === claim.id);
  const bound = cards.filter(card => selection.includes(card.id));
  const versions = state.versions.map(item => `<option value="${item.number}"${version === item.number ? ' selected' : ''}>v${item.number} · 已合并</option>`).join('');
  main.innerHTML = `${intro}
    <section class="panel"><div class="panel-head"><h2>章节论断与证据</h2><label>查看版本 <select id="versions"><option value="0">当前工作区</option>${versions}</select></label></div>
    <div class="bones" aria-label="章节鱼骨图">${sample.claims.map(item => {
      const items = historical ? historical.checks?.[item.id] : state.checks[item.id];
      const missingCount = items?.filter(entry => entry.status === 'missing').length;
      const pendingCount = items?.filter(entry => entry.status === 'pending').length;
      const label = missingCount ? `缺证 ${missingCount} 项` : pendingCount ? `待核验 ${pendingCount} 项` : items ? `${items.length} 项已核验` : '历史绑定';
      return `<button class="bone" data-action="pick" data-code="${h(item.id)}" aria-controls="claim-detail" aria-expanded="${item.id === selected}"><strong>${h(item.title)}</strong><small>${label} · ${(bindings[item.id] ?? []).length} 处绑定</small></button>`;
    }).join('')}</div>
    <section class="details" id="claim-detail" tabindex="-1" aria-labelledby="claim-title"><h3 id="claim-title">${h(claim.title)}</h3>
    ${historical ? versionDiff(historical, claim) : claimStart(claim, checklist)}
    <p class="banner error" role="status">${h(message)}</p><p class="claim">${h(claim.text)}</p>
    <div class="bound-evidence"><h4>已绑定证据 <span class="metadata muted">${bound.length} 处</span></h4>
    ${bound.length ? `<ul class="cards">${bound.map(card => cardRow(card, true)).join('')}</ul>` : '<p class="muted empty-state">还没有为这条论断绑定证据。</p>'}</div>
    ${!historical ? candidatePanel(checklist, cards.filter(card => !selection.includes(card.id))) : ''}
    <section class="item-review"><h4>逐项核验</h4>
    ${checklist ? `<ul class="checks">${checklist.map(item => itemRow(item,historical)).join('')}</ul>` : '<p class="muted">该版本合并时保存了证据绑定。逐项核验记录从新版开始保存。</p>'}
    ${allowedReview() ? `<div class="next"><input id="gap-note" aria-label="缺少的证据" maxlength="300" placeholder="补充其他证据缺口">${button('标为证据不足','flag',claim.id)}</div>` : ''}</section></section></section>
    <div id="model-panel">${modelPanel()}</div>${historyPanel()}`;
  disclosures.forEach((selector, index) => {
    if (opened[index] !== undefined) main.querySelector(selector)?.toggleAttribute('open', opened[index]);
  });
  main.querySelectorAll('.candidate-group').forEach(group => {group.open = openedGroups.has(group.dataset.group);});
}

function focusAt(id) {
  const target = document.getElementById(id);
  target?.focus({preventScroll:true});
  target?.scrollIntoView({block:'start'});
}

function applyRoute() {
  if (!sample) return;
  const [page, claim] = location.hash.slice(1).split('/');
  const taskTarget = page === 'overview' && sample.claims.some(item => item.id === claim);
  work = page === 'work';
  if (taskTarget) selected = claim;
  version = 0;
  message = '';
  candidateItem = null;
  document.getElementById(work ? 'mywork' : 'overview').setAttribute('aria-current','page');
  document.getElementById(work ? 'overview' : 'mywork').removeAttribute('aria-current');
  render(false);
  if (taskTarget) focusAt('claim-detail');
  else window.scrollTo(0,0);
}

function navigate(path) {
  if (location.hash === `#${path}`) applyRoute();
  else location.hash = path;
}

async function openPdf(cardId) {
  const card = sample.cards.find(item => item.id === cardId);
  const source = paper(card.paper);
  const currentRun = ++pdfRun;
  const body = document.getElementById('pdfbody');
  document.getElementById('pdftitle').textContent = `${source.title} · PDF 第 ${card.page} 页`;
  body.textContent = '正在加载 PDF…';
  pdfDialog.showModal();
  try {
    const pdfjs = await import('./vendor/pdf.min.mjs');
    pdfjs.GlobalWorkerOptions.workerSrc = new URL('./vendor/pdf.worker.min.mjs', import.meta.url).href;
    const documentPdf = await pdfjs.getDocument({url: `/demo/pdf/${source.file}`, isEvalSupported: false}).promise;
    const page = await documentPdf.getPage(card.page);
    const viewport = page.getViewport({scale: 1.45});
    const frame = document.createElement('div');
    const canvas = document.createElement('canvas');
    frame.className = 'canvas-frame';
    canvas.width = Math.ceil(viewport.width);
    canvas.height = Math.ceil(viewport.height);
    frame.append(canvas);
    await page.render({canvasContext: canvas.getContext('2d'), viewport}).promise;
    if (currentRun !== pdfRun) return;
    for (const [x0,y0,x1,y1] of card.rects) {
      const hit = document.createElement('span');
      hit.className = 'pdf-hit';
      Object.assign(hit.style,{left:`${x0*100}%`,top:`${y0*100}%`,width:`${(x1-x0)*100}%`,height:`${(y1-y0)*100}%`});
      frame.append(hit);
    }
    body.replaceChildren(frame);
    frame.querySelector('.pdf-hit')?.scrollIntoView({block:'center'});
  } catch {
    if (currentRun === pdfRun) body.textContent = 'PDF 加载失败，请关闭后重试。';
  }
}

main.addEventListener('change', event => {
  if (event.target.id === 'versions') { version = Number(event.target.value); candidateItem = null; render(false); }
});
main.addEventListener('click', async event => {
  const control = event.target.closest('button[data-action]');
  if (!control) return;
  const {action, code} = control.dataset;
  message = '';
  if (action === 'pick') {
    selected = code;
    candidateItem = null;
    if (!version) window.history.replaceState(null, '', `#overview/${code}`);
    render(false);
    document.querySelector('.bone[aria-expanded="true"]').focus();
    return;
  }
  if (action === 'work') { navigate('work'); return; }
  if (action === 'pdf') { await openPdf(code); return; }
  if (action === 'check') { focusAt(`check-${code}`); return; }
  if (action === 'candidates' || action === 'all-candidates') {
    candidateItem = action === 'candidates' ? code || null : null;
    render();
    document.getElementById('candidate-evidence').open = true;
    focusAt('candidate-title');
    return;
  }
  control.disabled = true;
  try {
    const response = await fetch(stateUrl, {method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({action, role:roleControl.value, revision:state.revision, card:code,
        paper:action === 'extract' ? code : undefined,
        claim:action === 'flag' ? code : selected, item:action === 'verify' ? code : undefined,
        note:document.getElementById('gap-note')?.value})});
    const data = await response.json();
    if (!response.ok) {
      if (response.status === 409) await readDemo();
      throw new Error(data.error);
    }
    ({sample,state,modelState} = data);
    if (action === 'bind' && candidateItem && state.checks[selected].find(item => item.id === candidateItem)?.status !== 'missing') candidateItem = null;
  } catch (error) { message = error.message || '操作失败，请重试。'; }
  render(action !== 'extract');
  if (['extract','bind','revise','submit','return','approve','merge'].includes(action) || message) focusAt('claim-detail');
  else if (action === 'verify') focusAt(`check-${code}`);
});
roleControl.addEventListener('change', () => {version=0;message='';candidateItem=null;render(false);});
document.getElementById('mywork').addEventListener('click', () => navigate('work'));
document.getElementById('overview').addEventListener('click', () => navigate('overview'));
window.addEventListener('hashchange', applyRoute);
document.getElementById('closepdf').addEventListener('click', () => pdfDialog.close());
pdfDialog.addEventListener('close', () => {pdfRun++;});

try {
  await readDemo();
  selected = sample.claims[0].id;
  applyRoute();
} catch { main.textContent = '无法读取试用项目，请确认本机 ReviewGit 服务运行中。'; }
