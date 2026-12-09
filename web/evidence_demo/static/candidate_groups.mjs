export function groupCandidates(cards) {
  const entries = cards.map(card => ({card, words: new Set(card.table?.words)}));
  const seen = new Set();
  const groups = [];

  function overlaps(left, right) {
    const a = left.card;
    const b = right.card;
    return a.table && b.table && a.paper === b.paper && a.page === b.page &&
      a.table.number === b.table.number && [...left.words].some(word => right.words.has(word));
  }

  for (const start of entries) {
    if (seen.has(start)) continue;
    const group = [start];
    seen.add(start);
    for (const member of group) {
      for (const next of entries) {
        if (!seen.has(next) && overlaps(member, next)) {
          seen.add(next);
          group.push(next);
        }
      }
    }
    groups.push(group.map(({card}) => card));
  }
  return groups;
}
