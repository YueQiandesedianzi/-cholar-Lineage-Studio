'use strict';
// Blind annotation never requests a machine prediction. Store only labels and compact offsets.
const el = (id) => document.getElementById(id);
const compact = (s) => s.replace(/\s/gu, '');
const code = (s) => Array.from(compact(s));
const equal = (a, b) => JSON.stringify(a) === JSON.stringify(b);
const names = { research: '原始研究', review: '叙述性综述', systematic: '系统综述' };
const demo = [
  '本研究在两种温度下测量薄膜的拉伸强度。',
  '升温后，薄膜的拉伸强度降低了 12%。',
  '但样本量较小，尚不能据此推断其他材料的表现。',
];
const sample = {
  id: '练习',
  mode: 'research',
  lang: 'zh',
  widths: demo.map((s) => code(s).length),
  title: '温度对薄膜拉伸强度的影响',
  location: '合成段落 · 点击句首编号切换句子',
};
let catalog, papers, page, line, rows, session, localKey, pair, texts;
const matched = new Map();
const entries = () => session.items;
const current = () => entries()[page.id];
const at = () => papers.indexOf(page);
const tell = (s) => (el('state').textContent = s);
const help = (s) => (el('error').textContent = s);
const buttons = (box, options, active, click) => {
  box.replaceChildren();
  for (const [key, label] of Object.entries(options)) {
    const b = document.createElement('button');
    b.textContent = label;
    if (active) b.setAttribute('aria-pressed', active.includes(key));
    b.onclick = () => click(key);
    box.append(b);
  }
};
async function hash(value) {
  const bytes = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(value));
  return Array.from(new Uint8Array(bytes), (v) => v.toString(16).padStart(2, '0')).join('');
}
async function findPassage(s, body) {
  const all = compact(body),
    start = compact(s.hint);
  const width = s.widths.reduce((a, b) => a + b);
  let pos = -1;
  for (let n = 0; n < 60; n++) {
    pos = all.indexOf(start, pos + 1);
    if (pos < 0) break;
    const raw = Array.from(all.slice(pos, pos + width * 2)).slice(0, width);
    if ((await hash(raw.join(''))) !== s.digest) continue;
    const gaps = new Set(s.spaces);
    let offset = 0;
    return s.widths.map((w) => {
      const sentence = raw
        .slice(offset, offset + w)
        .map((ch, i) => (i && gaps.has(i + offset) ? ' ' : '') + ch)
        .join('');
      offset += w;
      return sentence;
    });
  }
  return null;
}

function valid(a, s) {
  if (!a || a.digest !== s.digest || !Array.isArray(a.terms) || a.terms.length < 1 || a.terms.length > 3)
    return false;
  const size = s.widths.reduce((x, y) => x + y);
  if (
    !a.terms.every((t) => {
      if (!Array.isArray(t) || t.length !== 2) return false;
      const [x, y] = t;
      let edge = 0;
      return (
        Number.isInteger(x) &&
        Number.isInteger(y) &&
        0 <= x &&
        x < y &&
        y <= size &&
        !s.widths.some((w) => {
          edge += w;
          return x < edge && edge < y;
        })
      );
    })
  )
    return false;
  if (new Set(a.terms.map((t) => t.join())).size !== a.terms.length) return false;
  if (!a.slots || typeof a.slots !== 'object' || Array.isArray(a.slots)) return false;
  for (const [key, indices] of Object.entries(a.slots)) {
    if (
      !Object.hasOwn(catalog.options[s.mode], key) ||
      !Array.isArray(indices) ||
      !indices.length ||
      new Set(indices).size !== indices.length ||
      !indices.every((n) => Number.isInteger(n) && n >= 0 && n < s.widths.length)
    )
      return false;
  }
  return ['roles', 'voice', 'structure', 'relations'].every((k) => {
    if (!Array.isArray(a[k]) || a[k].length !== s.widths.length - Number(k === 'relations'))
      return false;
    return a[k].every((value) => {
      const vs = k === 'roles' ? value : [value];
      return (
        Array.isArray(vs) &&
        vs.length &&
        new Set(vs).size === vs.length &&
        (!vs.includes('待核对') || vs.length === 1) &&
        vs.every((v) => catalog.options[k].includes(v))
      );
    });
  });
}
function fields(a) {
  return [a.roles, a.voice, a.structure, a.relations, Object.entries(a.slots).sort(), a.terms];
}
function needsReason(s) {
  if (!pair.length) return false;
  const a = entries()[s.id];
  return pair.some((f) => !equal(fields(f.items[s.id]), fields(a)));
}
function done(s) {
  const a = entries()[s.id];
  return valid(a, s) && (!needsReason(s) || !!a.note?.trim());
}
function save() {
  if (localKey) {
    try {
      localStorage.setItem(localKey, JSON.stringify(session));
      tell('标注已存至本机浏览器');
    } catch {
      tell('本机未能暂存，请在关闭前导出标注。');
    }
  }
  progress();
}
function progress() {
  const count = papers.filter(done).length;
  el('count').textContent = localKey
    ? '已完成 ' + count + ' / ' + papers.length + ' 篇'
    : '练习 · 不保存';
  papers.forEach((s, i) => {
    el('picker').options[i].textContent = (done(s) ? '✓ ' : '') + s.id + '　' + s.title;
  });
}
function blank(s) {
  return {
    digest: s.digest,
    roles: s.widths.map(() => []),
    voice: s.widths.map(() => ''),
    structure: s.widths.map(() => ''),
    relations: s.widths.slice(1).map(() => ''),
    slots: {},
    terms: [],
    note: '',
  };
}
function initialize(name = '', files = [], ids = []) {
  pair = files;
  papers = name ? catalog.papers : [sample];
  localKey = name ? JSON.stringify(['reviewgit', catalog.version, name, ...ids]) : '';
  session = {
    version: catalog.version,
    reviewer: name,
    kind: pair.length ? 'decision' : 'blind',
    parents: pair.map((f) => f.reviewer),
    parentFiles: ids,
    items: {},
  };
  if (localKey) {
    try {
      const existing = JSON.parse(localStorage.getItem(localKey));
      if (existing?.version === catalog.version) session = existing;
    } catch {
      tell('未能读取本机进度。');
    }
  }
  el('identity').textContent = name ? (pair.length ? '仲裁 · ' : '独立盲标 · ') + name : '练习';
  el('setup').textContent = name ? '切换任务' : '开始或继续盲标';
  el('export').disabled = !name;
  el('picker').disabled = !name;
  el('picker').replaceChildren(...papers.map((s) => new Option(s.title, s.id)));
  el('start').close();
  openPaper(papers.find((s) => !done(s)) || papers[0]);
}
async function start() {
  const name = el('name').value.trim();
  if (!name) return help('请先填写代号。');
  if (el('kind').value === 'blind') return initialize(name);
  try {
    const inputs = ['first', 'second'].map((k) => el(k).files[0]);
    if (inputs.some((f) => !f || f.size > 512000)) return help('请选择两份完整的盲标 JSON。');
    const contents = await Promise.all(inputs.map((f) => f.text()));
    const files = contents.map((s) => JSON.parse(s));
    for (const f of files) {
      if (
        f.kind !== 'blind' ||
        f.version !== catalog.version ||
        !f.reviewer.trim() ||
        Object.keys(f.items).length !== catalog.papers.length ||
        !catalog.papers.every((s) => valid(f.items[s.id], s))
      )
        return help('标注未完成、原文有变化或版本不同。请核对两份文件。');
    }
    if (new Set([name, ...files.map((f) => f.reviewer)].map((x) => x.trim().toLowerCase())).size !== 3)
      return help('两位独立标注人和仲裁人需用三个不同署名。');
    initialize(name, files, await Promise.all(contents.map(hash)));
  } catch {
    help('标注文件无法读取，请选择 ReviewGit 导出的原始 JSON。');
  }
}
let epoch = 0;
async function openPaper(s, manual) {
  page = s;
  line = 0;
  rows = null;
  const ticket = ++epoch;
  el('picker').value = s.id;
  el('title').textContent = s.title;
  el('mode').textContent =
    names[s.mode] + ' · ' + (s.lang === 'zh' ? '中文' : '英文') + ' · ' + s.widths.length + ' 句';
  el('source').hidden = !s.url;
  if (s.url) el('source').href = s.url;
  el('where').textContent = [s.author, s.license, s.location].filter(Boolean).join('　·　');
  el('text').replaceChildren();
  for (const id of ['match', 'termBlock', 'panel']) el(id).hidden = true;
  progress();
  let found = s === sample ? demo : matched.get(s.id);
  if (!found) {
    tell('正在本机核对原句…');
    try {
      if (manual !== undefined) found = await findPassage(s, manual);
      else {
        // Reuse the current project's existing read-only paper endpoint; no external lookup.
        if (!texts) texts = await (await fetch('/api/papers', { cache: 'no-store' })).json();
        for (const p of texts) {
          const doi = (p.doi || '')
            .trim()
            .toLowerCase()
            .replace(/^https?:\/\/(?:dx\.)?doi\.org\//, '');
          if (doi !== s.doi.toLowerCase()) continue;
          found = await findPassage(s, p.full_text || p.abstract || '');
          if (found) break;
        }
      }
    } catch {
      found = null;
    }
    if (ticket !== epoch) return;
    if (!found) {
      el('match').hidden = false;
      if (manual === undefined) el('passage').value = '';
      el('hint').textContent = '从“' + s.hint + '…”开始，连续 ' + s.widths.length + ' 句。';
      tell(manual === undefined ? '本机未找到一致原文。' : '原句不一致，请核对版本、标点和引文编号。');
      return;
    }
    matched.set(s.id, found);
  }
  el('passage').value = '';
  tell(localKey ? '原句已在本机核对' : '先体验选句、标注和划词。');
  rows = found;
  // The adjudicator sees both independent decisions. Never silently adopt the first one.
  if (!current()) entries()[s.id] = blank(s);
  el('panel').hidden = el('termBlock').hidden = false;
  rows.forEach((value, i) => {
    const p = document.createElement('p'),
      b = document.createElement('button'),
      span = document.createElement('span');
    b.textContent = String(i + 1).padStart(2, '0');
    b.setAttribute('aria-label', '选择第 ' + (i + 1) + ' 句');
    span.textContent = value;
    p.append(b, span);
    p.onclick = () => {
      if (window.getSelection().isCollapsed) {
        line = i;
        render();
      }
    };
    el('text').append(p);
  });
  render();
}
function toggled(arr, v) {
  return arr.includes(v) ? arr.filter((x) => x !== v) : [...arr, v].sort();
}
function showTerm([a, b]) {
  const value = rows.join(' ');
  let seen = 0;
  return Array.from(value)
    .filter((c) => {
      if (!/\s/u.test(c)) seen++;
      return seen > a && seen <= b;
    })
    .join('')
    .trim();
}
function render() {
  const a = current(),
    opts = catalog.options;
  const slots = Object.keys(a.slots).filter((k) => a.slots[k].includes(line));
  Array.from(el('text').children).forEach((p, i) => p.classList.toggle('current', line === i));
  el('sentence').textContent = '第 ' + (line + 1) + ' / ' + rows.length + ' 句';
  const labels = opts.roles;
  buttons(el('roles'), Object.fromEntries(labels.map((v) => [v, v])), a.roles[line], (key) => {
    let result = toggled(a.roles[line], key);
    if (key === '待核对' && result.includes(key)) result = [key];
    else result = result.filter((r) => r !== '待核对');
    a.roles[line] = result;
    save();
    render();
  });
  for (const k of ['voice', 'structure', 'relations']) {
    const i = k === 'relations' ? line - 1 : line;
    el(k).replaceChildren(new Option('请选择', ''), ...opts[k].map((x) => new Option(x, x)));
    el(k).value = a[k][i] || '';
    el(k).onchange = () => {
      a[k][i] = el(k).value;
      save();
    };
  }
  el('relLabel').hidden = line === 0;
  buttons(el('slots'), opts[page.mode], slots, (k) => {
    const list = toggled(a.slots[k] || [], line);
    if (list.length) a.slots[k] = list;
    else delete a.slots[k];
    save();
    render();
  });
  buttons(
    el('terms'),
    a.terms.map((v) => showTerm(v) + ' ×'),
    null,
    (k) => {
      a.terms.splice(+k, 1);
      save();
      render();
    },
  );
  el('noteLabel').hidden = el('comparison').hidden = !pair.length;
  el('note').value = a.note || '';
  el('comparison').replaceChildren();
  for (const f of pair) {
    const t = f.items[page.id],
      p = document.createElement('p');
    const fieldsHere = Object.keys(t.slots)
      .filter((k) => t.slots[k].includes(line))
      .map((k) => opts[page.mode][k]);
    p.textContent = [
      f.reviewer,
      t.roles[line].join('、'),
      t.voice[line],
      t.structure[line],
      t.relations[line - 1],
      fieldsHere.join('、'),
      t.terms.map(showTerm).join('、'),
    ]
      .filter(Boolean)
      .join(' · ');
    const copy = document.createElement('button');
    copy.className = 'btn compact';
    copy.textContent = '采用这份标注';
    copy.onclick = () => {
      if (
        fields(current()).some((v) => v.flat().some(Boolean)) &&
        !window.confirm('替换本篇已填的标签和术语？现有仲裁理由会保留。')
      )
        return;
      entries()[page.id] = { ...structuredClone(t), note: current().note || '' };
      save();
      render();
    };
    p.append(' ', copy);
    el('comparison').append(p);
  }
  el('prev').disabled = line === 0;
  el('next').textContent = line < rows.length - 1 ? '下一句' : localKey ? '完成本篇' : '检查练习';
}
function addTerm() {
  const selection = window.getSelection();
  if (!selection.rangeCount || selection.isCollapsed) return tell('请先在原文中选中术语。');
  const range = selection.getRangeAt(0),
    node = range.startContainer;
  const span = node.parentElement;
  if (node !== range.endContainer || node.nodeType !== 3 || !span.matches('#text p span'))
    return tell('请在同一句内选择完整的术语。');
  const value = selection.toString().trim(),
    body = rows.join(' ');
  if (!value || value.length > 100) return tell('术语应在 1 到 100 字以内。');
  const validPos = Array.from(
    body.matchAll(
      new RegExp(
        (/^[a-z0-9_]/i.test(value) ? '(?<![a-zA-Z0-9_])' : '') +
          value.replace(/[.*+?^${}()|[\]\\]/g, '\\$&') +
          (/[a-z0-9_]$/i.test(value) ? '(?![a-zA-Z0-9_])' : ''),
        'gu',
      ),
    ),
  ).map((m) => m.index);
  const index = Array.from(el('text').querySelectorAll('span')).indexOf(span);
  const offset = rows.slice(0, index).reduce((n, s) => n + s.length + 1, 0);
  const where = offset + range.startOffset + selection.toString().indexOf(value);
  if (!validPos.includes(where)) return tell('请选择完整词形，避免截取英文单词。');
  const a = current(),
    start = code(body.slice(0, validPos[0])).length;
  const mark = [start, start + code(value).length];
  if (a.terms.some((t) => equal(t, mark))) return tell('这个词已经加入。');
  if (a.terms.length >= 3) return tell('每段最多选 3 个术语。');
  a.terms.push(mark);
  a.terms.sort((x, y) => x[0] - y[0] || x[1] - y[1]);
  selection.removeAllRanges();
  save();
  render();
}
function advance() {
  if (line < rows.length - 1) {
    line++;
    render();
    return;
  }
  if (!valid(current(), page)) return tell('请逐句选功能、归属、句式和相邻关系，再划选本段术语。');
  if (!done(page)) return tell('两人有分歧或仲裁有改判，请填写理由。');
  if (!localKey) return tell('已完成练习。可开始独立盲标。');
  const pending = papers
    .slice(at() + 1)
    .concat(papers.slice(0, at()))
    .find((s) => !done(s));
  if (pending) openPaper(pending);
  else tell('全部完成，可以导出标注。');
}
function download() {
  const a = document.createElement('a');
  a.href = URL.createObjectURL(
    new Blob([JSON.stringify(session, null, 2)], { type: 'application/json' }),
  );
  a.download = 'reviewgit-' + session.kind + '-' + session.reviewer + '.json';
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 2000);
}
el('picker').onchange = () => openPaper(papers[el('picker').selectedIndex]);
el('next').onclick = advance;
el('prev').onclick = () => {
  line--;
  render();
};
el('note').oninput = () => {
  current().note = el('note').value;
  save();
};
el('add').onmousedown = (e) => e.preventDefault();
el('add').onclick = addTerm;
el('retry').onclick = () => {
  texts = null;
  openPaper(page);
};
el('verify').onclick = () => openPaper(page, el('passage').value);
el('setup').onclick = () => {
  help('');
  el('start').showModal();
};
el('kind').onchange = () => {
  el('pairFiles').hidden = el('kind').value !== 'decision';
};
el('enter').onclick = start;
el('cancel').onclick = () => el('start').close();
el('practice').onclick = () => initialize();
el('export').onclick = download;
fetch('catalog.json')
  .then((r) => r.json())
  .then((c) => {
    catalog = c;
    initialize();
  })
  .catch(() => tell('标注清单读取失败，请刷新。'));
