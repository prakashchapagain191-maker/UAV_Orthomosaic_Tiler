# UAV Orthomosaic Tiler

A Python/Tkinter desktop application for splitting large georeferenced UAV orthomosaics into fixed-size GeoTIFF tiles.

## Features
- Browse for input GeoTIFF and output folder
- Configurable tile width/height (default 640 × 640)
- Optional percentage overlap (0–99%)
- Zero-padding on right and bottom borders, with valid-data mask
- Preserve CRS, pixel size, bands, dtype, and georeferencing
- Low-memory windowed Rasterio processing
- Preview of orthomosaic with tile-start grid
- Progress bar, background processing, and CSV tile manifest
- Optionally skip completely NoData tiles

## Installation
Python 3.10+ recommended. On Windows, install Python from python.org with Tkinter enabled.

```bash
python -m venv .venv
.venv\\Scripts\\activate
pip install -r requirements.txt
python main.py
```

On macOS/Linux, activate with `source .venv/bin/activate`. Linux may need `python3-tk` installed through its package manager.

## How it works
The stride is `round(tile_size * (1 - overlap_percent / 100))`, separately for x and y. Each tile is anchored on the regular pixel grid. Right and bottom edges are padded with zeros. A GeoTIFF mask marks the padded/NoData region invalid. Overlap can generate repeated pixels across tiles; avoid random train/test splitting of adjacent tiles.

## Output
`<orthomosaic>_r0000_c0000.tif` and a `tiles_manifest.csv` file with source pixel coordinates and padding dimensions. Preview is a visualization, not a full-resolution display.

## Notes
- Multispectral inputs retain all bands. The preview uses the first three bands (which may not be true RGB).
- Very high overlap may generate a huge number of tiles and require substantial disk space.
- Existing output files with matching names are overwritten. Use a fresh output directory per run.
- Source GeoTIFFs with exotic profiles or unusual masks may require dataset-specific handling.

