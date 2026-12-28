# Weft

A local, open-source explorer for non-personal networks. Import undirected edge
lists, inspect graph metrics and export an annotated neighborhood, community,
shortest path or overview. Includes a fictional orbital relay network with five
planted groups and a public-domain US boundary example.

## Launch

Use CPython 3.12 and a modern browser. From this directory on macOS or Linux run

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m weft
```

Open [127.0.0.1:8765](http://127.0.0.1:8765/). Use `python -m weft --port 8766`
if needed. Stop with Ctrl+C. No account, API key, CDN or frontend build is
required. Keep the single-user service on loopback. It has no authentication.

### First exploration

1. Click Lyra on the map or press **/** and search. Select **Neighborhood**
   to see its immediate neighbors. Expand to two hops or isolate a numbered
   community using the legend.
2. Choose **Shortest path** and select a second node from the map or Rankings.
   A disconnected pair returns a message. **New path** starts at the last
   destination. Click **Overview** to reset the subgraph.
3. Use **Export view** to download JSON. Switch examples via the graph title,
   or use **Import edges** to drop a file or paste text.

Circle size follows PageRank. Color identifies Louvain communities and repeats
after eight groups. Numbers disambiguate them. Drag to pan and scroll to zoom.
Rankings always searches the full graph, shows the first 100 matches and
prioritizes an exact case-sensitive match. On small screens the inspector
and rankings are below the map.

## Input and storage

Only use permitted public non-personal or synthetic graphs. Do not import private
data, personal identifiers or graphs for tracking people. This is a usage
restriction for responsible operation. The parser cannot assess consent or
identify a person from an arbitrary ID.

```csv
source,target
Earth,Moon
Mars,Phobos
Mars,Deimos
```

UTF-8 text, one pair per line, comma-separated or whitespace-separated.
The optional first data row `source,target` is reserved. Blank lines and lines
beginning with # are ignored. Use CSV for spaces in IDs. Each trimmed ID is
case-sensitive, 1–48 characters long and starts with a letter, number, dot,
underscore or hyphen. Colons, slashes and spaces are also accepted after the
first character. Duplicate and reversed pairs collapse to one edge. Loops,
weights, missing columns, unsupported characters and empty graphs are rejected.
Only nodes appearing in edges are represented. Maximum 2,000,000 bytes,
20,000 nodes and 80,000 data rows before deduplication.

The browser sends the graph to the local service for analysis and path requests.
The server keeps no graph database or access log. It processes one operation at
a time and rejects other origins. A failed import leaves the active graph alone.
Saving an import to this browser's local storage is opt-in. A successful new
import or example replaces or clears that entry. **Guide → Clear saved import**
removes the stored copy. Already downloaded files remain on disk.

## API

Send the edge list itself with `Content-Type: text/plain` to either endpoint.

```sh
curl -sS -H 'Content-Type: text/plain' --data-binary @data/relays.csv \
  http://127.0.0.1:8765/api/analyze
curl -sS -H 'Content-Type: text/plain' --data-binary @data/borders.csv \
  'http://127.0.0.1:8765/api/path?start=CA&end=NY'
```

- Analysis returns sorted `nodes`, `edges` as pairs of zero-based indices into
  that array, and `stats` including convergence information and source counts.
- Path returns `{"path":["CA", ... ,"NY"]}` in traversal order, or `{"path":null}`
  for disconnected endpoints. Ties follow sorted IDs. URL-encode IDs in queries.
- Errors include a JSON `detail` for invalid input (422), size (413), media
  type (415), upload timeout (408), foreign origin (403) or busy service (429).

### Export semantics

The map renders up to 120 nodes. Overview, community and neighborhood take
the highest PageRank nodes in scope, keeping the selection. A large graph's
overview can omit bridge nodes. A path shows its first 120 nodes and includes
the complete ordered sequence in `view.path.nodes`. The `weft-v1` JSON contains
all induced edges among displayed nodes as ID pairs, the full graph's scores,
methods, `view.total`, `view.truncated` and seed. Node x/y coordinates are in a
940 × 600 frame before responsive scaling, pan and zoom. A seeded, fixed-step
force layout uses community anchors. Paths use a folded grid. Reproducibility
assumes the same input, versions and view state. This is a view export, not a
backup of all input edges. Use the analysis API for complete graph metrics.

## Algorithms and evidence

- A symmetric compressed sparse row (CSR) matrix feeds
  [SciPy connected components](https://docs.scipy.org/doc/scipy/reference/generated/scipy.sparse.csgraph.connected_components.html).
  Degree centrality is degree divided by n − 1. Shortest paths use unweighted BFS.
- [PageRank](https://networkx.org/documentation/stable/reference/algorithms/generated/networkx.algorithms.link_analysis.pagerank_alg.pagerank.html)
  treats each edge as reciprocal. Iteration uses uniform teleportation,
  damping 0.85 and a global L1 change below 1e-11. It fails explicitly after
  200 iterations. The input model has no dangling nodes.
- [Louvain](https://arxiv.org/abs/0803.0476) moves nodes to increase modularity,
  then contracts communities, carrying forward internal weight. Resolution 1,
  seed 913, at most 20 sweeps per level and 16 levels. A budget flag warns when
  search is cut short. Results are heuristic and can differ across implementations.
- [Brandes betweenness](https://www.research-collection.ethz.ch/entities/publication/d0b4ba26-0eb4-4dae-aea6-bdc3b929a83c)
  excludes endpoints and uses normalized scores. It is exact through 256 nodes.
  Above that, 24 uniformly sampled sources without replacement contribute
  dependency sums scaled by n/24 before normalization. Estimates can miss small
  components and reorder close ranks. Seed 913 makes sampling repeatable.
- Storage for the analysis graph is O(n + m). Each PageRank iteration and BFS
  cost O(n + m). Betweenness takes O(k(n + m)) traversals with k sources.
  The quadratic layout work is limited to the displayed subset.

See [measurements and caveats](evaluation/README.md) and
[raw results](evaluation/results.json). Run tests and regenerate the report
from the repository root with the virtual environment active.

```sh
python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
OPENBLAS_NUM_THREADS=1 python -m evaluation.run > results-local.json
python tests/browser.py
```

The browser test launches a separate local server and needs Chromium. Set
`CHROMIUM` to an existing executable if it is not on PATH. The test also
accepts an existing Playwright Chromium installation. For a capacity probe
against a running app on 8765 run `python -m evaluation.boundary`.

### Regenerate example files

```sh
python -m evaluation.fixtures
curl -fLsS https://naturalearth.s3.amazonaws.com/50m_cultural/ne_50m_admin_1_states_provinces_lakes.zip -o regions.zip
python -m evaluation.borders regions.zip
```

The border converter validates the upstream archive's SHA-256 and fails if it
changes. Its exact-segment definition can omit real-world adjacencies.
The checked-in CSV files suffice for offline operation.

[MIT license](LICENSE) · [Attribution and data provenance](NOTICE.md)
