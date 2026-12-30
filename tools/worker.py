"""Bounded public-data jobs; no Atlas credentials or database access."""
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import sys

SOURCE_REF = "7409eda0a70414dc518e8c7f7e49d0cf5745e39a"
MAX_JOBS = 12
MAX_SPAN_M = 1800
MAX_ARTIFACT_BYTES = 40_000_000


def validate_boxes(raw):
    boxes = json.loads(raw)
    if not isinstance(boxes, list) or not 1 <= len(boxes) <= MAX_JOBS:
        raise ValueError("Provide 1 to 12 public bounding boxes")
    normalized = []
    for coords in boxes:
        if not isinstance(coords, list) or len(coords) != 4 or any(
            type(v) not in (int, float) or not math.isfinite(v) for v in coords
        ):
            raise ValueError("Each box must contain four finite numbers")
        w, s, e, n = coords
        if not (-180 <= w < e <= 180 and -85 <= s < n <= 85):
            raise ValueError("Invalid bounding box")
        width = (e - w) * 111320 * math.cos(math.radians((s + n) / 2))
        height = (n - s) * 111320
        if not (10 <= width <= MAX_SPAN_M and 10 <= height <= MAX_SPAN_M):
            raise ValueError("Box must be between 10 and 1800 metres on each side")
        item = [w, s, e, n]
        if item in normalized:
            raise ValueError("Duplicate bounding boxes are not allowed")
        normalized.append(item)
    return normalized


def plan(raw):
    return [{"id": i + 1, "box": box} for i, box in enumerate(validate_boxes(raw))]


def sha256_file(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def run_one(job, source, output):
    box = validate_boxes(json.dumps([job["box"]]))[0]
    identifier = job["id"]
    if type(identifier) is not int or not 1 <= identifier <= MAX_JOBS:
        raise ValueError("Invalid job number")
    output.mkdir(parents=True, exist_ok=False)
    # The public source's --box / --out path writes local files only.
    # No queue credentials or OIDC permission are provided to this workflow.
    subprocess.run(
        [sys.executable, str(source / "tree_heights.py"), "--box",
         *map(str, box), "--out", str(output / "trees.tif")],
        check=True, timeout=1200,
    )
    import rasterio
    files = sorted(output.glob("*.tif"))
    if not {"trees.tif", "trees.ground.tif"}.issubset({p.name for p in files}):
        raise RuntimeError("Missing tree or terrain output")
    if sum(p.stat().st_size for p in files) > MAX_ARTIFACT_BYTES:
        raise RuntimeError("Output exceeds 40 MB artifact cap")
    results = []
    for path in files:
        with rasterio.open(path) as ds:
            if ds.count != 1 or not ds.crs or ds.crs.to_epsg() != 3857:
                raise RuntimeError("Unexpected raster format")
            data = ds.read(1, masked=True)
            measured = int(data.count())
            results.append({
                "file": path.name, "sha256": sha256_file(path),
                "bytes": path.stat().st_size, "width": ds.width, "height": ds.height,
                "crs": str(ds.crs), "nodata": ds.nodata,
                "valid_fraction": measured / (ds.width * ds.height),
                "tags": {k: v for k, v in ds.tags().items() if k in ("BASE_M", "SCALE_M")},
                "pixel_size": list(ds.res),
            })
    state = "candidate" if any(r["valid_fraction"] > 0 for r in results) else "no_data"
    manifest = {
        "version": 1, "job": identifier, "public_box": box,
        "source": "USGS 3DEP / NOAA Digital Coast via public survey tool",
        "source_code_commit": SOURCE_REF, "state": state,
        "approved_for_publication": False, "files": results,
    }
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2, allow_nan=False) + "\n")
    print(f"Job {identifier}: {state}; {len(results)} candidate rasters")


if __name__ == "__main__":
    if sys.argv[1:] == ["plan"]:
        matrix = plan(os.environ["PUBLIC_BOXES"])
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf8") as f:
            f.write("jobs=" + json.dumps(matrix, separators=(",", ":")) + "\n")
    elif sys.argv[1:] == ["measure"]:
        run_one(json.loads(os.environ["PUBLIC_JOB"]), Path("upstream").resolve(), Path("result").resolve())
    else:
        raise SystemExit("Use plan or measure")
