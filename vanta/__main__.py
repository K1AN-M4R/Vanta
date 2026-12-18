
import argparse

from vanta.core.editor import launch


def main():
    parser = argparse.ArgumentParser(
        prog="vanta",
        description="Vanta - A Modern Terminal Text Editor"
    )

    parser.add_argument(
        "file",
        nargs="?",
        help="File to open"
    )

    args = parser.parse_args()
    launch(args.file)


if __name__ == "__main__":
    main()

