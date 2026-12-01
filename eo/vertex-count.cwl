#!/usr/bin/env cwl-runner
cwlVersion: v1.2
class: CommandLineTool
label: "eo:VertexCount"
doc: "Total number of vertices of all geometries of a vector file (all layers), as stored: a closed ring counts its closing vertex, a point counts 1. Reads every feature."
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

          from osgeo import gdal, ogr

          gdal.UseExceptions()
          ogr.UseExceptions()
          dataset = gdal.OpenEx(sys.argv[1], gdal.OF_VECTOR)


          def vertices(geometry):
              if geometry is None:
                  return 0
              parts = geometry.GetGeometryCount()
              if parts:
                  return sum(vertices(geometry.GetGeometryRef(i)) for i in range(parts))
              return geometry.GetPointCount()


          value = 0
          for i in range(dataset.GetLayerCount()):
              for feature in dataset.GetLayer(i):
                  value += sum(vertices(feature.GetGeomFieldRef(g)) for g in range(feature.GetGeomFieldCount()))
          with open("cwl.output.json", "w") as out:
              json.dump({"value": int(value)}, out)
  ToolTimeLimit:
    timelimit: 600
baseCommand: [python3, probe.py]
inputs:
  file:
    type: File
    inputBinding: {position: 1}
    secondaryFiles:  # the other files of a Shapefile, staged next to it when present
      - {pattern: ^.shx, required: false}
      - {pattern: ^.dbf, required: false}
      - {pattern: ^.prj, required: false}
      - {pattern: ^.cpg, required: false}
outputs:
  value: long
