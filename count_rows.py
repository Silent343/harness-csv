import argparse
import csv
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description="Cuenta las filas de datos de un CSV.")
    parser.add_argument("csv_path", type=Path)
    args = parser.parse_args()

    with args.csv_path.open(encoding="utf-8-sig", newline="") as csv_file:
        rows = csv.reader(csv_file)
        next(rows, None)
        print(sum(1 for _ in rows))


if __name__ == "__main__":
    main()
