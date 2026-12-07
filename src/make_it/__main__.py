"""Command line for local aggregation and the synthetic demo."""

import argparse
import sys
from pathlib import Path

from make_it.aggregate import InputError, aggregate, read_transactions, write_totals
from make_it.demo import demo


class QuietParser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        # The default diagnostic can echo unrecognized options, including paths.
        self.exit(2, "error: invalid arguments; use --help for usage\n")


def aggregate_file(source: Path, destination: Path) -> None:
    try:
        with source.open(encoding="utf-8-sig", newline="") as stream:
            result = aggregate(read_transactions(stream))
    except OSError:
        raise InputError("could not read input CSV") from None
    try:
        with destination.open("x", encoding="utf-8", newline="") as stream:
            write_totals(stream, result)
    except FileExistsError:
        raise InputError("output already exists; choose a new output file") from None
    except OSError:
        raise InputError("could not write output CSV") from None


def main() -> int:
    parser = QuietParser(prog="make_it", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("demo", help="run the bounded, synthetic-only classifier")
    aggregate_parser = commands.add_parser(
        "aggregate", help="write signed totals by ID and category"
    )
    aggregate_parser.add_argument("--input", type=Path, required=True)
    aggregate_parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    if args.command == "demo":
        result = demo()
        print(
            f"Synthetic only: train IDs={result.train_count}, holdout IDs={result.holdout_count}, "
            f"holdout macro-F1={result.score:.6f}"
        )
    else:
        try:
            aggregate_file(args.input, args.output)
        except InputError as error:
            print(f"error: {error}", file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
