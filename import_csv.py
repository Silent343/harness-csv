import argparse
import csv
import json
from pathlib import Path


COLUMNS = ["nombre", "ciudad"]


def import_csv(path):
    try:
        with path.open(encoding="utf-8-sig", newline="") as source:
            rows = csv.reader(source, strict=True)
            if next(rows, None) != COLUMNS:
                return {"error": "encabezado_invalido"}

            records = []
            for row in rows:
                if len(row) != len(COLUMNS):
                    return {"error": "columnas_invalidas"}
                records.append(dict(zip(COLUMNS, row)))
    except csv.Error:
        return {"error": "csv_invalido"}
    except UnicodeDecodeError:
        return {"error": "codificacion_invalida"}

    return {"registros": records}


def import_by_line(path):
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    records = [dict(zip(COLUMNS, line.split(","))) for line in lines[1:]]
    return {"registros": records}


def main():
    parser = argparse.ArgumentParser(description="Importa un CSV de nombres y ciudades.")
    parser.add_argument("csv_path", type=Path)
    parser.add_argument("--lines", action="store_true", help="Separa por líneas y comas")
    args = parser.parse_args()

    read = import_by_line if args.lines else import_csv
    print(json.dumps(read(args.csv_path)))


if __name__ == "__main__":
    main()
