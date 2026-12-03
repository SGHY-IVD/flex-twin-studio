"""Rebuild the registered Temperature pair from the recovered pre-registration inputs."""
from pathlib import Path
import argparse
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "deck_fit"))
from interface import fit
from shaker_glb import read, write


def build(destination):
    destination.mkdir(parents=True, exist_ok=True)
    for lod in (0, 1):
        name = f"Flex_Temperature_GEN2_LOD{lod}.glb"
        model = read(HERE / "Inputs" / name)
        if model[0]["asset"].get("extras", {}).get("deckInterface"):
            raise ValueError(f"Expected a pre-registration source for {name}")
        write(destination / name, *fit(*model))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    build(parser.parse_args().destination)
