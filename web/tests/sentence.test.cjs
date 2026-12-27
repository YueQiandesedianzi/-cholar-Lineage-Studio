const { test } = require('node:test');
const assert = require('node:assert/strict');
const { readFileSync } = require('node:fs');
const { runInNewContext } = require('node:vm');
const { inspectSentences: inspect } = require('../static/sentence.js');

test('browser entry point works without a DOM, model, library or network', () => {
  const context = {};
  runInNewContext(readFileSync(require.resolve('../static/sentence.js'), 'utf8'), context);
  assert.equal(context.inspectSentences('未知内容')[0].roles[0], '未知');
  assert.deepEqual(inspect(' \n  '), []);
});

test('UTF-16 positions, decimals, abbreviations, trailing sources and paragraph boundaries', () => {
  const expected = [
    '🧪 图 2 显示强度为 8.4 MPa。[证据 #1] [证据 #2]',
    'Lee et al. reported 6.2 MPa (Fig. 3), e.g., for group B. [3]',
    '温度为 25 ℃。',
    '“这个差值有多大？”',
    '尚无结论',
  ];
  const text = '  ' + expected.join('   ').replace('   温度', '\r\n温度') + ' ';
  const rows = inspect(text);
  assert.deepEqual(
    rows.map((r) => r.text),
    expected,
  );
  for (const r of rows) assert.equal(text.slice(r.start, r.end), r.text);
  assert.equal(rows[0].voice, '多篇综合');
  assert.equal(rows[1].voice, '文献转述');
  assert.equal(rows[2].relation, '待判断');
});

test('scientific roles, clause patterns, attribution, and reasoning are separate', () => {
  const [a, b, c] = inspect(
    '虽然强度提高了，但仅在高温条件下有效。[证据 #1] 下文讨论其他条件。因此不能直接排序。',
  );
  assert.ok(a.roles.includes('结果') && a.roles.includes('限定'));
  assert.equal(a.structure, '混合复句');
  assert.equal(a.voice, '文献转述');
  assert.equal(a.relation, '让步');
  assert.equal(b.relation, '承接');
  assert.equal(b.marker, '');
  assert.equal(c.relation, '推断');
  assert.equal(c.marker, '因此');
  assert.ok([a, b, c].every((r) => r.warnings.length === 0));
  const mixed = inspect('研究报告了这一结果[证据 #1]，但我们认为仍需验证。')[0];
  assert.equal(mixed.voice, '转述与判断');
  assert.match(mixed.frame, /结果/);
});

test('same words alone, changed conditions or a new source never trigger whole-sentence duplication', () => {
  for (const pair of [
    '温度为 25 ℃。温度为 60 ℃。',
    '强度提高。强度可能提高。',
    '强度提高。[证据 #1] 强度提高。[证据 #2]',
    '结果一致。\n结果一致。',
    '温度为 -5 ℃。温度为 5 ℃。',
    '本节讨论精度。精度取决于测量次数。',
  ])
    assert.ok(
      inspect(pair).every((r) => r.warnings.length === 0),
      pair,
    );
  assert.match(inspect('两组结果一致。两组结果一致。')[1].warnings.join(), /上一句/);
});

test('different cycle counts trigger a comparison prompt, with negation and context safeguards', () => {
  const pair = '甲报告首次修复率为82%。[证据 #1]乙报告第三次修复率为58%。[证据 #2]';
  const last = (s) => inspect(s).at(-1).warnings.join();
  assert.match(last(pair + '因此，甲更优。'), /条件/);
  assert.match(last('首次 82%，第三次 58%。因此，甲优于乙。'), /轮次/);
  assert.equal(last(pair + '因此两者不能直接比较优劣。'), '');
  assert.equal(last(pair + '\n因此，甲更优。'), '');
  assert.equal(last(pair.replace('第三次', '第一次') + '因此，甲更优。'), '');
});

test('distinguish a causal claim, an inference and a negated causal claim', () => {
  const prefix = '观测到 X 和 Y 相关。';
  const claim = inspect(prefix + '因此，X 导致 Y。')[1];
  assert.equal(claim.relation, '因果表述');
  assert.match(claim.warnings.join(), /相关性/);
  assert.deepEqual(inspect(prefix + '因此不能推断 X 导致 Y。')[1].warnings, []);
  assert.match(inspect('X and Y are correlated. Therefore X causes Y.')[1].warnings.join(), /因果/);
});

test('flag unsupported breadth and vague importance, not missing connectives or citations', () => {
  assert.match(inspect('这项研究具有重要意义。')[0].warnings.join(), /具体/);
  assert.match(inspect('该方法适用于所有领域。')[0].warnings.join(), /范围/);
  const [a, b, c] = inspect('本节讨论方法。样本来自两座城市。样本量仍需扩大。');
  assert.equal(b.relation, '隐式关系待核对');
  assert.deepEqual([...a.warnings, ...b.warnings, ...c.warnings], []);
});

test('a roadmap mentioning a result is not itself a result', () => {
  const [transition] = inspect('下文比较在相同测试条件下获得的结果。');
  assert.deepEqual(transition.roles, ['过渡']);
  assert.equal(transition.structure, '单主干');
  assert.equal(transition.voice, '行文组织');
  assert.deepEqual(inspect('In this section we discuss the results.')[0].roles, ['过渡']);
  assert.ok(inspect('本节介绍两个样品，结果显示甲高于乙。')[0].roles.includes('结果'));
  assert.ok(inspect('仅在同一测试条件下，才能比较不同样品。')[0].roles.includes('限定'));
});
