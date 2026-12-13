import argparse
import csv
import json
from pathlib import Path


def import_orders(path, version):
    with path.open(encoding="utf-8-sig", newline="") as source:
        records = list(csv.DictReader(source, strict=True))

    if version == "candidata":
        # La clave numérica de la caché mezcla códigos que el proveedor distingue.
        cached_codes = {}
        for record in records:
            code = record["codigo_producto"]
            if code.isdecimal():
                cache_key = code.lstrip("0") or "0"
                record["codigo_producto"] = cached_codes.setdefault(cache_key, code)

    return {"registros": records}


def main():
    parser = argparse.ArgumentParser(description="Importador de pedidos para la demo diferencial.")
    parser.add_argument("version", choices=("base", "candidata"))
    parser.add_argument("csv_path", type=Path)
    args = parser.parse_args()
    print(json.dumps(import_orders(args.csv_path, args.version)))


if __name__ == "__main__":
    main()
