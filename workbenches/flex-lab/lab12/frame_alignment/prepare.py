"""Switch the A1 expansion cover together with the thermocycler fixture."""
from pathlib import Path


def prepare(stage):
    path = Path(stage) / "assembly/assembly.js"
    s = path.read_text()
    marker = "    frontHalf:lookup('FRONT_DOOR_CLEAR_PC_LOWER'),"
    rule = "      if(p.topWindow && originalPanels.topWindow)"
    if s.count(marker) != 1 or s.count(rule) != 1:
        raise ValueError("Unable to locate the deck fixture visibility update")
    # refresh restores originalPanels to their original state, then applies
    # installed fixtures. Removal, replacement and saved layouts use this path.
    s = s.replace(marker, marker + "\n    a1Expansion:lookup('R124_A1_EXPANSION_COVER'),")
    s = s.replace(rule, """      if(r.assetId==='R03/modules/flex_thermocycler_module_v2' && originalPanels.a1Expansion)
        originalPanels.a1Expansion.visible=false;
""" + rule)
    path.write_text(s)
