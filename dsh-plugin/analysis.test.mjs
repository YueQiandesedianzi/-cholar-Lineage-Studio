import { test } from 'node:test';
import assert from 'node:assert/strict';
import { once } from 'node:events';
import { randomBytes } from 'node:crypto';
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
