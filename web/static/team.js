'use strict';

// The credential only lives in this tab. Cache and drafts never contain it.
let team = null,
  linked = null,
  credential = '',
  offline = false;
const loginField = `<label>HTTPS 凭据<input class="mt8" type="password" autocomplete="off" name="secret" required maxlength="4096" placeholder="仓库服务提供的密码或令牌"></label>`;
const provider = (address) => (address.startsWith('https://codeup.') ? '云效 Codeup' : 'Gitee');
const memberTime = (time) =>
  new Date(time).toLocaleString('zh-CN', {
    month: 'numeric',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  });
const teamReview = (id) => project.reviews.find((r) => r.id === id) || null;

async function switchProject(state, password = '') {
  team = state;
  credential = password;
  offline = false;
  try {
    localStorage.setItem('reviewgit.team', JSON.stringify(team?.project.project_id || null));
  } catch {
    /* A new tab can still reopen the cache from the team page. */
  }
  person = team?.member || read('reviewgit.identity', {}).me || '';
  study.node = null;
  study.legacy = false;
  project = mr = draft = sid = cardId = paperId = blockKey = savedPoint = null;
  filter = 'all';
  page = 'task';
  await load();
  navigate('task');
}

async function exchangeTeam(action, data, requestId = uid()) {
  try {
    const updated = await api('/api/team/sync', {
      secret: credential,
      project_id: project.project_id,
      binding: team.binding,
      command: action ? { action, data, request_id: requestId } : undefined,
    });
    team = linked = updated;
    offline = false;
    return updated.result;
  } catch (error) {
    if (error.status === 403 && error.message.includes('连接被拒绝')) credential = '';
    if (error.status === 503 || !error.status) {
      offline = true;
      $('#status').textContent = '同步未确认 · 缓存 v' + project.head;
    }
    throw error;
  }
}
// Check only when this tab has a live connection. Never swap an editor,
// comparison or approval form while somebody is working in it.
let checkingTeam = false;
async function checkTeamUpdates() {
  if (!team || !credential || busy || checkingTeam || document.hidden || $('#modal').open) return;
  const current = team;
  checkingTeam = true;
  try {
    const state = await api('/api/team/sync', {
      secret: credential,
      project_id: current.project.project_id,
      binding: current.binding,
    });
    if (current !== team || busy || state.sequence <= current.sequence) return;
    $('#update').textContent = '查看新动态 · ' + (state.sequence - current.sequence);
    $('#update').classList.add('tag');
  } catch (error) {
    if (current !== team || busy) return;
    if (error.status === 403) credential = '';
    $('#update').textContent = '检查未完成 · 重试';
  } finally {
    checkingTeam = false;
  }
}
window.setInterval(checkTeamUpdates, 60000);

async function syncNow() {
  await exchangeTeam();
  await load();
  toast('已同步到团队稿 v' + project.head);
}
function requestCredential(run) {
  form(
    '连接团队仓库',
    `<div class="pad"><b>${esc(team.member)} · ${provider(team.remote)}</b><div class="meta">${esc(team.remote)}</div>${esc(team.login)}</div>${loginField}<small>凭据只在当前页面使用。重新打开时需再次输入。</small>`,
    '连接并继续',
    async (data) => {
      credential = data.get('secret');
      try {
        await run();
      } catch (error) {
        credential = '';
        throw error;
      }
    },
  );
}
function syncPage() {
  if (!team && !linked?.linked)
    return `<div class="grid"><div class="stack">
    <div class="card focus"><div class="pair"><b>跨电脑写作</b>${tag('尚未连接', true)}</div>
    <h2>和同伴写同一份综述</h2><p class="muted">各写一章，送审后对方就能取回修改。审核通过后合入同一份团队稿。</p>
    <div class="row">${button('linkTeam:join', '加入团队' + ico('arrow', 'sm'), 'btn primary')}${button('linkTeam:create', '创建团队')}</div></div>
    <div class="box stack"><h3>哪些内容会共享？</h3>
    <p>团队成员能看到共享原句、送审稿、审核意见和已合入的正文。</p>
    <div class="pad">个人草稿、论文全文和本机数据库留在自己的电脑上。</div></div></div>
    <aside class="box stack"><h3>第一次连接</h3><b>1　负责人准备私有仓库</b><p class="muted">推荐云效 Codeup，也可以用 Gitee。邀请同伴加入并授予读写权限。</p>
    <b>2　发送项目地址</b><p class="muted">负责人先创建团队，再把 HTTPS 地址发给同伴。每个人使用自己的账号和凭据。</p>
    <b>3　点「同步更新」取稿</b><p class="muted">无需安装 Git。断网时可继续写，恢复连接后再送审。</p></aside></div>`;
  const current = team || linked;
  const verbs = {
    join: '加入了团队',
    section: '新增了大纲节点',
    plan: '修改了段落计划',
    evidence: '共享了原句',
    submit: '提交了审稿单',
    comment: '评论了审稿单',
    review: '通过了审稿单',
    merge: '合入了审稿单',
    tag: '固定了版本',
  };
  return `<div class="grid"><div class="stack">
    <div class="card focus"><div class="pair"><b>${esc(current.project.title)}</b>${tag(offline ? '同步未确认' : team ? '团队稿 v' + current.project.head : '本机项目中', offline)}</div>
    <h2>${team ? '取回同伴的最新修改' : '继续团队写作'}</h2>
    <p class="muted">上次同步　${esc(memberTime(current.synced))} · 已收录 ${current.sequence} 条记录</p>
    ${team ? button('refresh', ico('reset') + ' 同步更新', 'btn primary') : button('enterTeam', '进入团队稿', 'btn primary')}</div>
    <div class="box"><div class="pair"><h3>最近动态</h3>${team ? button('go:review', '去审核', 'link') : ''}</div>
    ${current.activity.map((e) => `<div class="pair taskline"><div><b>${esc(e.actor)}</b>　${e.verdict === 'request_changes' ? '退回了审稿单' : verbs[e.action]} ${e.mr_id ? '#' + e.mr_id : ''}</div>${team && e.mr_id ? button('review:' + e.mr_id, e.version ? '已合入 v' + e.version : '查看', 'link') : tag('记录 ' + e.seq)}</div>`).join('') || '<p>首次送审后，这里会列出团队动态。</p>'}</div></div>
    <aside class="stack"><div class="box stack"><div class="pair"><h3>团队连接</h3>${tag(provider(current.remote))}</div>
    <b>${esc(current.member)} · ${esc(current.login)}</b><div class="pad address">${esc(current.remote)}</div>
    <small>邀请同伴加入私有仓库后，只分享上面的地址。每人使用自己的账号和不同署名。</small>
    ${team ? button('credentials', credential ? '更换凭据' : '输入凭据', 'btn') + button('leaveTeam', '切回本机项目', 'link') : ''}</div>
    <div class="box stack"><h3>草稿只在这台电脑上</h3><p>送审、评论、审核、合入会立即发送。连接后，当前页面每分钟检查一次新动态。点击更新取回内容。</p><small>本机项目和团队稿分开保存。切换时会清除页面中的凭据。</small></div></aside></div>`;
}

async function setupTeam(create) {
  const rid = uid();
  let preview, problem;
  if (create) {
    try {
      preview = await api('/api/team/preview');
    } catch (error) {
      problem = error.message;
    }
  }
  const snapshot = preview?.snapshot;
  const range = snapshot
    ? `<label class="choice"><input type="checkbox" name="include">一并分享本机的 ${snapshot.sections.length}  个大纲节点（含段落计划）、${snapshot.cards.length} 条已核验原句和 ${snapshot.blocks.length} 段已合稿正文</label>
    <details><summary>查看将发送的具体内容</summary><div class="limit">${snapshot.sections.map((s) => esc(s.title) + (s.plan ? '<p>' + esc([s.plan.author, s.plan.point, ...s.plan.cases.map((c) => '[' + c.source + '] ' + c.figure + ' ' + c.caption), s.plan.assessment, s.plan.bridge].filter(Boolean).join(' · ')) + '</p>' : '')).join(' · ')}
    ${snapshot.cards.map((c) => `<p>#${c.id} ${esc([c.title, c.doi, c.field, c.claim, c.excerpt].filter(Boolean).join(' · '))}</p>`).join('')}
    ${snapshot.blocks.map((b) => `<p>${esc(b.text)}</p>`).join('')}</div></details>`
    : problem
      ? note(problem + ' 可创建空白团队。')
      : '';
  form(
    create ? '创建团队' : '加入团队',
    `<small>${create ? '请先在云效 Codeup 或 Gitee 新建专用私有仓库。' : '使用负责人发来的项目地址和你自己的账号。本机项目会保留。'}</small>
    ${create ? input('title', '团队项目名', project.title || '') : ''}
    <label>仓库 HTTPS 地址<input class="mt8" required name="url" type="url" placeholder="https://codeup.aliyun.com/组织/项目.git"></label>
    <div class="accountGrid">${input('member', '你的署名', person)}${input('login', 'HTTPS 用户名')}</div>
    ${loginField}<small>凭据只在当前页面使用。加入时会向团队登记署名。</small>
    ${range}
    <label class="choice"><input type="checkbox" required name="confirmed">${create ? '确认这是私有仓库，所选内容可共享给全部成员' : '我已获邀并确认这是团队的私有仓库'}</label>`,
    create ? '确认创建' : '加入并取回稿件',
    async (data) => {
      const state = await api('/api/team/link', {
        mode: create ? 'create' : 'join',
        title: data.get('title'),
        login: data.get('login'),
        member: data.get('member'),
        url: data.get('url'),
        secret: data.get('secret'),
        confirmed: data.has('confirmed'),
        empty: !data.has('include'),
        request_id: rid,
        preview_hash: preview?.fingerprint,
      });
      linked = state;
      await switchProject(state, data.get('secret'));
    },
  );
}
function sharedLibrary() {
  const current = getCard(cardId) || cards[0];
  return `<div class="stack"><div class="pair"><h2>共享原句 · ${cards.length}</h2>${button('share', '＋ 共享原句', 'btn primary', !section())}</div>
  ${!section() ? `<p>先建立目录，再为每章添加证据。</p>${button('addSection', '新建章节')}` : ''}
  <div class="grid"><div class="stack"><div class="box stack"><h3>按章节查找证据</h3>
  ${project.sections
    .map(
      (s) =>
        `<div><b>${esc(s.title)}</b>${
          cards
            .filter((c) => c.section_ids.includes(s.id))
            .map(
              (c) =>
                `<button data-act="select:${c.id}" class="evidenceRow ${c.id === current?.id ? 'selected' : ''}"><span class="meta">#${c.id} · ${esc(c.field)}</span>${esc(c.claim)}</button>`,
            )
            .join('') || '<p class="meta">还没有共享原句。</p>'
        }</div>`,
    )
    .join('')}</div>
  <small>共享前由提交人核对原文。内容写入项目历史，发布前请确认有权分享。</small></div>
  <aside class="box stack" id="source" tabindex="-1">${current ? source(current) + current.section_ids.map((sidValue) => button('writeWith:' + current.id + ':' + sidValue, '用于「' + esc(project.sections.find((s) => s.id === sidValue).title) + '」', 'btn weak')).join('') : '在这里查看出处和逐字摘录。'}</aside></div></div>`;
}
async function shareEvidence() {
  const rid = uid();
  const [refs, sources] = await Promise.all([api('/api/cards'), api('/api/papers')]);
  const usable = refs.filter((r) => r.status === 'verified');
  const picker = usable.length
    ? `<label>选用本机已核验的原句<select id="localRef">${option('', '选择一条，按需共享', '')}${usable.map((r) => option(r.id, r.paper_title + ' · ' + r.claim)).join('')}</select></label>`
    : '<small>可先切回本机项目，在文献库选用 Zotero 论文并核验原句。</small>';

  form(
    '共享已核对的原句',
    `${picker}<label>用于章节<select name="section">${project.sections.map((s) => option(s.id, nodeLabel(s), sid)).join('')}</select></label>
    <label>文献标题<input name="title" required maxlength="2000"></label><label>DOI（选填）<input name="doi"></label>${input('field', '原文位置', '结果')}<label>转述<textarea name="claim" required maxlength="2000"></textarea></label>
    <label>原文摘录<textarea name="excerpt" required maxlength="8000" rows="4"></textarea></label>
    <label class="choice"><input type="checkbox" required>已逐字核对，允许团队保存这条摘录</label>`,
    '共享给团队',
    async (data) => {
      const { section: chapter, ...details } = Object.fromEntries(data);
      const result = await exchangeTeam('evidence', { ...details, section_ids: [+chapter] }, rid);
      cardId = result.id;
      await load();
    },
  );
  $('#localRef')?.addEventListener('change', (e) => {
    const ref = usable.find((r) => r.id === +e.target.value);
    const source = sources.find((p) => p.id === ref?.paper_id);
    const formNode = $('#dialogForm');
    const info = {
      title: source?.title,
      doi: source?.doi,
      field: ref?.field,
      excerpt: ref?.excerpt,
      claim: ref?.claim,
    };
    for (const [name, value] of Object.entries(info))
      formNode.elements.namedItem(name).value = value || '';
    formNode.querySelector('[type="checkbox"]').checked = false;
  });
}
