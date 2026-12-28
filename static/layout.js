// Fixed iteration count and node order. Run on a bounded view only.
export function layout(nodes, edges, seed, path) {
  let random = () => (seed = (1664525 * seed + 1013904223) >>> 0) / 4294967296;
  let groups = [...new Set(nodes.map((n) => n.community))];
  let n = nodes.length;
  if (n === 1) return [[470, 300]];
  if (path) {
    let cols = Math.min(10, Math.ceil(Math.sqrt(n * 2)));
    let rows = Math.ceil(n / cols);
    return nodes.map((_, i) => {
      let r = Math.floor(i / cols),
        c = i % cols;
      return [
        60 + (820 * (r % 2 ? cols - 1 - c : c)) / (cols - 1),
        rows === 1 ? 300 : 60 + (r * 480) / (rows - 1),
      ];
    });
  }
  let anchors = nodes.map((node) => {
    const g = groups.indexOf(node.community);
    const angle = (2 * Math.PI * g) / groups.length - 0.36;
    return groups.length === 1
      ? [0, 0]
      : [150 * Math.cos(angle), 100 * Math.sin(angle)];
  });
  let p = anchors.map(([x, y]) => [
    x + 140 * (random() - 0.5),
    y + 140 * (random() - 0.5),
  ]);
  for (let step = 0; step < 320; step++) {
    let force = p.map(([x, y], i) => [
      (anchors[i][0] - x) * 0.075,
      (anchors[i][1] - y) * 0.075,
    ]);
    function apply(i, j, weight) {
      let x = p[i][0] - p[j][0],
        y = p[i][1] - p[j][1];
      let k = weight || 375 / Math.max(2, x * x + y * y);
      force[i][0] += x * k;
      force[j][0] -= x * k;
      force[i][1] += y * k;
      force[j][1] -= y * k;
    }
    for (let i = 0; i < n; i++) for (let j = 0; j < i; j++) apply(i, j);
    for (let [i, j] of edges)
      apply(i, j, nodes[i].community === nodes[j].community ? -0.095 : -0.043);
    p.forEach((a, i) => {
      let [x, y] = force[i],
        k = Math.min(
          0.52,
          (10 * (1 - step / 320) + 0.01) / Math.max(0.01, Math.hypot(x, y)),
        );
      a[0] += x * k;
      a[1] += y * k;
    });
  }
  for (let i = 0; i < 2; i++) {
    let min = Math.min(...p.map((a) => a[i])),
      max = Math.max(...p.map((a) => a[i]));
    for (let a of p)
      a[i] =
        Math.round(
          (50 + ((i ? 500 : 840) * (a[i] - min)) / Math.max(0.01, max - min)) *
            100,
        ) / 100;
  }
  return p;
}
