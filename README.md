# Harness de regresión para importadores CSV

Ejecuta un importador con archivos de ejemplo y comprueba qué registros leyó o por qué rechazó el archivo. Sirve para detectar si un cambio en un importador rompe formatos que ya debía admitir.

## Probarlo en Windows

Extrae el ZIP, abre la carpeta y haz doble clic en **`demo.cmd`**. La ventana muestra los siete casos del importador de referencia y enseguida ejecuta un caso con el importador por líneas. Se requiere Python disponible como `python` o `py -3`.

## Probarlo en la terminal

Abre una terminal en la carpeta del proyecto. Ejecuta los siguientes comandos por separado.

```text
python harness.py suite
python harness.py suite --demo --case campo-multilinea
```

El primer comando debe mostrar `7/7 OK`. El segundo falla a propósito. El archivo tiene tres registros, uno de ellos con `Lima` y `Centro` en dos líneas dentro del mismo campo. El importador por líneas devuelve cuatro registros y el reporte muestra ambas respuestas completas.

## Cómo funciona

1. El harness lee el resultado esperado de `cases/expected.json` y crea una copia temporal del CSV del caso.
2. Ejecuta el importador con la ruta de la copia y le da hasta cinco segundos para responder.
3. Comprueba la salida JSON y verifica que la copia termine con el mismo contenido. Informa el resultado por caso y un resumen final.

| Caso | Resultado que se verifica |
| --- | --- |
| `basico` | Tres registros con nombre y ciudad |
| `coma-entre-comillas` | `Lima, Perú` se conserva como un solo campo |
| `campo-multilinea` | El salto de línea forma parte del campo y el total es tres |
| `encabezado-ausente` | Rechazo con `encabezado_invalido` |
| `columnas-incompletas` | Rechazo con `columnas_invalidas` |
| `comilla-sin-cerrar` | Rechazo con `csv_invalido` |
| `solo-encabezado` | Importación válida con cero registros |

## Probar tu importador

Pasa tu comando al final con `--command`. El harness añade la ruta del CSV como último argumento.

```text
python harness.py suite --command python mi_importador.py
```

El importador debe escribir un objeto JSON en la salida estándar y terminar con código `0` cuando entregue un resultado, incluidos los rechazos previstos. Estos son dos ejemplos de respuesta.

```json
{"registros": [{"nombre": "Ana", "ciudad": "Lima"}]}
```

```json
{"error": "columnas_invalidas"}
```

Para agregar un caso, guarda el CSV en `cases/` y añade su resultado a `cases/expected.json` usando el nombre del archivo sin `.csv`. Coloca otros mensajes del importador en la salida de error.

## Reportes e integración continua

```text
python harness.py suite --format json
```

El código de salida es `0` si todos los casos pasan, `1` si falla alguno y `2` si ocurre un error del harness, por ejemplo cuando el comando no se puede iniciar.

El flujo de GitHub Actions incluido ejecuta la suite en Windows y Ubuntu en cada push y pull request cuando esta carpeta se usa como raíz de un repositorio en GitHub. [Documentación de GitHub Actions para Python](https://docs.github.com/en/actions/tutorials/build-and-test-code/python)

El ejemplo original de conteo está disponible con `python harness.py`.
