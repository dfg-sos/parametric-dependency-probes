#!/usr/bin/env cwl-runner
cwlVersion: v1.2
class: CommandLineTool
label: "eo:ValidPixelCount"
doc: "Number of pixels of band 1 that are not the band's nodata value, or not 0 if the band has no nodata value. Reads every pixel of band 1."
hints:
  DockerRequirement:
    dockerPull: ghcr.io/osgeo/gdal@sha256:885caba325a405ab08793feba1510170ef19d9758c41849f8554ac97e7221dd3  # ubuntu-small-3.12.2
requirements:
  InitialWorkDirRequirement:
    listing:
      - entryname: probe.py
        entry: |
          import json
          import math
          import sys

          import numpy as np
          from osgeo import gdal

          gdal.UseExceptions()
          dataset = gdal.OpenEx(sys.argv[1], gdal.OF_RASTER)  # keep a reference: the band dies with it
          band = dataset.GetRasterBand(1)
          nodata = band.GetNoDataValue()
          width, height = band.XSize, band.YSize
          block_rows = band.GetBlockSize()[1]
          # windows of whole block rows, about 2**24 pixels each
          rows = block_rows * max(1, 2**24 // max(width, 1) // block_rows)
          value = 0
          for y in range(0, height, rows):
              window = band.ReadAsArray(0, y, width, min(rows, height - y))
              if nodata is None:
                  value += np.count_nonzero(window)
              elif math.isnan(nodata):
                  value += np.count_nonzero(~np.isnan(window))
              else:
                  value += np.count_nonzero(window != nodata)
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
