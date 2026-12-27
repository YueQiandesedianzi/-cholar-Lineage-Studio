'use strict';

// Local library only. No Zotero index or unapproved analysis enters the team journal.
const study = {
  legacy: false,
  projectOnly: false,
  q: '',
  collection: '',
  start: 0,
  items: [],
  collections: [],
  mode: 'research',
  modes: new Map(),
  rows: [],
  slot: 'I',
  edits: new Map(),
};
const activePaper = () => papers.find((p) => p.id === paperId);
const currentRow = () => study.rows.find((r) => r.slot === study.slot) || study.rows[0];
const studyRef = (row) => [project.project_id, paperId, row.slot, row.revision].join('/');
const isEditorial = (s) => ['lead', 'closing'].includes(s?.plan?.role) && !s.plan.cases.length;
const byNode = (id) => project.sections.find((s) => s.id === id);
const nodeLabel = (s) => '　'.repeat(Math.max(0, (s.level || 1) - 1)) + s.title;
const authorYear = (p) => [p.authors, p.year].filter(Boolean).join(' · ');
const approved = () => cards.filter((c) => c.status === 'verified');
const subTitle = (label) => `<div class="kicker">${esc(label)}</div>`;
const openPdf = (p) =>
  /^[A-Z0-9]{8}$/.test(p.attachment || '')
    ? `<a class="link" href="zotero://open-pdf/library/items/${p.attachment}">在 Zotero 打开 ${ico('out', 'sm')}</a>`
    : '';
async function fetchStudy(next) {
  if (next === 'read') {
    study.rows = [];
    if (!activePaper()) return;
    const info = await api('/api/reading/' + paperId + '?mode=all');
    study.all = info.rows;
    study.coverage = info.coverage;
    setReadingMode(study.modes.get(paperId) || study.mode);
    study.dsh = info.dsh;
    study.slot = currentRow().slot;
  }
  if (next !== 'book' || study.legacy || study.projectOnly) return;
  const { q, start, collection } = study;
  try {
    const [data, folders] = await Promise.all([
      api('/api/zotero/items?' + new URLSearchParams({ q, start, collection })),
      api('/api/zotero/collections'),
    ]);
    Object.assign(study, data, { collections: folders, error: '' });
  } catch (e) {
    Object.assign(study, { items: [], collections: [], error: e.message });
  }
}

function studyLibrary() {
  const local = study.projectOnly;
  const list = local ? papers : study.items;
  const error = !local && study.error;
  return `<section class="study">
    <div class="pair"><div class="row"><span class="zmark">Z</span><h2>从 Zotero 选择论文</h2></div>${local ? '' : tag(error ? '未连接' : '本机 · 只读', !!error)}</div>
    <div class="pair"><div class="studyTabs">${button('studyBooks:all', '本机文献库', local ? '' : 'active')}${button('studyBooks:project', '项目文献 · ' + papers.length, local ? 'active' : '')}</div>${button('inspectTerms', '项目术语库', 'btn compact')}</div>
    ${
      local
        ? '<p class="meta">保留选用时的原文。文献更新后重新选用，可与旧版分别核验。</p>'
        : error
          ? `<div class="stack"><p>${esc(error)}</p><div class="row">${button('studyBooks:all', '重新连接', 'btn primary')}${button('studyBooks:project', '查看已选文献')}</div></div>`
          : `<form class="studySearch" id="studySearch">
    <select id="zcollection" aria-label="Zotero 分类">${option('', '全部分类', study.collection)}${study.collections.map((c) => option(c.key, c.name, study.collection)).join('')}</select>
    <input id="zquery" aria-label="检索论文" placeholder="输入标题或作者" maxlength="180" value="${esc(study.q)}">
    <button type="submit" class="btn">搜索</button></form>`
    }
    ${
      error
        ? ''
        : `<div class="bookTable"><div class="bookRow meta"><span>论文 / 作者</span><span>年份</span><span>${local ? '来源' : '使用情况'}</span><span></span></div>
    ${
      list
        .map(
          (
            p,
          ) => `<div class="bookRow"><div><b>${esc(p.title)}</b><small>${esc(p.authors || '未标作者')}${local && p.captured ? ' · ' + esc(timeLabel(p.captured)) : ''}</small></div>
    <span>${esc(p.year || '—')}</span><span>${local ? tag(p.kind === '全文索引' ? 'PDF 索引' : p.kind || '本机存档') : p.used ? tag('已选用') : '—'}</span>${button(local ? 'studyOpen:' + p.id : 'studyPick:' + p.key, (local ? '继续核验' : p.used ? '检查更新' : '选用并核验') + ico('arrow', 'sm'), 'link')}</div>`,
        )
        .join('') ||
      `<p class="pad">${local ? '还没选过论文，请从本机文献库选择。' : '没有找到论文，可更换关键词或分类。'}</p>`
    }</div>
    ${!local && (study.start || study.more) ? `<div class="row">${button('studyMove:-20', '上一页', 'btn', !study.start)}${button('studyMove:20', '下一页', 'btn', !study.more)}</div>` : ''}`
    }
    <div class="pair"><small>选用时保存 PDF 索引或摘要到本机。不会更改 Zotero 原库。</small>${button('studyLegacy', '旧项目维护', 'link')}</div>
  </section>`;
}

const readingModes = {
  research: ['原始研究 · IMRaD', [
    ['I', '引言', '要回答什么问题？', '研究背景、缺口与目标'],
    ['M', '方法', '怎样检验？', '对象、样本、对照、实验条件'],
    ['R', '结果', '实际观察到什么？', '指标、数值、单位与比较对象'],
    ['D', '讨论', '作者怎样解释？', '解释、其他可能性与边界'],
  ]],
  review: ['叙述性综述', [
    ['01', '问题与范围', '这篇综述要解释什么？', '研究问题、术语、覆盖范围'],
    ['02', '主题与共识', '哪些工作相互支持？', '主题、代表性案例与原始出处'],
    ['03', '分歧与证据', '结论为什么不同？', '比较条件、相反发现、作者评价'],
    ['04', '边界与展望', '还有什么没有解决？', '局限、未决问题与研究建议'],
  ]],
  systematic: ['系统综述', [
    ['01', '检索', '针对什么问题检索？', '数据库、策略、日期与范围'],
    ['02', '纳排', '如何筛选？', '纳排标准、筛选流程与数量'],
    ['03', '偏倚', '哪些因素影响可信度？', '偏倚来源、工具和评估结果'],
    ['04', '综合', '研究能否合并？', '综合方法、效应量与异质性'],
    ['05', '确定性', '结论有多可靠？', '证据等级、局限和适用条件'],
  ]],
};
function setReadingMode(mode) {
  study.mode = mode;
  if (paperId) study.modes.set(paperId, mode);
  const rows = study.all || [];
  study.rows = [...rows.filter((r) => !r.mode || r.mode === mode), ...rows.filter((r) => r.mode === 'common')];
  study.slot = currentRow()?.slot || 'I';
}
function modeControls() {
  return `<div class="studyTabs">${Object.entries(readingModes).map(([id, [label]]) =>
    button('studyMode:' + id, label, study.mode === id ? 'active' : '')).join('')}</div>`;
}
function studyTemplate() {
  const fields = [...readingModes[study.mode][1], ['Fig.', '图与图注', '哪一幅图能支持结论？', '图号、分图、图注与原文']];
  return `<section class="study">
  <div class="pair"><h2>按论文类型阅读</h2>${button(papers.length ? 'go:read' : 'go:book', (papers.length ? '开始核验' : '选择论文') + ico('arrow', 'sm'), 'btn primary')}</div>
  ${modeControls()}
  <div class="spec"><div class="specLine meta"><span></span><span>阅读重点</span><span>核对问题</span><span>记录内容</span></div>
  ${fields.map(([key, name, question, fields]) => `<div class="specLine"><strong>${key}</strong><h3>${name}</h3><b>${question}</b><span>${fields}</span></div>`).join('')}</div>
  <div class="pair"><p class="muted">按问题找原句，保留原文顺序。缺失可留空。${study.mode === 'systematic' ? '这是阅读提纲，不覆盖完整 PRISMA 清单。' : '图中数值需打开原图确认。'}</p>${button('go:outline', '查看写作大纲 ↗', 'link')}</div></section>`;
}

function quoteOptions(row, quote) {
  if (!row.choices?.some((q) => q !== quote)) return '';
  return `<details class="quoteOptions"><summary>查看其他候选原句</summary>
    ${row.choices.map((q, i) => q === quote ? '' :
      button('studyChoice:' + i, esc(q), 'altQuote')).join('')}</details>`;
}

function readerState(row) {
  return study.edits.get(studyRef(row)) || { quote: row.quote, claim: row.claim, note: '' };
}
function retainFields() {
  const row = currentRow();
  if (!row || !$('#claim')) return;
  study.edits.set(studyRef(row), {
    quote: readerState(row).quote,
    claim: $('#claim').value,
    note: $('#feedback').value,
  });
}
function studyReader() {
  const p = activePaper(),
    row = currentRow();
  if (!p || !row)
    return `<div class="study"><h2>先从 Zotero 选一篇论文</h2><div>${button('go:book', '打开文献库', 'btn primary')}</div></div>`;
  const t = p.full_text || p.abstract || '',
    edit = readerState(row),
    { quote, claim } = edit;
  const at = quote ? t.indexOf(quote) : -1,
    confirmed =
      row.card_id &&
      getCard(row.card_id)?.status === 'verified' &&
      row.quote === quote &&
      claim === row.claim;
  const figure = row.slot.startsWith('F');
  return `<section class="study readDesk"><div class="pair">
  <div><h2>${esc(p.title)}</h2><div class="meta">${esc([authorYear(p), study.coverage || p.kind || '项目存档'].filter(Boolean).join('　·　'))}</div></div>
  <div class="row"><select id="readingMode" aria-label="论文类型">${Object.entries(readingModes).map(([id,[label]]) => option(id,label,study.mode)).join('')}</select>${openPdf(p)}${button('studyBooks:project', '切换论文')}</div></div>
  <div class="readSplit">
  <article><div class="pair"><h3>论文原文</h3><div class="row">${button('studyQuote', '用选中文字替换高亮', 'link')}${p.attachment ? button('studyPdf', '查看 PDF 原图', 'btn compact') : ''}</div></div>
  <div id="pdfPreview" hidden></div>
  <div id="articleText" tabindex="0">${at === -1 ? esc(t) : esc(t.slice(0, at)) + '<mark>' + esc(quote) + '</mark>' + esc(t.slice(at + quote.length))}</div></article>
  <aside><div class="pair"><h3>AI 分析与核验</h3>${tag(study.rows.filter((r) => r.card_id && getCard(r.card_id)?.status === 'verified').length + ' / ' + study.rows.length + ' 已确认')}</div>
  <div class="studyTabs">${study.rows.map((r) => button('studySlot:' + r.slot, esc(r.name) + (getCard(r.card_id)?.status === 'verified' ? ' ✓' : ''), row === r ? 'active' : '')).join('')}</div>
  <div class="pair"><b>${esc(row.goal)}</b>${at >= 0 ? button('inspectQuote', '分析句子', 'link') : ''}</div>
  ${quoteOptions(row, quote)}
  ${figure ? '<small>模型只能读到图注。请打开 PDF 原图，核对分图、图例和坐标轴。</small>' : ''}
  ${at === -1 ? note('请在左侧选一段原文，再点击「用选中文字替换高亮」。') : ''}
  <div class="analysisText"><div class="pair"><span class="meta">${esc(row.engine && quote === row.quote ? (row.engine === 'DSH' ? 'DSH 分析' : '人工转述') : '待分析')}</span>
  ${study.dsh ? button('studyReview:analyze', claim ? '按建议重新分析' : '请 DSH 分析', 'link', at < 0) : '<small>DSH 未配置，可手写</small>'}</div>
  <textarea aria-label="分析或人工转述" id="claim" placeholder="对照原文填写转述，保留条件和单位" rows="4" maxlength="2000">${esc(claim)}</textarea></div>
  ${study.dsh ? '<small>点击分析时，仅将高亮原文、字段要求和本次建议发给配置的模型。</small>' : ''}
  ${row.notes.length ? `<details><summary>已保存 ${row.notes.length} 条建议</summary>${row.notes.map((n) => `<p>${esc(n.actor)} · ${esc(timeLabel(n.at))}　${esc(n.text)}</p>`).join('')}</details>` : ''}
  <div class="advice"><input id="feedback" placeholder="给这条分析提建议" aria-label="修改建议" value="${esc(edit.note)}" maxlength="400">${button('studyReview:suggest', '保存建议', 'btn', at < 0)}</div>
  <label class="choice"><input id="agreeQuote" type="checkbox">我已核对${figure ? '图注和原图' : '高亮原文'}，确认转述准确</label>
  <div class="pair">${button('studyReview:approve', ico('check', 'sm') + (confirmed ? ' 确认修订' : ' 确认本项'), 'btn primary', true)}
  ${confirmed ? button('go:outline', '用于写作大纲 →', 'link confirmedOnly') : button('studyNext', '下一项 →', 'link')}</div>
  ${confirmed ? `<div class="advice confirmedOnly"><select id="readingSection" aria-label="目标章节">${project.sections.map((s) => option(s.id, nodeLabel(s), sid)).join('')}</select>${button('studyAssign:' + row.card_id, '引用到正文', 'btn', !project.sections.length)}</div>` : ''}
  </aside></div></section>`;
}
// Load the viewer only on request. The PDF stays local and entirely outside model input.
let previewPdf = null,
  previewPage = 1;
function clearStudyPdf() {
  if (previewPdf) previewPdf.destroy().catch(() => {});
  previewPdf = null;
}
async function drawStudyPdf(n) {
  const host = $('#pdfPreview');
  const pdfPage = await previewPdf.getPage(n);
  const unit = pdfPage.getViewport({ scale: 1 });
  const scale = Math.min(2.3, 2300 / Math.max(unit.width, unit.height));
  const viewport = pdfPage.getViewport({ scale });
  const canvas = document.createElement('canvas');
  canvas.width = Math.ceil(viewport.width);
  canvas.height = Math.ceil(viewport.height);
  canvas.setAttribute('aria-label', '原图所在 PDF 第 ' + n + ' 页');
  await pdfPage.render({ canvasContext: canvas.getContext('2d'), viewport }).promise;
  previewPage = n;
  host.innerHTML = `<div class="pair">${button('studyTurn:-1', '上一页', 'link', n <= 1)}<span class="meta">第 ${n} / ${previewPdf.numPages} 页</span>${button('studyTurn:1', '下一页', 'link', n >= previewPdf.numPages)}</div><div class="pdfViewport"></div><p class="meta">${esc(readerState(currentRow()).quote)}</p>`;
  host.querySelector('.pdfViewport').append(canvas);
}
async function toggleStudyPdf() {
  const host = $('#pdfPreview'),
    trigger = $('[data-act="studyPdf"]');
  if (!host.hidden) {
    clearStudyPdf();
    host.hidden = true;
    host.replaceChildren();
    $('#articleText').hidden = false;
    $('[data-act="studyQuote"]').hidden = false;
    trigger.textContent = '查看 PDF 原图';
    alignQuote();
    return;
  }
  trigger.textContent = '读取中…';
  try {
    const response = await fetch('/api/reading/' + paperId + '/pdf', {
      cache: 'no-store',
      headers: { 'X-ReviewGit-Preview': '1' },
    });
    if (!response.ok) throw Error((await response.json()).error);
    const js = await import('/demo/assets/vendor/pdf.min.mjs');
    js.GlobalWorkerOptions.workerSrc = typeof Uint8Array.prototype.toHex === 'function'
      ? '/demo/assets/vendor/pdf.worker.min.mjs' : '/static/pdf-worker-compat.mjs';
    previewPdf = await js.getDocument({
      data: new Uint8Array(await response.arrayBuffer()),
      isEvalSupported: false,
      disableFontFace: typeof Uint8Array.prototype.toBase64 !== 'function',
      maxImageSize: 24000000,
    }).promise;
    const normalize = (t) => t.toLowerCase().replace(/[^a-z0-9\u3400-\u9fff]/g, '');
    const needle = normalize(readerState(currentRow()).quote).slice(0, 18);
    let found = 0;
    if (needle)
      for (let n = 1; n <= Math.min(80, previewPdf.numPages); n++) {
        const pdfPage = await previewPdf.getPage(n);
        const text = await pdfPage.getTextContent();
        if (normalize(text.items.map((v) => v.str).join('')).includes(needle)) {
          found = n;
          break;
        }
      }
    await drawStudyPdf(found || 1);
    if (!found) toast('未定位到对应文字，请翻页核对原图。');
    $('#articleText').hidden = true;
    $('[data-act="studyQuote"]').hidden = true;
    host.hidden = false;
    trigger.textContent = '返回原文';
  } catch (err) {
    clearStudyPdf();
    trigger.textContent = '查看 PDF 原图';
    throw Error(
      '预览失败，请在 Zotero 打开附件。' + (err.message.includes('Zotero') ? err.message : ''),
    );
  }
}
function alignQuote() {
  const box = $('#articleText'),
    mark = $('#articleText mark');
  if (mark && box && mark.offsetTop + mark.offsetHeight > box.clientHeight)
    box.scrollTop = Math.max(0, mark.offsetTop - box.clientHeight * 0.35);
}
async function readReview(op) {
  if (!person) {
    settings();
    return;
  }
  const row = currentRow(),
    edit = readerState(row);
  const data = {
    actor: person,
    slot: row.slot,
    revision: row.revision,
    action: op,
    quote: edit.quote,
    checked: $('#agreeQuote').checked,
    claim: $('#claim').value,
    note: $('#feedback').value,
  };
  if (op === 'analyze') toast('正在分析高亮部分…');
  let res;
  const inputs = [$('#claim'), $('#feedback')];
  try {
    inputs.forEach((el) => (el.readOnly = true));
    res = await api('/api/reading/' + paperId, data);
  } finally {
    inputs.forEach((el) => (el.readOnly = false));
  }

  study.edits.delete(studyRef(row));
  // A saved suggestion should not discard an unsent manual rewrite.
  if (op === 'suggest') {
    study.edits.set(studyRef({ ...row, revision: row.revision + 1 }), {
      quote: edit.quote,
      claim: data.claim,
      note: data.note,
    });
  }
  await load();
  toast(
    op === 'approve'
      ? '已确认，可用于大纲或正文'
      : op === 'suggest'
        ? '建议已记录'
        : res.cached
          ? '已复用本机分析'
          : '请核对分析后勾选确认',
  );
}

const roleNames = { lead: '开篇', argument: '论证', closing: '小结' };
function rootOf(node) {
  while (node?.parent_id) node = byNode(node.parent_id);
  return node;
}
function treeNumbers() {
  const counts = new Map(),
    paths = new Map();
  for (const s of project.sections) {
    const key = s.parent_id || 0,
      nth = (counts.get(key) || 0) + 1;
    counts.set(key, nth);
    paths.set(s.id, (paths.get(key) ? paths.get(key) + '.' : '') + nth);
  }
  return paths;
}
function caseDetail(c) {
  const card = getCard(c.source);
  if (!card || card.status !== 'verified') return note('原句已变化或撤回，请重新核验。');
  const paper = papers.find((p) => p.id === card.paper_id);
  return `<div class="exampleLine"><p>${esc(card.claim)} ${button('card:' + c.source, '[' + c.source + ']', 'link')}</p>
    <small>${esc((paper && authorYear(paper)) || card.paper_title || card.title || '')}${c.figure ? '　·　' + esc(c.figure) : ''}</small>${c.caption ? `<p class="caption">${esc(c.caption)}</p>` : ''}</div>`;
}
function planDetail(node) {
  const plan = node.plan;
  if (!plan)
    return `<div class="stack"><h2>${esc(node.title)}</h2><p>把本节拆成开篇、论证和小结。每个论证段可以引用多篇论文。</p><div class="row">${button('studyNew:sub:' + node.id, '＋ 新增小节')}${button('studyNew:para:' + node.id, '＋ 新增段落', 'btn primary')}</div>
 ${button('chapterOpen:' + node.id, '打开全文 ↗', 'link')}</div>`;
  const lines = [
    ['观点', plan.point],
    ['文献转述', plan.cases.map(caseDetail).join('')],
    ['评价', plan.assessment],
    ['衔接', plan.bridge],
  ];
  return `<div class="pair">${tag(roleNames[plan.role])}${button('studyEdit:' + node.id, ico('write', 'sm') + ' 编辑段落计划', 'link')}</div><h2>${esc(node.title)}</h2>
  ${lines.map(([label, text]) => (text ? `<div class="planLine"><b>${label}</b>${label === '文献转述' ? text : `<p>${esc(text)}</p>`}</div>` : '')).join('')}
  <div class="pair"><small>${esc(plan.author)} · ${esc(timeLabel(plan.at))}</small>${button('studyStart:' + node.id, '进入全文写作 ' + ico('arrow', 'sm'), 'btn primary')}</div>`;
}
function planPage() {
  const node = byNode(study.node) || section() || project.sections[0],
    root = rootOf(node),
    numbers = treeNumbers();
  const heads = project.sections.filter((s) => !s.parent_id);
  const within = project.sections.filter((s) => rootOf(s) === root && s !== root);
  return `<section class="study"><div class="pair"><h2>${esc(title())}</h2>${button('studyNew:root', '＋ 新建章', 'link')}</div>
 <div class="chapterNav">${heads.map((s, i) => button('studyNode:' + s.id, `<small>${String(i + 1).padStart(2, '0')}</small>${esc(s.title)}`, root === s ? 'active' : '')).join('')}</div>
 ${
   !node
     ? '先创建第一章。'
     : `<div class="planSplit"><div class="outlineList"><div class="pair"><b>${esc(root.title)} · 章节结构</b><div class="row">${button('studyNew:sub:' + root.id, '＋ 小节', 'link')}${button('studyNew:para:' + root.id, '＋ 段落', 'link')}</div></div>
 ${
   within
     .map(
       (
         s,
       ) => `<div class="nodeRow ${node.id === s.id ? 'selected' : ''} ${s.plan ? 'leaf' : ''}" style="--level:${Math.min(4, s.level - 2)}">
 ${button('studyNode:' + s.id, `<span>${numbers.get(s.id)}</span> ${esc(s.title)}`, 'nodeButton')}
 ${s.plan ? `<small>${roleNames[s.plan.role]}${s.plan.cases.length ? ' · ' + s.plan.cases.length + ' 引用' : ''}</small>` : button('studyNew:para:' + s.id, '＋ 段落', 'link')}</div>`,
     )
     .join('') || '<p class="muted">还没有小节或段落。</p>'
 }
 </div><aside class="planDetail">${planDetail(node)}</aside></div>`
 }</section>`;
}
function caseEditor(c = {}) {
  return `<div class="caseEdit"><div class="advice">
 <select name="source" aria-label="已核验原句">${option('', '选择已确认的文献原句', '')}${approved()
   .map((v) =>
     option(v.id, `[${v.id}] ${v.paper_title || v.title || ''} · ${v.field} · ${v.claim}`, c.source),
   )
   .join('')}</select>${button('studyRemove', '移除', 'link')}</div>
 <div class="figureEdit"><input aria-label="原图号" name="figure" value="${esc(c.figure || '')}" maxlength="80" placeholder="原图号（选填）">
 <input aria-label="图注" name="caption" maxlength="900" value="${esc(c.caption || '')}" placeholder="图注（选填）"></div></div>`;
}
function planEditor(old = {}, parent, para) {
  if (!person) return settings();
  const p = old.plan || {},
    changed = !!old.id;
  const area = (key, label, hint, limit = 1200) =>
    `<label>${label}<textarea rows="2" name="${key}" maxlength="${limit}" placeholder="${hint}">${esc(p[key] || '')}</textarea></label>`;
  const fields = para
    ? `<label>段落用途<select name="role">${Object.entries(roleNames)
        .map(([id, name]) => option(id, name, p.role || 'argument'))
        .join('')}</select></label>
 ${area('point', '观点', '这个段落要说清楚什么？')}
 <div><div class="pair"><b>文献转述</b>${button('studyCase', '＋ 添加案例', 'link', !approved().length)}</div>
 <div id="cases">${(p.cases || []).map(caseEditor).join('')}</div>
 <small>${approved().length ? '仅转述可留空图号和图注。图注示例　图 2. 强度恢复。（a）不同温度下的拉伸曲线。改编自 [1]。' : '暂无已确认的原句，可先保存观点。'}</small></div>
 ${area('assessment', '评价', '结果支持什么、受哪些条件限制？')}
 ${area('bridge', '衔接', '与前后段的联系', 800)}`
    : '';
  form(
    (changed ? '修改' : '新增') + (para ? '段落' : parent ? '小节' : '章节'),
    (parent ? subTitle(byNode(parent).title) : '') +
      input('title', para ? '段落标题' : '标题', old.title) +
      fields,
    team ? '保存并共享' : '保存',
    async (data) => {
      const body = { title: data.get('title') };
      if (!team) body.actor = person;
      if (para) {
        const cases = data
          .getAll('source')
          .map((id, i) => ({
            source: +id,
            figure: data.getAll('figure')[i],
            caption: data.getAll('caption')[i],
          }));
        if (cases.some((c) => !c.source)) throw Error('请为每条案例选择原句，或移除空行。');
        body.plan = {
          role: data.get('role'),
          point: data.get('point'),
          bridge: data.get('bridge'),
          assessment: data.get('assessment'),
          cases,
        };
      }
      if (changed) Object.assign(body, { id: old.id, previous: p, old_title: old.title });
      else if (parent) body.parent_id = parent;
      const result = team
        ? await exchangeTeam(changed ? 'plan' : 'section', body)
        : await api('/api/sections' + (changed ? '/' + old.id : ''), body, changed ? 'PUT' : 'POST');
      study.node = old.id || result.id;
      await load();
    },
  );
  $('#cases')?.addEventListener('click', (e) => {
    if (e.target.closest('[data-act="studyRemove"]')) e.target.closest('.caseEdit').remove();
  });
}

function historyPage() {
  const numbers = treeNumbers(),
    events = eventsForProject(),
    copies = drafts();
  const verbs = { submit: '送审', review: '通过', merge: '合入', comment: '评论' };
  const tree = project.sections
    .map((s) => {
      const changes = events.filter((e) => e.section_id === s.id);
      const last = new Map();
      if (s.plan) last.set(s.plan.author, { actor: s.plan.author, label: '规划', at: s.plan.at });
      for (const e of changes)
        last.set(e.actor, {
          actor: e.actor,
          label: e.verdict === 'request_changes' ? '退回' : verbs[e.action],
          at: e.at,
        });
      const mine = copies.find((d) => d.section_id === s.id);
      if (mine) last.set(person, { actor: person, label: '本机草稿', at: mine.time });
      const text = project.blocks
        .filter((b) => b.content.section_id === s.id)
        .map((b) => b.content.text)
        .join(' ');
      return `<div class="versionLine ${s.level === 1 ? 'major' : s.plan ? 'leaf' : ''}" style="--level:${Math.min(4, s.level - 1)}">
  <div>${button('chapterOpen:' + s.id, `<span>${numbers.get(s.id)}</span> ${esc(s.title)}`, 'nodeButton')}
  ${text && !s.plan ? `<div class="clipText">${formatText(text.slice(0, 100))}</div>` : ''}</div>
  <div class="row">${[...last.values()].map((v) => `<div class="byline" title="${esc(timeLabel(v.at))}">${portrait(v.actor)}<b>${esc(v.actor)}</b> ${esc(v.label)} <small>${esc(timeLabel(v.at))}</small></div>`).join('')}</div>
  ${changes.length ? button('studyHistory:' + s.id, '记录 ' + changes.length + ' ↗', 'link') : ''}
  </div>`;
    })
    .join('');
  return `<section class="study"><div class="pair"><h2>${esc(title())}</h2><div class="row">
 ${button('studyHistory:0', '时间线')}${button('studyRanking', '改动量')}${button('tag', '命名版本')}${button('export:' + project.head, '导出正文', 'btn primary', !project.blocks.length || !report.ok)}</div></div>
 <div class="versionTree">${tree || '还没有章节。'}</div>
 <details><summary>固定版本 · 已合入正文 · 其他导出</summary>${versions()}</details></section>`;
}
async function studyAction(kind, id, num) {
  switch (kind) {
    case 'studyLegacy':
      study.legacy = true;
      render();
      break;
    case 'studyBooks':
    case 'studyMove':
      study.projectOnly = id === 'project';
      study.legacy = false;
      study.start = kind === 'studyMove' ? Math.max(0, study.start + Number(id)) : 0;
      await fetchStudy('book');
      navigate('book');
      break;
    case 'studyPick':
    case 'studyOpen': {
      const target = kind === 'studyPick' ? (await api('/api/zotero/select', { key: id })).id : +id;
      if (kind === 'studyPick') papers = await api('/api/papers');
      study.slot = 'I';
      paperId = target;
      await fetchStudy('read');
      navigate('read');
      break;
    }
    case 'studyMode':
      retainFields();
      setReadingMode(id);
      render();
      break;
    case 'studyChoice':
      return changeQuote(currentRow().choices[+id]);
    case 'studySlot':
    case 'studyNext':
      study.slot =
        kind === 'studySlot'
          ? id
          : study.rows[(study.rows.indexOf(currentRow()) + 1) % study.rows.length].slot;
      render();
      break;
    case 'studyQuote': {
      const sel = window.getSelection(),
        box = $('#articleText'),
        quote = sel.toString().trim();
      if (
        !quote ||
        !box.contains(sel.anchorNode) ||
        !box.contains(sel.focusNode) ||
        Array.from(quote).length > 1800 ||
        !box.textContent.includes(quote)
      )
        throw Error('请在论文原文中选择不超过 1800 字的连续内容。');
      return changeQuote(quote);
    }
    case 'studyPdf':
      return toggleStudyPdf();
    case 'studyTurn':
      return drawStudyPdf(previewPage + Number(id));
    case 'studyReview':
      return readReview(id);
    case 'studyAssign':
      chooseChapter(+$('#readingSection').value);
      trayOpen = true;
      return action('assign:' + id);
    case 'studyNode':
      study.node = +id;
      render();
      break;
    case 'studyNew':
      return planEditor({}, +num || null, id === 'para');
    case 'studyEdit':
      return planEditor(byNode(+id), byNode(+id).parent_id, true);
    case 'studyCase':
      $('#cases').insertAdjacentHTML('beforeend', caseEditor());
      break;
    case 'studyStart':
      chooseChapter(+id);
      readOnlyMain = false;
      if (!draft.text && !draft.time && !draft.mr_id && !draft.block_key) {
        const plan = section().plan,
          clauses = [plan.point];
        for (const c of plan.cases) {
          const ref = getCard(c.source);
          if (!ref || !evidence().includes(ref)) throw Error('所选原句已变动，请先核验。');
          clauses.push(ref.claim + '[证据 #' + ref.id + ']');
          draft.proofs[ref.id] = ref.revision;
        }
        draft.text = clauses.concat(plan.assessment, plan.bridge).filter(Boolean).join('');
        if (draft.text) stash();
      }
      navigate('write');
      break;
    case 'studyHistory':
      return form(
        '修订时间线',
        '<div id="secondaryDock">' + timelineView(+id) + '</div>',
        '关闭',
        async () => {},
      );
    case 'studyRanking':
      return form(
        '成员贡献',
        '<div id="secondaryDock">' + rankingView() + '</div>',
        '关闭',
        async () => {},
      );
  }
}

document.addEventListener('mousedown', (e) => {
  if (e.target.closest('[data-act="studyQuote"]')) e.preventDefault();
});
document.addEventListener('submit', (e) => {
  if (e.target.id !== 'studySearch') return;
  e.preventDefault();
  study.q = $('#zquery').value;
  study.collection = $('#zcollection').value;
  guarded(() => studyAction('studyBooks', 'all'));
});
document.addEventListener('input', (e) => {
  if (['claim', 'feedback'].includes(e.target.id)) {
    retainFields();
    if (e.target.id === 'claim') {
      $('#agreeQuote').checked = false;
      document
        .querySelectorAll('.confirmedOnly')
        .forEach((btn) => (btn.hidden = e.target.value !== currentRow().claim));
    }
  }
  if (['claim', 'agreeQuote'].includes(e.target.id)) {
    $('[data-act="studyReview:approve"]').disabled =
      !$('#agreeQuote').checked || !$('#claim').value.trim() || !$('#articleText mark');
  }
});

function changeQuote(quote) {
  const row = currentRow();
  const before = readerState(row);
  if (before.quote === quote) return;
  if ((before.claim || before.note) &&
      !window.confirm('换原句后需重新填写转述和建议。已确认的引用会保留，继续吗？')) return;
  if (row.quote === quote) study.edits.delete(studyRef(row));
  else study.edits.set(studyRef(row), { quote, claim: '', note: '' });
  render();
}

document.addEventListener('change', (ev) => {
  if (ev.target.id === 'readingMode') guarded(() => studyAction('studyMode', ev.target.value));
});
