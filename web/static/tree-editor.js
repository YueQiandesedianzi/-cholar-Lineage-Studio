'use strict';

// Each editor has one immutable anchor and one private message history. It never
// calls the merge endpoint. Handoff creates a fresh copy in the usual review flow.
const TreeEditor = (() => {
  const prompts = {
    收紧结论: '保留限定条件，去掉无法由材料支持的比较和因果判断。',
    转述研究: '交代研究对象、条件和结果，保留原文的限定语和出处。',
    比较研究: '比较选中的研究，明确测试条件、评价指标和不可比之处。',
    作者评价: '区分文献转述和作者判断，指出证据的适用范围。',
    段落衔接: '写一句连接上下文的过渡，不补充实验事实。',
  };
  // Team imports assign each excerpt a synthetic paper_id. Use publication
  // metadata there so two quotations from one paper cannot enable comparison.
  const publication = (c) => {
    if (!team) return c.paper_id;
    const doi = (c.doi || '').trim().toLowerCase().replace(/^(?:https?:\/\/(?:dx\.)?doi\.org\/|doi:\s*)/, '');
    return doi || (c.paper_title || '').normalize('NFKC').toLowerCase().replace(/\s+/g, '');
  };
  const control = (id, text, style = 'btn', disabled = false) =>
    `<button type="button" data-edit="${id}" class="${style}" ${disabled ? 'disabled' : ''}>${text}</button>`;
  const field = (id) => document.getElementById('tr-' + id);
  const stamp = () => new Date().toISOString();
  let leaveGuard = null;

  function start(item, configured, path) {
    const host = field('editor'),
      d = structuredClone(item);
    let saving = null,
      timer,
      dirty = false,
      waiting = false,
      failed = false,
      conflict = false,
      handing = false;
    let mode = d.mode === 'chat' ? 'chat' : 'rewrite',
      suggestion = null,
      undo = null;
    const cited = cards.filter((c) => c.status === 'verified' && c.section_ids.includes(d.section_id));
    const template = Object.hasOwn(prompts, d.template) ? d.template : Object.keys(prompts)[0];
    const context = d.base.slice(Math.max(0, d.start - 140), d.start);
    const tail = d.base.slice(d.end, d.end + 140);
    host.innerHTML = `<div class="pair tr-editor-title"><div><small>${esc(path)}</small><h2>${esc(title())}</h2></div>
  <div class="row"><span id="tr-status" class="meta" role="status">本机草稿</span>${control('home', '返回项目树', 'link')}</div></div>
  <div class="tr-edit-grid">
   <div class="tr-card">
    <div class="pair"><h3>修改正文</h3>${tag(d.original ? '仅修改选区' : '本节新稿')}</div>
    ${!ProjectTree.current(d) ? note('原文已经更新。本窗口保留旧稿，不能直接转入送审。') : ''}
    <div class="tr-source"><small>原文与上下文</small><p class="tr-text">${formatText(context)}<span class="tr-mark">${formatText(d.original || '在这里开始写作')}</span>${formatText(tail)}</p></div>
    <label>个人草稿<textarea rows="5" maxlength="500000" id="tr-text" placeholder="在这里修改，或从右侧采纳 AI 建议">${esc(d.text)}</textarea></label>
    <label>修改说明 <small>选填，仅自己可见</small><textarea rows="2" maxlength="4000" id="tr-note" placeholder="为什么要改这一处？">${esc(d.note || '')}</textarea></label>
    <div class="pair">${control('undo', '撤销采纳', 'link', true)}${control('fork', '另存为新方案', 'btn')}</div>
    <div id="tr-failure" role="alert"></div>
    <div class="tr-bottom"><small>只把修改后的正文和出处带到全文写作。核对后再提交审核。</small>
    <div class="pair">${control('save', '保存草稿', 'btn')}${control('use', '转到全文写作 →', 'btn primary', !ProjectTree.current(d))}</div></div>
   </div>
   <div class="tr-card">
    <div class="pair"><h3>AI 写作助手</h3>${tag(configured ? 'DSH · 已设密钥' : 'DSH · 未配置', !configured)}</div>
    <div class="seg">${control('rewrite', '按模板写', '')}${control('chat', '连续对话', '')}</div>
    ${!configured ? note('未配置 DSH，可手动编辑和记录想法。请按 README 配置本机桥接密钥和模型。') : ''}
    <div id="tr-templatebox"><label>写作模板<select id="tr-template">${Object.keys(prompts)
      .map((k) => option(k, k, template))
      .join('')}</select></label>
    <small id="tr-intent"></small></div>
    <details class="tr-inputs"><summary>选择已核验的原句 · <span id="tr-count"></span></summary>
    ${
      cited
        .map(
          (
            c,
          ) => `<div class="tr-cite"><label><input type="checkbox" value="${c.id}" ${d.sources?.[c.id] === c.revision ? 'checked' : ''}>
    <b>[${c.id}] ${esc(c.paper_title || c.title || c.field)}</b></label>
    <p>${esc(c.excerpt)}</p>${control('insert:' + c.id, '在草稿中插入出处', 'link')}</div>`,
        )
        .join('') || '<small>请先在原文核验中确认并关联本节。</small>'
    }</details>
    <div id="tr-log"></div>
    <label id="tr-label" for="tr-question"></label>
    <textarea rows="2" maxlength="1400" placeholder="例如，首次和第三次的恢复率能直接比较吗？" id="tr-question">${esc(d.question || '')}</textarea>
    <small id="tr-scope"></small>
    <div class="pair">${control('memo', '只记想法', 'link')}${control('ask', '发送', 'btn primary', !configured)}</div>
    <div id="tr-ai-error" role="alert"></div>
    <div id="tr-proposal"></div>
   </div></div>`;
    const input = field('text'),
      question = field('question');
    const sourceBox = () =>
      Array.from(host.querySelectorAll('.tr-cite input:checked')).map((n) =>
        cited.find((c) => c.id === Number(n.value)),
      );
    function syncFields() {
      if (d.text !== input.value && d.mr_id) d.mr_id = null;
      d.text = input.value;
      d.note = field('note').value;
      d.question = question.value;
      d.mode = mode;
      d.template = field('template').value;
      d.sources = Object.fromEntries(sourceBox().map((c) => [c.id, c.revision]));
      field('count').textContent = sourceBox().length + ' / ' + cited.length;
      field('intent').textContent = prompts[d.template];
    }
    function status(text) {
      field('status').textContent = text;
    }
    function fail(message) {
      field('failure').innerHTML = message ? note(message) : '';
    }
    function changed() {
      syncFields();
      dirty = true;
      clearTimeout(timer);
      if (conflict) return;
      status('正在保存…');
      timer = setTimeout(() => flush().catch(() => {}), 350);
    }
    // Serialize saves even if an AI reply arrives while a keystroke is in flight.
    // Never replace current fields with a previous HTTP response.
    async function flush() {
      clearTimeout(timer);
      if (conflict) throw Error('另一窗口已保存更新，请另存为新方案。');
      if (!saving)
        saving = (async () => {
          while (dirty) {
            dirty = false;
            try {
              const result = await ProjectTree.call('save', { draft: d });
              d.revision = result.draft.revision;
              failed = false;
              fail('');
              ProjectTree.notify();
            } catch (e) {
              dirty = failed = true;
              conflict = e.status === 409;
              status('尚未保存');
              fail(e.message);
              throw e;
            }
          }
          status('已保存到本机');
        })().finally(() => {
          saving = null;
        });
      return saving;
    }
    leaveGuard = () => !!(waiting || saving || failed || dirty);
    function history() {
      const rows = [];
      let length = 0;
      // A request without a following response (timeout or interrupted save)
      // remains on the timeline but must not become a second prompt on retry.
      for (const [i, m] of [...d.messages.entries()].reverse()) {
        if (m.role === 'user' && d.messages[i + 1]?.role !== 'assistant') continue;
        if (m.mode !== 'chat' || m.local || m.failed) continue;
        const text = m.text ?? m.content;
        length += text.length;
        if (rows.length === 12 || length > 16000 || text.length > 4000) break;
        rows.unshift({ role: m.role, text });
      }
      return rows;
    }
    function showMode() {
      host
        .querySelectorAll('.seg button')
        .forEach((b) => b.classList.toggle('active', b.dataset.edit === mode));
      field('templatebox').hidden = mode === 'chat';
      field('label').textContent = mode === 'chat' ? '继续讨论' : '写作要求（选填）';
      field('scope').textContent =
        mode === 'chat'
          ? '仅发送当前草稿、勾选原句、问题和这份方案最近 ' + history().length + ' 条对话。'
          : '仅发送当前草稿、勾选原句和模板要求，不发送全文和对话历史。';
      host.querySelector('[data-edit="ask"]').textContent = waiting
        ? '等待回答…'
        : mode === 'chat'
          ? '发送给 AI'
          : '生成修改建议';
    }
    function log() {
      field('log').innerHTML = d.messages
        .map((m, i) =>
          m.mode && m.mode !== mode
            ? ''
            : `<div class="tr-message ${m.role === 'user' ? 'mine' : ''}"><small>${m.role === 'assistant' ? 'AI 助手' : esc(d.author)}　·　${m.local ? '个人想法' : m.mode === 'chat' ? '对话' : '模板写作'}</small><p>${esc(m.text ?? m.content)}</p>
    ${m.role === 'assistant' ? control('suggest:' + i, '作为修改建议', 'link') : ''}</div>`,
        )
        .join('');
      field('log').scrollTop = field('log').scrollHeight;
      showMode();
    }
    function showProposal(i) {
      const m = d.messages[i],
        base = input.value;
      suggestion = { base, text: m.text ?? m.content };
      field('proposal').innerHTML = `<div class="tr-source"><strong>对照修改</strong>
     ${m.basis !== base ? note('回答生成后草稿已有修改，请按当前版本重新核对。') : ''}
     ${comparison(base, suggestion.text)}<div class="pair">${control('reject', '不采纳', 'link')}${control('accept', '采纳到个人草稿', 'btn primary')}</div></div>`;
      field('proposal').scrollIntoView({ block: 'nearest' });
    }
    function clearProposal() {
      suggestion = null;
      field('proposal').innerHTML = '';
    }
    function lock(active) {
      host.querySelectorAll('button,textarea,select,input').forEach((el) => {
        if (active) {
          el.dataset.wasDisabled = String(el.disabled);
          el.disabled = true;
        } else el.disabled = el.dataset.wasDisabled === 'true';
      });
    }
    async function ask() {
      const questionText = question.value.trim(),
        selected = sourceBox(),
        basis = input.value.trim();
      if (mode === 'chat' && !questionText) throw Error('请先写下要讨论的问题。');
      if (
        mode === 'rewrite' &&
        d.template === '比较研究' &&
        new Set(selected.map(publication)).size < 2
      )
        throw Error('请勾选来自至少两篇不同文献的原句。');
      if (!basis && !selected.length) throw Error('先写一段草稿，或勾选已核验的资料。');
      const instruction =
        mode === 'chat' ? questionText : prompts[d.template] + (questionText ? ' ' + questionText : '');
      const request = {
        mode,
        text: basis || '根据勾选的资料起草本段。',
        instruction,
        context: selected.map((c) => `[证据 #${c.id}] ${c.excerpt}`).join('\n'),
        history: mode === 'chat' ? history() : [],
      };
      const message = {
        role: 'user',
        text: instruction,
        label: questionText || d.template,
        mode,
        at: stamp(),
        sources: d.sources,
      };
      waiting = true;
      lock(true);
      showMode();
      clearProposal();
      try {
        if (selected.length) {
          const latest = team ? (await api('/api/team')).cards : await api('/api/cards');
          if (
            !selected.every((c) =>
              latest?.some(
                (row) =>
                  row.id === c.id &&
                  row.status === 'verified' &&
                  row.section_ids.includes(d.section_id) &&
                  row.revision === c.revision &&
                  row.excerpt === c.excerpt,
              ),
            )
          )
            throw Error('选用的原句已更新或撤回，请重新核验后打开。');
        }
        d.messages.push(message);
        question.value = '';
        changed();
        log();
        await flush();
        const { reply } = await ProjectTree.call('ask', { request });
        d.messages.push({ role: 'assistant', text: reply, mode, at: stamp(), basis: request.text });
        changed();
        log();
        await flush();
        if (mode === 'rewrite') showProposal(d.messages.length - 1);
      } catch (e) {
        question.value = questionText;
        changed();
        throw e;
      } finally {
        waiting = false;
        lock(false);
        showMode();
      }
    }
    async function handoff() {
      if (!input.value.trim()) throw Error('请先写入草稿。');
      if (input.value === d.original) throw Error('草稿和原文一致。');
      await flush();
      const fresh = (await ProjectTree.call('list')).drafts.find((row) => row.id === d.id);
      if (!fresh || fresh.revision !== d.revision) {
        conflict = true;
        throw Error('另一个窗口已更新此稿。请另存为新方案，或重新打开最新草稿。');
      }
      const state = team ? await api('/api/team') : null;
      if (team && state.binding !== team.binding) throw Error('团队已切换，请保留草稿。');
      const latest = team ? state.project : await api('/api/workspace');
      const current = latest.blocks.find((b) => b.key === d.block_key);
      if (
        latest.project_id !== d.project_id ||
        !latest.sections.some((s) => s.id === d.section_id && s.title === d.section_title) ||
        (d.block_key
          ? current?.hash !== d.old_hash || current?.content.text !== d.base
          : latest.blocks.some((b) => b.content.section_id === d.section_id))
      )
        throw Error('原文版本或章节已经更新，未覆盖正文。请返回项目树重新选句。');
      sid = d.section_id;
      const copy = makeDraft(current);
      copy.text = ProjectTree.joinText(d);
      copy.treeId = d.id;
      copy.treeRevision = d.revision;
      // Only explicit insertion confirms a reference. Unknown AI-generated tags
      // remain unbound and the existing submitData() validation blocks them.
      copy.proofs = { ...copy.proofs, ...d.inserted };
      draft = copy;
      stash();
      leaveGuard = null;
      ProjectTree.finishEditor();
      openDraft(copy);
      toast('个人草稿已放入全文写作。请检查引用后再送审。');
    }
    async function act(cmd) {
      if (waiting || handing) return;
      field('ai-error').innerHTML = '';
      const [kind, num] = cmd.split(':');
      switch (kind) {
        case 'chat':
        case 'rewrite':
          mode = kind;
          clearProposal();
          log();
          changed();
          return;
        case 'save':
          await flush();
          return;
        case 'memo':
          if (!question.value.trim()) throw Error('请先写下想法。');
          d.messages.push({ role: 'user', text: question.value.trim(), local: true, at: stamp() });
          question.value = '';
          changed();
          log();
          return flush();
        case 'ask':
          return ask();
        case 'suggest':
          return showProposal(+num);
        case 'reject':
          return clearProposal();
        case 'accept':
          if (input.value !== suggestion.base) throw Error('草稿已变化，请重新点「作为修改建议」核对。');
          undo = { text: input.value, after: suggestion.text };
          input.value = undo.after;
          host.querySelector('[data-edit="undo"]').disabled = false;
          clearProposal();
          changed();
          return flush();
        case 'undo':
          if (!undo || input.value !== undo.after)
            throw Error('采纳后又编辑了草稿，撤销会覆盖新内容，请手动调整。');
          input.value = undo.text;
          undo = null;
          host.querySelector('[data-edit="undo"]').disabled = true;
          changed();
          return flush();
        case 'insert': {
          const c = cited.find((r) => r.id === Number(num));
          input.setRangeText('[证据 #' + c.id + ']', input.selectionStart, input.selectionEnd, 'end');
          d.inserted = { ...d.inserted, [c.id]: c.revision };
          input.focus();
          changed();
          return;
        }
        case 'use':
          handing = true;
          lock(true);
          try {
            await handoff();
          } finally {
            handing = false;
            lock(false);
          }
          return;
        case 'home':
          await flush();
          location.replace('/#tree');
          return;
        case 'fork': {
          // A fork includes the text and links to its parent; conversations stay with their source.
          if (saving) await saving.catch(() => {});
          if (!conflict) await flush();
          const parent = d.id;
          d.id = uid();
          d.revision = 0;
          d.parent_id = parent;
          if (!conflict) d.messages = [];
          log();
          clearProposal();
          d.mr_id = null;
          conflict = false;
          changed();
          await flush();
          const url = new URL(location.href);
          url.searchParams.set('edit', d.id);
          window.history.replaceState(null, '', url);
          toast('本窗口已切换到新方案，原方案仍保留。');
          return;
        }
      }
    }

    host.oninput = () => {
      field('ai-error').innerHTML = '';
      changed();
    };
    host.onclick = (e) => {
      const b = e.target.closest('[data-edit]');
      if (b)
        act(b.dataset.edit).catch((err) => {
          field('ai-error').innerHTML = note(err.message);
          field('ai-error').scrollIntoView({ block: 'nearest' });
        });
    };
    syncFields();
    log();
  }
  window.addEventListener('beforeunload', (e) => {
    if (leaveGuard?.()) {
      e.preventDefault();
      e.returnValue = '';
    }
  });
  return { start };
})();
