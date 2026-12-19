"""Command-line entry point for running Vanta with ``python -m vanta``."""

import argparse

from vanta import __version__
from vanta.core.editor import launch


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="vanta",
        description="Vanta - A lightweight terminal text editor",
    )
    parser.add_argument(
        "file",
        nargs="?",
        help="File to open or create",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )

    args = parser.parse_args()

    try:
        launch(args.file)
    except KeyboardInterrupt:
        # curses.wrapper restores the terminal before control reaches here.
        return 130
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
