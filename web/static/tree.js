'use strict';

// A view over the manuscript, private edits and the existing review timeline.
// Only the normal writing form can submit a block to the collaboration engine.
const ProjectTree = (() => {
  const query = new URLSearchParams(location.search);
  let editId = query.get('edit');
  const call = (name, body = {}) =>
    api('/api/tree/' + name, {
      project_id: project.project_id,
      author: person,
      binding: team?.binding ?? null,
      ...body,
    });
  const action = (name, label, cls = 'link', disabled = false) =>
    button('tree:' + name, label, cls, disabled);
  const visibleChange = (d) =>
    d.text !== d.original || d.note || d.question?.trim() || d.messages.length || d.title || d.parent_id;
  const owner = () => JSON.stringify([project.project_id, person, team?.binding]);
  const joinText = (d) => d.base.slice(0, d.start) + d.text + d.base.slice(d.end);
  const blockAt = (d) =>
    project.blocks.find((b) => b.key === d.block_key && b.content.section_id === d.section_id);
  const current = (d) =>
    !!byNode(d.section_id) &&
    (d.block_key
      ? blockAt(d)?.hash === d.old_hash && blockAt(d)?.content.text === d.base
      : !d.base && !project.blocks.some((b) => b.content.section_id === d.section_id));
  let local = [],
    records = [],
    parts = [],
    numbers,
    selection,
    opened = new Set(),
    filterOnly = false,
    reader = false;
  let context,
    view = 'read',
    idx = 0,
    options = [],
    pick = [],
    error = '',
    configured = false,
    fetchSerial = 0;
  const editing = () => !!editId && page === 'tree';
  const path = (d) =>
    [numbers.get(d.section_id), byNode(d.section_id)?.title || d.section_title || '已移除章节', d.place]
      .filter(Boolean)
      .join(' · ');
  const heading = (d) =>
    d.title ||
    d.note?.trim().slice(0, 28) ||
    d.messages?.find((m) => m.role === 'user')?.label?.slice(0, 23) ||
    d.messages?.find((m) => m.role === 'user')?.text?.slice(0, 23) ||
    d.question?.trim().slice(0, 23) ||
    (d.text !== d.original ? '修改' + (d.place || '正文') : '本机讨论');
  const keyFor = (d) => d.block_key || 'new-' + d.section_id;
  const same = (a, b) =>
    a.section_id === b.section_id &&
    keyFor(a) === keyFor(b) &&
    a.old_hash === b.old_hash &&
    a.base === b.base &&
    a.start === b.start &&
    a.end === b.end;
  function group(d) {
    // Keep a private conversation visible, but never compare its exact submission to itself.
    const rows = records.filter((r) => !r.browser && same(r, d) && r.text !== r.original);
    return rows.filter(
      (r) =>
        r.shared ||
        !r.mr_id ||
        !rows.some((other) => other.shared && other.mr_id === r.mr_id && other.text === r.text),
    );
  }
  const choices = (d) => records.filter((r) => same(r, d));
  const excerpt = (d) => d.original || '本节尚无正文';
  const pairs = () =>
    new Map(project.sections.map((s) => [s.id, project.sections.filter((c) => c.parent_id === s.id)]));
  const revision = (d) =>
    d.browser
      ? '浏览器草稿'
      : d.shared
        ? '审稿单 #' + d.mr_id + ' · ' + (statusNames[d.state] || '历史稿')
        : d.mr_id
          ? '已转送审 #' + d.mr_id
          : d.text === d.original
            ? '个人讨论'
            : '个人草稿';
  const author = (d) =>
    `<div class="row">${portrait(d.author)}<b>${esc(d.author)}</b><small>${esc(timeLabel(d.updated_at))}</small>${tag(revision(d))}</div>`;

  async function fetchData() {
    const who = owner(),
      serial = ++fetchSerial;
    if (who !== context) {
      context = who;
      local = [];
      view = 'read';
      selection = null;
      opened = new Set();
      filterOnly = reader = false;
    }
    error = '';
    try {
      const r = person ? await call('list') : { drafts: [], configured: false };
      if (serial !== fetchSerial || owner() !== who) return;
      local = r.drafts;
      configured = r.configured;
    } catch (e) {
      if (serial === fetchSerial) {
        error = e.message;
        local = [];
      }
    }
  }

  // Reduce old block submissions to the smallest whole sentence/paragraph that
  // changed. Re-diffing against today's main would misattribute later revisions.
  function region(base, after) {
    let left = 0,
      right = base.length,
      last = after.length;
    while (left < right && left < last && base[left] === after[left]) left++;
    while (right > left && last > left && base[right - 1] === after[last - 1]) {
      right--;
      last--;
    }
    const inside = (s) => s.start <= left && s.end >= right;
    const ps = paragraphs(base).map((p) => ({ start: p.index, end: p.index + p[0].length }));
    const span = sentenceSpans(base).find(inside) || ps.find(inside) || { start: 0, end: base.length };
    return {
      ...span,
      original: base.slice(span.start, span.end),
      text: after.slice(span.start, after.length - (base.length - span.end)),
    };
  }
  function rows() {
    const events = eventsForProject(),
      reviews = new Map(project.reviews.map((r) => [r.id, r]));
    const submitted = events
      .filter((e) => e.action === 'submit')
      .map((e) => {
        const linked = events.filter(
          (a) => a.mr_id === e.mr_id && a.source === e.source && a.action !== 'submit',
        );
        return {
          id: 'mr-' + e.mr_id + '-' + e.source,
          shared: true,
          section_id: e.section_id,
          block_key: e.key,
          author: e.author,
          old_hash: e.old_hash ?? null,
          base: e.before,
          ...region(e.before, e.text),
          mr_id: e.mr_id,
          source: e.source,
          updated_at: e.at,
          state: reviews.get(e.mr_id)?.status,
          events: linked,
          messages: [],
          title: e.before ? '修订正文' : '首次送审',
        };
      });
    const browser = drafts()
      .filter((d) => d.time)
      .map((d) => ({
        ...d,
        browser: true,
        original: '',
        base: '',
        start: 0,
        end: 0,
        updated_at: d.time,
        title: '继续浏览器草稿',
        messages: [],
      }));
    const result = [
      ...local.filter(visibleChange).map((d) => ({ ...d })),
      ...browser,
      ...submitted.reverse(),
    ];
    for (const [i, d] of result.entries()) {
      d.index = i;
      const p = parts.find(
        (x) =>
          x.section_id === d.section_id &&
          keyFor(x) === keyFor(d) &&
          d.base === x.base &&
          d.start >= x.start &&
          d.end <= x.end,
      );
      const n = p?.spans.findIndex((s) => s.start === d.start && s.end === d.end) ?? -1;
      d.place = p
        ? p.place + (n >= 0 ? ' · 第 ' + (n + 1) + ' 句' : '')
        : d.browser
          ? '全文写作'
          : d.base
            ? '原版本'
            : '新稿';
      d.part = p?.num;
      if (d.shared && d.base) d.title = '修改' + d.place;
    }
    return result;
  }
  function index() {
    numbers = treeNumbers();
    parts = [];
    for (const s of project.sections) {
      const list = project.blocks.filter((b) => b.content.section_id === s.id);
      if (!list.length) list.push({ key: null, hash: null, content: { text: '' } });
      let n = 0;
      for (const b of list) {
        const base = b.content.text;
        for (const m of paragraphs(base).length ? paragraphs(base) : [{ 0: '', index: 0 }]) {
          const start = m.index,
            original = m[0];
          const spans = sentenceSpans(original).map((q) => ({
            ...q,
            start: q.start + start,
            end: q.end + start,
          }));
          parts.push({
            section_id: s.id,
            section_title: s.title,
            block_key: b.key,
            old_hash: b.hash,
            base,
            original,
            start,
            end: start + original.length,
            num: parts.length,
            place: original ? '第 ' + ++n + ' 段' : '新段落',
            spans,
          });
        }
      }
    }
    records = rows();
    const previous = selection;
    if (!selection || !current(selection)) {
      const target =
        records.find((r) => r.shared && r.state === 'open' && r.part != null && current(r)) ||
        parts.find((p) => p.base) ||
        parts[0];
      if (target) select(target);
      else selection = null;
    } else if (previous) {
      const part = parts.find(
        (p) =>
          p.section_id === previous.section_id &&
          keyFor(p) === keyFor(previous) &&
          previous.start >= p.start &&
          previous.end <= p.end,
      );
      selection = part ? { ...previous, num: part.num, part: part.num } : null;
    }
  }
  function select(d) {
    const p = d.part ?? d.num;
    selection = { ...d, num: p, start: d.start, end: d.end };
    let section = byNode(d.section_id);
    while (section) {
      opened.add('s' + section.id);
      section = byNode(section.parent_id);
    }
    opened.add('p' + p);
  }
  function focusOrigin(d) {
    // A full-block submission may span paragraphs. Return to its first paragraph
    // without treating the whole submission as one selectable sentence.
    if (current(d) && (d.part ?? d.num) != null) return select(d);
    const first =
      parts.find((p) => p.section_id === d.section_id && p.block_key === d.block_key) ||
      parts.find((p) => p.section_id === d.section_id);
    if (first) select(first);
  }
  function descendants(id) {
    const set = new Set([id]);
    for (const s of project.sections) if (set.has(s.parent_id)) set.add(s.id);
    return records.filter((d) => set.has(d.section_id));
  }
  function leaf(d) {
    return action(
      'detail:' + d.index,
      portrait(d.author) +
        `<span><b>${esc(d.author)}</b>　${esc(heading(d))}<small>${esc(timeLabel(d.updated_at))}　${esc(revision(d))}</small></span>`,
      'tr-leaf' + (view === 'detail' && d.index === idx ? ' tr-selected' : ''),
    );
  }
  function node(key, label, target, entries, selected, children) {
    if (filterOnly && !entries.length) return '';
    const open = opened.has(key) || filterOnly;
    return `<div class="tr-node ${selected ? 'tr-selected' : ''}">
    ${children && !filterOnly ? action('toggle:' + key, open ? '⌄' : '›', 'tr-toggle') : '<span class="tr-toggle"></span>'}
    ${action(target, esc(label), 'tr-label')}
    ${entries.length ? action('list:' + key, '' + entries.length, 'tr-num') : ''}</div>
    ${children && open ? '<div class="tr-level">' + children + '</div>' : ''}`;
  }
  function outline() {
    const children = pairs();
    function branch(s) {
      const content = parts
        .filter((p) => p.section_id === s.id && p.base)
        .map((p) => {
          const items = records.filter((d) => d.part === p.num);
          return node(
            'p' + p.num,
            p.place + '　' + p.original.slice(0, 22),
            'part:' + p.num,
            items,
            selection?.num === p.num,
            items.map(leaf).join(''),
          );
        })
        .join('');
      const extra = records
        .filter((r) => r.section_id === s.id && (!r.base || r.part == null))
        .map(leaf)
        .join('');
      return node(
        's' + s.id,
        numbers.get(s.id) + '　' + s.title,
        'section:' + s.id,
        descendants(s.id),
        selection?.section_id === s.id,
        content + extra + children.get(s.id).map(branch).join(''),
      );
    }
    const missing = records.filter((r) => !byNode(r.section_id));
    return `<div class="pair"><h2>项目树</h2>${action('collapse', '全部收起')}</div>
   <div class="seg">${action('all', '全文目录', !filterOnly ? 'active' : '')}${action('changes', '只看改动', filterOnly ? 'active' : '')}</div>
   <div class="tr-branches">${
     project.sections
       .filter((s) => !s.parent_id)
       .map(branch)
       .join('') || '<small>暂无记录</small>'
   }
   ${missing.length ? '<h4>原章节已移除</h4>' + missing.map(leaf).join('') : ''}</div>
   <div class="pair tr-sidefoot">${button('go:outline', '管理大纲', 'link')}${button('go:version', '协作与版本', 'link')}</div>`;
  }
  function paper() {
    const groups = pairs();
    return project.sections
      .map((s) => {
        const ps = parts.filter((p) => p.section_id === s.id);
        const body = ps
          .map((p) => {
            if (!p.base)
              return groups.get(s.id).length
                ? ''
                : action('write:' + p.num, '＋ 在这里起草', 'tr-empty');
            const focused = selection?.num === p.num,
              here = records.filter((r) => r.part === p.num);
            let text = '',
              pos = p.start;
            p.spans.forEach((span, n) => {
              const on = focused && selection.start <= span.start && selection.end >= span.end;
              text +=
                esc(p.base.slice(pos, span.start)) +
                `<span tabindex="0" role="button" data-sentence="${p.num}:${n}" class="${on ? 'tr-mark' : here.some((r) => r.start === span.start && r.end === span.end) ? 'tr-underline' : ''}">${formatText(span.text)}</span>`;
              pos = span.end;
            });
            let bar = '';
            if (focused) {
              const selected =
                selection.start === p.start && selection.end === p.end ? here : choices(selection);
              const authors = [...new Set(selected.map((d) => d.author))];
              bar = `<div class="tr-actions pair"><div class="row">${authors
                .slice(0, 4)
                .map((a) => portrait(a))
                .join('')}<small>${esc(selection.place)} · ${selected.length} 条记录</small></div>
        <div class="row">${selection.original !== p.original ? action('part:' + p.num, '选整段') : ''}
        ${selected.length ? action('list:here', '查看记录', 'btn') : ''}
        ${group(selection).length >= 2 ? action('compare:here', '横向比较', 'btn soft') : ''}
        ${action('edit', '新窗口修改 ↗', 'btn primary')}</div></div>`;
            }
            return `<div class="tr-para ${focused ? 'on' : ''}" id="tr-p${p.num}"><p class="tr-text">${text + esc(p.base.slice(pos, p.end))}</p>
        ${bar}${!focused && here.length ? action('list:p' + p.num, ico('review', 'sm') + ' ' + here.length, 'tr-pcount') : ''}</div>`;
          })
          .join('');
        return `<section id="tr-s${s.id}" class="tr-section level${s.level}"><div class="pair"><h3>${esc(numbers.get(s.id) + '　' + s.title)}</h3>
      ${action('list:s' + s.id, '记录 ' + descendants(s.id).length, 'link', !descendants(s.id).length)}</div>${body}</section>`;
      })
      .join('');
  }
  function recordList() {
    const list = options.map((i) => records[i]).filter(Boolean);
    const groups = [];
    for (const d of list) {
      const g = groups.find((a) => !d.browser && !a[0].browser && same(a[0], d));
      if (g) g.push(d);
      else groups.push([d]);
    }
    return (
      `<h2>修改与讨论 · ${list.length}</h2>` +
      groups
        .map((g) => {
          const d = g[0];
          return `<section class="tr-card"><div class="pair"><strong>${esc(path(d))}</strong>${group(d).length > 1 ? action('compare:' + d.index, '横向比较', 'btn soft') : ''}</div>
      ${!d.browser ? '<p class="tr-text">' + formatText(excerpt(d)) + '</p>' : ''}
      ${g.map(leaf).join('')}</section>`;
        })
        .join('')
    );
  }
  function compareView() {
    const base = records[pick[0]],
      all = group(base);
    return `<h2>${base.place.includes('句') ? '同一句话' : '同一处正文'}的两种改法</h2>
    <div class="tr-source"><small>共同原文　·　${esc(path(base))}</small><p class="tr-text">${formatText(excerpt(base))}</p></div>
    <div class="tr-cols">${pick
      .map((id, i) => {
        const d = records[id];
        return `<div class="tr-card">
       ${all.length > 2 ? `<select data-compare="${i}" aria-label="选择改稿 ${i + 1}">${all.map((r) => option(r.index, r.author + ' · ' + heading(r) + ' · ' + timeLabel(r.updated_at), id)).join('')}</select>` : ''}
       ${author(d)}<p class="tr-text">${
         textDiff(base.original, d.text)
           .spans.filter((t) => t.kind !== 'del')
           .map((t) => (t.kind ? '<ins>' + formatText(t.text) + '</ins>' : formatText(t.text)))
           .join('') || '（删除此处）'
       }</p>
       ${d.note ? '<p>' + esc(d.note) + '</p>' : ''}
       <div class="pair tr-bottom">${action('detail:' + id, '差异与讨论')}${current(d) ? action('fork:' + id, '基于此稿再改 ↗', 'btn') : tag('原文已更新', true)}</div>
      </div>`;
      })
      .join(
        '',
      )}</div><small>绿色表示相对共同原文增加的文字。点「差异与讨论」可查看删除的内容和修改理由。</small>`;
  }

  function detail(d) {
    const events = d.events || [],
      parent = records.find((r) => r.id === d.parent_id);
    const states = { merge: '合入', review: '审核', comment: '评论' };
    return `<h2>${esc(heading(d))}</h2><div class="tr-card">${author(d)}
    <small>${esc(path(d))}</small>${d.original !== d.text ? comparison(d.original, d.text) : '<p class="tr-text">' + formatText(excerpt(d)) + '</p>'}
    ${d.note ? '<p>' + esc(d.note) + '</p>' : ''}
    ${parent ? action('detail:' + parent.index, '上一步 · ' + esc(heading(parent))) : ''}
    ${!current(d) ? note('原文版本已变化，保留当时的快照。请回到最新正文重新选句。') : ''}
    <div class="row">
    ${group(d).length >= 2 ? action('compare:' + d.index, '横向比较', 'btn soft') : ''}
    ${!d.shared ? action('resume:' + d.index, '继续此对话 ↗', 'btn') : ''}
    ${current(d) ? action('fork:' + d.index, '基于此稿再改 ↗', 'btn') : ''}
    ${d.mr_id && project.reviews.some((m) => m.id === d.mr_id) ? button('review:' + d.mr_id, '查看审稿单', 'btn primary') : ''}
    </div></div><h3 class="mt">相关讨论与记录</h3>
    ${
      [
        ...d.messages.map((m) => [
          m.role === 'assistant' ? 'AI 助手' : d.author,
          m.at,
          m.text ?? m.content,
        ]),
        ...events.map((e) => [
          e.actor,
          e.at,
          states[e.action] +
            '　' +
            (e.reason ||
              (e.verdict === 'request_changes'
                ? '退回修改'
                : e.verdict === 'approve'
                  ? '审核通过'
                  : '')),
        ]),
      ]
        .map(
          ([name, at, text]) =>
            `<div class="tr-thread">${portrait(name)}<div><b>${esc(name)}</b>　<small>${esc(timeLabel(at))}</small><p>${esc(text)}</p></div></div>`,
        )
        .join('') || '<p class="muted">暂无讨论</p>'
    }`;
  }
  function mount() {
    document.body.classList.toggle('treeEditing', editing());
    if (editing()) return '<div id="tr-editor"></div>';
    index();
    if (view !== 'read') view = 'read';
    return `<div id="tr-work" class="${reader ? 'tr-quiet' : ''}"><aside id="tr-nav"></aside><div class="tr-main">
    <div class="tr-bar pair"></div><div id="tr-scroll"><article id="tr-page"></article></div></div></div>`;
  }
  function ready() {
    if (editing()) {
      const item = local.find((d) => d.id === editId && project.project_id === query.get('project'));
      if (!item) {
        $('#tr-editor').innerHTML =
          note(error || '找不到本机草稿，请核对当前署名和项目。') + '<a href="/">返回项目树</a>';
        return;
      }
      numbers = treeNumbers();
      TreeEditor.start(item, configured, path(item));
      return;
    }
    paint(selection?.num != null ? 'tr-p' + selection.num : null);
  }
  function paint(target = null) {
    const scroll = $('#tr-scroll');
    if (!scroll) return;
    const top = scroll.scrollTop,
      treeTop = $('.tr-branches')?.scrollTop || 0;
    $('#tr-nav').innerHTML = outline();
    $('.tr-branches').scrollTop = treeTop;
    $('.tr-bar').innerHTML =
      `<div class="row">${action('drawer', ico('tree') + ' 目录', 'link tr-mobile')}
   ${view === 'read' ? '<b>' + esc(title()) + '</b>' : action('back', '← 回到正文')}</div>
   <div class="row">${view === 'read' ? action('quiet', reader ? '退出阅读' : '专注阅读') + (!reader ? action('compose', '全文写作', 'btn') : '') : ''}</div>`;
    $('#tr-page').innerHTML =
      (error ? note(error) : '') +
      (view === 'read'
        ? (!person
            ? `<div class="tr-welcome pair"><span>点一句话试改，或进入全文写作插入出处。</span>${button('settings', '设置署名', 'btn primary')}</div>`
            : '') + (parts.length ? paper() : button('go:outline', '创建写作大纲', 'btn primary'))
        : view === 'detail'
          ? detail(records[idx])
          : view === 'list'
            ? recordList()
            : compareView());
    scroll.scrollTop = view === 'read' ? top : 0;
    const e = target && document.getElementById(target);
    if (e)
      scroll.scrollTop +=
        e.getBoundingClientRect().top -
        scroll.getBoundingClientRect().top -
        (target.includes('tr-p') ? Math.min(260, scroll.clientHeight * 0.32) : 10);
  }
  async function launch(d, fork = false, resume = false) {
    if (!person) return settings();
    if (!resume && !current(d)) throw Error('原文已更新，请刷新后重新选句。');
    let win;
    try {
      win = window.open('', '_blank', 'popup,width=1080,height=880,resizable=yes,scrollbars=yes');
    } catch {
      /* Some embedded browsers only support same-tab navigation. */
    }
    let id = d.id;
    try {
      if (!resume) {
        const { section_id, block_key, old_hash, base, start, end, original, place } = d;
        id = uid();
        const body = {
          id,
          revision: 0,
          section_id,
          section_title: byNode(section_id).title,
          block_key,
          old_hash,
          base,
          start,
          end,
          original,
          place,
          text: fork ? d.text : original,
          parent_id: fork ? d.id : null,
          messages: [],
          inserted: fork ? d.inserted : undefined,
        };
        await call('save', { draft: body });
      }
      const url = '/?' + new URLSearchParams({ edit: id, project: project.project_id }) + '#tree';
      if (win && !win.closed) {
        win.opener = null;
        win.location.replace(url);
      } else location.assign(url);
    } catch (e) {
      win?.close();
      throw e;
    }
  }
  function handle(kind, arg) {
    const r = records[+arg],
      num = +arg;
    const panel = $('#tr-work');
    if (!panel) return;
    if (kind !== 'drawer' && kind !== 'toggle') panel.classList.remove('tr-open');
    switch (kind) {
      case 'drawer':
        panel.classList.toggle('tr-open');
        return;
      case 'quiet':
        reader = !reader;
        panel.classList.toggle('tr-quiet', reader);
        break;
      case 'collapse':
        opened.clear();
        filterOnly = false;
        break;
      case 'all':
      case 'changes':
        filterOnly = kind === 'changes';
        break;
      case 'toggle':
        if (opened.has(arg)) opened.delete(arg);
        else opened.add(arg);
        break;
      case 'section':
      case 'part': {
        const d = kind === 'part' ? parts[num] : parts.find((p) => p.section_id === num);
        select(d);
        view = 'read';
        return paint(kind === 'part' ? 'tr-p' + num : 'tr-s' + num);
      }
      case 'list': {
        let rowsHere;
        if (arg === 'here')
          rowsHere =
            selection.original === parts[selection.num]?.original
              ? records.filter((d) => d.part === selection.num)
              : choices(selection);
        else
          rowsHere =
            arg[0] === 's'
              ? descendants(+arg.slice(1))
              : records.filter((d) => d.part === +arg.slice(1));
        options = rowsHere.map((d) => d.index);
        view = 'list';
        break;
      }
      case 'detail':
        if (r.browser) return openDraft(drafts().find((d) => d.key === r.key) || r);
        if (view === 'detail' && idx === num) return handle('back');
        idx = num;
        view = 'detail';
        focusOrigin(r);
        break;
      case 'compare': {
        const d = arg === 'here' ? selection : r,
          all = group(d);
        const a = all.includes(r) ? r : all[0];
        pick = [a.index, all.find((item) => item !== a).index];
        focusOrigin(d);
        view = 'compare';
        break;
      }
      case 'compose': {
        if (!selection) return navigate('write');
        chooseChapter(selection.section_id, selection.block_key);
        readOnlyMain = false;
        return navigate('write');
      }
      case 'back':
        view = 'read';
        return paint('tr-p' + selection?.num);
      case 'edit':
        return launch(selection);
      case 'write':
        return launch(parts[num]);
      case 'fork':
        return launch(r, true);
      case 'resume':
        return launch(r, false, true);
      default:
        return;
    }
    paint();
  }
  function sentence(e) {
    const item = e.target.closest('[data-sentence]');
    if (!item || reader || busy || window.getSelection()?.toString()) return;
    const [n, i] = item.dataset.sentence.split(':').map(Number),
      part = parts[n];
    select({
      ...part,
      ...part.spans[i],
      original: part.spans[i].text,
      place: part.place + ' · 第 ' + (i + 1) + ' 句',
    });
    paint();
    const bar = $('.tr-para.on .tr-actions');
    if (bar && bar.getBoundingClientRect().bottom > $('#tr-scroll').getBoundingClientRect().bottom)
      bar.scrollIntoView({ block: 'nearest' });
  }
  document.addEventListener('click', sentence);
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && e.target.matches('[data-sentence]')) sentence(e);
  });
  document.addEventListener('change', (e) => {
    if (e.target.dataset.compare == null) return;
    const i = +e.target.dataset.compare,
      next = +e.target.value;
    if (pick[1 - i] === next) pick[1 - i] = pick[i];
    pick[i] = next;
    paint();
  });
  async function refreshPrivate() {
    if (!project || busy || page !== 'tree' || editing() || !$('#tr-work')) return;
    const who = owner(),
      before = local.map((d) => d.id + d.revision).join();
    await fetchData();
    if (who !== owner() || busy || page !== 'tree' || !$('#tr-work')) return;
    if (!error && before === local.map((d) => d.id + d.revision).join()) return;
    const ids = records.map((r) => r.id || r.key);
    index();
    const match = (i) => records.findIndex((d) => (d.id || d.key) === ids[i]);
    if (view === 'compare') {
      pick = pick.map(match);
      if (pick.some((i) => i < 0) || !pick.every((i) => group(records[pick[0]]).includes(records[i])))
        view = 'read';
    }
    if (view === 'detail') idx = match(idx);
    if (view === 'list') options = options.map(match).filter((i) => i >= 0);
    if ((view === 'detail' && idx < 0) || (view === 'compare' && pick.includes(-1))) view = 'read';
    paint();
  }
  const channel =
    typeof BroadcastChannel !== 'undefined' ? new BroadcastChannel('reviewgit-tree') : null;
  if (channel)
    channel.onmessage = (event) => {
      if (
        event.data === 'submitted' &&
        project &&
        !busy &&
        page === 'tree' &&
        !editing() &&
        view === 'read'
      ) {
        guarded(load);
      } else refreshPrivate();
    };
  window.addEventListener('focus', refreshPrivate);
  const notify = () => channel?.postMessage('refresh');
  async function linkReview(copy, response) {
    try {
      const row = (await call('list')).drafts.find((d) => d.id === copy.treeId);
      if (!row || row.revision !== copy.treeRevision || joinText(row) !== copy.text) return;
      await call('save', { draft: { id: row.id, revision: row.revision, mr_id: response.mr_id } });
    } catch {
      toast('已送审，个人记录暂未关联审稿单，可在项目树按章节查找。');
    } finally {
      channel?.postMessage('submitted');
    }
  }
  function finishEditor() {
    editId = null;
    document.body.classList.remove('treeEditing');
    history.replaceState(null, '', '/#write');
  }
  return {
    fetchData,
    mount,
    ready,
    handle,
    call,
    current,
    joinText,
    notify,
    linkReview,
    editing,
    finishEditor,
  };
})();
