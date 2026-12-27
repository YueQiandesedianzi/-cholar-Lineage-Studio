// Use a temporary project and the real Flask routes. No browser or remote service required.
const assert = require('node:assert/strict');
const { test } = require('node:test');
const { spawn } = require('node:child_process');
const { mkdtempSync, rmSync } = require('node:fs');
const { tmpdir } = require('node:os');
const { join, resolve } = require('node:path');
const { once } = require('node:events');
const { setTimeout: delay } = require('node:timers/promises');
const { JSDOM, VirtualConsole } = require('jsdom');

async function start(t) {
  const dir = mkdtempSync(join(tmpdir(), 'reviewgit-dom-'));
  const service = spawn(
    process.env.PYTHON || 'python',
    [
      '-u',
      '-c',
      [
        'from werkzeug.serving import make_server',
        'from app import app',
        "server=make_server('127.0.0.1',0,app)",
        'print(server.server_port,flush=True)',
        'server.serve_forever()',
      ].join('\n'),
    ],
    { cwd: resolve(__dirname, '..'), env: { ...process.env, REVIEWGIT_DB: join(dir, 'sample.db') } },
  );
  const errors = [];
  service.stderr.on('data', (msg) => errors.push(String(msg)));
  t.after(async () => {
    if (service.exitCode === null) {
      const exit = once(service, 'exit');
      service.kill();
      await exit;
    }
    rmSync(dir, { recursive: true, force: true });
  });
  const port = await Promise.race([
    once(service.stdout, 'data').then(([data]) => String(data).trim()),
    once(service, 'exit').then(() => {
      throw Error(errors.join(''));
    }),
  ]);
  const origin = 'http://127.0.0.1:' + port;
  const html = await (await fetch(origin)).text();
  const script =
    (await (await fetch(origin + '/static/team.js')).text()) +
    '\n' +
    (await (await fetch(origin + '/static/study.js')).text()) + '\n' +
    (await (await fetch(origin + '/static/studio.js')).text()) +
    '\n' +
    (await (await fetch(origin + '/static/sentence.js')).text()) + '\n' +
    (await (await fetch(origin + '/static/language.js')).text()) + '\n' +
    (await (await fetch(origin + '/static/tree.js')).text()) + '\n' +
    (await (await fetch(origin + '/static/tree-editor.js')).text()) + '\n' +
    (await (await fetch(origin + '/static/workbench.js')).text());
  async function open(storage = {}) {
    const log = new VirtualConsole();
    const failures = [];
    log.on('jsdomError', (e) => failures.push(e.message));
    const dom = new JSDOM(html, { url: origin, runScripts: 'outside-only', virtualConsole: log });
    const w = dom.window,
      d = w.document,
      find = (selector) => d.querySelector(selector);
    t.after(() => {
      w.close();
      assert.deepEqual(failures, []);
    });
    Object.assign(w.localStorage, storage);
    w.fetch = (url, opts) => fetch(new URL(url, origin), opts);
    w.HTMLDialogElement.prototype.showModal = function () {
      this.open = true;
    };
    w.HTMLDialogElement.prototype.close = function () {
      this.open = false;
    };
    async function idle() {
      for (let i = 0; i < 500 && find('.panel').getAttribute('aria-busy') === 'true'; i++)
        await delay(10);
      assert.equal(find('.panel').getAttribute('aria-busy'), null);
    }
    function check() {
      assert.equal(find('#notice').textContent, '');
      assert.deepEqual(failures, []);
    }
    async function click(action, expectedError = false) {
      const button = find('[data-act="' + action + '"]');
      assert.ok(
        button && !button.disabled,
        'missing/disabled ' + action + ': ' + find('#stage').textContent.slice(0, 320),
      );
      button.click();
      await idle();
      if (!expectedError) check();
    }
    async function form(action, values) {
      await click(action);
      const form = find('dialog form');
      for (const [name, value] of Object.entries(values)) form.elements.namedItem(name).value = value;
      form.requestSubmit();
      await idle();
      assert.equal(find('#modal-error').textContent, '');
      assert.equal(find('dialog').open, false);
      check();
    }
    function type(selector, value) {
      find(selector).value = value;
      find(selector).dispatchEvent(new w.Event('input', { bubbles: true }));
    }
    w.eval(script);
    await idle();
    check();
    return { w, find, click, form, type, doc: d };
  }
  return { open, origin };
}

test('draft to reviewed article, including lost response, reload and return', async (t) => {
  const { open, origin } = await start(t);
  const a = await open();
  assert.equal(a.doc.querySelectorAll('#nav button[aria-current]').length, 1);
  await a.form('settings', { person: '作者甲', title: '研究综述' });
  await a.click('go:book');
  await a.click('studyLegacy');
  await a.form('import', { title: '<b>研究 A</b>', abstract: '本项比较在室温下完成，读数是 8.4 MPa。' });
  await a.click('extract');
  assert.equal(a.find('#source h4').textContent, '<b>研究 A</b>');
  assert.equal(a.find('#source h4 b'), null);
  assert.equal(a.find('#source mark').textContent, '本项比较在室温下完成，读数是 8.4 MPa。');
  await a.click('verify:approve:1');
  await a.click('assign:1');
  a.type('#body', '室温下完成比较。');
  await a.click('insert:1');
  assert.match(a.find('#body').value, /证据 #1/);
  const b = await open({ ...a.w.localStorage });
  await b.click('go:write');
  assert.equal(b.find('#body').value, a.find('#body').value);
  const original = b.w.fetch;
  b.w.fetch = async (url, opts) => {
    const reply = await original(url, opts);
    if (url === '/api/writing/submit') {
      await reply.text();
      throw new Error('lost response');
    }
    return reply;
  };
  await b.click('submit', true);
  assert.match(b.find('#notice').textContent, /lost response/);
  assert.match(b.find('#body').value, /证据 #1/);
  b.w.fetch = (url, opts) => {
    if (url === '/api/workspace') throw Error('read unavailable');
    return original(url, opts);
  };
  await b.click('submit', true);
  assert.match(b.find('#notice').textContent, /已收到审稿单/);
  assert.match(b.find('#body').value, /证据 #1/);
  b.w.fetch = original;
  await b.click('submit');
  assert.equal((await (await fetch(origin + '/api/merge-requests')).json()).length, 1);
  assert.equal(b.find('[data-act="approve"]'), null);
  await b.form('settings', { person: '审核乙' });
  b.type('#commentText', '<i>第一版</i> 请标明测试对象。');
  await b.click('comment');
  assert.match(b.find('.discussion').textContent, /第一版/);
  assert.equal(b.find('.discussion i'), null);
  assert.equal(b.doc.querySelectorAll('.check').length, 3);
  b.type('#reason', '请说明哪一组。');
  await b.click('return');
  await b.form('settings', { person: '作者甲' });
  await b.click('revise');
  assert.match(b.find('#stage').textContent, /请说明哪一组/);
  b.type('#body', '本组在室温下完成比较。[证据 #1]');
  await b.click('submit');
  await b.form('settings', { person: '审核乙' });
  assert.equal(b.doc.querySelectorAll('.check').length, 3);
  for (const box of b.doc.querySelectorAll('.check')) box.click();
  await b.click('approve');
  await b.click('merge');
  assert.match(b.find('#stage').textContent, /本组在室温/);
  const state = await (await fetch(origin + '/api/workspace')).json();
  assert.deepEqual(state.timeline.map((e) => e.action).sort(), [
    'comment',
    'merge',
    'review',
    'review',
    'submit',
    'submit',
  ]);
  assert.equal(state.timeline.at(-1).author, '作者甲');
  assert.equal(state.timeline.at(-1).actor, '审核乙');
  assert.equal(state.reviews.length, 1);
  assert.equal(state.reviews[0].status, 'merged');
  const article = await (await fetch(origin + '/api/export/manuscript/' + state.head + '.md')).text();
  assert.match(article, /本组在室温/);
  assert.match(article, /本项比较在室温/);
});

test('a byline prefix and a stale second tab cannot overwrite a personal draft', async (t) => {
  const { open } = await start(t);
  const a = await open();
  await a.form('settings', { person: '组员.A', title: '独立草稿' });
  await a.click('go:write');
  a.type('#body', '第一稿');
  const b = await open({ ...a.w.localStorage });
  await b.click('go:write');
  a.type('#body', '甲页的更新');
  // Model the storage change delivered by a different tab after b opened the draft.
  Object.assign(b.w.localStorage, a.w.localStorage);
  b.type('#body', '乙页的更新');
  const drafts = Object.entries(b.w.localStorage).filter(([key]) => key.startsWith('reviewgit.draft.'));
  assert.deepEqual(
    drafts.map(([, data]) => JSON.parse(data).text).sort(),
    ['甲页的更新', '乙页的更新'].sort(),
  );
  await b.form('settings', { person: '组员' });
  assert.equal(b.find('#body').value, '');
  await b.click('go:task');
  assert.equal(b.find('[data-act^="draft:"]'), null);
});

test('a paragraph edit, evidence toggles and history keep surrounding text intact', async (t) => {
  const { open } = await start(t);
  const a = await open();
  await a.click('go:write');
  a.type('#body', '前文。\n\n第一版。\n后文。');
  await a.click('passage:local:1');
  assert.equal(a.find('#body').value, '第一版。');
  a.type('#body', '第二版。');
  const el = a.find('#body');
  el.setSelectionRange(1, 2);
  await a.click('tray');
  await a.click('expand');
  await a.click('mode:history');
  await a.click('mode:write');
  assert.equal(a.find('#body'), el);
  assert.equal(el.selectionStart, 1);
  assert.equal(el.selectionEnd, 2);
  await a.click('whole');
  assert.equal(a.find('#body').value, '前文。\n\n第二版。\n后文。');
  assert.equal(a.doc.querySelectorAll('.reader .chapter').length, 4);
});
