# Probes for parametric dependency annotations

A probe is a CWL tool that takes a measure from an input file, e.g. the pixel count of a raster. A runner
uses it to get the value of a complexity variable such as `{symbol: n, measure: eo:PixelCount}` before a job
([resource demand vocabulary](https://dfg-sos.github.io/ontologies/resource-demand)). One directory per
domain; [`eo/`](eo/) implements the measures of the [SOS EO vocabulary](https://dfg-sos.github.io/ontologies/eo-formats),
whose definitions they follow:

| Probe | Measure | Reads | Value |
|---|---|---|---|
| [`pixel-count.cwl`](eo/pixel-count.cwl) | `eo:PixelCount` | header | width × height, per band |
| [`band-count.cwl`](eo/band-count.cwl) | `eo:BandCount` | header | number of bands |
| [`valid-pixel-count.cwl`](eo/valid-pixel-count.cwl) | `eo:ValidPixelCount` | every pixel of band 1 | pixels not nodata (not 0 without a nodata value) |
| [`feature-count.cwl`](eo/feature-count.cwl) | `eo:FeatureCount` | header (Shapefile, GeoPackage), whole file (GeoJSON) | features, all layers |
| [`vertex-count.cwl`](eo/vertex-count.cwl) | `eo:VertexCount` | every feature | vertices as stored, all layers |

## How runners find them
The vocabulary links each measure to its probe in a release of this repo, published on
[GitHub Pages](https://dfg-sos.github.io/parametric-dependency-probes/):
```turtle
eo:PixelCount rd:defaultProbe <https://dfg-sos.github.io/parametric-dependency-probes/v1.0.0/eo/pixel-count.cwl> .
```
A runner (e.g. the [SOS CWL runner](https://github.com/dfg-sos/file-format-aware-cwl-runner)) loads the
probe from that link and runs it on the job's input.

## Probe contract
A `CommandLineTool` with exactly one input, a `File`, and exactly one output, a number (`int`, `long`,
`float` or `double`); the names are free. In addition, every probe here runs in a container image
(`DockerRequirement`), stops after at most 10 minutes (`ToolTimeLimit`), and needs no JavaScript (Node.js).

The `eo/` probes are single files: an embedded Python script in GDAL's `ubuntu-small` image (3.12.2,
pinned by digest).

## Tests
```sh
uv run pytest   # needs Docker
```
cwltool runs every probe in its image, as a runner would, on the cases in
[`tests/<domain>/inputs.py`](tests/eo/inputs.py). A case builds its input file and states what each probe
must return; the values follow from how the input is built, never from running a probe.

## Releasing
Tag `vMAJOR.MINOR.PATCH` on `main` after CI passes and push the tag. CI tests the tag, then publishes the
probes of every release tag on Pages ([`scripts/build-pages.sh`](scripts/build-pages.sh)) at
`https://dfg-sos.github.io/parametric-dependency-probes/<tag>/<domain>/<probe>.cwl`. Never move or delete
a tag, so a link always names the same file. A changed probe is a new release; the vocabulary's links are
updated in its next release.
