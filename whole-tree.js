/* Relationship graph and layered layout for the family tree viewer. */
window.WholeTree = (() => {
  const directions = ['parents', 'siblings', 'spouses', 'children'];
  const unique = xs => [...new Set(xs)];

  function build(people, families) {
    const ids = Object.keys(people), order = new Map(ids.map((id, i) => [id, i]));
    const links = new Map(ids.map(id => [id, Object.fromEntries(directions.map(k => [k, new Set()]))]));
    const groups = [...Object.values(families)].map((f, i) => ({
      i, parents: unique([f.h, f.w].filter(id => order.has(id))),
      children: unique(f.c.filter(id => order.has(id) && id !== f.h && id !== f.w)),
    }));
    const list = (id, k) => [...links.get(id)[k]];
    for (const {parents, children} of groups) {
      if (parents.length === 2) {
        links.get(parents[0]).spouses.add(parents[1]); links.get(parents[1]).spouses.add(parents[0]);
      }
      for (const child of children) {
        for (const parent of parents) {
          links.get(parent).children.add(child); links.get(child).parents.add(parent);
        }
        for (const sibling of children) if (child !== sibling) links.get(child).siblings.add(sibling);
      }
    }
    const components = [], remaining = new Set(ids);
    for (const id of ids) if (remaining.delete(id)) {
      const comp = [id];
      for (const p of comp) for (const key of directions) for (const relative of links.get(p)[key]) {
        if (remaining.delete(relative)) comp.push(relative);
      }
      components.push(comp);
    }
    components.sort((a, b) => b.length - a.length || order.get(a[0]) - order.get(b[0]));

    // Keep partners in the same generation when possible. Do not collapse a
    // parent-child cycle or a cross-generation partnership to force alignment.
    function ranksFor(member) {
      const roots = unique(ids.map(id => member.get(id)));
      const out = new Map(roots.map(id => [id, new Set()]));
      const count = new Map(roots.map(id => [id, 0])), ranks = new Map(roots.map(id => [id, 0]));
      for (const {parents, children} of groups) for (const parent of parents) for (const child of children) {
        const a = member.get(parent), b = member.get(child);
        if (a === b) return null;
        if (!out.get(a).has(b)) { out.get(a).add(b); count.set(b, count.get(b) + 1); }
      }
      const queue = roots.filter(id => count.get(id) === 0);
      for (const id of queue) for (const c of out.get(id)) {
        ranks.set(c, Math.max(ranks.get(c), ranks.get(id) + 1));
        count.set(c, count.get(c) - 1); if (count.get(c) === 0) queue.push(c);
      }
      return queue.length === roots.length ? ranks : null;
    }
    let member = new Map(ids.map(id => [id, id])), groupRank = ranksFor(member);
    if (groupRank) for (const {parents} of groups) if (parents.length === 2) {
      const x = member.get(parents[0]), y = member.get(parents[1]);
      if (x === y) continue;
      const trial = new Map([...member].map(([id, g]) => [id, g === y ? x : g]));
      const rank = ranksFor(trial);
      if (rank) { member = trial; groupRank = rank; }
    }
    // Invalid cyclic data should still be navigable rather than recurse forever.
    const rank = new Map(ids.map(id => [id, groupRank?.get(member.get(id)) ?? 0]));
    return { ids, list, components, groups, rank, order };
  }

  function around(graph, root, up = 3, down = 2) {
    const visible = new Set([root]);
    for (const [direction, depth] of [['parents', up], ['children', down]]) {
      let row = [root]; const seen = new Set(row);
      for (let i = 0; i < depth; i++) {
        row = unique(row.flatMap(id => graph.list(id, direction))).filter(id => !seen.has(id));
        for (const id of row) { seen.add(id); visible.add(id); }
      }
    }
    return visible;
  }

  function arrange(graph, visible, people, width, height) {
    const dx = width + 56, dy = height + 114, positions = new Map(), labels = [];
    const sections = graph.components.map(part => ({part, ids: part.filter(id => visible.has(id))})).filter(s => s.ids.length);
    const cmp = (a, b) => (people[a].by || 9999) - (people[b].by || 9999) || graph.order.get(a) - graph.order.get(b);
    let top = 0, maxWidth = width;
    for (const {part, ids} of sections) {
      const byRank = new Map();
      for (const id of ids) {
        const r = graph.rank.get(id);
        if (!byRank.has(r)) byRank.set(r, []);
        byRank.get(r).push(id);
      }
      const rows = [...byRank].sort((a, b) => a[0] - b[0]).map(([, row]) => row.sort(cmp));
      const columns = Math.max(...rows.map(row => row.length));
      const local = new Map(), update = row => row.forEach((id, i) => local.set(id, i - (row.length - 1) / 2));
      rows.forEach(update);
      // Alternating barycentric passes pull relatives near one another while
      // leaving room between cards. Existing family edges remain unchanged.
      for (let pass = 0; pass < 6; pass++) for (const row of pass % 2 ? [...rows].reverse() : rows) {
        const weights = [pass % 2 ? 'children' : 'parents', 'spouses', 'siblings'];
        const scored = row.map((id, i) => {
          let value = local.get(id) * .3, scale = .3;
          weights.forEach((key, j) => {
            const xs = graph.list(id, key).filter(n => local.has(n)).map(n => local.get(n));
            if (xs.length) { const w = [2, 3, 1][j]; value += w * xs.reduce((a,b) => a+b,0) / xs.length; scale += w; }
          });
          return [id, value / scale, i];
        });
        scored.sort((a, b) => a[1] - b[1] || a[2] - b[2]);
        row.splice(0, row.length, ...scored.map(([id]) => id)); update(row);
      }
      maxWidth = Math.max(maxWidth, (columns - 1) * dx + width);
      if (sections.length > 1 && part.length < graph.components[0].length) {
        labels.push({x: 0, y: top - 51, text: part.length === 1 ? 'Unlinked person' : 'Separate branch'});
      }
      rows.forEach((row, r) => row.forEach(id => positions.set(id, {id, x: local.get(id) * dx, y: top + r * dy})));
      top += rows.length * dy + 105;
    }
    const wires = [];
    const center = ps => (Math.min(...ps.map(p => p.x)) + Math.max(...ps.map(p => p.x))) / 2;
    for (const {i, parents, children} of graph.groups) {
      const ps = parents.map(id => positions.get(id)).filter(Boolean);
      const cs = children.map(id => positions.get(id)).filter(Boolean);
      const offset = (i % 5) * 7;
      if (!ps.length && cs.length < 2) continue;
      if (ps.length === 1 && !cs.length) continue;
      const x = ps.length ? center(ps) : center(cs);
      const y = ps.length ? Math.max(...ps.map(p => p.y)) + height / 2 + 23 + offset
        : Math.min(...cs.map(p => p.y)) - height / 2 - 18 - offset;
      for (const p of ps) wires.push(`M${p.x} ${p.y + height / 2} V${y} H${x}`);
      for (const c of cs) {
        const end = c.y - height / 2, lane = end > y ? y + (end-y) * .5 : end - 14;
        wires.push(`M${x} ${y} V${lane} H${c.x} V${end}`);
      }
    }
    const ys = [...positions.values()].map(p => p.y);
    return {positions, wires, labels, bounds: {x0: -maxWidth / 2, x1: maxWidth / 2,
      y0: Math.min(...ys) - height / 2, y1: Math.max(...ys) + height / 2}};
  }

  return {directions, build, around, arrange};
})();
