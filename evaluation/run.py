"""Regenerate JSON from the repository root with python -m evaluation.run."""

import json
import platform
from collections import Counter, defaultdict
from math import comb
from pathlib import Path
from statistics import median
from time import perf_counter

import numpy as np
import networkx as nx
import scipy
from scipy.sparse.csgraph import connected_components

from weft.graph import analyze, parse, pagerank, shortest, SEED
from .fixtures import encode, relays, planted


def ari(a, b):
    """Adjusted Rand index, invariant to label permutations."""

    def pairs(labels):
        return sum(comb(c, 2) for c in Counter(labels).values())

    ca, cb = pairs(a), pairs(b)
    expected = ca * cb / comb(len(a), 2)
    upper = (ca + cb) / 2
    return (
        (pairs(zip(a, b)) - expected) / (upper - expected) if upper != expected else 1.0
    )


def quality(text, truth=None):
    graph = parse(text)
    result = analyze(graph)
    nodes = result["nodes"]
    gold = nx.Graph()
    gold.add_nodes_from(range(len(nodes)))
    gold.add_edges_from(graph.edges)
    ranks = nx.pagerank(gold, alpha=0.85, tol=1e-13 / len(nodes), max_iter=300)
    exact = nx.betweenness_centrality(gold)
    degree = nx.degree_centrality(gold)
    labels = [n["community"] for n in nodes]
    clusters = defaultdict(set)
    components = defaultdict(set)
    for i, node in enumerate(nodes):
        clusters[labels[i]].add(i)
        components[node["component"]].add(i)
    reference = nx.community.louvain_communities(gold, seed=SEED)
    ref_labels = {i: c for c, group in enumerate(reference) for i in group}

    def err(metric, target):
        return max(abs(n[metric] - target[i]) for i, n in enumerate(nodes))

    assert set(map(frozenset, components.values())) == set(
        map(frozenset, nx.connected_components(gold))
    )
    assert (
        abs(
            result["stats"]["modularity"]
            - nx.community.modularity(gold, list(clusters.values()))
        )
        < 1e-12
    )
    pairs = 0
    if len(nodes) <= 100:
        for i, source in enumerate(graph.ids):
            lengths = nx.single_source_shortest_path_length(gold, i)
            for j, dest in enumerate(graph.ids):
                path = shortest(graph, source, dest)
                assert (len(path) - 1 if path else None) == lengths.get(j)
                pairs += 1
    out = {
        "nodes": len(nodes),
        "edges": len(graph.edges),
        "ordered_distances_checked": pairs,
        "pagerank_max_abs": err("pagerank", ranks),
        "degree_centrality_max_abs": err("centrality", degree),
        "betweenness_max_abs": err("betweenness", exact),
        "betweenness_mae": sum(
            abs(n["betweenness"] - exact[i]) for i, n in enumerate(nodes)
        )
        / len(nodes),
        "betweenness_sources": result["stats"]["betweenness_sources"],
        "weft_Q": result["stats"]["modularity"],
        "networkx_Q": nx.community.modularity(gold, reference),
        "ari_vs_networkx": ari(labels, [ref_labels[i] for i in range(len(nodes))]),
        "community_budget_hit": result["stats"]["community_budget_hit"],
    }
    if truth:
        out["ari_vs_planted"] = ari(labels, [truth[n["id"]] for n in nodes])
    return out


def timed(fn):
    fn()
    times = []
    for _ in range(3):
        start = perf_counter()
        fn()
        times.append(round(1000 * (perf_counter() - start), 3))
    return dict(median_ms=median(times), samples_ms=times)


def benchmark(n):
    text = encode(planted(n))
    g = parse(text)
    gold = nx.Graph()
    gold.add_nodes_from(range(n))
    gold.add_edges_from(g.edges)
    matrix = g.matrix

    def reference():
        return list(nx.connected_components(gold)), nx.pagerank(
            gold, tol=1e-11 / n, alpha=0.85, max_iter=200
        )

    def sparse():
        return connected_components(matrix, directed=False), pagerank(matrix)

    ref_cc, ref_pr = reference()
    (cc, _), (pr, it) = sparse()
    error = max(abs(pr[i] - ref_pr[i]) for i in range(n))
    assert cc == len(ref_cc) and error < 1e-10
    return dict(
        nodes=n,
        edges=len(g.edges),
        csr_bytes=sum(a.nbytes for a in (matrix.data, matrix.indices, matrix.indptr)),
        pr_iterations=it,
        pagerank_max_abs=float(error),
        weft_cc_pr=timed(sparse),
        networkx_cc_pr=timed(reference),
        weft_parse_and_analyze=timed(lambda: analyze(parse(text))),
    )


if __name__ == "__main__":
    edges, truth = relays()
    assert Path("data/relays.csv").read_text() == encode(edges)
    print(
        json.dumps(
            dict(
                python=platform.python_version(),
                architecture=platform.machine(),
                numpy=np.__version__,
                scipy=scipy.__version__,
                networkx=nx.__version__,
                seed=SEED,
                quality={
                    "relays": quality(encode(edges), truth),
                    "borders": quality(Path("data/borders.csv").read_text()),
                    "sampled": quality(
                        encode(planted(400)), {str(i): i // 20 for i in range(400)}
                    ),
                },
                benchmarks=[benchmark(n) for n in (400, 2000, 10000)],
            ),
            indent=2,
        )
    )
