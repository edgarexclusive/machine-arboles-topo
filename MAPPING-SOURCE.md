# Independent public mapping source

Migrated from the owner's existing public survey source, Edgarj507/arboles_distancias commit 7409eda0a70414dc518e8c7f7e49d0cf5745e39a. Source provenance is retained; no original repository checkout is necessary for local use.

- Tree and terrain measurement via USGS 3DEP public survey data: `tree_heights.py` (local output only).
- NOAA public catalog generator: `noaa_surveys.py`. The original large catalog was not transferred; regenerate it when NOAA coverage is required. Without this catalog the tree tool clearly reports USGS-only coverage.
- OSM local course extraction: `build_course_copy.py`, `golf_inventory.py`. OSM data © OpenStreetMap contributors, ODbL. Keep attribution when using it.
- Public NAIP and feature-sampling utilities: `naip_green_sample.py`, `public_feature_sample.py`, `feature_sample.py`, `hole_survey.py`.

For local development: `python -m pip install -r requirements.txt`, optionally generate the NOAA catalog using `python noaa_surveys.py > noaa_surveys.geojson`, and run `python tree_heights.py --box -96.005 41.003 -96.001 41.007 --out trees.tif`. Install Pillow and osmium separately for the imagery and OSM utilities respectively.

Production ingest paths, GitHub OIDC access, queue processing, self-dispatch, schedules and service credentials were intentionally not migrated. This source is for independent development and bounded tests, not a workaround for billing or account restrictions.
