'use strict';

// Only the viewport is a paragraph. Submit the original unit with its original
// revision guard, including untouched paragraphs, whitespace and references.
let focusPart = null,
  readOnlyMain = false,
  largeEditor = false,
  trayOpen = false;
const eventsForProject = () => project.timeline || [];
const sectionName = (id) => project.sections.find((s) => s.id === id)?.title || '未命名章节';
const paragraphs = (text) => [...text.matchAll(/[^\n]+/g)].filter((m) => m[0].trim());
const focused = () => focusPart?.key === draft?.key && focusPart;
const editorValue = () =>
  focused() ? draft.text.slice(focusPart.start, draft.text.length - focusPart.tail) : draft.text;
function patchDraft(value) {
  const part = focused();
  draft.text = part
    ? draft.text.slice(0, part.start) + value + draft.text.slice(draft.text.length - part.tail)
    : value;
  const live = $('#liveBlock');
  if (live) live.innerHTML = blockText(draft.text, 'local', true);
  else if (!readOnlyMain && $('.reader')) {
    // First keystroke replaces the last published byline with a private one.
    draft.time = Date.now();
    $('.reader').innerHTML = readingSheet();
  }
  if ($('#localStamp')) $('#localStamp').textContent = '本机草稿 · ' + timeLabel(Date.now());
}
function timeLabel(at) {
  return at && Number.isFinite(new Date(at).getTime()) ? memberTime(at) : '时间未记录';
}
function portrait(name, lit = false) {
  const initial = Array.from(name || '我')[0];
  return `<span class="face hue${initial.codePointAt(0) % 5} ${lit ? 'lit' : ''}" aria-hidden="true">${esc(initial)}</span>`;
}
function formatText(text) {
  return esc(text).replace(/\[证据 #(\d+)\]/g, '<span class="ref">[$1]</span>');
}
function blockText(text, key, selected, original = null) {
  const rows = paragraphs(text);
  if (!rows.length) return button('passage:' + key + ':0', '＋ 在这里开始写作', 'emptyLine');
  return rows
    .map((m, i) => {
      const on =
        selected &&
        (original === null || m[0] !== original[i]?.[0]) &&
        (!focused() ||
          page !== 'write' ||
          (m.index >= focusPart.start && m.index < text.length - focusPart.tail));
      return button('passage:' + key + ':' + i, formatText(m[0]), 'passage' + (on ? ' picked' : ''));
    })
    .join('');
}
function readingSheet() {
  const pending = active();
  const byId = new Map(pending.map((r) => [r.id, r]));
  const latest = new Map(),
    merged = new Map();
  for (const e of eventsForProject()) {
    if (e.action === 'submit' && byId.has(e.mr_id)) latest.set(e.mr_id, e);
    if (e.action === 'merge') merged.set(e.key, e);
  }
  const selected = page === 'review' ? latest.get(mr?.id) : null;
  const local = page === 'write' && draft && !readOnlyMain;
  const queue = [...latest.values()].sort((a, b) => a.source - b.source);
  const chapters = project.sections
    .map((ch) => {
      const items = new Map();
      for (const b of project.blocks.filter((b) => b.content.section_id === ch.id)) {
        items.set(b.key, {
          key: String(b.key.split(':')[1]),
          text: b.content.text,
          event: merged.get(b.key),
        });
      }
      const proposals = queue.filter((e) => e.section_id === ch.id);
      if (!readOnlyMain) {
        for (const e of proposals) {
          if (selected?.key === e.key && selected.mr_id !== e.mr_id) continue;
          const main = project.blocks.find((b) => b.key === e.key);
          items.set(e.key, {
            key: 'mr' + e.mr_id,
            text: e.text,
            event: e,
            pending: true,
            original: main ? paragraphs(main.content.text) : null,
          });
        }
        if (local && ch.id === sid && (draft.time || draft.mr_id || !items.size)) {
          // A blank new editor must never hide somebody else's pending text.
          if (blockKey || draft.time || !items.size)
            items.set(blockKey || 'local', { key: 'local', text: draft.text });
        }
      }
      const target = (page === 'review' ? selected?.section_id : sid) === ch.id;
      const lines = [...items]
        .map(([key, b]) => {
          const isLocal = b.key === 'local',
            e = b.event;
          const chosen =
            target && (page === 'review' ? key === selected?.key : isLocal || key === blockKey);
          const who = isLocal ? person || '我' : e?.author;
          const info = isLocal
            ? `<span id="localStamp">${draft.time ? '本机草稿 · ' + timeLabel(draft.time) : '本机编辑'}</span>`
            : e
              ? `${timeLabel(e.at)}　${b.pending ? tag(statusNames[byId.get(e.mr_id).status], true) : '已合入'}`
              : '';
          return `<div class="readingBlock" ${chosen ? 'data-current' : ''}>
        ${who ? `<div class="byline">${portrait(who, isLocal)}<b>${esc(who)}</b>${info}</div>` : ''}
        <div ${isLocal ? 'id="liveBlock"' : ''}>${blockText(b.text, b.key, chosen, b.original)}</div></div>`;
        })
        .join('');
      const others = proposals.filter((e) => !items.get(e.key)?.pending || items.get(e.key).event !== e);
      return `<section id="part-${ch.id}" class="chapter depth${ch.level} ${ch.plan ? 'planned' : ''} ${target ? 'target' : ''}">
      <div class="pair"><h3>${esc(ch.title)}</h3>${button('chapterOpen:' + ch.id, ico('write', 'sm') + ' 编辑', 'link')}</div>
      ${lines || (project.sections.some((s) => s.parent_id === ch.id) ? '' : button('chapterOpen:' + ch.id, readOnlyMain ? '暂无合入正文' : '＋ 撰写正文', 'emptyLine'))}
      ${others.map((e) => button('review:' + e.mr_id, esc(e.author) + ' 的送审稿 #' + e.mr_id + ' ↗', 'link alternate')).join('')}
    </section>`;
    })
    .join('');
  return `<div class="readingTop pair"><b>${ico('book')} 全文</b><div class="seg">
    ${button('edition:preview', '含送审稿', !readOnlyMain ? 'active' : '')}
    ${button('edition:main', '仅已合入', readOnlyMain ? 'active' : '')}</div></div>
    <article class="manuscript"><h2>${esc(title())}</h2><p class="meta">${project.sections.filter((s) => !s.parent_id).length} 章　·　${readOnlyMain ? '已合入的正文，点击段落开始修改' : '点击段落编辑，点击送审稿查看差异'}</p>
    ${chapters || '<p class="muted mt">新建章节后，全文会按目录顺序显示。</p>'}</article>`;
}
function studioView() {
  return `<div class="studio ${largeEditor && page === 'write' ? 'large' : ''}">
    <section class="reader" aria-label="全文对照">${readingSheet()}</section>
    <section class="dock" aria-label="段落工作区">
    <div class="dockTabs">
    ${button('sheet', '全文', 'sheetTab')}
    ${button('mode:write', ico('write', 'sm') + ' 编辑', page === 'write' ? 'active' : '')}
    ${button('mode:review', '审核' + (active().length ? ' ' + active().length : ''), page === 'review' ? 'active' : '')}
    ${button('mode:history', ico('version', 'sm') + ' 记录', '')}
    ${button('mode:ranking', '贡献', '')}</div>
    <div class="dockBody" id="primaryDock">${page === 'write' ? editor() : reviewPage()}</div>
    <div class="dockBody" id="secondaryDock" hidden></div>
    </section></div>`;
}
function alignReading() {
  const reader = $('.reader'),
    target = $('.reader [data-current] .picked') || $('.reader [data-current]') || $('.reader .target');
  if (!reader || !target) return;
  const delta = target.getBoundingClientRect().top - reader.getBoundingClientRect().top;
  if (delta > reader.clientHeight * 0.67 || delta < 0)
    reader.scrollTop += delta - reader.clientHeight * 0.32;
}
function selectPassage(key, index) {
  if (key.startsWith('mr')) return seeReview(+key.slice(2));
  if (key !== 'local') {
    const item = project.blocks.find((b) => b.key === 'block:' + key);
    if (!item) return;
    const earlier = paragraphs(item.content.text)[index];
    if (item.key !== draft?.block_key || draft?.mr_id || draft?.section_id !== item.content.section_id)
      chooseChapter(item.content.section_id, item.key);
    if (draft.text !== item.content.text && paragraphs(draft.text)[index]?.[0] !== earlier?.[0]) {
      index = -1;
      toast('本机草稿已有修改，已打开整段供你对照。');
    }
  }
  readOnlyMain = false;
  const row = paragraphs(draft.text)[index];
  focusPart = row
    ? { key: draft.key, start: row.index, tail: draft.text.length - row.index - row[0].length, index }
    : null;
  savedPoint = null;
  navigate('write');
  $('#body')?.focus({ preventScroll: true });
}

// Trim common edges before LCS. Bound memory on wholesale replacements and
// label the changed span estimate instead of claiming an exact edit count.
function textDiff(before, after) {
  const a = Array.from(before),
    b = Array.from(after);
  let start = 0,
    x = a.length,
    y = b.length;
  while (start < x && start < y && a[start] === b[start]) start++;
  while (x > start && y > start && a[x - 1] === b[y - 1]) {
    x--;
    y--;
  }
  const n = x - start,
    m = y - start,
    approximate = n * m > 500000;
  let added = 0,
    removed = 0;
  const spans = [];
  function append(kind, t) {
    if (!t) return;
    const prev = spans.at(-1);
    if (prev?.kind === kind) prev.text += t;
    else spans.push({ kind, text: t });
  }
  append('', a.slice(0, start).join(''));
  if (approximate || !n || !m) {
    removed = n;
    added = m;
    append('del', a.slice(start, x).join(''));
    append('ins', b.slice(start, y).join(''));
  } else {
    const width = m + 1,
      lcs = new Uint32Array((n + 1) * width);
    for (let i = n - 1; i >= 0; i--)
      for (let j = m - 1; j >= 0; j--) {
        const k = i * width + j;
        lcs[k] =
          a[start + i] === b[start + j] ? lcs[k + width + 1] + 1 : Math.max(lcs[k + width], lcs[k + 1]);
      }
    let i = 0,
      j = 0;
    while (i < n || j < m) {
      const k = i * width + j;
      if (i < n && j < m && a[start + i] === b[start + j]) {
        append('', a[start + i++]);
        j++;
      } else if (j === m || (i < n && lcs[k + width] >= lcs[k + 1])) {
        append('del', a[start + i++]);
        removed++;
      } else {
        append('ins', b[start + j++]);
        added++;
      }
    }
  }
  append('', a.slice(x).join(''));
  return { added, removed, approximate, spans };
}
function comparison(before, after) {
  const oldLines = before.split('\n'),
    lines = after.split('\n');
  let start = 0,
    last = lines.length,
    oldLast = oldLines.length;
  while (start < Math.min(last, oldLast) && lines[start] === oldLines[start]) start++;
  while (last > start && oldLast > start && lines[last - 1] === oldLines[oldLast - 1]) {
    last--;
    oldLast--;
  }
  const diff = textDiff(before, after);
  // Keep the context on the left, and show the affected lines in the review dock.
  const visible =
    start || last < lines.length
      ? textDiff(oldLines.slice(start, oldLast).join('\n'), lines.slice(start, last).join('\n'))
      : diff;
  return `<div class="delta"><span>新增 +${diff.added}</span> <span>删除 −${diff.removed}</span>${diff.approximate ? ' 按变动范围估算' : ''}</div><p class="changes">${visible.spans.map((s) => (s.kind ? `<${s.kind}>${formatText(s.text)}</${s.kind}>` : formatText(s.text))).join('') || '正文没有可见的文字变化，请核对换行和出处。'}</p>`;
}
function compareProposal(previous = false) {
  const change = mr.preview.changes[0];
  const submissions = eventsForProject().filter((e) => e.action === 'submit' && e.mr_id === mr.id);
  const prior = submissions.at(-2);
  const current = change.ours_content?.text || '';
  return `<div class="pair"><h3>本次改动</h3>${prior ? `<div class="seg">${button('compare:main', '对比已合入', previous ? '' : 'active')}${button('compare:prior', '对比上次送审', previous ? 'active' : '')}</div>` : tag(current ? '对比已合入' : '首次送审')}</div>
    ${comparison(previous && prior ? prior.text : current, change.theirs_content.text)}
    <div class="pair"><details><summary>查看完整送审稿</summary><p class="prose">${esc(change.theirs_content.text)}</p></details>${button('discuss', '讨论 · ' + eventsForProject().filter((e) => e.action === 'comment' && e.mr_id === mr.id).length, 'link')}</div>`;
}
function comments() {
  const messages = eventsForProject().filter((e) => e.action === 'comment' && e.mr_id === mr.id);
  return `<div class="discussion stack gap8"><b>讨论 · ${messages.length}</b>
    ${messages.map((e) => `<div class="remark"><div class="byline">${portrait(e.actor)}<b>${esc(e.actor)}</b>${timeLabel(e.at)} · ${e.source === mr.preview.source_commit_id ? '当前版' : '旧稿 #' + e.source}</div><p class="prose">${esc(e.reason)}</p></div>`).join('')}
    <textarea id="commentText" aria-label="评论" maxlength="3000" rows="2" placeholder="给这一版留条意见，不改变审核状态"></textarea>
    <div class="row">${button('comment', '发表评论', 'btn compact')}</div></div>`;
}
async function postComment() {
  if (!person) return settings();
  const reason = $('#commentText').value.trim();
  if (!reason) throw Error('请填写评论内容');
  const opinion = $('#reason')?.value,
    checks = [...document.querySelectorAll('.check')].map((c) => c.checked);
  const data = { reason, signature: mr.preview.signature, mr_id: mr.id };
  if (team) await exchangeTeam('comment', data);
  else await api('/api/writing/comment', { ...data, project_id: project.project_id, actor: person });
  await load();
  if (mr?.preview.signature === data.signature && $('#reason')) {
    $('#reason').value = opinion || '';
    document.querySelectorAll('.check').forEach((c, i) => (c.checked = checks[i]));
  }
  toast(team ? '评论已同步' : '评论已记录');
}
function timelineView(id = 0) {
  const positions = new Map(eventsForProject().map((e, i) => [e, i]));
  const events = eventsForProject()
    .filter((e) => !id || e.section_id === id)
    .reverse();
  const verbs = { submit: '送审', comment: '评论', review: '通过审核', merge: '合入' };
  return `<div class="pair"><h2>修订记录</h2><select aria-label="筛选修订章节" id="filterSection">${option(0, '全部章节', id)}${project.sections.map((ch) => option(ch.id, ch.title, id)).join('')}</select></div>
    <p class="meta mt8">最新改动在上。展开节点可查看这一版改了什么。</p>
    <ol class="timeline">${
      events
        .map(
          (
            e,
            i,
          ) => `<li class="event ${e.action}"><div class="pair"><div class="byline">${portrait(e.actor)}<b>${esc(e.actor)}</b>${e.verdict === 'request_changes' ? '退回修改' : verbs[e.action]} ${e.version ? '· v' + e.version : ''}</div><small>${timeLabel(e.at)}</small></div>
    <div class="meta">${esc(sectionName(e.section_id))}　·　审稿单 #${e.mr_id}　·　稿件 #${e.source}</div>
    ${e.reason ? `<p class="remark prose">${esc(e.reason)}</p>` : ''}
    ${e.text != null ? `<details class="historyDiff" data-pos="${positions.get(e)}" ${i === 0 ? 'open' : ''}><summary>${e.action === 'merge' ? '合入差异' : '送审差异'}</summary>${i === 0 ? comparison(e.before, e.text) : ''}</details>` : ''}
    ${active().some((r) => r.id === e.mr_id) ? button('review:' + e.mr_id, '看最新送审稿 ↗', 'link') : ''}
    </li>`,
        )
        .join('') || '<li>送审后，这里会显示修改、评论、审核和合入记录。</li>'
    }</ol>`;
}
function rankingView(kind = 'merge') {
  const people = new Map();
  const clean = (t) => t.replace(/\[证据 #\d+\]|\s/gu, '');
  for (const e of eventsForProject()) {
    if (e.action !== kind) continue;
    const r = people.get(e.author) || { author: e.author, added: 0, removed: 0, count: 0 };
    const d = textDiff(clean(e.before), clean(e.text));
    r.added += d.added;
    r.removed += d.removed;
    r.count++;
    r.at = e.at;
    r.approximate ||= d.approximate;
    people.set(e.author, r);
  }
  const total = (r) => r.added + r.removed;
  const rows = [...people.values()].sort((a, b) => total(b) - total(a));
  return `<div class="pair"><h2>成员贡献</h2><div class="seg">${button('rank:merge', '已合入', kind === 'merge' ? 'active' : '')}${button('rank:submit', '送审记录', kind === 'submit' ? 'active' : '')}</div></div>
    <p class="meta mt">按新增和删除的字符总数排序，忽略空白与证据编号。${kind === 'merge' ? '按合入前后差异计给原作者。' : '逐次对比上一版，包含退回后重写的内容。'}</p>
    <ol class="ranking">${
      rows
        .map(
          (
            r,
            i,
          ) => `<li><div class="pair"><div class="byline"><strong>${i + 1}</strong>${portrait(r.author)}<b>${esc(r.author)}</b> · ${r.count} 次</div><b>${r.approximate ? '约 ' : ''}${total(r)} 字符</b></div>
    <div class="bar"><span style="width:${(100 * total(r)) / (total(rows[0]) || 1)}%"></span></div>
    <div class="pair"><div class="delta"><span>+${r.added}</span> <span>−${r.removed}</span></div><small>最近一次 ${timeLabel(r.at)}</small></div></li>`,
        )
        .join('') || '<li>暂无记录。可切换到送审记录查看尚未合入的修改。</li>'
    }</ol>
    <small>仅统计写作台记录的改动量，不代表写作质量。大段重写时以变动范围估算。</small>`;
}
function dockMode(mode) {
  if (mode === 'write' && page !== 'write') {
    const change = mr?.preview.changes[0];
    if (change?.theirs_content && change.theirs_content.section_id !== sid)
      chooseChapter(change.theirs_content.section_id, change.unit_key);
    return navigate('write');
  }
  if (mode === 'review' && page !== 'review') {
    const ids = eventsForProject()
      .filter((e) => e.section_id === sid)
      .map((e) => e.mr_id);
    return seeReview(active().find((r) => ids.includes(r.id))?.id ?? active()[0]?.id);
  }
  const secondary = ['ranking', 'history'].includes(mode);
  $('#primaryDock').hidden = secondary;
  $('#secondaryDock').hidden = !secondary;
  $('#secondaryDock').innerHTML =
    mode === 'ranking' ? rankingView() : mode === 'history' ? timelineView() : '';
  document
    .querySelectorAll('.dockTabs button')
    .forEach((b) => b.classList.toggle('active', b.dataset.act === 'mode:' + mode));
  $('.studio').classList.remove('sheetOnly');
}
document.addEventListener(
  'toggle',
  (e) => {
    const node = e.target;
    if (node.open && node.matches('.historyDiff') && !node.querySelector('.changes')) {
      const record = eventsForProject()[+node.dataset.pos];
      if (record) node.insertAdjacentHTML('beforeend', comparison(record.before, record.text));
    }
  },
  true,
);
