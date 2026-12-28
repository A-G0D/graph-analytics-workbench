"""Original fictional relay network and larger planted-partition stress cases."""

from random import Random
from pathlib import Path


def relays():
    rng = Random(913)
    groups = []
    edges = set()
    for label, other, n in [
        ("Orion", "Rigel", 19),
        ("Lyra", "Vega", 16),
        ("Vela", "Suhail", 14),
        ("Cygnus", "Deneb", 13),
        ("Draco", "Thuban", 12),
    ]:
        group = [label, other] + [
            f"{label[:2].upper()}-{i:02}" for i in range(1, n - 1)
        ]
        groups.append(group)
        for i in range(1, n):
            parent = 0 if i <= n // 2 else rng.randrange(1, i)
            edges.add((group[parent], group[i]))
            if i > 1 and rng.random() < 0.85:
                edges.add((group[rng.randrange(i)], group[i]))
            if i > 4 and rng.random() < 0.50:
                edges.add((group[rng.randrange(i)], group[i]))
    for a, b in [(0, 1), (0, 2), (0, 3), (0, 4), (1, 2), (2, 3), (3, 4), (4, 1)]:
        edges.add((groups[a][0], groups[b][1]))
        edges.add((groups[a][2 + b], groups[b][2 + a]))
    return sorted(edges), {v: k for k, g in enumerate(groups) for v in g}


def planted(size, seed=913):
    """Connected ring of blocks, 20 nodes per block and ~4 edges/node."""
    rng = Random(seed)
    assert size % 20 == 0
    edges = set()
    for i in range(size):
        block = i // 20 * 20
        for j in [(i + 1) % size, *rng.sample(range(block, block + 20), 4)]:
            if i != j:
                edges.add(tuple(sorted((str(i), str(j)))))
    return sorted(edges)


def encode(edges):
    return "source,target\n" + "".join(f"{a},{b}\n" for a, b in edges)


if __name__ == "__main__":
    Path("data/relays.csv").write_text(encode(relays()[0]))
