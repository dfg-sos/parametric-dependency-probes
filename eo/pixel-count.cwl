#!/usr/bin/env cwl-runner
cwlVersion: v1.2
class: CommandLineTool
label: "eo:PixelCount"
doc: "Width times height of a raster, per band (not multiplied by the band count). Reads only the header."
hints:
  DockerRequirement:
    dockerPull: ghcr.io/osgeo/gdal@sha256:885caba325a405ab08793feba1510170ef19d9758c41849f8554ac97e7221dd3  # ubuntu-small-3.12.2
requirements:
  InitialWorkDirRequirement:
    listing:
      - entryname: probe.py
        entry: |
          import json
          import sys

          from osgeo import gdal

          gdal.UseExceptions()
          dataset = gdal.OpenEx(sys.argv[1], gdal.OF_RASTER)
          value = dataset.RasterXSize * dataset.RasterYSize
          with open("cwl.output.json", "w") as out:
              json.dump({"value": int(value)}, out)
  ToolTimeLimit:
    timelimit: 600
baseCommand: [python3, probe.py]
inputs:
  file:
    type: File
    inputBinding: {position: 1}
outputs:
  value: long
