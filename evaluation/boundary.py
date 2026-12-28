"""Single HTTP capacity probe. Launch the app on the default port first."""

from time import perf_counter
import httpx

from .fixtures import encode, planted

edges = planted(20000)
# Remove the first extra non-ring edges in sorted order, retaining connectivity.
extra = [(a, b) for a, b in edges if abs(int(a) - int(b)) not in (1, 19999)]
body = encode(sorted(set(edges) - set(extra[: len(edges) - 80000])))
start = perf_counter()
r = httpx.post(
    "http://127.0.0.1:8765/api/analyze",
    content=body,
    headers={"Content-Type": "text/plain"},
    timeout=60,
)
elapsed = perf_counter() - start
r.raise_for_status()
result = r.json()
assert len(result["nodes"]) == 20000 and len(result["edges"]) == 80000
assert result["stats"]["components"] == 1
print(f"20,000 nodes and 80,000 edges in {elapsed:.3f}s through HTTP")
print(result["stats"])
