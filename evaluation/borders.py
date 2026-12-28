"""Derive a non-geographic edge list from Natural Earth 5.1.1."""

import hashlib
import sys
from itertools import pairwise, combinations
from pathlib import Path
import shapefile

source = Path(sys.argv[1])
if (
    hashlib.sha256(source.read_bytes()).hexdigest()
    != "2506a9fad6b5de40d6fe096e341d32ced112d58ac5dd3eb85b907bb16942e6bc"
):
    raise SystemExit("Expected the Natural Earth 5.1.1 ZIP. See README.")

segments = {}
for region in shapefile.Reader(str(source)).iterShapeRecords():
    if region.record.adm0_a3 != "USA":
        continue
    shape = region.shape
    segments[region.record.postal] = {
        tuple(sorted((a, b)))
        for begin, end in pairwise([*shape.parts, len(shape.points)])
        for a, b in pairwise(shape.points[begin:end])
        if a != b
    }
with open("data/borders.csv", "w") as f:
    f.write("source,target\n")
    for a, b in combinations(sorted(segments), 2):
        if not segments[a].isdisjoint(segments[b]):
            f.write(f"{a},{b}\n")
