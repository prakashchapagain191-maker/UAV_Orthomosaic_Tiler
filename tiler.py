"""Memory-efficient, georeferenced UAV orthomosaic tiling."""
from pathlib import Path
import csv
import math
import numpy as np
import rasterio
from PIL import Image
from rasterio.windows import Window
from rasterio.windows import transform as window_transform


def positions(length, size, stride):
    """Regular grid starts; final tile may extend beyond the image."""
    return list(range(0, length, stride))


def tile_raster(source, destination, tile_width=640, tile_height=640,
                overlap=0, skip_empty=False, progress=None, output_format="GeoTIFF"):
    source, destination = Path(source), Path(destination)
    if not source.is_file():
        raise FileNotFoundError(f'Input not found: {source}')
    if tile_width < 1 or tile_height < 1 or not 0 <= overlap < 100:
        raise ValueError('Tile dimensions must be positive and overlap must be 0–99%.')
    fmt = output_format.strip().upper()
    if fmt not in ('GEOTIFF', 'PNG', 'JPEG'):
        raise ValueError('Output format must be GeoTIFF, PNG, or JPEG.')
    stride_x = max(1, round(tile_width * (1 - overlap / 100)))
    stride_y = max(1, round(tile_height * (1 - overlap / 100)))
    destination.mkdir(parents=True, exist_ok=True)
    with rasterio.open(source) as src:
        if fmt != 'GEOTIFF':
            if src.dtypes[0] != 'uint8' or any(dt != 'uint8' for dt in src.dtypes):
                raise ValueError('PNG/JPEG output requires 8-bit imagery. Select GeoTIFF for 16-bit or floating-point data.')
            if fmt == 'PNG' and src.count not in (1, 3, 4):
                raise ValueError('PNG output requires 1, 3, or 4 bands. Use GeoTIFF for multispectral images.')
            if fmt == 'JPEG' and src.count not in (1, 3):
                raise ValueError('JPEG output requires 1 or 3 bands. Use GeoTIFF for multispectral images.')
        xs = positions(src.width, tile_width, stride_x)
        ys = positions(src.height, tile_height, stride_y)
        total = len(xs) * len(ys)
        count = 0
        rows = []
        for row_idx, y in enumerate(ys):
            for col_idx, x in enumerate(xs):
                valid_w = min(tile_width, src.width - x)
                valid_h = min(tile_height, src.height - y)
                win = Window(x, y, valid_w, valid_h)
                data = src.read(window=win)
                masks = src.read_masks(window=win)
                valid = np.any(masks > 0, axis=0)
                if skip_empty and not valid.any():
                    count += 1
                    if progress: progress(count, total)
                    continue
                padded = np.zeros((src.count, tile_height, tile_width), dtype=data.dtype)
                padded[:, :valid_h, :valid_w] = data
                mask = np.zeros((tile_height, tile_width), dtype='uint8')
                mask[:valid_h, :valid_w] = np.where(valid, 255, 0).astype('uint8')
                extension = {'GEOTIFF': '.tif', 'PNG': '.png', 'JPEG': '.jpg'}[fmt]
                name = f'{source.stem}_r{row_idx:04d}_c{col_idx:04d}{extension}'
                target = destination / name
                if fmt == 'GEOTIFF':
                    profile = src.profile.copy()
                    profile.update(driver='GTiff', width=tile_width, height=tile_height,
                                   transform=window_transform(win, src.transform),
                                   compress='deflate', tiled=True,
                                   blockxsize=256, blockysize=256)
                    profile.pop('photometric', None)
                    with rasterio.open(target, 'w', **profile) as dst:
                        dst.write(padded)
                        dst.write_mask(mask)
                else:
                    # Convert Rasterio (bands, rows, cols) to Pillow layout.
                    pixels = padded[0] if src.count == 1 else np.moveaxis(padded, 0, -1)
                    image = Image.fromarray(pixels)
                    if fmt == 'PNG':
                        image.save(target, format='PNG')
                    else:
                        image.save(target, format='JPEG', quality=95)
                rows.append(dict(filename=name, row=row_idx, col=col_idx,
                                 x=x, y=y, valid_width=valid_w, valid_height=valid_h,
                                 pad_right=tile_width-valid_w, pad_bottom=tile_height-valid_h))
                count += 1
                if progress: progress(count, total)
        with (destination / 'tiles_manifest.csv').open('w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=['filename','row','col','x','y','valid_width','valid_height','pad_right','pad_bottom'])
            writer.writeheader()
            writer.writerows(rows)
    return len(rows), total
