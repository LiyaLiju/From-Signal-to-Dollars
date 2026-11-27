"""Export a reproducible, date-then-company sorted panel."""

import argparse
import gzip
import io
import tempfile
from pathlib import Path

from .panel import SPLITS, load_panel


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=Path("data"), help="directory of the ten course CSVs")
    parser.add_argument("--split", choices=SPLITS, default="development", help="split by subsequent holding month")
    parser.add_argument("--through", metavar="YYYY-MM-DD", help="inclusive decision-date cutoff")
    parser.add_argument("--output", type=Path, help="destination .csv.gz (default outputs/features/<split>.csv.gz)")
    args = parser.parse_args()
    output = args.output or Path("outputs/features") / f"{args.split}.csv.gz"
    if not output.name.endswith(".csv.gz"):
        parser.error("--output must end in .csv.gz")
    panel = load_panel(args.data, split=args.split, through=args.through)
    if panel.empty:
        parser.error("the split and cutoff contain no decision dates")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=output.parent, delete=False) as temp:
        temp_path = Path(temp.name)
    try:
        with temp_path.open("wb") as raw:
            with gzip.GzipFile(filename="", mode="wb", fileobj=raw, compresslevel=3, mtime=0) as compressed:
                with io.TextIOWrapper(compressed, encoding="utf-8", newline="") as stream:
                    panel.to_csv(stream, index=False, date_format="%Y-%m-%d", lineterminator="\n")
        temp_path.replace(output)
    finally:
        temp_path.unlink(missing_ok=True)
    print(f"{output}: {len(panel):,} rows, {panel['date'].nunique()} decision months, "
          f"{int(panel['eligible'].sum()):,} eligible company-months")


if __name__ == "__main__":
    main()
