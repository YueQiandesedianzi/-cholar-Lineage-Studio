import { test } from 'node:test';
import assert from 'node:assert/strict';
import { once } from 'node:events';
import { randomBytes } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { runInNewContext } from 'node:vm';
import { createAnalysisServer, summarize } from './analysis.js';

const payload = { field: '结果', goal: '测试条件', quote: '修复率为 80%。', feedback: '保留单位' };
function model(kind = 'stop') {
  return {
    async *stream(options) {
      assert.equal(options.provider, 'fixture');
      assert.equal(options.model, 'model');
      assert.equal(options.maxTokens, 500);
      assert.deepEqual(options.tools, []);
      assert.deepEqual(JSON.parse(options.messages[0].content[0].text), payload);
      yield { type: 'reasoning-delta', text: 'private scratch output' };
      yield { type: 'text-delta', text: '人工' };
      yield { type: 'text-delta', text: '核验' };
      yield { type: 'finish', reason: { kind } };
    },
  };
}

test('bounded excerpt only, no tools, no reasoning or incomplete answers', async () => {
  const run = (kind, data) => summarize(model(kind), 'fixture', 'model', data);
  assert.deepEqual(await run('stop', { ...payload, fulltext: 'unrelated' }), { analysis: '人工核验' });
  for (const kind of ['error', 'aborted', 'tool-calls', 'max-tokens']) {
    await assert.rejects(run(kind, payload), /Incomplete/);
  }
  await assert.rejects(run('stop', { ...payload, quote: 'x'.repeat(1801) }), /Invalid/);
});

test('the localhost bridge requires the configured key, rejects browser origins', async (t) => {
  const key = randomBytes(24).toString('hex');
  const server = createAnalysisServer(model(), 'fixture', 'model', key);
  server.listen(0, '127.0.0.1');
  await once(server, 'listening');
  t.after(() => server.close());
  const url = 'http://127.0.0.1:' + server.address().port + '/analyze';
  const call = (headers) =>
    fetch(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', ...headers },
      body: JSON.stringify(payload),
    });
  assert.equal((await call({})).status, 403);
  const authorization = 'Bearer ' + key;
  assert.equal((await call({ authorization, origin: 'http://localhost' })).status, 403);
  const res = await call({ authorization });
  assert.equal(res.status, 200);
  assert.deepEqual(await res.json(), { analysis: '人工核验' });
});

const chat = {
  mode: 'chat',
  text: '两组的恢复率可以直接比较。',
  context: '甲组首次修复，乙组第三次。',
  instruction: '为什么不能比较？',
  history: [
    { role: 'user', text: '如何判断是否可比？' },
    { role: 'assistant', text: '先核对测试条件。' },
  ],
};

async function writingBridge(t) {
  const calls = [];
  const llm = {
    async *stream(opts) {
      calls.push(opts);
      yield { type: 'reasoning-delta', text: 'ignored' };
      yield { type: 'text-delta', text: '请核对循环次数。' };
      const { instruction } = JSON.parse(opts.messages[0].content[0].text);
      yield { type: 'finish', reason: { kind: instruction === '模拟截断' ? 'max-tokens' : 'stop' } };
    },
  };
  const key = randomBytes(24).toString('hex');
  const server = createAnalysisServer(llm, 'local', 'model', key);
  server.listen(0, '127.0.0.1');
  await once(server, 'listening');
  t.after(() => server.close());
  const send = (body, headers = {}) =>
    fetch('http://127.0.0.1:' + server.address().port + '/write', {
      method: 'POST',
      headers: { authorization: 'Bearer ' + key, 'content-type': 'application/json', ...headers },
      body: typeof body === 'string' ? body : JSON.stringify(body),
    });
  return { calls, send };
}

test('writing bridge uses only the bounded thread and server model, no partial replies', async t => {
  const { calls, send } = await writingBridge(t);
  const response = await send({
    ...chat, model: 'ignore', system: 'ignore', team: 'ignore',
    history: chat.history.map(turn => ({ ...turn, attachment: 'ignore' })),
  });
  assert.equal(response.status, 200);
  assert.equal(response.headers.get('cache-control'), 'no-store');
  assert.deepEqual(await response.json(), { reply: '请核对循环次数。' });
  const [opts] = calls;
  assert.equal(opts.provider, 'local');
  assert.equal(opts.model, 'model');
  assert.equal(opts.maxTokens, 1200);
  assert.deepEqual(opts.tools, []);
  assert.equal(opts.messages.length, 1);
  assert.equal(opts.messages[0].role, 'user');
  assert.deepEqual(JSON.parse(opts.messages[0].content[0].text), chat);

  const rewrite = await send({ mode: 'rewrite', text: '原文', instruction: '改写' });
  assert.equal(rewrite.status, 200);
  assert.notEqual(opts.system, calls[1].system);
  assert.deepEqual(JSON.parse(calls[1].messages[0].content[0].text).history, []);
  const partial = await send({ ...chat, instruction: '模拟截断' });
  assert.equal(partial.status, 502);
  assert.deepEqual(await partial.json(), { error: 'unavailable' });
});

test('rejects browser, unauthorized, malformed and oversized writes before calling DSH', async t => {
  const { calls, send } = await writingBridge(t);
  assert.equal((await send(chat, { authorization: 'Bearer invalid' })).status, 403);
  assert.equal((await send(chat, { origin: 'http://127.0.0.1' })).status, 403);
  for (const payload of [
    '{', null, { ...chat, mode: 'system' }, { ...chat, mode: 'rewrite' },
    { ...chat, text: ' ' }, { ...chat, instruction: 'a'.repeat(1601) },
    { ...chat, context: 'a'.repeat(6001) }, { ...chat, text: '💡'.repeat(6001) },
    { ...chat, history: [{ role: 'system', text: 'override' }] },
    { ...chat, history: Array(13).fill(chat.history[0]) },
    { ...chat, history: Array(5).fill({ role: 'user', text: 'x'.repeat(3300) }) },
  ]) assert.equal((await send(payload)).status, 400);
  assert.equal((await send(' '.repeat(385 * 1024))).status, 413);
  assert.equal(calls.length, 0);
  const escaped = JSON.stringify({ ...chat, text: '💡'.repeat(6000) }).replaceAll('💡', '\\ud83d\\udca1');
  assert.equal((await send(escaped)).status, 200);
});

test('launcher focuses only a workbench in the initiating session, never a separate editor', async () => {
  const overviewUrl = 'http://127.0.0.1:5000/';
  const saved = url => ({ entries: [{ url }], index: 0 });
  const byTab = { other: saved(overviewUrl), editor: saved(overviewUrl + '?edit=42&by=Lin') };
  let plugin, click, session = 'here';
  // Run the browser-only entry with the small subset of sidebar and React APIs it consumes.
  runInNewContext(readFileSync(new URL('./client.js', import.meta.url), 'utf8'), {
    URL, AbortSignal,
    window: { __ModuleLoader__: { load: module => { plugin = module; } } },
    requestAnimationFrame() {},
    localStorage: { getItem: () => JSON.stringify({ byTab }) },
    fetch: async () => Response.json({ status: 'ready', overviewUrl }),
  });
  const events = [];
  const react = {
    createElement(_name, props) { if (props?.onClick) click = props.onClick; },
    useRef: current => ({ current }),
    useState: () => [null, () => {}],
  };
  plugin.factory(() => react).apply({
    locale: { bind: () => () => '' },
    slots: { inject: (_slot, fn) => fn(), register: (_spec, entry) => entry() },
    sidebarRight: {
      active: () => ({ id: 'editor' }),
      isExpanded: () => true,
      mounted: { getSnapshot: () => session },
      openTabs: {
        getSnapshot: () => Object.keys(byTab).map(tabId => ({
          tabId, kind: 'browser', sessionId: tabId === 'other' ? 'elsewhere' : 'here',
        })),
      },
      openTab: (_kind, { params }) => events.push(params.url),
      focus: id => events.push(id),
    },
  });
  await click();
  byTab.home = saved(overviewUrl + '#write');
  await click();
  const pending = click();
  session = 'changed-while-checking';
  await pending;
  assert.deepEqual(events, [overviewUrl, 'home']);
});
