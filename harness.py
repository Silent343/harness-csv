import argparse
from pathlib import Path
import sys

from harness_runner import TargetFailure, run_target


CSV_CONTENT = b"nombre,ciudad\nAna,Lima\nLuis,Cusco\nSol,Piura\n"


def run_case(command, expected_rows):
    try:
        result = run_target(command, "personas.csv", CSV_CONTENT)
    except TargetFailure as error:
        print(f"FALLO | {error}")
        return 1

    if result.returncode != 0:
        print(f"FALLO | El programa terminó con código {result.returncode}.")
        if result.stderr.strip():
            print(result.stderr.strip(), file=sys.stderr)
        return 1

    actual = result.stdout.strip()
    if actual != str(expected_rows):
        print(f"FALLO | Se esperaba {expected_rows} y se recibió {actual!r}.")
        return 1

    print(f"OK | {actual} filas de datos. El CSV quedó intacto.")
    return 0


def main():
    if sys.argv[1:2] == ["suite"]:
        from csv_suite import main as suite_main

        return suite_main(sys.argv[2:])

    if sys.argv[1:2] in (["compare"], ["demo"]):
        from csv_compare import main as compare_main

        return compare_main(sys.argv[1:])

    parser = argparse.ArgumentParser(
        description="Verifica el conteo de filas y la integridad de un CSV.",
        epilog="También puedes usar harness.py suite, harness.py compare o harness.py demo.",
    )
    parser.add_argument("--expected", type=int, default=3, help="Conteo esperado")
    parser.add_argument(
        "--command",
        nargs=argparse.REMAINDER,
        help="Comando a evaluar. Debe ir al final y recibir la ruta del CSV.",
    )
    args = parser.parse_args()
    if args.command == []:
        parser.error("--command requiere un ejecutable")

    command = args.command or [
        sys.executable,
        str(Path(__file__).with_name("count_rows.py").resolve()),
    ]
    try:
        return run_case(command, args.expected)
    except OSError as error:
        print(f"ERROR | No se pudo ejecutar el caso. {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
