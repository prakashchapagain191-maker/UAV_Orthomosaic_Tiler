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
Python 3.10 or newer is recommended. Install Python with Tkinter enabled (Tkinter is included with the standard Windows and macOS installers; Linux users may need to install it separately).

From the project folder, create and activate a virtual environment, then install the dependencies:

```bash
# Windows PowerShell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt

# macOS/Linux (use python3 if python is not available)
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

On Linux, install the Tkinter package through your distribution's package manager if it is missing (often named `python3-tk`).

## Run
With the virtual environment activated, launch the desktop app from the project folder:

```bash
python main.py
```

In the app, select an input GeoTIFF and output folder, set the tile dimensions and any overlap, choose an output format, then click **Start tiling**. Use **Preview tile grid** to inspect the layout before processing. The output folder is created if it does not already exist.

## How it works
The stride is `round(tile_size * (1 - overlap_percent / 100))`, separately for x and y. Each tile is anchored on the regular pixel grid. Right and bottom edges are padded with zeros. A GeoTIFF mask marks the padded/NoData region invalid. Overlap can generate repeated pixels across tiles; avoid random train/test splitting of adjacent tiles.

## Output
Tiles are named `<orthomosaic>_r0000_c0000` with an extension matching the selected format (`.tif`, `.png`, or `.jpg`). GeoTIFF is the default and preserves georeferencing; PNG and JPEG outputs are image files without georeferencing. A `tiles_manifest.csv` records tile names, source pixel coordinates, and padding dimensions. The preview is a visualization, not a full-resolution display.

## Notes
- Multispectral inputs retain all bands. The preview uses the first three bands (which may not be true RGB).
- Very high overlap may generate a huge number of tiles and require substantial disk space.
- Existing output files with matching names are overwritten. Use a fresh output directory per run.
- Source GeoTIFFs with exotic profiles or unusual masks may require dataset-specific handling.

