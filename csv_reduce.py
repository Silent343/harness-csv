import codecs
import csv
from dataclasses import dataclass
import io


class ReductionInterrupted(Exception):
    """La comprobación de un subconjunto no se pudo completar."""


@dataclass(frozen=True)
class Reduction:
    content: bytes | None
    original_count: int | None
    remaining_count: int | None
    trials: int
    verified: bool
    detail: str = ""


def split_records(content):
    """Conserva el encabezado y los bytes originales de cada registro CSV."""
    prefix = codecs.BOM_UTF8 if content.startswith(codecs.BOM_UTF8) else b""
    text = content[len(prefix):].decode("utf-8")
    lines = io.StringIO(text, newline="").readlines()
    reader = csv.reader(lines, strict=True)
    next(reader, None)
    end = reader.line_num
    header = prefix + "".join(lines[:end]).encode("utf-8")
    records = []
    for _ in reader:
        records.append("".join(lines[end:reader.line_num]).encode("utf-8"))
        end = reader.line_num
    return header, records


def reduce_csv(content, reproduces, max_trials):
    try:
        header, records = split_records(content)
    except (csv.Error, UnicodeError) as error:
        return Reduction(None, None, None, 0, False, f"No se pudieron separar los registros. {error}")

    current = tuple(range(len(records)))
    tested = {current: True}
    trials = 0

    def contents(selection):
        return header + b"".join(records[index] for index in selection)

    def matches(selection):
        nonlocal trials
        if selection not in tested:
            if trials == max_trials:
                raise ReductionInterrupted(f"Se alcanzó el límite de {max_trials} intentos.")
            trials += 1
            tested[selection] = reproduces(contents(selection))
        return tested[selection]

    detail = ""
    try:
        if matches(()):
            current = ()

        partitions = 2
        while len(current) > 1:
            length = len(current)
            size = (length + partitions - 1) // partitions
            for start in range(0, length, size):
                subset = current[:start] + current[start + size:]
                if matches(subset):
                    current = subset
                    partitions = max(2, partitions - 1)
                    break
            else:
                if partitions >= length:
                    break
                partitions = min(length, partitions * 2)
    except ReductionInterrupted as error:
        detail = str(error)

    return Reduction(contents(current), len(records), len(current), trials, not detail, detail)
