"""Give only the outward-facing Stacker paint the existing exterior room probe."""

from pathlib import Path


def prepare(stage):
    path = Path(stage) / "lighting/local-reflections.js"
    source = path.read_text()
    marker = "    const pane = material.userData.flexViewPane === true;"
    if source.count(marker) != 1:
        raise ValueError("Apply the existing window finish before the Stacker reflection binding")
    source = source.replace(marker, """    if (material.userData.stackerExterior) {
      if (!paneMaterials.has(material)) {
        paneMaterials.set(material, withProbe(material, glassCube, probes.glass, .78, false));
      }
      return paneMaterials.get(material);
    }
""" + marker)
    path.write_text(source)
