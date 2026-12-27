'use strict';

// Local hints, not proof of attribution, causality or redundancy. Never rewrite the draft.
(function () {
  const citation = /\[证据\s*#\d+\]|\[\d+(?:\s*[,，–-]\s*\d+)*\]/g;
  const abbr =
    /(?:\b(?:figs?|eqs?|refs?|dr|prof|no|vs|e\.g|i\.e|et al|approx|vol|pp)|\b[A-Z]\.[A-Z])\.$/i;

  // Work on the original JS string: textarea selection indices count UTF-16 code units.
  // Ignore the period inside a number / identifier. Keep trailing quotes and source tags.
  function split(text) {
    const spans = [];
    const breaks = /[。！？!?]+|\.+|\r?\n/g;
    const trail =
      /[”’」』"')）]*(?:[ \t]*(?:\[证据\s*#\d+\]|\[\d+(?:\s*[,，–-]\s*\d+)*\])[。.!?！？]*)*/y;
    let start = 0;
    function emit(end) {
      const part = text.slice(start, end);
      const value = part.trim();
      if (value) {
        const begin = start + part.indexOf(value);
        spans.push({ text: value, start: begin, end: begin + value.length });
      }
      start = end;
    }
    let hit;
    while ((hit = breaks.exec(text))) {
      if (hit[0] === '.') {
        const left = text.slice(Math.max(0, hit.index - 16), breaks.lastIndex);
        const right = text[breaks.lastIndex] || '';
        if (/\d/.test(right) || (/[a-z0-9]\.$/i.test(left) && /[a-z]/i.test(right))) continue;
        if (right && !/[\r\n]/.test(right) && abbr.test(left)) continue;
      }
      if (!hit[0].endsWith('\n')) {
        trail.lastIndex = breaks.lastIndex;
        trail.exec(text);
        breaks.lastIndex = trail.lastIndex;
      }
      emit(breaks.lastIndex);
    }
    emit(text.length);
    return spans;
  }

  const functions = [
    [
      '背景',
      /近年来|目前|已有研究|以往|广泛|现有研究|\b(?:previous studies|recently|widely|to date)\b/i,
    ],
    ['定义', /定义|称为|是指|记作|即指|\b(?:define[ds]?|refers? to|denotes?)\b/i],
    [
      '问题',
      /尚不|尚未|缺乏|仍需|难以|不足之处|挑战|有待|[？?]|\b(?:unclear|unknown|challenge|lack of)\b/i,
    ],
    [
      '目的',
      /为了|旨在|目的是|(?:^|[，。；])为(?:进一步)?(?:探究|验证|研究|阐明|比较)|\b(?:aims? to|in order to|objective|purpose)\b/i,
    ],
    [
      '方法',
      /采用|利用|制备|选取|测定|测量|测试了|实验中|\b(?:used|using|measured|prepared|tested)\b/i,
    ],
    [
      '结果',
      /结果|观察到|报告|发现|表明|显示|增加|降低|提高|达到|恢复至|[0-9]\s*(?:[%％]|MPa|GPa)|\b(?:results?|reported|found|observed|increased|decreased|reached)\b/i,
    ],
    [
      '解释',
      /因为|源于|归因|机制|导致|解释|可能是|\b(?:because|explained|attributed|caus(?:e[sd]?|ing)|mechanism)\b/i,
    ],
    [
      '比较',
      /相比|相较|对比|比较|差异|不同|高于|低于|优于|更优|排序|\b(?:compare[ds]?|contrast|whereas|higher|lower|better|outperform\w*)\b/i,
    ],
    [
      '评价',
      /认为|提示|说明|推测|意味着|局限|重要|意义|不足以|不能|不宜|无法|更优|优于|值得|\b(?:suggests?|implies|infer|limitation[s]?|important|better|cannot)\b/i,
    ],
    [
      '限定',
      /仅限|仅在|只在|条件下|前提|可能|不一定|未必|尚不能|不能据此|仍需|样本量|\b(?:may|might|possibly|only|unless|limited to)\b/i,
    ],
    [
      '总结',
      /总体而言|综上|总之|可见|概括|结论|综合来看|\b(?:overall|in summary|in conclusion|taken together)\b/i,
    ],
    [
      '过渡',
      /下文|下一节|本节|接下来|下节|前文|下章|以下将|\b(?:next section|we now turn|in this section)\b/i,
    ],
  ];
  const reported =
    /等人|等(?:发现|报告|指出|提出|认为)|研究(?:者|显示|报告|表明|发现)|文献|据报道|\bet al\.|\breported\b/i;
  const opinion =
    /我们认为|本文认为|笔者|据此|推断|推测|不足以|不能直接|不宜|\b(?:we (?:infer|conclude|argue)|in our view)\b/i;
  const causes =
    /导致|引起|造成|归因于|使得|源于|引发|\b(?:caus(?:e[sd]?|ing)|leads? to|led to|results? in|due to|attributed to)\b/i;
  const caution =
    /不能|无法|不宜|不应|不可|并不|未能|未必|未证实|不足以|并非|不代表|不意味着|不等于|是否|没有|尚难|不一定|未发现|\b(?:not|never|cannot|unclear|insufficient|no evidence|whether)\b/i;
  const rank =
    /更优|优于|最优|最好|最佳|更好|更强|更高|更低|胜过|优劣|\b(?:better|superior|best|outperforms?|higher|lower)\b/i;
  const association = /相关|关联|\b(?:correlat\w*|associat\w*)\b/i;

  function attribution(value, plain, roles) {
    const refs = new Set(value.match(citation));
    if (refs.size || reported.test(plain)) {
      if (opinion.test(plain)) return '转述与判断';
      const many =
        refs.size > 1 || /\[\d+\s*[,，–-]|多项研究|两项研究|多篇|\bseveral studies\b/i.test(value);
      return many ? '多篇综合' : '文献转述';
    }
    if (opinion.test(plain) || roles.includes('评价')) return '作者判断';
    if (roles.includes('过渡')) return '行文组织';
    return '待核对';
  }

  // Surface patterns only. A clause can both report a result and qualify its scope.
  function skeleton(s) {
    s = s.replace(
      /^(?:因此|然而|此外|综上|例如|据此|同时|进一步|therefore|however|thus|for example)[，,]\s*/i,
      '',
    );
    const nested =
      /如果|若|只要|尽管|虽然|由于|因为|发现[，,]|表明[，,]|认为[，,]|\b(?:if|unless|although|because|which|that|when)\b/i.test(
        s,
      );
    const parallel = /[；;]|[，,]\s*(?:而|但|且|并|同时|也|另)|\b(?:whereas|but)\b/i.test(s);
    if (nested && parallel) return '混合复句';
    if (nested) return '主从复句';
    if (parallel) return '并列分句';
    return /[，,]/.test(s) ? '分句待核对' : '单主干';
  }

  function frame(s, roles) {
    if (roles.includes('定义')) return '术语 → 定义';
    if (roles.includes('过渡')) return '上文主题 → 下文问题';
    if (roles.includes('目的')) return '研究目标 → 研究对象或方法';
    if (roles.includes('比较')) return '对象与基准 → 指标差异';
    if (causes.test(s) && !caution.test(s)) return '原因 → 结果';
    if (roles.includes('结果')) return '条件 → 对象 → 观测结果';
    if (roles.includes('方法')) return '对象 → 操作 → 测量指标';
    if (roles.includes('限定')) return '适用条件 → 结论边界';
    if (roles.includes('评价') || roles.includes('总结')) return '依据 → 判断';
    if (roles.includes('问题')) return '已知情况 → 未解问题';
    return '待核对';
  }

  // Prefer a lead-in that connects to the previous sentence over an internal marker.
  const links = [
    ['推断', /因此|因而|所以|由此可见|据此|由此|可见|\b(?:therefore|thus|hence|consequently)\b/i],
    ['让步', /尽管|虽然|即使|\b(?:although|despite|even if)\b/i],
    ['转折', /然而|但是|不过|但|却|\b(?:however|but|nevertheless)\b/i],
    ['递进', /更重要的是|进一步|不仅|不但|而且|甚至|\b(?:moreover|furthermore|more importantly)\b/i],
    [
      '对比',
      /相比之下|相较于|相比|相反|与此不同|而非|\b(?:in contrast|by contrast|whereas|compared with)\b/i,
    ],
    ['并列补充', /此外|另外|同时|并且|也同样|\b(?:in addition|also|additionally)\b/i],
    ['条件', /如果|若|只有|只要|\b(?:if|unless|provided that)\b/i],
    ['举例', /例如|比如|以此为例|\b(?:for example|for instance)\b/i],
    ['解释', /因为|由于|即指|换言之|也就是说|\b(?:because|in other words)\b/i],
    ['时序', /随后|然后|之后|\b(?:subsequently|then|afterwards)\b/i],
    ['总结', /综上所述|综上|总之|总体而言|\b(?:in summary|in conclusion|overall)\b/i],
    ['因果表述', causes],
  ];
  function connection(s, previous) {
    let marker = '';
    let relation = previous ? '隐式关系待核对' : '待判断';
    let pos = Infinity;
    for (const [kind, re] of links) {
      const found = re.exec(s);
      if (found && found.index < pos) {
        relation = kind;
        marker = found[0];
        pos = found.index;
      }
    }
    if (relation === '推断' && causes.test(s) && !caution.test(s)) relation = '因果表述';
    if (relation === '因果表述' && caution.test(s)) relation = '因果待核对';
    if (!marker && previous && /本节|下文|下一节|\bnext section\b/i.test(s)) relation = '承接';
    return { marker, relation };
  }

  function cycleMismatch(context) {
    const numbers = new Set();
    for (const m of context.matchAll(
      /首[次轮]|第\s*([一二三四五六七八九十\d]+)\s*[次轮]|\b(first|second|third|\d+(?:st|nd|rd|th))\b/gi,
    )) {
      const n = (m[1] || m[2] || '1').toLowerCase();
      numbers.add(
        { 一: '1', first: '1', 二: '2', second: '2', 三: '3', third: '3' }[n] ||
          n.replace(/[a-z]+$/, ''),
      );
    }
    return numbers.size > 1;
  }

  function review(s, previous, context) {
    const notes = [];
    // Do not discard reference markers, qualifiers, case, signs, units or numbers.
    const key = (v) =>
      v
        .trim()
        .replace(/[。.]$/, '')
        .replace(/\s+/g, ' ');
    if (previous && key(previous) === key(s)) {
      notes.push('与上一句相同。若无强调或承接作用，可考虑合并。');
    }
    if (
      /重要意义|意义重大|非常重要|至关重要|具有重要价值|广阔的?应用前景|\b(?:very important|of great (?:importance|significance))\b/i.test(
        s,
      ) &&
      !/因为|例如|由于|从而|使得|\d|[：:]|\b(?:because|such as)\b/i.test(s.replace(citation, ''))
    ) {
      notes.push('请说明具体影响了哪个问题、指标或决定。');
    }
    if (rank.test(s) && !caution.test(s) && cycleMismatch(context)) {
      notes.push('附近出现不同次数或轮次。排序前请对照两项研究的条件和比较基准。');
    }
    if (causes.test(s) && association.test(context) && !caution.test(s)) {
      notes.push('相关性本身不能证明因果。请核对研究设计，或改为描述关联。');
    }
    if (
      !caution.test(s) &&
      /必然|一定会|毫无疑问|总是|完全证明|充分证明|无一例外|适用于所有|\b(?:always|undoubtedly|definitively proves?|inevitably)\b/i.test(
        s,
      )
    ) {
      notes.push('请核对断言的适用范围，补上条件或例外。');
    }
    return notes;
  }

  function detectRoles(plain) {
    // A roadmap can name results, mechanisms or comparisons without asserting any of them.
    // Only narrow an unambiguous single-clause preview; preserve claims after a contrast.
    const preview =
      /^(?:下文|下一节|本节|接下来|下节|下章|以下)(?:中)?[，,]?\s*(?:我们)?(?:将|会)?(?:进一步)?(?:介绍|讨论|对比|比较|分析|回顾|概述|总结|说明|阐述)|^(?:in (?:this|the next) section[ ,]+we|we (?:will|now|next))\s+(?:discuss|review|compare|summarize|describe|examine)\b/i;
    const extra =
      /[；;：:]|[，,]\s*(?:但|而|并|其|然而|but|whereas)|表明|显示|发现|提示|导致|(?:高于|低于|优于)|\d\s*(?:%|％|MPa)|\b(?:shows?|found|higher|lower|suggests?|that)\b/i;
    if (preview.test(plain) && !extra.test(plain)) return ['过渡'];
    return functions.filter(([, re]) => re.test(plain)).map(([key]) => key);
  }

  function inspectSentences(text) {
    const recent = [];
    let end = 0;
    return split(text).map((span) => {
      if (/[\r\n]/.test(text.slice(end, span.start))) recent.length = 0;
      const plain = span.text.replace(citation, ' ');
      const roles = detectRoles(plain);
      if (!roles.length) roles.push('未知');
      const previous = recent[recent.length - 1];
      const warnings = review(span.text, previous, [...recent, span.text].join(' '));
      const result = {
        ...span,
        roles,
        structure: skeleton(plain),
        frame: frame(plain, roles),
        voice: attribution(span.text, plain, roles),
        ...connection(plain, previous),
        warnings,
      };
      recent.push(span.text);
      if (recent.length > 2) recent.shift();
      end = span.end;
      return result;
    });
  }

  if (typeof module !== 'undefined' && module.exports) module.exports = { inspectSentences };
  else {
    globalThis.inspectSentences = inspectSentences;
    globalThis.sentenceSpans = split;
  }
})();
