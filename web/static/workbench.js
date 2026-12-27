'use strict';

const shapes = {
  tree: '<path d="M4 3v16h4M4 8h4M10 4h11v6H10zM10 15h11v6H10z"/>',
  format: '<rect x="4" y="3" width="16" height="18" rx="2"/><path d="M8 8h8M8 12h8M8 16h5"/>',
  outline: '<path d="M5 5v14h4M5 11h4M11 9h9v4h-9zM11 17h9v4h-9zM3 3h6v3H3z"/>',
  read: '<path d="M4 4h16v16H4zM12 4v16M6 9h4m-4 4h4m4 0 1.5 1.5L18 10"/>',
  task: '<rect x="4" y="4" width="16" height="17" rx="3"/><path d="M8 4V2m8 2V2M8 12l3 3 5-6"/>',
  write:
    '<path d="M14 4H5a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2h13a2 2 0 0 0 2-2v-8M16 7l2 2m-9 6 1-4 9-9 3 3-9 9Z"/>',
  book: '<path d="M12 6C8 3 5 4 2 4v15c4-1 7 0 10 2 3-2 6-3 10-2V4c-3 0-6-1-10 2Zm0 0v15"/>',
  review:
    '<path d="M4 4h16a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H9l-6 4v-4a2 2 0 0 1-2-2V6a2 2 0 0 1 3-2Z M7 11l3 3 7-6"/>',
  version: '<path d="M3 7a10 10 0 1 1-1 8M3 2v6h6m3 0v5l4 2"/>',
  arrow: '<path d="M4 12h16m-6-6 6 6-6 6"/>',
  reset: '<path d="M3 9a9 9 0 1 1 1 8M3 3v6h6"/>',
  check: '<path d="M4 12l5 5L20 6"/>',
  down: '<path d="M3 16v5h18v-5M12 2v14m-6-6 6 6 6-6"/>',
  signal: '<path d="M3 18v-3m6 3v-7m6 7V8m6 10V4"/>',
  quote: '<path d="M10 6H4v7h5l-3 6M20 6h-6v7h5l-3 6"/>',
  file: '<path d="M5 2h9l5 5v15H5ZM13 2v6h6M9 12h6m-6 4h5"/>',
  out: '<path d="M5 19 19 5M7 5h12v12"/>',
};
const ico = (n, s = '') =>
  '<svg aria-hidden="true" class="ic ' +
  s +
  '" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" viewBox="0 0 24 24">' +
  shapes[n === 'sync' ? 'signal' : n] +
  '</svg>';
const esc = (t) =>
  String(t)
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#39;');

const $ = (q) => document.querySelector(q);
const pages = {
  tree: '项目树',
  task: '项目首页',
  book: '文献库',
  format: '阅读模板',
  read: '原文核验',
  outline: '写作大纲',
  write: '全文写作',
  review: '审核',
  version: '协作与版本',
  sync: '团队同步',
};
const statusNames = {
  pending: '待核验',
  verified: '已核验',
  rejected: '已驳回',
  open: '待审核',
  approved: '待合入',
  needs_changes: '需修改',
  merged: '已合入',
  closed: '已关闭',
};
const button = (action, label, mode = 'btn', disabled = false) =>
  `<button type="button" class="${mode}" data-act="${esc(action)}" ${disabled ? 'disabled' : ''}>${label}</button>`;
const tag = (label, warning = false) =>
  `<span class="tag ${warning ? 'amber' : ''}">${esc(label)}</span>`;
const option = (value, label, selected) =>
  `<option value="${esc(value)}" ${value === selected ? 'selected' : ''}>${esc(label)}</option>`;
const note = (msg) => `<div class="pad warn">${esc(msg)}</div>`;
const uid = () =>
  Array.from(crypto.getRandomValues(new Uint8Array(16)), (b) => b.toString(16).padStart(2, '0')).join(
    '',
  );
const pane = $('#stage');
let project,
  cards = [],
  papers = [],
  templates = [],
  tags = [],
  report;
let sid,
  cardId,
  paperId,
  blockKey,
  mr,
  filter = 'all',
  savedPoint,
  timer,
  busy = false;
let page = Object.hasOwn(pages, location.hash.slice(1)) ? location.hash.slice(1) : 'tree';
const active = () =>
  project.reviews.filter((r) => ['open', 'approved', 'needs_changes'].includes(r.status));
const section = () => project.sections.find((s) => s.id === sid);
const chapterBlocks = () => project.blocks.filter((b) => b.content.section_id === sid);
const evidence = () => cards.filter((c) => c.status === 'verified' && c.section_ids.includes(sid));
const title = () => project.title || '未命名综述';
const getCard = (id) => cards.find((c) => c.id === Number(id));
const reviewUrl = (id) => '/api/merge-requests/' + id;

function read(key, backup = null) {
  try {
    return JSON.parse(localStorage.getItem(key)) ?? backup;
  } catch {
    return backup;
  }
}
let person = read('reviewgit.identity', {}).me || '';
function toast(message) {
  $('#msg').textContent = message;
  clearTimeout(timer);
  timer = setTimeout(() => ($('#msg').textContent = ''), 4400);
}
async function api(url, body, method = body ? 'POST' : 'GET') {
  const response = await fetch(url, {
    method,
    cache: 'no-store',
    headers: body ? { 'Content-Type': 'application/json' } : {},
    body: body ? JSON.stringify(body) : undefined,
  });
  const result = await response.json().catch(() => null);
  if (!response.ok || !result)
    throw Object.assign(Error(result?.error || '请求失败，请检查连接并重试'), {
      status: response.status,
    });
  return result;
}
function download(filename, blob) {
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = filename;
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 15000);
}
async function guarded(fn) {
  if (busy) return;
  busy = true;
  $('.panel').setAttribute('aria-busy', 'true');
  try {
    await fn();
  } catch (e) {
    const message = e instanceof TypeError ? '无法完成请求，请检查本地服务后重试。' : e.message;
    if ($('#modal').open) {
      $('#modal-error').textContent = message;
    } else {
      $('#notice').innerHTML = note(message);
      toast(message);
    }
  } finally {
    busy = false;
    $('.panel').removeAttribute('aria-busy');
  }
}

// Index drafts by database and author. Never replace the version another tab just saved.
const prefix = () => `reviewgit.draft.${project.project_id}.${encodeURIComponent(person)}.`;
const memory = new Map();
let draft = null;
function drafts() {
  const items = new Map();
  try {
    for (let i = 0; i < localStorage.length; i++) {
      const key = localStorage.key(i);
      if (key?.startsWith(prefix())) {
        const value = read(key);
        if (value?.key === key) items.set(key, value);
      }
    }
  } catch {
    /* private browsing may disable localStorage */
  }
  for (const [k, v] of memory) if (k.startsWith(prefix())) items.set(k, v);
  // A period can be part of a byline. Prefix matches alone do not establish ownership.
  return [...items.values()]
    .filter((value) => value.author === person && value.project_id === project.project_id)
    .sort((a, b) => b.time - a.time);
}
function stash(changed = true) {
  if (changed) {
    draft.time = Date.now();
    draft.request_id = uid();
    delete draft.outbox;
  }
  const prev = read(draft.key);
  if (prev && prev.revisionId !== draft.revisionId) {
    const selection = focused();
    draft.key = prefix() + uid();
    if (selection) selection.key = draft.key;
    toast('另一页也保存了草稿，两份已分别保留在「项目首页」。');
  }
  draft.revisionId = uid();
  try {
    localStorage.setItem(draft.key, JSON.stringify(draft));
    memory.delete(draft.key);
  } catch {
    memory.set(draft.key, draft);
  }
  const hint = $('#savehint');
  if (hint) hint.textContent = savedStatus();
}
function savedStatus() {
  if (memory.has(draft.key)) return '仅暂存在当前页面，请下载草稿后再关闭';
  if (draft.outbox) return '送审回执待核对，可重试同一请求';
  return draft.time ? '草稿已存此浏览器' : '输入后自动保存到此浏览器';
}
window.addEventListener('beforeunload', (event) => {
  if (memory.size) {
    event.preventDefault();
    event.returnValue = true;
  }
});
function forget(copy) {
  memory.delete(copy.key);
  try {
    if (read(copy.key)?.revisionId === copy.revisionId) localStorage.removeItem(copy.key);
  } catch {
    /* stored in memory */
  }
}
function makeDraft(item, request = null) {
  const content = item?.content || {};
  return {
    key: prefix() + uid(),
    author: person,
    project_id: project.project_id,
    section_id: sid,
    section_title: section().title,
    block_key: item?.key ?? null,
    old_hash: item?.hash ?? null,
    text: content.text || '',
    proofs: { ...content.proofs },
    mr_id: request?.id ?? null,
    feedback: request?.reviews.flatMap((r) => r.comments.map((c) => c.body)).slice(-1)[0] || '',
  };
}
function chooseChapter(id, preferred = null) {
  focusPart = null;
  sid = id;
  cardId = evidence()[0]?.id;
  const block = chapterBlocks().find((b) => b.key === preferred) || chapterBlocks()[0];
  blockKey = block?.key ?? null;
  draft =
    drafts().find((d) => d.section_id === sid && !d.mr_id && d.block_key === blockKey) ||
    (section() ? makeDraft(block) : null);
}
function openDraft(copy) {
  focusPart = null;
  readOnlyMain = false;
  draft = copy;
  sid = draft.section_id;
  blockKey = draft.block_key;
  const id = citations(draft.text)[0];
  cardId = id ? Number(id) : evidence()[0]?.id;
  navigate('write');
}
function citations(text) {
  return [...new Set([...text.matchAll(/\[证据 #([1-9]\d*)\]/g)].map((m) => m[1]))];
}
function outdated() {
  if (!section() || section().title !== draft.section_title) return true;
  if (draft.mr_id) {
    const current = active().find((r) => r.id === draft.mr_id);
    return (
      !current ||
      (team &&
        (draft.old_hash !== current.proposal.hash ||
          (current.preview.conflict_count &&
            draft.resolved_against !== current.preview.changes[0].ours_hash)))
    );
  }
  const current = chapterBlocks().find((b) => b.key === draft.block_key);
  return draft.block_key ? draft.old_hash !== current?.hash : chapterBlocks().length > 0;
}
async function load() {
  const chosen = project ? null : read('reviewgit.team');
  if (chosen || page === 'sync' || team) {
    linked = await api('/api/team');
    if (
      team &&
      (!linked.linked ||
        team.binding !== linked.binding ||
        team.project.project_id !== linked.project.project_id)
    ) {
      credential = '';
      throw Error('团队连接已变化。请先保存草稿，再重新打开工作台。');
    }
    if (linked.linked && (team || chosen === linked.project.project_id)) {
      team = linked;
      person = team.member;
    }
  }
  const result = team
    ? [team.project, team.cards, team.papers, [], team.tags, { ok: true }]
    : await Promise.all(
        [
          '/api/workspace',
          '/api/cards',
          '/api/papers',
          '/api/templates',
          '/api/tags',
          '/api/consistency',
        ].map((url) => api(url)),
      );
  if (project && project.project_id !== result[0].project_id)
    throw Error('当前数据库已切换。请下载未送审的草稿后重新打开工作台。');
  [project, cards, papers, templates, tags, report] = result;
  if (!section() && !(draft && page === 'write')) chooseChapter(project.sections[0]?.id);
  if (!draft && section()) chooseChapter(sid);
  if (!papers.some((p) => p.id === paperId)) paperId = papers[0]?.id;
  if (!getCard(cardId)) cardId = cards.find((c) => c.status === 'pending')?.id || cards[0]?.id;
  if (draft && !draft.time && !draft.mr_id && (!focused() || page !== 'write') && section())
    chooseChapter(sid, blockKey);
  if (page === 'review') {
    const id = mr?.id ?? active()[0]?.id;
    mr = team ? teamReview(id) : id ? await api(reviewUrl(id)) : null;
  }
  if (team && ['read', 'format'].includes(page)) page = 'book';
  if (!team) await fetchStudy(page);
  if (page === 'tree') await ProjectTree.fetchData();
  render();
}
function navigate(next) {
  if (page === 'write' && next !== 'write' && $('#body')) savedPoint = $('#body').selectionStart;
  if (next !== 'book') study.legacy = false;
  page = next;
  history.replaceState(null, '', '#' + page);
  render();
  pane.focus({ preventScroll: true });
  if (page === 'write' && $('#body') && savedPoint != null)
    $('#body').setSelectionRange(savedPoint, savedPoint);
}
function render() {
  clearStudyPdf();
  $('#root').dataset.page = page;
  $('#identity').textContent = person ? '署名 · ' + person : '设置署名';
  $('#page').textContent = ['write', 'review'].includes(page)
    ? team
      ? '上次同步 · ' + memberTime(team.synced)
      : title()
    : pages[page];
  $('#status').textContent = team
    ? (offline ? '同步未确认 · 缓存 v' : '团队稿 v') + project.head
    : '本地项目 · 主干 #' + project.head;
  $('#update').classList.remove('tag');
  $('#update').textContent = team ? '同步更新' : '刷新';
  $('#scope').textContent = team
    ? '团队稿 · 上次同步 ' + memberTime(team.synced) + ' · 项目树草稿保存在本机'
    : '本地项目 · 署名仅用于记录，未连接远端仓库';
  $('#identity').dataset.act = team ? 'go:sync' : 'settings';
  $('#classic').hidden = $('#tryDemo').hidden = !!team;
  $('.intro h1').textContent = team ? title() : '和同伴一起写文献综述';
  $('.intro p').textContent = team
    ? '写完本章后送审。点「同步更新」取回同伴的稿件、意见和合入结果。'
    : '从 Zotero 选论文，对照原文核验分析，按大纲一起写作、审稿和导出。';
  $('#notice').innerHTML = report.ok
    ? ''
    : `<div class="pad warn">工作数据与历史有差异，已阻止覆盖。请先<a href="/api/backup/db">下载备份</a>，再<a href="/api/consistency" target="_blank" rel="noopener">对照两份内容</a>。</div>`;
  $('#nav').innerHTML = `<div class="proj"><span class="meta">当前项目</span><b>${esc(title())}</b></div>
 ${Object.entries(pages)
   .filter(([key]) => !team || !['read', 'format'].includes(key))
   .map(
     ([key, label]) =>
       `<button data-act="go:${key}" ${page === key ? 'aria-current="page"' : ''}>${ico(key)}${label}${key === 'review' && active().length ? `<span class="count">${active().length}</span>` : ''}</button>`,
   )
   .join('')}
 <div class="person"><div class="meta">${esc(person || '还未署名')}</div>${team ? button('leaveTeam', '切回本机项目', 'link') : button('settings', '项目与署名', 'link')}</div>`;
  pane.innerHTML = {
    tree: ProjectTree.mount,
    task: home,
    write: studioView,
    book: team ? sharedLibrary : study.legacy ? library : studyLibrary,
    format: studyTemplate,
    read: studyReader,
    outline: planPage,
    review: studioView,
    version: historyPage,
    sync: syncPage,
  }[page]();
  if (page === 'tree') ProjectTree.ready();
  if (page === 'read') alignQuote();
  if (page === 'write' && draft) showBindings();
  if (page === 'write' || page === 'review') alignReading();
}
function nextAction() {
  if (!person)
    return [
      title(),
      '首次使用',
      '从一篇论文开始',
      '打开本机 Zotero，选一篇论文，逐项核对原文和分析。',
      'go:book',
      '从 Zotero 选文献',
      0,
    ];
  if (team) {
    const collision = active().find((r) => r.author === person && r.preview.conflict_count);
    if (collision)
      return [
        collision.title,
        '待对照',
        '同一段有两份修改',
        '对照你的送审稿和团队稿，保留需要的文字后重新送审。',
        'review:' + collision.id,
        '对照两份稿件',
        0,
      ];
  }
  const todo =
    active().find((r) => r.author === person && r.status === 'needs_changes') ||
    active().find(
      (r) =>
        !r.preview?.conflict_count &&
        (r.status === 'approved' || (r.author !== person && r.status === 'open')),
    );
  const draftList = drafts();
  const pending = cards.filter((c) => c.status === 'pending');
  if (todo) {
    const merge = todo.status === 'approved',
      back = todo.status === 'needs_changes';
    return [
      todo.title,
      statusNames[todo.status],
      merge ? '检查修改，决定是否合稿' : back ? '查看审核意见' : '核对正文和原文',
      merge
        ? '审核已通过，合入后才会更新团队稿。'
        : `${todo.author} 的第 ${todo.id} 号审稿单。${back ? '打开后按意见修改并重新送审。' : '确认数值、比较对象和实验条件。'}`,
      'review:' + todo.id,
      merge ? '查看修订' : '打开审稿单',
      merge ? 2 : back ? 0 : 1,
    ];
  }
  if (draftList.length) {
    const d = draftList[0];
    return [
      d.section_title,
      '浏览器草稿',
      d.outbox ? '确认上次送审结果' : '继续写这一章',
      d.outbox
        ? '可以安全重试同一份稿件。'
        : d.text.slice(0, 90) || '补上正文和出处，交给另一位成员审核。',
      'draft:' + d.key,
      '打开草稿',
      0,
    ];
  }
  if (!project.sections.length)
    return [title(), '准备中', '建好第一章', '先给文章列一个简短的目录。', 'addSection', '新建章节', 0];
  if (!papers.length)
    return [
      title(),
      '新项目',
      team ? '为第一章共享原句' : '从 Zotero 选择论文',
      team
        ? '选择章节，填写可供同伴核对的出处和逐字摘录。'
        : '按引言、方法、结果、讨论核验原句，单独核对图与图注。',
      'go:book',
      team ? '共享原句' : '打开文献库',
      0,
    ];
  if (pending.length)
    return [
      pending[0].field,
      '待核验',
      '核对下一条原句',
      pending[0].claim,
      'card:' + pending[0].id,
      '核对原文',
      0,
    ];
  if (active().length)
    return [
      active()[0].title,
      '已送审',
      '等待另一位成员核验',
      team ? '提醒同伴同步更新并打开审稿单。审核通过后即可合入。' : '审核通过后，由主编合入本地团队稿。',
      'review:' + active()[0].id,
      '查看送审稿',
      1,
    ];
  const merged = project.reviews.find((r) => r.status === 'merged');
  if (merged && project.blocks.length)
    return [
      merged.title,
      '已合入',
      '核对并导出团队稿',
      '查看合入后的正文和引用，下载指定版本。',
      'go:version',
      '查看版本',
      3,
    ];
  if (!evidence().length)
    return [
      section().title,
      '待补证',
      '为段落选择文献',
      '列出段落观点，关联几篇已核验的研究，再写下自己的评价。',
      cards.some((c) => c.status === 'verified') ? 'go:outline' : 'go:book',
      cards.some((c) => c.status === 'verified') ? '规划段落' : '核对文献',
      0,
    ];
  return [
    section().title,
    '待写作',
    '写下第一句有出处的结论',
    `本章已关联 ${evidence().length} 条已核验证据。在句末插入出处，再交给另一位成员审核。`,
    'go:write',
    '开始写作',
    0,
  ];
}
function home() {
  if (!report.ok)
    return '<div class="card focus"><h2>先核对工作数据和历史的差异</h2><p>已保留两份内容。请下载备份，按仓库的数据保护指南在副本上处理。</p><a href="/api/backup/db" class="btn primary">下载备份</a></div>';
  const [chapter, status, heading, desc, action, caption, step] = nextAction();
  const steps = [
    ['book', team ? '共享原文' : '核验文献', team ? '查看团队的引用' : 'Zotero 与原文对照'],
    ['outline', '规划段落', '组织观点、案例和图注'],
    ['write', '协作写作', '对照全文修改和互审'],
    ['version', '合稿导出', '保留版本与参考原文'],
  ];
  return `<div class="steps">${steps.map(([key, name, tip], i) => button('go:' + key, `<span>${ico(key)} 0${i + 1}</span><b>${name}</b><small>${tip}</small>`, 'stepLink')).join('')}</div>
  <div class="grid"><div class="stack">
 <div class="card focus"><div class="pair"><b>${esc(chapter)}</b>${tag(status, step === 0)}</div>
 <h2>${esc(heading)}</h2><p class="muted line">${esc(desc)}</p>
 ${button(action, caption + ico('arrow', 'sm'), 'btn primary')}</div>
 ${
   drafts().length
     ? `<div class="box"><h3>我的草稿</h3>${drafts()
         .map(
           (d) =>
             `<div class="pair taskline"><div><b>${esc(d.section_title)}</b><div class="meta">${esc(new Date(d.time).toLocaleString())} · ${d.text.length} 字</div></div>${button('draft:' + d.key, '继续写', 'link')}</div>`,
         )
         .join('')}</div>`
     : ''
 }
 <div class="box"><div class="pair"><h3>项目进度</h3>${team ? button('go:sync', '团队动态', 'link') : button('settings', '项目设置', 'link')}</div>
 ${[
   [
     'write',
     '章节正文',
     project.sections.filter((s) => project.blocks.some((b) => b.content.section_id === s.id)).length +
       ' / ' +
       project.sections.length +
       ' 项已入稿',
   ],
   [
     'book',
     '文献与出处',
     (team ? '已共享 ' : papers.length + ' 篇 · ') +
       cards.filter((c) => c.status === 'verified').length +
       ' 条已核验',
   ],
   ['review', '待处理审核', active().length + ' 份'],
 ]
   .map(
     ([key, name, n]) =>
       `<div class="pair taskline">${button('go:' + key, name, 'link')}<span class="meta">${n}</span></div>`,
   )
   .join('')}</div></div>
 <aside class="box example">${
   person || team || project.blocks.length
     ? `<div class="pair"><h3>章节进度</h3>${button('go:write', '查看全文 ↗', 'link')}</div>
 ${
   project.sections
     .map((ch) => {
       const waiting = active().some((r) =>
         eventsForProject().some((e) => e.mr_id === r.id && e.section_id === ch.id),
       );
       const done = project.blocks.some((b) => b.content.section_id === ch.id);
       return `<div class="pair taskline">${button('chapterOpen:' + ch.id, esc(nodeLabel(ch)), 'link')}${tag(waiting ? '送审中' : done ? '已合入' : '待写', waiting)}</div>`;
     })
     .join('') || '还没有章节。'
 }
 <p class="meta mt">${team ? '上次同步 ' + esc(memberTime(team.synced)) : '私有仓库连接后，可与同伴跨电脑协作。'}</p>${button('go:sync', team ? '同步与团队动态 ↗' : '连接团队 ↗', 'link')}`
     : `<div class="pair"><h3>一句结论，怎么查出处？</h3>${tag('合成示例')}</div>
 <div class="sample"><b>综述正文</b><p>处理组的拉伸强度高于对照组。<span class="ref">[1]</span></p></div>
 <div class="src"><b>[1] 对应的论文原句</b><p>合成试验 A 中，处理组的拉伸强度为 8.4&nbsp;MPa，对照组为 6.0&nbsp;MPa，测试温度为 23&nbsp;°C。</p></div>
 <a href="/demo/#overview" class="btn mt">试一次原文核对 ${ico('arrow', 'sm')}</a>`
 }</aside></div>`;
}

function chooser() {
  return `<div class="pair"><select id="chapter" aria-label="选择章节">${project.sections.map((c) => option(c.id, nodeLabel(c), sid)).join('')}</select>${button('addSection', '＋ 新建章节', 'link')}</div>`;
}
function source(card) {
  if (!card) return note('暂时没有匹配的原句。');
  const paper = papers.find((p) => p.id === card.paper_id);
  const text = paper?.full_text || paper?.abstract || '',
    excerpt = card.excerpt || '';
  const pos = excerpt ? text.indexOf(excerpt) : -1;
  const match =
    pos < 0
      ? ''
      : esc(text.slice(0, pos)) +
        '<mark>' +
        esc(excerpt) +
        '</mark>' +
        esc(text.slice(pos + excerpt.length));
  return `<div class="stack gap8"><div class="pair"><b>证据 #${card.id}</b>${tag(statusNames[card.status] || card.status, card.status !== 'verified')}</div>
 <h4>${esc(card.paper_title)}</h4><div class="meta">${esc([paper?.year, paper?.doi, card.field].filter(Boolean).join(' · '))}</div>
 <div class="src source">${esc(excerpt || '暂无摘录')}</div>
 ${
   team
     ? '<small>由成员核对后共享，仅含摘录。请结合来源判断适用范围。</small>'
     : `<details><summary>${pos >= 0 ? '找到原句 · 查看上下文' : '未找到原句'}</summary>
 <div class="source">${match || esc(text || '尚未导入原文')}</div></details>`
 }</div>`;
}
function editor() {
  if (!draft)
    return `<div class="stack"><h2>先给正文建一个章节</h2>${button('addSection', '新建章节', 'btn primary')}</div>`;
  const options = evidence();
  const card = options.find((c) => c.id === cardId) || options[0];
  const blocks = chapterBlocks();
  const stale = outdated();
  const part = focused();
  return `<div class="stack editPane">
 ${chooser()}
 ${blocks.length > 1 ? `<label>正文段落<select id="block">${blocks.map((b, i) => option(b.key, `第 ${i + 1} 段 · ${b.content.text?.slice(0, 24) || '空段落'}`, blockKey)).join('')}</select></label>` : ''}
 <div class="pair"><div class="byline">${portrait(person, true)}<b>${esc(person || '我')}</b>${draft.mr_id ? '修订 #' + draft.mr_id : '本机编辑'}</div>
 <div class="row">${button('expand', largeEditor ? '恢复对照' : '放大编辑', 'link')}
 <button type="button" class="btn compact" data-act="tray" aria-expanded="${trayOpen}" aria-controls="proofTray">${trayOpen ? '收起出处' : '查看出处 ' + options.length}</button></div></div>
 ${draft.feedback ? note('审核意见　' + draft.feedback) : ''}
 ${draft.resolved_against && !stale ? `<div class="box stack"><h3>已合入的团队稿</h3><p class="prose">${esc(blocks.find((b) => b.hash === draft.resolved_against)?.content.text)}</p><small>请把需要保留的文字合到下方。重新送审后仍需同伴审核。</small></div>` : ''}
 ${
   stale
     ? `${note('目录、正文或原审稿单已更新。草稿保留在这里，请对照后再决定如何修改。')}
 ${
   section()
     ? `<details open class="box"><summary>当前团队稿</summary>${blocks.map((b) => `<p class="prose">${esc(b.content.text)}</p>`).join('') || '当前章节还没有正文。'}
 ${draft.mr_id && team && teamReview(draft.mr_id)?.status !== 'merged' ? button('review:' + draft.mr_id, '重新对照送审稿', 'btn mt') : blocks.length <= 1 ? button('rebase', '保留原稿并另存为新版草稿', 'btn mt') : ''}</details>`
     : ''
 }`
     : ''
 }
 <div class="pair"><label for="body"><b>${part ? '第 ' + (part.index + 1) + ' 段' : '正文'}</b></label>${part ? button('whole', '编辑完整正文', 'link') : ''}<small id="savehint" role="status">${savedStatus()}</small></div>
 <textarea class="editor" id="body" placeholder="写下结论，在句末点击「查看出处」插入出处。">${esc(editorValue())}</textarea>
 <div class="pair"><div id="bindings"></div>
 <div class="row">${button('inspectDraft', '逐句检查', 'link')}${button('inspectTerms', '查术语', 'link')}</div></div>
 <div class="row">${button('submit', draft.outbox ? '重试送审' : draft.mr_id ? '修改后重新送审' : '提交审核', 'btn primary', stale || !report.ok)}
 ${button('download', '下载草稿', 'btn')}${draft.time ? button('discard', '移除草稿', 'link') : ''}</div>
 <small>${part ? '送审会包含同一正文块中其他未提交的修改。' : ''}${team ? '送审后同步给同伴。审核并合入后才会更新团队正文。' : '送审保存在本地项目。合并前，团队稿保持原样。'}</small>
 <aside class="box stack" id="proofTray" ${trayOpen ? '' : 'hidden'}><div class="pair"><h3>本章出处</h3>${button('go:book', '选择文献', 'link')}</div>
 ${
   card
     ? `<select id="citeCard" aria-label="选择已核验证据">${options.map((c) => option(c.id, '#' + c.id + ' · ' + c.field + ' · ' + c.paper_title, card.id)).join('')}</select>
 <p class="prose">${esc(card.excerpt)}</p>
 <div class="pair">${button('insert:' + card.id, '在光标处插入出处', 'btn weak compact')}<details><summary>核对来源</summary>${source(card)}</details></div>`
     : `<p class="muted">先在「文献库」核对原句并关联本章。</p>${button('go:book', '为本章补证', 'btn primary')}`
 }
 </aside></div>`;
}
function showBindings() {
  const box = $('#bindings');
  if (!box) return;
  const ids = citations(draft.text);
  box.innerHTML = ids.length
    ? ids
        .map((id) => {
          const card = evidence().find((c) => String(c.id) === id);
          const ok = card && draft.proofs[id] === card.revision;
          return `<div class="pair">${button('card:' + id, '回查 #' + esc(id), 'link')}${ok ? tag('已关联原文') : card ? button('rebind:' + id, '重新核对出处', 'btn compact amber') : tag('证据需重新核验或挂载', true)}</div>`;
        })
        .join('')
    : isEditorial(section())
      ? '<small>作者自己的开篇或小结可独立送审。转述研究发现时请补引用。</small>'
      : '<small>还没有引用。把光标放在结论后，插入一条已核验的出处。</small>';
}
function submitData() {
  const proofs = {};
  for (const id of citations(draft.text)) {
    const c = evidence().find((item) => String(item.id) === id);
    if (!c || c.revision !== draft.proofs[id])
      throw Error('请重新核对证据 #' + id + '，并确认已关联本章');
    proofs[id] = c.revision;
  }
  if (
    (!Object.keys(proofs).length && !isEditorial(section())) ||
    !draft.text.replace(/\[证据 #\d+\]/g, '').trim()
  )
    throw Error('送审需要正文和至少一条已核验的出处');
  const { request_id, author, project_id, section_id, section_title, block_key, old_hash, text, mr_id } =
    draft;
  return {
    ...(draft.resolved_against ? { resolved_against: draft.resolved_against } : {}),
    request_id,
    author,
    project_id,
    section_id,
    section_title,
    block_key,
    old_hash,
    text,
    mr_id,
    proofs,
  };
}
async function submit() {
  if (!person) {
    settings();
    return;
  }
  if (!draft.request_id) stash();
  // Freeze the exact payload for a safe retry if the server commits but the response is lost.
  const copy = draft;
  if (!copy.outbox) copy.outbox = submitData();
  stash(false);
  const token = copy.request_id;
  const { request_id, author, project_id, ...payload } = copy.outbox;
  if (author !== person || project_id !== project.project_id) throw Error('草稿与当前项目或作者不一致');
  const response = await (
    team ? exchangeTeam('submit', payload, request_id) : api('/api/writing/submit', copy.outbox)
  ).catch((error) => {
    if ($('#savehint')) $('#savehint').textContent = '未确认送审成功，草稿已保留。请检查后重试。';
    const retry = document.querySelector('[data-act="submit"]');
    if (retry) retry.textContent = '重试送审';
    throw error;
  });
  readOnlyMain = false;
  page = 'review';
  mr = { id: response.mr_id };
  try {
    await load();
  } catch {
    // The receipt is durable, but keep the retry key and text until the handoff opens.
    page = 'write';
    mr = null;
    render();
    throw Error(`已收到审稿单 #${response.mr_id}，读取失败。草稿已保留，可重试或刷新审核列表。`);
  }
  if (copy.treeId) await ProjectTree.linkReview(copy, response);
  if (draft === copy && draft.request_id === token) {
    forget(copy);
    chooseChapter(sid, blockKey);
  }
  navigate('review');
  toast('已送审 · #' + response.mr_id);
}
function library() {
  const selected = papers.find((p) => p.id === paperId);
  const list = cards.filter(
    (c) => filter === 'all' || filter === c.status || (filter === 'paper' && c.paper_id === paperId),
  );
  const card = list.find((c) => c.id === cardId) || list[0];
  const mounted = card?.section_ids.includes(sid);
  return `<div class="stack">
 <div class="pair"><h2>文献与证据</h2><div class="row">${button('import', '＋ 添加文献', 'btn')}<a href="/classic#papers">批量导入</a></div></div>
 ${
   selected
     ? `<div class="box stack gap8">
 <label for="paper">从文献提取候选原句</label>
 <select id="paper">${papers.map((p) => option(p.id, '#' + p.id + ' · ' + p.title, paperId)).join('')}</select>
 <div class="pair"><select id="template" aria-label="提取模板">${templates.map((t) => option(t.id, t.name, templates.filter((x) => x.is_active).at(-1)?.id)).join('')}</select>
 ${button('extract', '规则提取', 'btn')}</div>
 <small>按模板从已导入的文本取句，需人工核对。<a href="/classic#templates">管理模板</a></small></div>`
     : `<div class="card focus"><h2>从一篇文献开始</h2><p>粘贴标题和摘要，或在批量导入中使用 BibTeX、RIS 和 DOI。</p>${button('import', '录入第一篇', 'btn primary')}</div>`
 }
 ${
   cards.length
     ? `<div class="grid">
 <section class="stack">
 <div class="pair"><b>旧版摘录 · ${list.length}</b>
 <select id="filter" aria-label="筛选卡片">${[
   ['all', '全部文献'],
   ['paper', '所选文献'],
   ['pending', '待核验'],
   ['verified', '已核验'],
   ['rejected', '已驳回'],
 ]
   .map(([v, t]) => option(v, t, filter))
   .join('')}</select></div>
 <div class="stack gap8 limit">${
   list
     .map(
       (c) => `<button class="entry" aria-pressed="${card?.id === c.id}" data-act="select:${c.id}">
 <div class="pair"><b>#${c.id}　${esc(c.field)}</b>${tag(statusNames[c.status] || c.status, c.status !== 'verified')}</div>
 <span class="line">${esc(c.claim)}</span></button>`,
     )
     .join('') || '<p>当前筛选下没有卡片。</p>'
 }</div>
 <a href="/classic#extract">批量核验和修改论断</a></section>
 ${
   card
     ? `<aside class="box stack" id="source" tabindex="-1">${source(card)}
 <div><b>待核对的论断</b><p class="mt8">${esc(card.claim)}</p></div>
 <div class="row">${card.status !== 'verified' ? button('verify:approve:' + card.id, '核验通过', 'btn primary') : button('verify:reset:' + card.id, '重新核验', 'link')}
 ${card.status !== 'rejected' ? button('verify:reject:' + card.id, '驳回', 'btn') : ''}</div>
 ${
   card.status === 'verified'
     ? `<hr class="rule"><b>用于哪一章</b>${chooser()}
 ${mounted ? button('use:' + card.id, '返回本章写作', 'btn primary') : button('assign:' + card.id, '挂到所选章节', 'btn primary', !section())}`
     : ''
 }</aside>`
     : ''
 }
 </div>`
     : ''
 }</div>`;
}
function revisionPanel() {
  if (!mr) return '<p class="muted">选择一份审稿单，核对原文后再决定。</p>';
  if (mr.status === 'merged')
    return `<div class="card focus"><b>已合入${team ? '团队稿 v' : '主干 #'}${mr.merged_commit_id}</b><p>正文已进入团队稿。</p>${button('go:version', '查看版本与导出', 'btn primary')}</div>`;
  const preview = mr.preview;
  const proposal = preview.changes[0];
  const mine = person === mr.author;
  const writable = project.reviews.some((r) => r.id === mr.id && r.block_key === proposal?.unit_key);
  const content = proposal?.theirs_content;
  const feedback = mr.reviews
    .flatMap((r) =>
      r.comments.map(
        (c) =>
          `<div class="pad warn"><b>${esc(r.reviewer)} · 第 ${team ? r.revision : r.source_commit_id} 版</b><p>${esc(c.body)}</p></div>`,
      ),
    )
    .join('');
  const detail = `<div class="pair"><div class="byline">${portrait(mr.author)}<b>${esc(mr.author)}</b>${team ? '第 ' + mr.revision + ' 版' : '送审稿 #' + preview.source_commit_id}　·　${mr.review_status.approvals} / ${mr.review_status.required_approvals} 人通过</div>${tag(statusNames[mr.status] || mr.status, true)}</div>${feedback}`;
  if (!writable || preview.changes.length !== 1 || !content?.proofs)
    return detail + '<a href="/classic#collaboration">在维护工具中审阅多项改动与冲突</a>';
  const refs = Object.keys(content.proofs).map(getCard);
  const invalid = refs.some(
    (c) =>
      !c ||
      c.status !== 'verified' ||
      !c.section_ids.includes(content.section_id) ||
      c.revision !== content.proofs[c.id],
  );
  const blocked = preview.stale || preview.conflict_count || invalid || !report.ok;
  return `${detail}<div class="grid reviewGrid"><section class="stack">
 <div class="box stack proposal">${compareProposal()}</div>
 ${comments()}
 ${preview.stale ? `${note('提交后有更新，请刷新预览再决定。')}${button('preview', '刷新合并预览')}` : ''}
 ${preview.conflict_count ? (team ? note('同一段已经有更新。请原作者对照两份文字，修订后重新送审。') : '<a href="/classic#collaboration">同一段有冲突，到维护工具逐项处理</a>') : ''}
 ${invalid ? note('引用已变更。请作者重新核验、更新出处并送审。') : ''}
 ${
   mine
     ? `<div class="pad">${team ? '请另一位成员同步并核验。改稿后需要重新审核。' : '作者不能批准自己的送审稿。请另一位成员在同一服务中核验。'}</div>${button('revise', team && preview.conflict_count ? '对照团队稿并修订' : '修改这一版并重新送审', 'btn')}`
     : team && mr.status !== 'open'
       ? mr.status === 'needs_changes'
         ? note('已退回，等待作者修订。')
         : ''
       : `<div class="box"><h3>审核意见</h3>${(refs.length ? ['数值、单位和结论相符', '比较对象与原文一致', '实验条件与适用范围明确'] : ['属于作者自述，无需转述文献', '与相邻段落衔接', '没有遗漏需要引用的研究结论']).map((label) => `<label class="choice"><input type="checkbox" class="check">${label}</label>`).join('')}
 <small>逐项确认，无关项可在意见中说明。</small>
 <textarea class="mt8" id="reason" aria-label="审核意见" rows="3" placeholder="退回时说明哪一句需要修改"></textarea>
 <div class="row mt8">${button('approve', '审核通过', 'btn primary', !!blocked)}${button('return', '退回修改', 'btn', preview.stale || !!(team && preview.conflict_count))}</div></div>`
 }
 ${mr.status === 'approved' ? button('merge', '确认合入团队稿', 'btn primary', !!blocked) : ''}
 </section><aside class="stack">${refs.map((c) => (c ? `<div class="reviewProof"><b>证据 #${c.id} · ${esc(c.paper_title)}</b><div>${esc(c.excerpt)}</div><details><summary>核对来源</summary>${source(c)}</details></div>` : note('原文不可用'))).join('')}</aside></div>`;
}
function reviewPage() {
  const entries = active();
  return `<div class="stack"><div class="pair"><b>待处理 · ${entries.length}</b>
 ${entries.length ? `<select aria-label="选择审稿单" id="reviewSelect">${entries.map((r) => option(r.id, '#' + r.id + ' ' + r.title + ' · ' + r.author + ' · ' + statusNames[r.status], mr?.id)).join('')}</select>` : ''}
 ${team ? '' : '<a href="/classic#collaboration">高级审核</a>'}</div>
 ${mr ? revisionPanel() : `<div class="card focus"><h2>目前没有待审稿件</h2><p>写完章节并插入出处后，从写作页送审。</p>${button('go:write', '打开全文写作', 'btn primary')}</div>`}</div>`;
}
function versions() {
  return `<div class="grid"><section class="stack">
 <div class="pair"><h2>团队稿 ${team ? 'v' : '#'}${project.head}</h2>${tag(team ? '已合入版本' : '本地主干')}</div>
 <div class="box stack">${
   project.sections
     .map((s) => ({ s, blocks: project.blocks.filter((b) => b.content.section_id === s.id) }))
     .filter((x) => x.blocks.length)
     .map(
       ({ s, blocks }) =>
         `<div><h3>${esc(s.title)}</h3>${blocks
           .map(
             (b) =>
               `<p class="paper prose mt8">${esc(b.content.text || '')}</p>${citations(
                 b.content.text || '',
               )
                 .map((id) => button('card:' + id, '回查 #' + id, 'link'))
                 .join('')}`,
           )
           .join('')}</div>`,
     )
     .join('') || '<p>团队稿还没有正文。送审后由另一人批准，合入后在这里查看。</p>'
 }</div>

 <small>只含本版有正文的章节，未合入草稿不会导出。请核对章节完整性。</small>
 <div class="box stack"><div class="pair"><h3>固定版本</h3></div>
 ${tags.map((t) => `<div class="pair"><b>${esc(t.name)} · #${t.commit_id}</b>${button('export:' + t.commit_id, '导出正文', 'link')}</div>`).join('') || '<small>给当前提交起名，日后仍能取得这一版。</small>'}</div>
 </section><aside class="stack">${
   team
     ? `<div class="box stack"><h3>交给同伴</h3><p>已合入的章节会出现在团队稿中。同伴点「同步更新」即可取回。</p>${button('go:sync', '查看团队动态', 'btn weak')}</div>`
     : `<div class="box stack"><h3>其他导出</h3>
 <a href="/api/export/markdown">章节证据稿 · Markdown</a>
 <a href="/api/export/cards.csv">证据表 · CSV</a><a href="/api/export/cards.json">题录与摘录 · JSON</a>
 <a href="/api/backup/db">备份主数据库</a><small>包含文献和审稿历史。项目树个人库和浏览器草稿需另行备份。</small>
 <a href="/classic#collaboration">查看历史、回滚与恢复工具</a></div>`
 }
 <div class="box stack"><h3>最近合稿</h3>${
   project.reviews
     .filter((r) => r.status === 'merged')
     .slice(0, 6)
     .map(
       (r) =>
         `<div><b>${esc(r.title)}</b><div class="meta">${esc(r.author)} · ${team ? '团队稿 v' : '主干 #'}${r.merged_commit_id}</div>${button('export:' + r.merged_commit_id, '导出此版', 'link')}</div>`,
     )
     .join('') || '<small>尚无合入记录。</small>'
 }</div></aside></div>`;
}

const modal = $('#modal');
modal.addEventListener('close', () => {
  if (!modal.open) modal.replaceChildren();
});
function form(titleText, fields, confirm, onSave) {
  modal.innerHTML = `<form id="dialogForm" class="stack"><h2 id="modal-title">${esc(titleText)}</h2>${fields}
 <div id="modal-error" role="alert"></div><div class="row"><button type="submit" class="btn primary">${confirm}</button>${button('cancel', '取消', 'link')}</div></form>`;
  $('#dialogForm').onsubmit = (e) => {
    e.preventDefault();
    const data = new FormData(e.currentTarget);
    guarded(async () => {
      await onSave(data);
      if (e.target === $('#dialogForm')) modal.close();
    });
  };
  modal.showModal();
}
function input(name, label, value = '') {
  return `<label>${label}<input class="mt8" required name="${name}" value="${esc(value)}" maxlength="180"></label>`;
}
function settings() {
  if (!project) return;
  form(
    '项目与署名',
    `${input('person', '你的署名', person)}${input('title', '当前综述名称', title())}
 <small>使用同一资料库的成员可以分别署名。署名用于追溯操作，不提供身份认证。改名不会清空当前项目。</small>
 <details><summary>新建独立综述或加入已有项目</summary>
 <p>在仓库目录指定新的数据库路径并启动，已有路径会打开原项目。</p>
 <code>REVIEWGIT_DB=./web/my-review.db python scripts/launch.py --empty --port 5001</code>
 <p class="mt8">跨电脑协作请打开「团队同步」，通过私有仓库加入项目。</p></details>`,
    '进入项目',
    async (data) => {
      const next = data.get('person').trim(),
        name = data.get('title').trim();
      if (next.length > 80) throw Error('署名最多 80 字');
      if (!next || !name) throw Error('请填写署名和综述名称');
      if (name !== title()) {
        await api(
          '/api/workspace',
          { project_id: project.project_id, title: name, old_title: project.title },
          'PUT',
        );
        project.title = name;
      }
      const unsigned = !person;
      person = next;
      try {
        localStorage.setItem(
          'reviewgit.identity',
          JSON.stringify({ ...read('reviewgit.identity', {}), me: person }),
        );
      } catch {
        toast('署名仅保留在本页');
      }
      if (draft?.author !== next) {
        if (unsigned && draft?.time) {
          const prior = draft;
          draft = { ...prior, key: prefix() + uid(), author: next };
          stash();
          if (!memory.has(draft.key)) forget(prior);
        } else chooseChapter(sid, blockKey);
      }
      if (page === 'tree') await ProjectTree.fetchData();
      render();
    },
  );
}
async function seeReview(id) {
  readOnlyMain = false;
  mr = team ? teamReview(id) : id ? await api(reviewUrl(id)) : null;
  navigate('review');
}
async function decide(approve) {
  if (!person) {
    settings();
    return;
  }
  const reason = $('#reason').value.trim();
  if (approve && Array.from(document.querySelectorAll('.check')).some((c) => !c.checked))
    throw Error('请逐项核对数值、比较对象和条件');
  if (!approve && !reason) throw Error('请写明退回原因，方便作者修订');
  if (team)
    await exchangeTeam('review', {
      mr_id: mr.id,
      signature: mr.preview.signature,
      verdict: approve ? 'approve' : 'request_changes',
      reason,
      checks: approve ? ['value', 'group', 'conditions'] : [],
    });
  else
    await api(reviewUrl(mr.id) + '/reviews', {
      reviewer: person,
      verdict: approve ? 'approve' : 'request_changes',
      signature: mr.preview.signature,
      comments: reason ? [{ unit_key: mr.preview.changes[0].unit_key, body: reason }] : [],
    });
  await load();
  toast(approve ? '审核已通过，等待合入' : '已退回并记录意见');
}
function showCitation(id, rebind = false) {
  const card = getCard(id);
  if (!card) return;
  const el = $('#body');
  if (!rebind) {
    const mark = `[证据 #${id}]`;
    el.setRangeText(mark, el.selectionStart, el.selectionStart, 'end');
    el.focus();
    patchDraft(el.value);
  }
  draft.proofs[id] = card.revision;
  stash();
  showBindings();
}
async function action(raw) {
  const [kind, id, num] = raw.split(':');
  if (kind === 'cancel') {
    modal.close();
    return;
  }
  if (
    team &&
    !credential &&
    [
      'refresh',
      'comment',
      'approve',
      'return',
      'merge',
      'submit',
      'share',
      'tag',
      'addSection',
      'studyNew',
      'studyEdit',
    ].includes(kind)
  ) {
    requestCredential(async () => {
      if (['share', 'tag', 'addSection', 'studyNew', 'studyEdit'].includes(kind)) modal.close();
      await action(raw);
    });
    return;
  }
  if (kind === 'refresh') {
    if (team) return syncNow();
    await load();
    toast('已读取最新版本');
    return;
  }
  if (!project) return;
  if (kind === 'tree') return ProjectTree.handle(id, num);
  if (kind === 'inspectTerms') return openTermIndex();
  if (kind === 'inspectQuote') return openSentenceReview(readerState(currentRow()).quote, false);
  if (kind === 'inspectDraft') return openSentenceReview($('#body').value, true);
  if (kind.startsWith('study')) return studyAction(kind, id, num);
  switch (kind) {
    case 'tray': {
      trayOpen = !trayOpen;
      $('#proofTray').hidden = !trayOpen;
      const toggle = $('[data-act="tray"]');
      toggle.textContent = trayOpen ? '收起出处' : '查看出处 ' + evidence().length;
      toggle.setAttribute('aria-expanded', String(trayOpen));
      break;
    }
    case 'expand':
      largeEditor = !largeEditor;
      $('.studio').classList.toggle('large', largeEditor);
      $('[data-act="expand"]').textContent = largeEditor ? '恢复对照' : '放大编辑';
      break;
    case 'sheet':
      $('.studio').classList.toggle('sheetOnly');
      alignReading();
      break;
    case 'edition':
      readOnlyMain = id === 'main';
      $('.reader').innerHTML = readingSheet();
      alignReading();
      break;
    case 'passage':
      return selectPassage(id, +num);
    case 'chapterOpen':
      chooseChapter(+id);
      readOnlyMain = false;
      navigate('write');
      break;
    case 'whole':
      focusPart = null;
      render();
      break;
    case 'mode':
      return dockMode(id);
    case 'compare':
      $('.proposal').innerHTML = compareProposal(id === 'prior');
      break;
    case 'rank':
      $('#secondaryDock').innerHTML = rankingView(id);
      break;
    case 'discuss':
      $('#commentText').focus();
      break;
    case 'comment':
      await postComment();
      break;
    case 'linkTeam':
      await setupTeam(id === 'create');
      break;
    case 'enterTeam':
      await switchProject(linked);
      break;
    case 'leaveTeam':
      await switchProject(null);
      break;
    case 'credentials':
      requestCredential(syncNow);
      break;
    case 'share':
      await shareEvidence();
      break;
    case 'writeWith':
      if (sid !== +num) chooseChapter(+num);
      trayOpen = true;
      cardId = +id;
      navigate('write');
      break;
    case 'settings':
      settings();
      break;
    case 'go':
      if (id === 'tree') {
        await ProjectTree.fetchData();
        navigate('tree');
      } else if (id === 'sync') {
        linked = await api('/api/team');
        navigate('sync');
      } else if (id === 'review')
        await seeReview(
          active().find((r) => r.author !== person && r.status === 'open')?.id ?? active()[0]?.id,
        );
      else if (['book', 'read'].includes(id)) {
        filter = 'all';
        study.legacy = false;
        if (!team) await fetchStudy(id);
        navigate(id);
      } else navigate(id);
      break;
    case 'addSection':
      form('新建章节', input('title', '章节标题'), '新建并打开', async (data) => {
        const result = team
          ? await exchangeTeam('section', { title: data.get('title') })
          : await api('/api/sections', { title: data.get('title'), actor: person });
        await load();
        chooseChapter(result.id);
        navigate('write');
      });
      break;
    case 'draft': {
      const copy = drafts().find((d) => d.key === raw.slice(6));
      if (!copy) throw Error('这份草稿已在另一页更新，请刷新');
      openDraft(copy);
      break;
    }
    case 'rebase': {
      const old = draft;
      const fresh = makeDraft(chapterBlocks()[0]);
      draft = { ...fresh, text: old.text, proofs: { ...old.proofs } };
      stash();
      render();
      break;
    }
    case 'download':
      download(
        'reviewgit-draft-' + sid + '.md',
        new Blob(['# ' + draft.section_title + '\n\n' + draft.text], {
          type: 'text/markdown;charset=utf-8',
        }),
      );
      break;
    case 'discard':
      form('移除本地草稿', '<p>只移除这份浏览器草稿。建议先下载保存。</p>', '确认移除', async () => {
        forget(draft);
        chooseChapter(sid);
        render();
      });
      break;
    case 'insert':
      showCitation(id);
      break;
    case 'rebind':
      form('核对更新后的出处', source(getCard(id)), '确认仍支持正文', async () =>
        showCitation(id, true),
      );
      break;
    case 'submit':
      await submit();
      break;
    case 'import':
      form(
        '添加文献',
        input('title', '文献标题') +
          '<label>摘要或原文<textarea name="abstract" class="mt8" required rows="6"></textarea></label><label>DOI（选填）<input name="doi"></label>',
        '保存文献',
        async (data) => {
          const p = await api('/api/papers', Object.fromEntries(data));
          paperId = p.id;
          filter = 'paper';
          await load();
          toast('文献已保存，可提取候选原句');
        },
      );
      break;
    case 'extract': {
      const run = async () => {
        const result = await api('/api/extract', {
          paper_id: paperId,
          template_id: +$('#template').value,
          actor: person,
        });
        filter = 'paper';
        await load();
        cardId = cards.find((c) => c.paper_id === paperId && c.status === 'pending')?.id;
        render();
        toast('新增 ' + result.created + ' 条候选，请逐条核对');
      };
      if (cards.some((c) => c.paper_id === paperId && c.template_id === +$('#template').value)) {
        form(
          '该模板已经提取过这篇文献',
          '<p>再次提取会新增一组卡片，已有核验结果会保留。</p>',
          '继续新增',
          run,
        );
      } else await run();
      break;
    }
    case 'card':
    case 'select':
      cardId = +id;
      if (!getCard(id)) throw Error('此证据当前不可用');
      if (kind === 'card') {
        filter = 'all';
        paperId = getCard(id).paper_id;
        if (!team) {
          await fetchStudy('read');
          const found = study.rows.find((r) => r.card_id === +id);
          if (found) {
            study.slot = found.slot;
            navigate('read');
            return;
          }
          study.legacy = true;
        }
        navigate('book');
      } else render();
      $('#source')?.focus();
      break;
    case 'verify':
      await api('/api/cards/' + num + '/verify', {
        action: id,
        actor: person,
        revision: getCard(num).revision,
      });
      cardId = +num;
      filter = 'all';
      await load();
      $('#source')?.focus();
      toast('核验结果已记录');
      break;
    case 'assign':
      await api('/api/cards/' + id + '/assign', {
        section_id: sid,
        actor: person,
        revision: getCard(id).revision,
      });
      await load();
      cardId = +id;
      navigate('write');
      toast('已挂到本章，可在句末插入出处');
      break;
    case 'use':
      cardId = +id;
      navigate('write');
      break;
    case 'review':
      if (modal.open) modal.close();
      await seeReview(+id);
      break;
    case 'preview':
      mr = await api(reviewUrl(mr.id) + '/preview', {});
      await load();
      break;
    case 'revise': {
      const change = mr.preview.changes[0];
      sid = change.theirs_content.section_id;
      if (!section()) throw Error('章节已删除，请到维护工具核对');
      const copy = drafts().find(
        (d) =>
          d.mr_id === mr.id &&
          d.old_hash === change.theirs_hash &&
          (!team || !mr.preview.conflict_count || d.resolved_against === change.ours_hash),
      );
      openDraft(
        copy ||
          makeDraft(
            { key: change.unit_key, hash: change.theirs_hash, content: change.theirs_content },
            mr,
          ),
      );
      if (team && mr.preview.conflict_count) {
        draft.resolved_against = change.ours_hash;
        render();
      }
      break;
    }
    case 'approve':
      await decide(true);
      break;
    case 'return':
      await decide(false);
      break;
    case 'merge':
      if (!person) {
        settings();
        break;
      }
      if (team) await exchangeTeam('merge', { mr_id: mr.id, signature: mr.preview.signature });
      else await api(reviewUrl(mr.id) + '/merge', { actor: person, signature: mr.preview.signature });
      mr = null;
      page = 'version';
      await load();
      chooseChapter(sid);
      navigate('version');
      toast(team ? '修改已合入团队稿 v' + project.head : '修改已合入本地团队稿');
      break;
    case 'tag':
      if (!person) {
        settings();
        break;
      }
      form('固定版本 #' + project.head, input('name', '版本名称'), '保存版本', async (data) => {
        if (team) await exchangeTeam('tag', { name: data.get('name'), commit_id: project.head });
        else await api('/api/tags', { name: data.get('name'), author: person, commit_id: project.head });
        await load();
      });
      break;
    case 'export': {
      const response = await fetch(
        team
          ? '/api/team/export/' + id + '.md?project_id=' + encodeURIComponent(project.project_id)
          : '/api/export/manuscript/' + id + '.md',
      );
      if (!response.ok) throw Error((await response.json()).error);
      download((team ? 'reviewgit-team-v' : 'reviewgit-main-') + id + '.md', await response.blob());
      break;
    }
  }
}

document.addEventListener('click', (event) => {
  const node = event.target.closest('[data-act]');
  if (node) guarded(() => action(node.dataset.act));
});
document.addEventListener('input', (e) => {
  if (e.target.id === 'body') {
    patchDraft(e.target.value);
    const submitButton = $('[data-act="submit"]');
    if (draft.outbox && submitButton)
      submitButton.textContent = draft.mr_id ? '修改后重新送审' : '提交审核';
    stash();
    showBindings();
  }
});
document.addEventListener('change', (e) => {
  const { id, value } = e.target;
  if (id === 'filterSection') $('#secondaryDock').innerHTML = timelineView(+value);
  if (id === 'chapter') {
    if (+value !== sid) chooseChapter(+value);
    render();
  }
  if (id === 'block') {
    chooseChapter(sid, value);
    render();
  }
  if (id === 'citeCard') {
    const cursor = $('#body').selectionStart;
    cardId = +value;
    render();
    $('#body').setSelectionRange(cursor, cursor);
    $('#citeCard').focus();
  }
  if (id === 'paper') {
    paperId = +value;
    filter = 'paper';
    render();
  }
  if (id === 'filter') {
    filter = value;
    render();
  }
  if (id === 'reviewSelect') guarded(() => seeReview(+value));
  if (e.target.classList.contains('check'))
    $('#notice').innerHTML = report.ok ? '' : $('#notice').innerHTML;
});
if (location.hash === '#overview') location.replace('/classic#overview');
else guarded(load);
