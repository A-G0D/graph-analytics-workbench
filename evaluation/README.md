# Evaluation

The checked-in [run](results.json) used Linux x86-64, Python 3.12.14,
NumPy 2.3.5, SciPy 1.17.0 and NetworkX 3.5 on a shared cloud CPU allocation
with a four-core quota. OPENBLAS_NUM_THREADS was 1. Timings vary with load.

## Correctness

NetworkX was the reference for component sets, shortest distances, PageRank,
degree centrality, betweenness and independent scoring of the returned partition.
Classic cases in the unit tests include a path, star, cycle, Petersen, barbell,
complete and disconnected graphs. For the examples, all 7,877 ordered distances
matched. Maximum absolute PageRank error across the two examples was 3.36e-12
or less. Exact betweenness differed by at most 1.39e-17.

| Graph | Weft modularity | NetworkX modularity | ARI vs NetworkX | ARI vs planted |
|---|---:|---:|---:|---:|
| Orbital relays (74) | 0.6768 | 0.6768 | 1.000 | 0.923 |
| US borders (49) | 0.5896 | 0.5910 | 0.670 | — |
| Planted ring (400) | 0.9376 | 0.9376 | 1.000 | 1.000 |

Adjusted Rand index (ARI) compares pairwise assignments with chance correction.
One means identical partitions up to relabeling. The borders example has no
ground-truth community labels. Near-equal modularity can correspond to different
assignments. On the 400-node ring, estimated betweenness from 24 pivots had
mean absolute error 0.00265 and maximum error 0.02864 against exact scores.
These errors characterize that fixture and seed only.

## CPU timings

Each operation ran once to warm up, then three times with a monotonic clock.
The table shows medians in milliseconds. Fixture generation is outside timing.
Synthetic rings of blocks of 20 nodes use seed 913. Each vertex joins the
next vertex in the ring and samples four candidates within its block. Self
links and duplicate undirected edges are discarded.

| Nodes | Edges | CSR bytes | Weft CC + PR | NetworkX CC + PR | Weft parse + analysis |
|---:|---:|---:|---:|---:|---:|
| 400 | 1,617 | 27,476 | 2.110 | 5.951 | 32.066 |
| 2,000 | 8,113 | 137,812 | 6.527 | 20.474 | 189.205 |
| 10,000 | 40,819 | 693,108 | 24.888 | 117.641 | 923.165 |

CC + PR starts from the native in-memory graph for each implementation.
Both compute connected components and PageRank with the same global
tolerance and damping. NetworkX includes its own sparse conversion in the
timed API call. Weft reuses CSR. The comparison includes representation and
API overhead. It cannot establish an algorithmic speedup or a general ranking.
CSR bytes include data, indices and row offsets only. Process memory is larger.

The final column includes parsing, graph construction, components, PageRank,
community discovery, degree, sampled betweenness and Python result assembly.
It excludes serialization, transport, rendering and on-demand path queries.
The separate HTTP boundary probe returned 20,000 nodes and 80,000 edges with
status 200. It hit the community sweep budget. That probe exercises the
capacity guard and does not establish a latency guarantee.
