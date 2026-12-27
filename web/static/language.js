'use strict';

// Both tools are opt-in. Keep the live editor, selection, citations and undo stack intact.
function languageDialog(title, content) {
  const panel = $('#language');
  panel.innerHTML = `<header class="pair"><h2 id="language-title">${esc(title)}</h2>
    <button class="btn compact" id="exitLanguage">关闭</button></header>${content}`;
  $('#exitLanguage').onclick = () => panel.close();
  panel.onclose = () => {
    if (!panel.open) panel.replaceChildren();
  };
  panel.showModal();
  return panel;
}

const transitions = {
  因果待核对: '这里出现因果措辞。先核对是否包含否定、保留或争议。',
  推断: '因此、据此推测。说明哪些前提支持判断，并保留不确定性。',
  因果表述: '导致、由于。先排除反向解释和混杂因素。相关性本身不足以支持因果。',
  递进: '进一步、更重要的是。后句应增加一层发现或推进论证。',
  并列补充: '此外、同时。两项发现处于同一层次。',
  对比: '相比之下、而。先确认指标、对照和测量条件是否可比。',
  转折: '然而、但。后句是否改变了前句带来的预期？',
  让步: '尽管、即使。交代保留哪项事实，又限制哪项结论。',
  条件: '当……时、仅在……条件下。条件改变，判断是否仍成立？',
  举例: '例如、以……为例。案例需对应上文的一般判断。',
  解释: '换言之、这可能与……有关。区分换一种说法和提出新解释。',
  时序: '随后、在……之后。先后顺序不足以说明因果。',
  总结: '综上、总体而言。结论范围不要超过前文依据。',
  承接: '可以重复上句的关键对象，引出下一个问题。',
};

function openSentenceReview(text, writing) {
  if (!text.trim()) return toast('请先写一段正文，再检查句子。');
  const rows = inspectSentences(text);
  const editor = writing && $('#body');
  const at =
    editor && editor.selectionStart !== editor.selectionEnd
      ? rows.findIndex((r) => editor.selectionStart >= r.start && editor.selectionStart < r.end)
      : rows.findIndex((r) => r.warnings.length);
  if (!rows.length) return;
  const panel = languageDialog(
    writing ? '逐句检查' : '原句分析',
    `
    <p class="meta">本机规则初筛 · ${rows.length} 句，${rows.filter((r) => r.warnings.length).length} 句有提示。标注仅供本次推敲，不会修改原文。</p>
    <div class="langSplit"><div id="sentences" aria-label="选择句子"></div><section id="readingNotes"></section></div>`,
  );
  const list = $('#sentences');
  list.innerHTML = rows
    .map(
      (r, i) => `<button class="linePick" data-index="${i}">
    <b>${i + 1}</b><span>${esc(r.text)}${r.warnings.length ? '<small>值得复核</small>' : ''}</span></button>`,
    )
    .join('');
  const choices = [
    '背景',
    '定义',
    '问题',
    '目的',
    '方法',
    '结果',
    '解释',
    '比较',
    '评价',
    '限定',
    '总结',
    '过渡',
    '未知',
  ];
  function renderLine(i) {
    const r = rows[i],
      notes = $('#readingNotes');
    const field = (label, key, values) => `<label>${label}<select data-label="${key}">
      ${[...new Set([r[key], ...values])].map((v) => option(v, v, r[key])).join('')}</select></label>`;
    const sources = [...new Set(Array.from(r.text.matchAll(/\[证据\s*#(\d+)\]/g), (m) => m[1]))];
    list.querySelector('[aria-current]')?.removeAttribute('aria-current');
    const activeLine = list.children[i];
    activeLine.setAttribute('aria-current', 'true');
    activeLine.scrollIntoView({ block: 'nearest' });
    const preview =
      text.slice(rows[i - 1]?.start ?? r.start, r.start) + text.slice(r.end, rows[i + 1]?.end ?? r.end);
    notes.innerHTML = `<div class="pair"><h3>第 ${i + 1} 句</h3>
      ${writing ? '<button class="link" id="locateSentence">回正文修改 ↗</button>' : ''}</div>
      ${r.warnings.map(note).join('')}
      <div><b>句子作用</b><div class="roleList">${choices.map((role) => `<button data-role="${role}" aria-pressed="${r.roles.includes(role)}">${role}</button>`).join('')}</div></div>
      <div class="fieldPair">
      ${field('表述归属', 'voice', ['本文陈述', '文献转述', '多篇综合', '作者判断', '转述与判断', '行文组织', '待核对'])}
      ${field('句法结构', 'structure', ['单主干', '主从复句', '并列分句', '混合复句', '分句待核对'])}
      </div>
      <div class="frame">参考句式　${esc(r.frame)}</div>
      ${field('逻辑关系' + (r.marker ? ' · 检出“' + esc(r.marker) + '”' : ' · 未见显式标记'), 'relation', [...Object.keys(transitions), '隐式关系待核对'])}
      <p class="logicHint"></p>
      ${writing ? sources.map((id) => `<details><summary>核对原句 [${id}]</summary><p>${esc(getCard(id)?.excerpt || '当前项目没有这条原句，请核对引用。')}</p></details>`).join('') : ''}
      ${
        writing
          ? `<details id="removePreview"><summary>试着略去这句</summary>
       <p class="meta">只预览相邻句。是否丢失了条件、独有出处、转折或下文指代？</p>
       <p>${esc(preview || '略去后，这段没有其他句子。')}</p></details>`
          : ''
      }`;
    notes.scrollTop = 0;
    const hint = () => {
      notes.querySelector('.logicHint').textContent =
        transitions[r.relation] || '可以没有连接词。先看前后是否共享对象、前提或例证，再决定是否补词。';
    };
    hint();
    notes.onchange = (ev) => {
      const key = ev.target.dataset.label;
      if (key) r[key] = ev.target.value;
      hint();
    };
    notes.querySelectorAll('[data-role]').forEach((el) => {
      el.onclick = () => {
        const v = el.dataset.role;
        r.roles =
          v === '未知'
            ? []
            : r.roles.includes(v)
              ? r.roles.filter((k) => k !== v)
              : r.roles.filter((k) => k !== '未知').concat(v);
        if (!r.roles.length) r.roles.push('未知');
        notes
          .querySelectorAll('[data-role]')
          .forEach((t) => t.setAttribute('aria-pressed', r.roles.includes(t.dataset.role)));
      };
    });
    if (writing)
      $('#locateSentence').onclick = () => {
        panel.close();
        if (!editor.isConnected || text !== editor.value) return toast('正文已变化，请重新检查。');
        editor.focus();
        editor.setSelectionRange(r.start, r.end);
      };
  }
  list.onclick = (e) => {
    const target = e.target.closest('[data-index]');
    if (target) renderLine(+target.dataset.index);
  };
  renderLine(Math.max(0, at));
}

// Send only a selected term or a small set of possible names to the local index.
function draftTerms(value) {
  const selected = new Set();
  for (const m of value.matchAll(
    /[“「"]([^”」"\n]{2,40})[”」"]|\b[A-Z][A-Z\d-]{1,14}\b|[\u4e00-\u9fff]{2,10}(?:机制|效应|指数|理论|定律|模型|系数|因子|框架|范式)/g,
  )) {
    const word = m[1] || m[0].split(/提出了?|采用了?|称为|定义为|所谓|本文|这种|一种|基于|的/).pop();
    if (word.length >= 2) selected.add(word);
    if (selected.size === 12) break;
  }
  return [...selected];
}

function openTermIndex() {
  const input = $('#body');
  const selection = input?.value.slice(input.selectionStart, input.selectionEnd).trim();
  const query = selection && selection.length <= 100 && !/[\r\n]/.test(selection) ? selection : '';
  const candidates = input ? draftTerms(input.value) : [];
  languageDialog(
    '本机项目术语库',
    `
    <form id="termSearch" class="row"><input type="search" aria-label="查术语" placeholder="输入词语或缩写，按原文精确检索" maxlength="100" value="${esc(query)}">
    <button class="btn primary">查询</button><button type="button" id="termAll" class="btn">术语列表</button>
    ${candidates.length ? '<button type="button" class="btn" id="checkTerms">检查正文用词</button>' : ''}</form>
    <p class="meta" id="termCoverage"></p>
    <div class="langSplit"><div id="termList"></div><section id="termNotes"></section></div>
    <p class="meta">按原文大小写匹配。标记只存入本机项目。未检出时请核对译名、缩写与索引范围。</p>`,
  );
  const search = $('#termSearch'),
    box = search.querySelector('input');
  const list = $('#termList'),
    detail = $('#termNotes');
  let pending = false;
  function showItem(items, n) {
    const t = items[n];
    list.querySelector('[aria-current]')?.removeAttribute('aria-current');
    list.children[n].setAttribute('aria-current', 'true');
    detail.innerHTML = `<div class="pair"><h3>${esc(t.term)}</h3>${tag('检出 ' + t.count + ' 篇', !t.count)}</div>
      ${!t.count ? note('当前范围未检出。若为新概念，请给出定义，并标为自定义。') : ''}
      ${t.alternatives.length ? note('检出多种释义或写法，请逐条核对，不自动合并。' + t.alternatives.join(' / ')) : ''}
      ${t.status === '存疑' ? note('这个词已标记存疑。请检查定义和当前语境是否相符。') : ''}
      <form class="stack" id="markTerm"><label>含义或推荐写法<input maxlength="500" placeholder="可补充英文全称或限定条件" value="${esc(t.meaning)}"></label>
      <div class="row"><select aria-label="术语状态">${['推荐', '存疑', '自定义', '候选']
        .filter((s) => s !== '推荐' || t.count)
        .map((s) => option(s, s === '候选' ? '清除标记' : s, t.status))
        .join('')}</select>
      <button class="btn primary">保存标记</button></div><small role="status"></small></form>
      ${t.samples
        .map(
          (
            s,
          ) => `<article class="termSource"><b>${esc(s.title)}</b><small>文献 #${s.id} · ${esc(s.kind)}</small>
        <p>${esc(s.before)}<mark>${esc(t.term)}</mark>${esc(s.after)}</p></article>`,
        )
        .join('')}`;
    const form = $('#markTerm');
    if (['候选', '未检出'].includes(t.status))
      form.querySelector('select').value = t.count ? '推荐' : '自定义';
    form.onsubmit = async (e) => {
      e.preventDefault();
      if (pending) return;
      pending = true;
      const status = form.querySelector('select').value;
      const meaning = form.querySelector('input').value;
      const output = form.querySelector('small');
      const save = form.querySelector('button');
      save.disabled = true;
      try {
        const result = await api('/api/terms', { term: t.term, meaning, status, previous: t.revision });
        if (!form.isConnected) return;
        t.revision = result.revision;
        t.status = status === '候选' && !t.count ? '未检出' : status;
        t.meaning = status === '候选' ? '' : meaning;
        list.children[n].innerHTML = termRow(t);
        showItem(items, n);
        detail.querySelector('form small').textContent = '已保存到本机';
      } catch (err) {
        output.textContent = err.message;
      } finally {
        pending = false;
        save.disabled = false;
      }
    };
    detail.scrollTop = 0;
  }
  function termRow(t) {
    return `<b>${esc(t.term)}</b><small>${t.count} 篇 · ${esc(t.status)}</small>`;
  }
  async function lookup(queries) {
    if (pending) return;
    pending = true;
    list.innerHTML = '';
    detail.textContent = '正在检索本机文献…';
    try {
      const result = queries.length
        ? await api('/api/terms/lookup', { queries })
        : await api('/api/terms');
      if (!list.isConnected) return;
      const items = result.items;
      $('#termCoverage').textContent =
        (queries.length > 1 ? '试查正文中的前 12 个候选词 · ' : '') + result.coverage;
      list.innerHTML = items
        .map((t, i) => `<button class="linePick termRow" data-index="${i}">${termRow(t)}</button>`)
        .join('');
      list.onclick = (ev) => {
        const button = ev.target.closest('[data-index]');
        if (button && !pending) showItem(items, +button.dataset.index);
      };
      if (items.length) showItem(items, 0);
      else detail.textContent = '暂无候选。请先从 Zotero 选用论文，或搜索词语并添加个人定义。';
    } catch (err) {
      detail.textContent = err.message;
    } finally {
      pending = false;
    }
  }
  search.onsubmit = (e) => {
    e.preventDefault();
    lookup(box.value.trim() ? [box.value.trim()] : []);
  };
  $('#termAll').onclick = () => {
    box.value = '';
    lookup([]);
  };
  if (candidates.length)
    $('#checkTerms').onclick = () => {
      box.value = '';
      lookup(candidates);
    };
  lookup(query ? [query] : candidates);
}
