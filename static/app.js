import { layout } from "./layout.js";
const $ = (id) => document.getElementById(id);
const icons = {
  help: "M22 12A10 10 0 1 1 2 12a10 10 0 1 1 20 0 M9 9a3 3 0 1 1 4 3c-1 .4-1 1-1 2 M12 17h.01",
  upload: "M12 15V3m-5 5 5-5 5 5M4 14v6h16v-6",
  download: "M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5",
  down: "m6 9 6 6 6-6",
  search: "M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0m-2 5 6 6",
  close: "M6 6l12 12M6 18 18 6",
  plus: "M5 12h14M12 5v14",
  minus: "M5 12h14",
  fit: "M4 9V4h5m6 0h5v5m0 6v5h-5m-6 0H4v-5",
  label: "M3 8V5h12v3m-6-3v14m-3 0h6m8-8v8m0-4a3 3 0 1 0 0 .1",
  inspect:
    "M20 12a8 8 0 1 1-16 0 8 8 0 1 1 16 0M12 1v5m0 12v5M1 12h5m12 0h5m-10 0a1 1 0 1 1-2 0 1 1 0 1 1 2 0",
  ego: "M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M16 12a4 4 0 1 1-8 0 4 4 0 1 1 8 0",
  route:
    "M8 6a3 3 0 1 1-6 0 3 3 0 1 1 6 0m0 0h10a3 3 0 0 1 0 6H6a3 3 0 0 0 0 6h10m6 0a3 3 0 1 1-6 0 3 3 0 1 1 6 0",
  network:
    "M8 7a3 3 0 1 1-6 0 3 3 0 1 1 6 0m8-1a3 3 0 1 1 6 0 3 3 0 1 1-6 0M8 7l8-1M6 10l4 6m8-7-5 7m1 2a3 3 0 1 1-6 0 3 3 0 1 1 6 0",
};
document
  .querySelectorAll("[data-icon]")
  .forEach((el) =>
    el.insertAdjacentHTML(
      "afterbegin",
      `<svg class="icon" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" viewBox="0 0 24 24"><path d="${icons[el.dataset.icon]}"/></svg>`,
    ),
  );
const colors = [
  "#168f86",
  "#5465e9",
  "#f59622",
  "#e45952",
  "#9861cd",
  "#2f9ac7",
  "#cf4f92",
  "#779932",
];
const color = (n) => colors[(n.community - 1) % colors.length];
const storageKey = "weft.graph.v1",
  limit = 120;
const map = $("map"),
  canvas = $("canvas");
let graph,
  raw,
  selected,
  ranking,
  mode = "all",
  hops = 1,
  filter,
  route,
  source,
  destination,
  activeView;
let scale = 1,
  dx = 0,
  dy = 0,
  labels = true,
  busy = false,
  timer;
function notify(message, hold = false) {
  clearTimeout(timer);
  $("status").hidden = false;
  $("status").textContent = message;
  if (!hold) timer = setTimeout(() => ($("status").hidden = true), 3500);
}
async function api(path, body) {
  let response = await fetch("/api/" + path, {
    method: "POST",
    headers: { "Content-Type": "text/plain" },
    body,
  });
  if (!response.headers.get("content-type")?.includes("application/json"))
    throw Error("Server unavailable. Check the local service.");
  let data = await response.json();
  if (!response.ok) throw Error(data.detail || "Could not process graph.");
  return data;
}
function save(value) {
  try {
    if (value) localStorage.setItem(storageKey, JSON.stringify(value));
    else localStorage.removeItem(storageKey);
  } catch {
    notify(
      "Browser storage unavailable. Check site data to manage saved lists.",
    );
  }
}
async function load(text, name, kind, remember = false) {
  if (busy) return;
  busy = true;
  $("importForm").querySelector(".submit").disabled = true;
  notify("Analyzing network…", true);
  try {
    let result = await api("analyze", text);
    graph = result;
    raw = text;
    const { nodes, edges, stats: s } = result;
    nodes.forEach((node, i) => (node.i = i));
    ranking = [...nodes].sort((a, b) => b.pagerank - a.pagerank);
    selected = ranking[0];
    mode = "all";
    filter = null;
    route = null;
    hops = 1;
    $("name").textContent = name;
    $("kind").textContent = kind;
    $("sourceFile").hidden = kind === "Imported";
    $("sourceFile").href =
      kind === "Synthetic" ? "/data/relays.csv" : "/data/borders.csv";
    $("stats").innerHTML = [
      [nodes.length, "node"],
      [edges.length, "edge"],
      [s.communities, "communit"],
      [s.components, "component"],
    ]
      .map(
        ([v, k]) =>
          `<span><b>${v.toLocaleString()}</b> ${k}${k === "communit" ? (v === 1 ? "y" : "ies") : v === 1 ? "" : "s"}</span>`,
      )
      .join("");
    $("method").textContent =
      `Seed ${s.seed} · Modularity ${s.modularity.toFixed(4)}${s.community_budget_hit ? " (sweep limit reached)" : ""}. PageRank used ${s.pagerank_iterations} iterations with damping 0.85. Betweenness used ${s.betweenness_sources} sources${s.betweenness_sources < nodes.length ? " (estimated)" : " (exact)"}. Views show up to ${limit} nodes. Colors repeat after eight groups.`;
    $("sort").value = "pagerank";
    $("search").value = "";
    $("export").disabled = false;
    $("load").close();
    $("status").hidden = true;
    $("ranking").scrollTop = 0;
    refresh();
    if (s.duplicates) notify(`Merged ${s.duplicates} duplicate edge(s).`);
    if (remember !== null) save(remember ? { text, name } : null);
  } finally {
    busy = false;
    $("importForm").querySelector(".submit").disabled = false;
  }
}
async function example(key) {
  try {
    const response = await fetch("/data/" + key + ".csv");
    if (!response.ok) throw Error("Example unavailable.");
    await load(
      await response.text(),
      ...(key === "relays"
        ? ["Orbital relays", "Synthetic"]
        : ["US borders", "Public data"]),
    );
  } catch (err) {
    notify(err.message);
  }
}
function inspect() {
  let n = selected;
  $("selected").innerHTML =
    `<i class="dot" style="--color:${color(n)}"></i><div style="min-width:0"><div class="nodeName"></div><div class="nodeDetails">Community ${n.community} &nbsp;·&nbsp; Component ${n.component}</div></div>`;
  $("selected").querySelector(".nodeName").textContent = n.id;
  let approx = graph.stats.betweenness_sources < graph.nodes.length;
  $("metrics").innerHTML = [
    ["PageRank", n.pagerank.toPrecision(4)],
    ["Degree", n.degree],
    ["Betweenness" + (approx ? " (est.)" : ""), n.betweenness.toPrecision(4)],
    ["Degree centrality", n.centrality.toPrecision(4)],
  ]
    .map(([k, v]) => `<div>${k}<strong>${v}</strong></div>`)
    .join("");
}
function ranked() {
  const key = $("sort").value,
    list = $("ranking"),
    term = $("search").value.trim(),
    query = term.toLowerCase();
  const sorted = [...graph.nodes].sort((a, b) => b[key] - a[key]);
  const matches = sorted
    .map((n, i) => [n, i + 1])
    .filter(([n]) => n.id.toLowerCase().includes(query));
  // Exact IDs must remain reachable even when a substring has >100 hits.
  const exact = matches.findIndex(([n]) => n.id === term);
  if (exact > 0) matches.unshift(...matches.splice(exact, 1));
  let max = sorted[0][key] || 1;
  list.replaceChildren();
  if (!matches.length) list.textContent = "No matching nodes";
  for (let [n, pos] of matches.slice(0, 100)) {
    let button = document.createElement("button");
    button.style.setProperty("--color", color(n));
    button.setAttribute("aria-current", n === selected);
    button.title = n.id;
    button.innerHTML = `<small>${pos}</small><i class="dot"></i><span class="rankName"></span><span class="track"><i style="width:${(n[key] / max) * 100}%"></i></span><span class="value">${key === "degree" ? n[key] : n[key] > 0 && n[key] < 0.0001 ? n[key].toExponential(1) : n[key].toFixed(4)}</span>`;
    button.querySelector(".rankName").textContent = n.id;
    button.onclick = () => choose(n);
    list.append(button);
  }
  if (matches.length > 100)
    list.insertAdjacentHTML(
      "beforeend",
      "<p>First 100 results. Refine your search.</p>",
    );
}
function buildView() {
  let nodes = ranking,
    path = false;
  if (mode === "ego") {
    let included = new Set([selected.i]);
    for (let k = 0; k < hops; k++) {
      let previous = new Set(included);
      for (let [i, j] of graph.edges) {
        if (previous.has(i)) included.add(j);
        if (previous.has(j)) included.add(i);
      }
    }
    nodes = ranking.filter((n) => included.has(n.i));
  } else if (mode === "path" && route) {
    path = true;
    nodes = route;
  } else if (filter) nodes = ranking.filter((n) => n.community === filter);
  const total = nodes.length;
  nodes = nodes.slice(0, limit);
  if (!path && !nodes.includes(selected)) nodes.splice(limit - 1, 1, selected);
  let local = new Map(nodes.map((n, i) => [n.i, i]));
  let edges = graph.edges
    .filter(([a, b]) => local.has(a) && local.has(b))
    .map(([a, b]) => [local.get(a), local.get(b)]);
  let points = layout(nodes, edges, graph.stats.seed, path);
  return { nodes, edges, points, total };
}
function draw() {
  if (!activeView) return;
  $("tip").hidden = true;
  const { nodes, edges, points } = activeView;
  let width = map.clientWidth,
    height = map.clientHeight;
  let top = $("context").hidden ? 55 : $("context").offsetHeight + 75;
  let h = Math.max(100, height - top - 50);
  let pos = points.map(([x, y]) => [(width * x) / 940, top + (h * y) / 600]);
  let base = Math.max(0.6, Math.min(1.35, Math.min(width / 880, h / 540)));
  let radii = nodes.map(
    (n) => base * (4 + 13 * Math.pow(n.pagerank / ranking[0].pagerank, 0.85)),
  );
  let svg = `<g id="world">`;
  for (let [i, j] of edges) {
    let same = nodes[i].community === nodes[j].community;
    let stroke = same ? color(nodes[i]) : "#788696";
    svg += `<line x1="${pos[i][0]}" y1="${pos[i][1]}" x2="${pos[j][0]}" y2="${pos[j][1]}" stroke="${stroke}" opacity="${route ? 0.85 : same ? 0.45 : 0.48}" stroke-width="${route ? 2 : 1.35}"/>`;
  }
  const boxes = pos.map(([x, y], i) => [
    x - radii[i],
    y - radii[i],
    x + radii[i],
    y + radii[i],
  ]);
  let captions = "";
  const font = Math.min(14, Math.max(11, 12.5 * base));
  const order = nodes
    .map((n, i) => i)
    .sort(
      (i, j) => Number(nodes[j] === selected) - Number(nodes[i] === selected),
    );
  for (let i of order) {
    let n = nodes[i],
      [x, y] = pos[i],
      r = radii[i],
      c = color(n);
    let focused = n === selected || (n === source && mode === "path");
    svg += `<g transform="translate(${x} ${y})" data-index="${n.i}" tabindex="0" role="button" aria-label="${n.id}"><circle r="${Math.max(11, r + 4)}" fill="transparent"/>${focused ? `<circle r="${r + 5}" stroke="${c}" stroke-width="1.7" fill="${c}" fill-opacity=".13"/>` : ""}<circle class="core" r="${r}" fill="${c}" stroke="white" stroke-width="1.6"/></g>`;
    if (
      !labels ||
      (!focused && nodes.length > 22 && i >= (width < 550 ? 5 : 11) && !route)
    )
      continue;
    let caption = n.id.length > 16 ? n.id.slice(0, 14) + "…" : n.id;
    let w = caption.length * font * 0.63,
      gap = r + (focused ? 12 : 5);
    for (let [cx, cy] of [
      [x, y + gap + font / 2],
      [x, y - gap - font / 2],
      [x + gap + w / 2, y],
      [x - gap - w / 2, y],
    ]) {
      let box = [
        cx - w / 2 - 2,
        cy - font * 0.7,
        cx + w / 2 + 2,
        cy + font * 0.7,
      ];
      if (
        box[0] < 1 ||
        box[2] > width ||
        boxes.some(
          ([l, t, r, b]) =>
            box[0] < r && box[2] > l && box[1] < b && box[3] > t,
        )
      )
        continue;
      captions += `<text x="${cx}" y="${cy}" font-size="${font}" text-anchor="middle" dominant-baseline="central">${caption}</text>`;
      boxes.push(box);
      break;
    }
  }
  map.innerHTML = svg + captions + "</g>";
  transform();
}
function transform() {
  $("world")?.setAttribute(
    "transform",
    `translate(${dx} ${dy}) scale(${scale})`,
  );
  $("reset").textContent = Math.round(scale * 100) + "%";
}
function reset() {
  scale = 1;
  dx = dy = 0;
  transform();
}
function zoom(f, x = map.clientWidth / 2, y = map.clientHeight / 2) {
  let next = Math.max(0.4, Math.min(5, scale * f));
  dx = x - ((x - dx) * next) / scale;
  dy = y - ((y - dy) * next) / scale;
  scale = next;
  transform();
}
$("plus").onclick = () => zoom(1.25);
$("minus").onclick = () => zoom(0.8);
$("reset").onclick = $("fit").onclick = reset;
$("labels").onclick = () => {
  $("labels").setAttribute("aria-pressed", (labels = !labels));
  draw();
};
map.onwheel = (e) => {
  e.preventDefault();
  const rect = map.getBoundingClientRect();
  zoom(
    e.deltaY > 0 ? 0.9 : 1 / 0.9,
    e.clientX - rect.left,
    e.clientY - rect.top,
  );
};
let drag;
map.onpointerdown = (e) => {
  if (e.button !== 0) return;
  drag = {
    x: e.clientX,
    y: e.clientY,
    dx,
    dy,
    index: e.target.closest("[data-index]")?.dataset.index,
  };
  map.setPointerCapture(e.pointerId);
};
map.onpointermove = (e) => {
  let tip = $("tip"),
    index = e.target.closest("[data-index]")?.dataset.index;
  tip.hidden = true;
  if (drag) {
    dx = drag.dx + e.clientX - drag.x;
    dy = drag.dy + e.clientY - drag.y;
    transform();
  } else if (index !== undefined) {
    let node = graph.nodes[index],
      rect = map.getBoundingClientRect();
    tip.textContent = node.id + " · Degree " + node.degree;
    tip.hidden = false;
    tip.style.left =
      Math.max(
        0,
        Math.min(
          map.clientWidth - tip.offsetWidth - 8,
          e.clientX - rect.left + 14,
        ),
      ) + "px";
    tip.style.top =
      Math.max(0, e.clientY - rect.top - tip.offsetHeight - 8) + "px";
  }
};
map.onpointerleave = () => ($("tip").hidden = true);
map.onpointercancel = () => (drag = null);
map.onpointerup = (e) => {
  if (
    drag?.index !== undefined &&
    Math.hypot(e.clientX - drag.x, e.clientY - drag.y) < 5
  )
    choose(graph.nodes[drag.index]);
  drag = null;
};
map.onkeydown = (e) => {
  if (e.key === "Enter" && e.target.dataset.index !== undefined)
    choose(graph.nodes[e.target.dataset.index]);
};
new ResizeObserver(draw).observe(canvas);
function context() {
  const box = $("context");
  box.replaceChildren();
  function action(label, handler) {
    let button = document.createElement("button");
    button.textContent = label;
    button.onclick = handler;
    box.append(button);
  }
  function info(label) {
    let b = document.createElement("b");
    b.textContent = label;
    box.append(b);
  }
  if (mode === "ego") {
    info(`${hops} hop${hops === 1 ? "" : "s"} from ${selected.id}`);
    action(hops === 1 ? "Show 2 hops" : "Show 1 hop", () => {
      hops = 3 - hops;
      refresh();
    });
  } else if (mode === "path") {
    if (destination) {
      info(source.id + " → " + destination.id);
      box.append(
        route
          ? `${route.length - 1} ${route.length === 2 ? "hop" : "hops"}`
          : "No path · separate components",
      );
      action("New path", () => switchMode("path"));
    } else {
      info("From " + source.id);
      box.append("Choose a destination on the map or in Rankings.");
    }
  } else if (filter) {
    info("Community " + filter);
    action("Clear", () => switchMode("all"));
  }
  if (activeView.total > limit)
    box.append(
      `Showing ${limit} of ${activeView.total} · ${route ? "path prefix" : "top PageRank + selection"}`,
    );
  if (graph.stats.community_budget_hit)
    info("Community search reached its iteration limit.");
  box.hidden = !box.childNodes.length;
}
function legend() {
  const container = $("legend");
  container.innerHTML = "<span>Communities</span>";
  let count = graph.stats.communities;
  for (let i = 1; i <= Math.min(count, 30); i++) {
    let button = document.createElement("button");
    button.setAttribute("aria-pressed", i === filter);
    button.title = "Isolate community " + i;
    button.innerHTML = `<i class="dot" style="--color:${color({ community: i })}"></i>${i}`;
    button.onclick = () => isolate(i);
    container.append(button);
  }
  if (count > 30) {
    let input = document.createElement("input");
    input.type = "number";
    input.min = 1;
    input.max = count;
    input.placeholder = "1–" + count;
    input.setAttribute("aria-label", "Community number");
    input.onchange = () => {
      if (input.value && input.validity.valid) isolate(Number(input.value));
    };
    container.append(input);
  }
}
function isolate(group) {
  if (busy) return;
  let target = group === filter ? null : group;
  if (target && selected.community !== target)
    selected = ranking.find((n) => n.community === target);
  switchMode("all", target);
}
function refresh() {
  activeView = buildView();
  inspect();
  ranked();
  context();
  legend();
  reset();
  draw();
  document
    .querySelectorAll("[data-mode]")
    .forEach((button) =>
      button.setAttribute("aria-pressed", button.dataset.mode === mode),
    );
}
function switchMode(next, group = null) {
  if (!graph || busy) return;
  mode = next;
  filter = group;
  route = null;
  source = selected;
  destination = null;
  refresh();
}
async function choose(n) {
  if (busy) return;
  if (mode === "path" && !destination) {
    busy = true;
    try {
      let params = new URLSearchParams({ start: source.id, end: n.id });
      let data = await api("path?" + params, raw);
      let byId = new Map(graph.nodes.map((n) => [n.id, n]));
      route = data.path?.map((id) => byId.get(id)) || null;
      destination = n;
    } catch (e) {
      notify(e.message);
      return;
    } finally {
      busy = false;
    }
  } else if (mode === "path") {
    route = null;
    source = n;
    destination = null;
  }
  selected = n;
  if (filter && filter !== n.community) filter = null;
  refresh();
}
document
  .querySelectorAll("[data-mode]")
  .forEach((el) => (el.onclick = () => switchMode(el.dataset.mode)));
$("search").oninput = $("sort").onchange = () => {
  if (graph) {
    $("ranking").scrollTop = 0;
    ranked();
  }
};
$("search").onkeydown = (e) => {
  if (e.key === "Enter") $("ranking").querySelector("button")?.click();
};
function menu(open) {
  $("datasets").hidden = !open;
  $("dataset").setAttribute("aria-expanded", open);
}
$("dataset").onclick = () => menu($("datasets").hidden);
document.addEventListener("click", (e) => {
  if (!e.target.closest("#dataset")) menu(false);
});
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") menu(false);
  if (
    e.key === "/" &&
    !document.querySelector("dialog[open]") &&
    e.target.tagName !== "INPUT"
  ) {
    e.preventDefault();
    $("search").focus();
  }
});
for (let key of ["relays", "borders"]) $(key).onclick = () => example(key);
$("help").onclick = () => $("guide").showModal();
$("forget").onclick = () => {
  save(null);
  $("guide").close();
};
$("import").onclick = () => {
  if (busy) return;
  fileName = null;
  $("importForm").reset();
  $("error").textContent = "";
  $("filename").textContent = "Choose a file or drop it here";
  $("load").showModal();
};
document
  .querySelectorAll(".close")
  .forEach((el) => (el.onclick = () => el.closest("dialog").close()));
let fileName;
$("edges").oninput = () => {
  fileName = null;
  $("filename").textContent = "Choose a file or drop it here";
  $("file").value = "";
};
async function fileInput(file) {
  if (!file) return;
  $("error").textContent = "";
  $("edges").value = "";
  fileName = null;
  try {
    if (file.size > 2e6) throw Error("File exceeds 2 MB.");
    $("edges").value = new TextDecoder("utf-8", { fatal: true }).decode(
      await file.arrayBuffer(),
    );
    fileName = file.name;
    $("filename").textContent = fileName;
  } catch (e) {
    $("error").textContent =
      e instanceof TypeError ? "Use a UTF-8 file." : e.message;
  }
}
$("file").onchange = (e) => fileInput(e.target.files[0]);
$("drop").ondragover = (e) => e.preventDefault();
$("drop").ondrop = (e) => {
  e.preventDefault();
  fileInput(e.dataTransfer.files[0]);
};
$("importForm").onsubmit = async (e) => {
  e.preventDefault();
  $("error").textContent = "";
  try {
    await load(
      $("edges").value,
      fileName || "Imported graph",
      "Imported",
      $("remember").checked,
    );
  } catch (e) {
    $("status").hidden = true;
    $("error").textContent = e.message;
  }
};
$("export").onclick = () => {
  const { nodes, edges, points, total } = activeView;
  const result = {
    format: "weft-v1",
    name: $("name").textContent,
    kind: $("kind").textContent,
    directed: false,
    weighted: false,
    metricsScope: "full graph",
    method: {
      pagerank: { damping: 0.85, l1Tolerance: 1e-11 },
      community: "Louvain, resolution 1",
      centrality: "degree / (node count - 1)",
      betweenness:
        graph.stats.betweenness_sources === graph.nodes.length
          ? "exact normalized Brandes"
          : "estimated normalized Brandes",
      path: "unweighted BFS",
    },
    fullGraph: {
      nodes: graph.nodes.length,
      edges: graph.edges.length,
      ...graph.stats,
    },
    view: {
      mode,
      selected: selected.id,
      community: filter,
      hops: mode === "ego" ? hops : undefined,
      total,
      truncated: total > limit,
      layoutWidth: 940,
      layoutHeight: 600,
      path:
        mode === "path"
          ? {
              from: source.id,
              to: destination?.id,
              nodes: route?.map((n) => n.id) ?? null,
            }
          : undefined,
    },
    nodes: nodes.map(({ i, ...n }, j) => ({
      ...n,
      x: points[j][0],
      y: points[j][1],
    })),
    edges: edges.map(([a, b]) => ({
      source: nodes[a].id,
      target: nodes[b].id,
    })),
  };
  let a = document.createElement("a");
  a.href = URL.createObjectURL(
    new Blob([JSON.stringify(result, null, 2)], { type: "application/json" }),
  );
  a.download = "weft-" + mode + ".json";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 10000);
};
async function start() {
  try {
    const stored = JSON.parse(localStorage.getItem(storageKey));
    if (stored) {
      await load(stored.text, stored.name, "Imported", true);
      return;
    }
  } catch {
    // A service interruption must not silently erase the user's saved list.
    try {
      const demo = await fetch("/data/relays.csv");
      if (!demo.ok) throw Error();
      await load(await demo.text(), "Orbital relays", "Synthetic", null);
      notify("Could not restore browser data. Showing the example.");
    } catch {
      notify(
        "Can't load the network. Check the local server and reload.",
        true,
      );
    }
    return;
  }
  await example("relays");
}
start();
