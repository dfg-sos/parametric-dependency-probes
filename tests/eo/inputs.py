"""Inputs of the eo/ probes and the values they must return (see tests/cases.py)."""

from __future__ import annotations

import json
import struct
from pathlib import Path
from typing import Any

import fiona
import numpy as np
import rasterio
import rasterio.shutil
from rasterio.transform import from_origin
from rasterio.windows import Window

from tests.cases import FAILS, case

# --- Rasters ---

GEOREFERENCE = {"crs": "EPSG:4326", "transform": from_origin(10, 50, 1e-3, 1e-3)}


def write_tif(path: Path, bands: list[np.ndarray], nodata: float | None = None, **options: Any) -> Path:
    height, width = bands[0].shape
    profile = dict(width=width, height=height, count=len(bands), dtype=bands[0].dtype, nodata=nodata)
    with rasterio.open(path, "w", driver="GTiff", **GEOREFERENCE, **profile, **options) as dataset:
        for i, band in enumerate(bands, start=1):
            dataset.write(band, i)
    return path


@case(pixel_count=35, band_count=1, valid_pixel_count=29)
def nodata_255(directory: Path) -> Path:
    """7 x 5, nodata 255 on 6 pixels. 0 is a valid value when the band has a nodata value."""
    band = np.ones((5, 7), np.uint8)
    band[0, :4] = 0
    band[1, 1:4] = 255
    band[4, 4:7] = 255
    return write_tif(directory / "nodata-255.tif", [band], nodata=255)


@case(pixel_count=12, band_count=3, valid_pixel_count=5)
def without_nodata(directory: Path) -> Path:
    """4 x 3, 3 bands, no nodata value: 0 is invalid. Band 1 has 5 pixels that are not 0, bands 2 and 3 none
    that are 0, so a probe that reads another band than band 1 gets 12."""
    band1 = np.zeros((3, 4), np.uint8)
    band1[0, 0] = band1[0, 3] = band1[1, 1] = band1[2, 2] = band1[2, 3] = 7
    band2, band3 = np.full((3, 4), 1, np.uint8), np.full((3, 4), 2, np.uint8)
    return write_tif(directory / "without-nodata.tif", [band1, band2, band3])


@case(pixel_count=8, band_count=1, valid_pixel_count=5)
def nodata_zero(directory: Path) -> Path:
    """4 x 2 int16, nodata 0 on 3 pixels; negative values are valid."""
    band = np.array([[0, -1, 5, 0], [-300, 0, 2, 1]], np.int16)
    return write_tif(directory / "nodata-zero.tif", [band], nodata=0)


@case(pixel_count=6, band_count=1, valid_pixel_count=4)
def nodata_nan(directory: Path) -> Path:
    """3 x 2 float32, nodata NaN on 2 pixels; 0.0 is valid."""
    band = np.array([[0.0, np.nan, 1.5], [np.nan, -2.0, 3.0]], np.float32)
    return write_tif(directory / "nodata-nan.tif", [band], nodata=float("nan"))


@case(pixel_count=4096 * 4100, band_count=1, valid_pixel_count=5)
def larger_than_a_window(directory: Path) -> Path:
    """4096 x 4100 = 16,793,600 pixels, more than valid-pixel-count reads at once (about 2**24 = 16,777,216).
    nodata 0 everywhere except 3 pixels in the first row and 2 in the last. Tiled and sparse: blocks that are
    never written are not stored and read as nodata, so the file stays small."""
    path = directory / "larger-than-a-window.tif"
    profile = dict(width=4096, height=4100, count=1, dtype="uint8", nodata=0)
    tiling = dict(tiled=True, blockxsize=256, blockysize=256, compress="deflate", sparse_ok=True)
    with rasterio.open(path, "w", driver="GTiff", **GEOREFERENCE, **profile, **tiling) as dataset:
        dataset.write(np.full((1, 3), 7, np.uint8), 1, window=Window(0, 0, 3, 1))
        dataset.write(np.full((1, 2), 7, np.uint8), 1, window=Window(0, 4099, 2, 1))
    return path


@case(pixel_count=600 * 400, band_count=2, valid_pixel_count=FAILS)
def header_only(directory: Path) -> Path:
    """A 600 x 400 GeoTIFF with 2 bands, cut off where its pixels start. The header is complete, so probes
    that read only the header still give their values; a probe that reads pixels must fail. A COG stores
    its header before the pixels."""
    tif = write_tif(directory / "full.tif", [np.ones((400, 600), np.uint8)] * 2)
    path = directory / "header-only.tif"
    rasterio.shutil.copy(tif, path, driver="COG", overviews="NONE")
    tif.unlink()
    data = path.read_bytes()
    path.write_bytes(data[: min(tile_offsets(data))])
    return path


def tile_offsets(tiff: bytes) -> list[int]:
    """TileOffsets (tag 324) of the first image of a little-endian classic TIFF."""
    assert tiff[:4] == b"II*\x00"
    (ifd,) = struct.unpack_from("<I", tiff, 4)
    (entries,) = struct.unpack_from("<H", tiff, ifd)
    for i in range(entries):
        tag, kind, count, value = struct.unpack_from("<HHII", tiff, ifd + 2 + 12 * i)
        if tag == 324:
            assert kind == 4  # LONG
            return [value] if count == 1 else list(struct.unpack_from(f"<{count}I", tiff, value))
    raise AssertionError("no TileOffsets")


# --- Vectors ---

Geometry = dict[str, Any] | None


def point(x: float, y: float) -> Geometry:
    return {"type": "Point", "coordinates": (x, y)}


def line(*xy: tuple[float, ...]) -> Geometry:
    return {"type": "LineString", "coordinates": xy}


def polygon(*rings: list[tuple[float, ...]]) -> Geometry:
    return {"type": "Polygon", "coordinates": rings}


def square(x: float, y: float) -> list[tuple[float, float]]:
    """A closed ring of 5 vertices (the first repeated at the end)."""
    return [(x, y), (x + 1, y), (x + 1, y + 1), (x, y + 1), (x, y)]


def write_geojson(path: Path, geometries: list[Geometry]) -> Path:
    features = [{"type": "Feature", "properties": {"id": i}, "geometry": g} for i, g in enumerate(geometries)]
    path.write_text(json.dumps({"type": "FeatureCollection", "features": features}))
    return path


def write_layers(path: Path, driver: str, layers: dict[str, tuple[str, list[Geometry]]]) -> Path:
    """One layer per entry: (geometry type, one feature per geometry)."""
    for name, (geometry_type, geometries) in layers.items():
        schema = {"geometry": geometry_type, "properties": {"id": "int"}}
        with fiona.open(path, "w", driver=driver, layer=name, schema=schema, crs="EPSG:4326") as layer:
            for i, geometry in enumerate(geometries):
                layer.write(fiona.Feature.from_dict({"geometry": geometry, "properties": {"id": i}}))
    return path


@case(feature_count=5, vertex_count=22)
def shapes_geojson(directory: Path) -> Path:
    """5 features: a point (1 vertex), a line (4), a polygon with a hole (5 + 4), a multipolygon of two
    triangles (4 + 4), a feature without geometry (0): 22 vertices."""
    triangle = [(0, 0), (1, 0), (0, 1), (0, 0)]
    return write_geojson(
        directory / "shapes.geojson",
        [
            point(10, 50),
            line((10, 50), (11, 50), (11, 51), (12, 51)),
            polygon(square(0, 0), [(0.2, 0.2), (0.4, 0.2), (0.2, 0.4), (0.2, 0.2)]),
            {"type": "MultiPolygon", "coordinates": [[triangle], [[(x + 5, y + 5) for x, y in triangle]]]},
            None,
        ],
    )


@case(feature_count=0, vertex_count=0)
def empty_geojson(directory: Path) -> Path:
    return write_geojson(directory / "empty.geojson", [])


@case(feature_count=2, vertex_count=10)
def shapefile(directory: Path) -> Path:
    """2 squares (5 vertices each), with .shx, .dbf, .prj and .cpg; the probe gets only the .shp."""
    squares = [polygon(square(0, 0)), polygon(square(2, 2))]
    path = write_layers(directory / "parcels.shp", "ESRI Shapefile", {"parcels": ("Polygon", squares)})
    assert {p.suffix for p in directory.glob("parcels.*")} == {".shp", ".shx", ".dbf", ".prj", ".cpg"}
    return path


@case(feature_count=3, vertex_count=9)
def shapefile_without_dbf(directory: Path) -> Path:
    """3 lines of 2, 3 and 4 vertices; only .shp and .shx, the optional secondary files are missing."""
    lines = [line((0, 0), (1, 1)), line((0, 0), (1, 1), (2, 0)), line((0, 0), (1, 1), (2, 0), (3, 1))]
    path = write_layers(directory / "lines.shp", "ESRI Shapefile", {"lines": ("LineString", lines)})
    for suffix in (".dbf", ".prj", ".cpg"):
        path.with_suffix(suffix).unlink()
    return path


@case(feature_count=5, vertex_count=11)
def geopackage_layers(directory: Path) -> Path:
    """4 layers: 3 points (3 vertices), a line of 3 vertices, a 3D square (5), an empty layer: 5 features,
    11 vertices."""
    return write_layers(
        directory / "layers.gpkg",
        "GPKG",
        {
            "points": ("Point", [point(0, 0), point(1, 1), point(2, 2)]),
            "lines": ("LineString", [line((0, 0), (1, 1), (2, 0))]),
            "squares_3d": ("3D Polygon", [polygon([(x, y, 100.0) for x, y in square(0, 0)])]),
            "empty": ("Polygon", []),
        },
    )
