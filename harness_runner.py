import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory


TIMEOUT_SECONDS = 5


class TargetFailure(Exception):
    """El programa evaluado incumplió una condición de ejecución."""


def read_json_object(stdout):
    value = json.loads(stdout)
    if not isinstance(value, dict):
        raise ValueError("Se esperaba un objeto JSON")
    json.dumps(value, allow_nan=False)
    return value


def run_target(command, filename, content):
    with TemporaryDirectory(prefix="harness-csv-") as directory:
        csv_path = Path(directory) / filename
        csv_path.write_bytes(content)

        try:
            result = subprocess.run(
                [*command, str(csv_path)],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=TIMEOUT_SECONDS,
                check=False,
            )
        except subprocess.TimeoutExpired as error:
            raise TargetFailure(
                f"El programa excedió {TIMEOUT_SECONDS} segundos."
            ) from error

        if not csv_path.is_file() or csv_path.read_bytes() != content:
            raise TargetFailure("El programa modificó o eliminó el CSV.")

    return result
