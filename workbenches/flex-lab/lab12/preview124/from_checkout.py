"""Rebuild the R12.4 workbench from a clean source checkout."""
import argparse
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

LAB = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(LAB))
from lab12.pages.build import build as build_baseline


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    with TemporaryDirectory(prefix="flex-r123-") as scratch:
        baseline = build_baseline(Path(scratch))
        subprocess.run([
            sys.executable, Path(__file__).with_name("build.py"),
            "--base", baseline, "--out", args.out.resolve(),
        ], check=True)


if __name__ == "__main__":
    main()
