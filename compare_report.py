from html import escape
import json


def code_cell(value):
    text = json.dumps(value, ensure_ascii=False)
    if len(text) > 120:
        text = text[:117] + "…"
    return "<code>" + escape(text).replace("|", "&#124;").replace("`", "&#96;") + "</code>"


def render_report(report):
    differences = report["diferencias"]
    counts = report["registros"]
    lines = [f"### {code_cell(report['archivo'])}", ""]
    if counts["base"] is not None and counts["candidata"] is not None:
        lines.append(f"La base devolvió **{counts['base']}** registros y la candidata **{counts['candidata']}**.")
    if not report["hay_cambios"]:
        if counts["base"] is None:
            lines.append("Las dos versiones rechazaron el archivo con el mismo código.")
        else:
            lines.append("Los resultados coinciden.")
        return "\n".join(lines) + "\n"

    if differences["rechazo"] is not None:
        old_error, new_error = (differences["rechazo"][value] for value in ("base", "candidata"))
        lines.append(f"Base {code_cell(old_error or 'aceptado')}. Candidata {code_cell(new_error or 'aceptado')}.")
    else:
        lines.extend([
            "",
            f"Agregados **{len(differences['agregados'])}** · Eliminados **{len(differences['eliminados'])}** · "
            f"Modificados **{len(differences['modificados'])}**.",
            "",
            "| Registro | Campo | Base | Candidata |",
            "| --- | --- | --- | --- |",
        ])
        rows = []
        for kind, old, new in (("agregados", "Ausente", "Presente"), ("eliminados", "Presente", "Ausente")):
            rows.extend(f"| {code_cell(change['id'])} | Registro completo | {old} | {new} |"
                        for change in differences[kind][:10])
        for change in differences["modificados"][:10]:
            identifier = code_cell(change["id"])
            for field in change["campos"][:10]:
                old = code_cell(field["base"]["valor"]) if field["base"] else "Ausente"
                new = code_cell(field["candidata"]["valor"]) if field["candidata"] else "Ausente"
                rows.append(f"| {identifier} | {code_cell(field['campo'])} | {old} | {new} |")
        lines.extend(rows[:10])
        lines.extend(["", "El archivo `resultado.json` contiene todas las diferencias."])

    reduction = report.get("reduccion")
    if reduction and reduction["archivo"]:
        lines.extend([
            "",
            f"**Reducción de {reduction['original']} a {reduction['restantes']} registros** "
            f"en {reduction['intentos']} intentos.",
            f"El CSV reproducible está en {code_cell(reduction['archivo'])}.",
        ])
        if reduction["verificada"]:
            lines.append("Quitar cualquier registro restante hace que el conjunto de diferencias cambie.")
    if reduction and reduction["detalle"]:
        lines.extend(["", f"Reducción incompleta. {code_cell(reduction['detalle'])}."])
    return "\n".join(lines) + "\n"


def save_report(folder, report, reduction, original):
    if original is not None:
        (folder / "original").mkdir()
        (folder / "original" / report["archivo"]).write_bytes(original)
    if reduction is not None:
        minimum = None
        if reduction.content is not None:
            minimum = f"minimo/{report['archivo']}"
            (folder / "minimo").mkdir()
            (folder / minimum).write_bytes(reduction.content)
        report["reduccion"] = {
            "archivo": minimum,
            "original": reduction.original_count,
            "restantes": reduction.remaining_count,
            "intentos": reduction.trials,
            "verificada": reduction.verified,
            "detalle": reduction.detail,
        }
    (folder / "resultado.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (folder / "informe.md").write_text(render_report(report), encoding="utf-8")
