import argparse
import json
from pathlib import Path
import sys

from harness_runner import TargetFailure, run_target


PROJECT_DIR = Path(__file__).resolve().parent
CASES_DIR = PROJECT_DIR / "cases"


def evaluate_case(name, expected, command):
    case = {"caso": name}
    if not isinstance(expected, dict) or set(expected) not in ({"registros"}, {"error"}):
        return {
            **case,
            "estado": "error",
            "detalle": "El resultado esperado debe contener registros o un código de error.",
        }

    fixture = CASES_DIR / f"{name}.csv"
    try:
        result = run_target(command, fixture.name, fixture.read_bytes())
    except OSError as error:
        return {**case, "estado": "error", "detalle": str(error)}
    except TargetFailure as error:
        return {**case, "estado": "fallo", "detalle": str(error)}

    if result.returncode != 0:
        return {
            **case,
            "estado": "fallo",
            "detalle": f"El importador terminó con código {result.returncode}.",
            "stderr": result.stderr.strip(),
        }

    try:
        actual = json.loads(result.stdout)
        if not isinstance(actual, dict):
            raise ValueError("Se esperaba un objeto JSON")
        json.dumps(actual, allow_nan=False)
    except (ValueError, RecursionError):
        return {
            **case,
            "estado": "fallo",
            "detalle": "La salida del importador debe ser un objeto JSON.",
            "esperado": expected,
            "recibido": result.stdout.strip(),
        }

    if actual != expected:
        detail = "La respuesta difiere de la esperada."
        expected_records = expected.get("registros")
        actual_records = actual.get("registros")
        if isinstance(expected_records, list) and isinstance(actual_records, list):
            if len(expected_records) != len(actual_records):
                detail = (f"Registros esperados {len(expected_records)}. "
                          f"Registros recibidos {len(actual_records)}.")
        return {
            **case,
            "estado": "fallo",
            "detalle": detail,
            "esperado": expected,
            "recibido": actual,
        }

    return {**case, "estado": "ok"}


def print_report(results, output_format):
    counts = {"ok": 0, "fallo": 0, "error": 0}
    for case in results:
        counts[case["estado"]] += 1

    if output_format == "json":
        print(json.dumps({"resumen": counts, "casos": results}, indent=2))
    else:
        for case in results:
            detail = f" | {case['detalle']}" if "detalle" in case else ""
            print(f"{case['estado'].upper()} | {case['caso']}{detail}")
            for key in ("esperado", "recibido", "stderr"):
                if key in case and (key != "stderr" or case[key]):
                    value = json.dumps(case[key], ensure_ascii=False)
                    print(f"  {key.capitalize()} | {value}")
        print(
            f"\nResumen | {counts['ok']}/{len(results)} OK | "
            f"Fallos {counts['fallo']} | Errores {counts['error']}"
        )

    if counts["error"]:
        return 2
    return int(counts["fallo"] > 0)


def main(argv):
    parser = argparse.ArgumentParser(
        prog="harness.py suite",
        description="Comprueba los registros y rechazos de un importador CSV.",
    )
    parser.add_argument("--case", help="Ejecuta solo el caso con este nombre")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    target = parser.add_mutually_exclusive_group()
    target.add_argument("--demo", action="store_true", help="Usa el importador por líneas")
    target.add_argument(
        "--command",
        nargs=argparse.REMAINDER,
        help="Comando propio. Debe ir al final y recibir la ruta del CSV.",
    )
    args = parser.parse_args(argv)
    if args.command == []:
        parser.error("--command requiere un ejecutable")

    try:
        cases = json.loads((CASES_DIR / "expected.json").read_text(encoding="utf-8"))
        if not isinstance(cases, dict) or not cases:
            raise ValueError("expected.json debe contener al menos un caso.")
    except (OSError, ValueError) as error:
        print(f"ERROR | No se pudieron cargar los casos. {error}", file=sys.stderr)
        return 2

    if args.case is not None and args.case not in cases:
        parser.error(f"Caso desconocido {args.case!r}. Puedes usar {', '.join(cases)}.")
    names = list(cases) if args.case is None else [args.case]

    command = args.command or [sys.executable, str(PROJECT_DIR / "import_csv.py")]
    if args.demo:
        command.append("--lines")

    results = [evaluate_case(name, cases[name], command) for name in names]
    return print_report(results, args.format)
