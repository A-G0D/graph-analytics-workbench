"""Simple undirected graphs. Every internal index follows sorted node ID order."""

import csv
import re
from collections import defaultdict, deque
from dataclasses import dataclass
from random import Random

import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components

MAX_BYTES = 2_000_000
MAX_NODES = 20_000
MAX_ROWS = 80_000
SEED = 913
EXACT_LIMIT = 256
PIVOTS = 24


class InvalidGraph(ValueError):
    pass


@dataclass
class Graph:
    ids: list[str]
    edges: list[tuple[int, int]]
    matrix: csr_matrix
    duplicates: int

    @property
    def neighbors(self):
        ptr, indices = self.matrix.indptr.tolist(), self.matrix.indices.tolist()
        return [indices[a:b] for a, b in zip(ptr, ptr[1:])]


def parse(text):
    if len(text.encode("utf8")) > MAX_BYTES:
        raise InvalidGraph("File exceeds 2 MB.")
    pairs, names = set(), set()
    rows = 0
    first = True
    for number, line in enumerate(text.removeprefix("\ufeff").splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        try:
            parts = (
                next(csv.reader([line], skipinitialspace=True, strict=True))
                if "," in line
                else line.split()
            )
        except csv.Error:
            raise InvalidGraph(f"Line {number}: malformed CSV.") from None
        parts = [p.strip() for p in parts]
        if first and [p.lower() for p in parts] == ["source", "target"]:
            first = False
            continue
        first = False
        if len(parts) != 2 or not all(parts):
            raise InvalidGraph(f"Line {number}: expected two non-empty IDs.")
        if not all(re.fullmatch(r"[\w.\-][\w. :/\-]{0,47}", p) for p in parts):
            raise InvalidGraph(
                f"Line {number}: invalid ID. Use 1–48 letters, digits, spaces or _ . : / -"
            )
        a, b = sorted(parts)
        if a == b:
            raise InvalidGraph(f"Line {number}: self-links are unsupported.")
        rows += 1
        if rows > MAX_ROWS:
            raise InvalidGraph("Limit is 80,000 data rows.")
        pairs.add((a, b))
        names.update(parts)
        if len(names) > MAX_NODES:
            raise InvalidGraph("Limit is 20,000 nodes.")
    if not pairs:
        raise InvalidGraph("Supply at least one edge.")
    ids = sorted(names)
    index = {name: i for i, name in enumerate(ids)}
    edges = [(index[a], index[b]) for a, b in sorted(pairs)]
    x, y = np.array(edges, dtype=np.int32).T
    upper = csr_matrix(
        (np.ones(len(x), dtype=np.int32), (x, y)), shape=(len(ids), len(ids))
    )
    matrix = upper + upper.T
    matrix.sort_indices()
    return Graph(ids, edges, matrix, rows - len(edges))


def pagerank(matrix, tolerance=1e-11, limit=200):
    """Undirected, no isolates. Global L1 stopping criterion."""
    n = matrix.shape[0]
    degree = np.diff(matrix.indptr)
    previous = np.full(n, 1 / n)
    for iteration in range(1, limit + 1):
        current = 0.85 * (matrix @ (previous / degree)) + 0.15 / n
        if np.abs(current - previous).sum() < tolerance:
            return current, iteration
        previous = current
    raise InvalidGraph("PageRank did not converge within the iteration budget.")


def communities(matrix):
    """Louvain with fixed visit order per seed, retaining loops after contraction."""
    rng = Random(SEED)
    membership = np.arange(matrix.shape[0])
    mass = int(matrix.sum())
    limited = False
    for level in range(16):
        n = matrix.shape[0]
        labels = list(range(n))
        order = labels.copy()
        degrees = matrix.sum(axis=1).A1.tolist()
        total = degrees.copy()
        ptr, cols, weights = (
            matrix.indptr.tolist(),
            matrix.indices.tolist(),
            matrix.data.tolist(),
        )
        for sweep in range(20):
            changed = False
            rng.shuffle(order)
            for i in order:
                adjacent = defaultdict(int)
                for k in range(ptr[i], ptr[i + 1]):
                    if cols[k] != i:
                        adjacent[labels[cols[k]]] += weights[k]
                old = labels[i]
                degree = degrees[i]
                total[old] -= degree
                best = old
                score = adjacent[old] * mass - degree * total[old]
                for label, weight in adjacent.items():
                    gain = weight * mass - degree * total[label]
                    if gain > score:
                        best, score = label, gain
                total[best] += degree
                labels[i] = best
                changed |= old != best
            if not changed:
                break
        else:
            limited = True
        _, groups = np.unique(labels, return_inverse=True)
        count = int(groups.max()) + 1
        if count == n:
            break
        membership = groups[membership]
        projection = csr_matrix(
            (np.ones(n, dtype=np.int32), (np.arange(n), groups)), shape=(n, count)
        )
        matrix = (projection.T @ matrix @ projection).tocsr()
        matrix.sort_indices()
    else:
        limited = True
    modularity = (
        matrix.diagonal().sum() / mass - np.square(matrix.sum(axis=1).A1 / mass).sum()
    )
    # Stable visible group IDs, largest first; first sorted member breaks ties.
    remap = {}
    for label in membership.tolist():
        remap.setdefault(label, len(remap))
    sizes = np.bincount(membership)
    ranking = sorted(remap, key=lambda label: -sizes[label])
    return [int(i) for i in np.argsort(ranking)[membership]], float(modularity), limited


def betweenness(adj):
    """Brandes dependency accumulation over all or uniformly sampled sources."""
    n = len(adj)
    pivots = range(n) if n <= EXACT_LIMIT else Random(SEED).sample(range(n), PIVOTS)
    scores = np.zeros(n)
    for source in pivots:
        order = [source]
        distance = [-1] * n
        paths = [0] * n
        distance[source] = 0
        paths[source] = 1
        for u in order:
            for v in adj[u]:
                if distance[v] < 0:
                    order.append(v)
                    distance[v] = distance[u] + 1
                if distance[v] == distance[u] + 1:
                    paths[v] += paths[u]
        dependency = [0.0] * n
        for v in reversed(order[1:]):
            scores[v] += dependency[v]
            for u in adj[v]:
                if distance[u] == distance[v] - 1:
                    dependency[u] += (paths[u] / paths[v]) * (1 + dependency[v])
    if n > 2:
        scores *= n / len(pivots) / ((n - 1) * (n - 2))
    return scores, len(pivots)


def shortest(graph, start, end):
    try:
        source = graph.ids.index(start)
        target = graph.ids.index(end)
    except ValueError:
        raise InvalidGraph("Choose two existing nodes.") from None
    adj = graph.neighbors
    queue = deque([source])
    parent = {source: None}
    while queue:
        node = queue.popleft()
        if node == target:
            path = []
            while node is not None:
                path.append(graph.ids[node])
                node = parent[node]
            return path[::-1]
        for neighbor in adj[node]:
            if neighbor not in parent:
                parent[neighbor] = node
                queue.append(neighbor)
    return None


def analyze(graph):
    n = len(graph.ids)
    count, components = connected_components(graph.matrix, directed=False)
    rank, iterations = pagerank(graph.matrix)
    groups, modularity, limited = communities(graph.matrix)
    between, sources = betweenness(graph.neighbors)
    degrees = np.diff(graph.matrix.indptr).tolist()
    return {
        "nodes": [
            dict(
                id=name,
                degree=degrees[i],
                centrality=degrees[i] / (n - 1),
                pagerank=float(rank[i]),
                betweenness=float(between[i]),
                community=groups[i] + 1,
                component=int(components[i]) + 1,
            )
            for i, name in enumerate(graph.ids)
        ],
        "edges": graph.edges,
        "stats": dict(
            components=count,
            communities=max(groups) + 1,
            modularity=modularity,
            community_budget_hit=limited,
            duplicates=graph.duplicates,
            pagerank_iterations=iterations,
            betweenness_sources=sources,
            seed=SEED,
        ),
    }
