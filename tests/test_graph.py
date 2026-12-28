from collections import defaultdict
from pathlib import Path
import unittest
import networkx as nx
import numpy as np

from weft.graph import parse, analyze, pagerank, shortest, InvalidGraph
from evaluation.fixtures import encode, planted, relays
from evaluation.run import ari


class GraphTests(unittest.TestCase):
    def test_dialect_and_deduplication(self):
        g = parse(
            '\ufeff# comment\nsource,target\n"North Rim",Lake\nLake,North Rim\nLake\tBay\n'
        )
        self.assertEqual(g.ids, ["Bay", "Lake", "North Rim"])
        self.assertEqual(g.duplicates, 1)
        self.assertEqual(g.neighbors, [[1], [0, 2], [1]])

    def test_corrupt_inputs(self):
        for bad in [
            "# empty",
            "x x",
            "x",
            "a,,",
            "a b 3",
            '"x,y',
            "x,<tag>",
            "x," + "y" * 49,
            "x,\0",
            "source,target",
        ]:
            with self.subTest(text=bad), self.assertRaises(InvalidGraph):
                parse(bad)

    def test_limits(self):
        with self.assertRaisesRegex(InvalidGraph, "20,000"):
            parse("".join(f"{i} x\n" for i in range(20000)))
        with self.assertRaisesRegex(InvalidGraph, "80,000"):
            parse("x y\n" * 80001)

    def test_paths_and_components(self):
        g = parse("a b\nb d\na c\nc d\nx y")
        self.assertEqual(shortest(g, "a", "d"), ["a", "b", "d"])
        self.assertEqual(shortest(g, "a", "a"), ["a"])
        self.assertIsNone(shortest(g, "a", "x"))
        with self.assertRaises(InvalidGraph):
            shortest(g, "missing", "x")
        self.assertEqual(analyze(g)["stats"]["components"], 2)

    def test_nonconvergence(self):
        with self.assertRaisesRegex(InvalidGraph, "converge"):
            pagerank(parse("x y\ny z").matrix, limit=1)

    def test_classic_graphs(self):
        for ref in (
            nx.path_graph(2),
            nx.star_graph(11),
            nx.cycle_graph(8),
            nx.petersen_graph(),
            nx.barbell_graph(6, 3),
            nx.complete_graph(10),
            nx.disjoint_union(nx.path_graph(5), nx.cycle_graph(4)),
        ):
            with self.subTest(nodes=len(ref), edges=len(ref.edges)):
                res = analyze(parse(encode(ref.edges)))
                nodes = res["nodes"]
                order = [int(n["id"]) for n in nodes]
                self.assertEqual(
                    res["stats"]["components"], nx.number_connected_components(ref)
                )
                for metric, scores in [
                    ("centrality", nx.degree_centrality(ref)),
                    ("degree", dict(ref.degree())),
                    ("pagerank", nx.pagerank(ref, max_iter=300, tol=1e-14)),
                    ("betweenness", nx.betweenness_centrality(ref)),
                ]:
                    np.testing.assert_allclose(
                        [n[metric] for n in nodes],
                        [scores[i] for i in order],
                        rtol=0,
                        atol=1e-10,
                    )
                groups = defaultdict(set)
                for n in nodes:
                    groups[n["community"]].add(int(n["id"]))
                self.assertAlmostEqual(
                    res["stats"]["modularity"],
                    nx.community.modularity(ref, list(groups.values())),
                )

    def test_relays(self):
        edges, truth = relays()
        self.assertEqual(Path("data/relays.csv").read_text(), encode(edges))
        res = analyze(parse(encode(edges)))
        self.assertEqual(res["stats"]["communities"], 5)
        self.assertGreater(
            ari(
                [truth[n["id"]] for n in res["nodes"]],
                [n["community"] for n in res["nodes"]],
            ),
            0.90,
        )

    def test_reordering_and_sampling(self):
        edges = planted(400)
        g = parse(encode(edges))
        result = analyze(g)
        self.assertEqual(
            result, analyze(parse(encode((j, i) for i, j in reversed(edges))))
        )
        self.assertEqual(result["stats"]["betweenness_sources"], 24)
        self.assertEqual(g.matrix.nnz, len(g.edges) * 2)
        self.assertAlmostEqual(sum(n["pagerank"] for n in result["nodes"]), 1)
