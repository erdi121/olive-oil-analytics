"""Command line: `python -m olive_analytics build` or `python -m olive_analytics simulate`."""

from __future__ import annotations

import argparse


def main() -> None:
    parser = argparse.ArgumentParser(prog="olive_analytics", description=__doc__)
    parser.add_argument(
        "command",
        choices=["build", "simulate"],
        help="build: source files to dashboard data. simulate: create the source files again.",
    )
    command = parser.parse_args().command

    if command == "simulate":
        from .simulate.raw_files import write_raw_files
        from .simulate.world import simulate

        problems = write_raw_files(simulate())
        print("Source files written to data/raw. Problems planted on purpose:")
        for name, count in problems.items():
            print(f"  {name:<44}{count:>6}")
    else:
        from .pipeline import build

        build()


if __name__ == "__main__":
    main()
