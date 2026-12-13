import argparse
import json
from pathlib import Path
import sys
from tempfile import mkdtemp

from compare_report import save_report
from csv_reduce import ReductionInterrupted, reduce_csv, split_records
from harness_runner import TargetFailure, read_json_object, run_target


DEFAULT_TRIALS = 120
PROJECT_DIR = Path(__file__).resolve().parent


class ComparisonError(Exception):
    """No se pudieron comparar los resultados de los importadores."""


def index_records(response, key):
    if set(response) == {"error"} and isinstance(response["error"], str) and response["error"]:
        return response["error"]
    if set(response) != {"registros"} or not isinstance(response["registros"], list):
        raise ValueError('Se esperaba un objeto con "registros" o un código de "error".')

    records = {}
    for index, record in enumerate(response["registros"], start=1):
        identifier = record.get(key) if isinstance(record, dict) else None
        if not isinstance(identifier, str) or not identifier:
            raise ValueError(f"El registro {index} requiere un valor de texto en {key!r}.")
        if identifier in records:
            raise ValueError(f"Clave duplicada {identifier!r} en {key!r}.")
        records[identifier] = record
    return records


def import_records(label, command, key, filename, content):
    try:
        result = run_target(command, filename, content)
        if result.returncode != 0:
            details = result.stderr.strip()[:400]
            raise ValueError(f"Terminó con código {result.returncode}. {details}".strip())
        return index_records(read_json_object(result.stdout), key)
    except (OSError, TargetFailure, ValueError, RecursionError) as error:
        raise ComparisonError(f"Importador {label}. {error}") from error


def json_value(value):
    return json.dumps(value, sort_keys=True)


def compare_records(base, candidate):
    differences = {"agregados": [], "eliminados": [], "modificados": [], "rechazo": None}
    if isinstance(base, str) or isinstance(candidate, str):
        if base != candidate:
            differences["rechazo"] = {
                "base": base if isinstance(base, str) else None,
                "candidata": candidate if isinstance(candidate, str) else None,
            }
        return differences

    differences["agregados"] = [
        {"id": identifier, "registro": candidate[identifier]}
        for identifier in sorted(candidate.keys() - base.keys())
    ]
    differences["eliminados"] = [
        {"id": identifier, "registro": base[identifier]}
        for identifier in sorted(base.keys() - candidate.keys())
    ]
    for identifier in sorted(base.keys() & candidate.keys()):
        old_record = base[identifier]
        new_record = candidate[identifier]
        fields = []
        for field in sorted(old_record.keys() | new_record.keys()):
            old_value = {"valor": old_record[field]} if field in old_record else {}
            new_value = {"valor": new_record[field]} if field in new_record else {}
            if json_value(old_value) != json_value(new_value):
                fields.append({"campo": field, "base": old_value, "candidata": new_value})
        if fields:
            differences["modificados"].append({"id": identifier, "campos": fields})
    return differences


def compare_csv(filename, content, key, commands, max_trials):
    def evaluate(data):
        base = import_records("base", commands[0], key, filename, data)
        candidate = import_records("candidato", commands[1], key, filename, data)
        return base, candidate, compare_records(base, candidate)

    base, candidate, differences = evaluate(content)
    changed = any(differences.values())
    report = {
        "archivo": filename,
        "clave": key,
        "hay_cambios": changed,
        "registros": {
            "base": len(base) if isinstance(base, dict) else None,
            "candidata": len(candidate) if isinstance(candidate, dict) else None,
        },
        "diferencias": differences,
    }
    reduction = None
    if changed:
        signature = json_value(differences)

        def reproduces(data):
            try:
                _, _, reduced_differences = evaluate(data)
            except ComparisonError as error:
                raise ReductionInterrupted(str(error)) from error
            return json_value(reduced_differences) == signature

        reduction = reduce_csv(content, reproduces, max_trials)
    return report, reduction


def load_config(path):
    config = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(config, dict) or not isinstance(config.get("key"), str) or not config["key"]:
        raise ValueError('La configuración requiere "key" con el nombre de la columna identificadora.')

    commands = []
    for label in ("base", "candidate"):
        command = config.get(label)
        if not isinstance(command, list) or not command or not command[0] or not all(
            isinstance(argument, str) for argument in command
        ):
            raise ValueError(f"{label!r} debe ser una lista con el ejecutable y sus argumentos.")
        commands.append(command)
    return config["key"], commands


def demo_csv():
    codes = {137: "123", 781: "00123"}
    rows = ["pedido_id,codigo_producto\n"]
    for number in range(1, 1001):
        code = codes.get(number, f"SKU-{number:04d}")
        rows.append(f"P{number:04d},{code}\n")
    return "".join(rows).encode("utf-8")


def verify_demo(report, reduction, commands, filename, key):
    expected_change = [{"id": "P0781", "campos": [
        {"campo": "codigo_producto", "base": {"valor": "00123"}, "candidata": {"valor": "123"}},
    ]}]
    if (
        report["registros"] != {"base": 1000, "candidata": 1000}
        or report["diferencias"] != {
            "agregados": [], "eliminados": [], "modificados": expected_change, "rechazo": None,
        }
        or reduction is None or reduction.content is None or not reduction.verified
        or reduction.original_count != 1000 or reduction.remaining_count != 2
    ):
        raise ComparisonError("La demo debe detectar el cambio en P0781 y reducirlo a dos registros.")

    header, records = split_records(reduction.content)
    base = import_records("base", commands[0], key, filename, reduction.content)
    candidate = import_records("candidato", commands[1], key, filename, reduction.content)
    if compare_records(base, candidate) != report["diferencias"]:
        raise ComparisonError("El CSV reducido debe reproducir la diferencia original.")
    for sample in (header, *(header + record for record in records)):
        base = import_records("base", commands[0], key, filename, sample)
        candidate = import_records("candidato", commands[1], key, filename, sample)
        if any(compare_records(base, candidate).values()):
            raise ComparisonError("La demo reprodujo un cambio con menos de dos registros.")


def main(argv):
    parser = argparse.ArgumentParser(prog="harness.py")
    modes = parser.add_subparsers(dest="mode", required=True)
    comparison = modes.add_parser("compare", help="Compara dos importadores con el mismo CSV")
    comparison.add_argument("csv", type=Path)
    comparison.add_argument("--config", required=True, type=Path)
    comparison.add_argument("--max-trials", type=int, default=DEFAULT_TRIALS)
    demo = modes.add_parser("demo", help="Reproduce y reduce una regresión de ejemplo")
    for mode in (comparison, demo):
        mode.add_argument("--output-dir", type=Path, help="Carpeta nueva para el informe")
    args = parser.parse_args(argv)

    try:
        if args.mode == "demo":
            filename, key = "pedidos.csv", "pedido_id"
            command = [sys.executable, str(PROJECT_DIR / "order_importer.py")]
            commands = [command + [version] for version in ("base", "candidata")]
            content = demo_csv()
            report, reduction = compare_csv(filename, content, key, commands, DEFAULT_TRIALS)
            verify_demo(report, reduction, commands, filename, key)
        else:
            if args.max_trials < 0:
                comparison.error("--max-trials debe ser cero o mayor.")
            filename = args.csv.name
            key, commands = load_config(args.config)
            content = args.csv.read_bytes()
            report, reduction = compare_csv(filename, content, key, commands, args.max_trials)

        if args.output_dir is None:
            output_dir = Path(mkdtemp(prefix="harness-report-", dir=Path.cwd()))
        else:
            output_dir = args.output_dir.resolve()
            output_dir.mkdir(parents=True)
        save_report(output_dir, report, reduction, content if args.mode == "demo" else None)
    except (OSError, ValueError, ComparisonError) as error:
        print(f"ERROR | {error}", file=sys.stderr)
        return 2

    counts = report["registros"]
    status = "CAMBIO" if report["hay_cambios"] else "OK"
    print(f"{status} | {filename}")
    differences = report["diferencias"]
    if counts["base"] is not None and counts["candidata"] is not None:
        print(f"Registros | Base {counts['base']} | Candidata {counts['candidata']}")
        print(f"Diferencias | Agregados {len(differences['agregados'])} | "
              f"Eliminados {len(differences['eliminados'])} | Modificados {len(differences['modificados'])}")
    elif differences["rechazo"]:
        print(f"Rechazo | Base {differences['rechazo']['base'] or 'aceptado'} | "
              f"Candidata {differences['rechazo']['candidata'] or 'aceptado'}")
    else:
        print("Rechazo | Ambas versiones devolvieron el mismo código.")
    for change in differences["modificados"][:3]:
        for field in change["campos"][:3]:
            old = repr(field["base"]["valor"]) if field["base"] else "ausente"
            new = repr(field["candidata"]["valor"]) if field["candidata"] else "ausente"
            print(f"  {change['id']} | {field['campo']} | {old} -> {new}")
    if reduction is not None and reduction.content is not None:
        print(f"CSV reproducible | {reduction.original_count} -> {reduction.remaining_count} registros")
    if reduction is not None and reduction.detail:
        print(f"Reducción incompleta | {reduction.detail}")
    print(f"Informe | {output_dir / 'informe.md'}")
    if args.mode == "demo":
        print("OK | La regresión es intencional. Se verificaron los subconjuntos de cero y un registro.")
        return 0
    return int(report["hay_cambios"])
