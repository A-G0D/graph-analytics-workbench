# Licenses and provenance

The Weft source, original SVG artwork and synthetic fixtures are MIT licensed.
No third-party libraries are bundled. Runtime packages are NumPy and SciPy
(BSD-3-Clause, with additional notices for bundled libraries in their wheels),
FastAPI (MIT) and Uvicorn (BSD-3-Clause). Development tools include NetworkX
(BSD-3-Clause), HTTPX (BSD-3-Clause), Playwright (Apache-2.0) and PyShp (MIT).
Refer to each installed distribution for its own terms.

`data/borders.csv` is derived from [Natural Earth](https://www.naturalearthdata.com/about/terms-of-use/),
public domain. It uses exact shared segments in US admin-1 polygons at 1:50m,
including DC, omitting isolates. Simplification, water boundaries and resolution
affect these edges. This graph illustrates connectivity, not legal boundaries.
See `evaluation/borders.py` for reproduction from the
[5.1.1 source ZIP](https://naturalearth.s3.amazonaws.com/50m_cultural/ne_50m_admin_1_states_provinces_lakes.zip).
