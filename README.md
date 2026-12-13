# Harness de regresión para importadores CSV

Detecta cambios en los datos que importa una versión nueva, incluso cuando el conteo de registros coincide. Compara los campos por identificador, reduce el CSV al conjunto de registros que reproduce el cambio y muestra la evidencia en GitHub Actions.

## Demo de 1.000 pedidos

En Windows, abre **`demo.cmd`** con doble clic. La última sección ejecuta la comparación. En cualquier sistema con Python 3.12 o posterior, puedes ejecutar solo esa parte con este comando.

```text
python harness.py demo
```

La base y la candidata devuelven **1.000 pedidos**. En el pedido `P0781`, la base conserva el código `00123` y la candidata devuelve `123` porque reutiliza el código de otro pedido. El harness comprueba el cambio y guarda un CSV de **dos registros**. La demo prueba que la diferencia desaparece con cualquiera de los pedidos por separado y con el encabezado solo.

La terminal muestra la ruta de la carpeta `harness-report-*`. Allí quedan `informe.md`, `resultado.json`, el CSV original y `minimo/pedidos.csv`.

## Comparar tus importadores

Crea un archivo `comparacion.json` con el identificador único de cada registro y los dos comandos. Cada comando recibe la ruta de una copia del CSV como último argumento. Ejecuta el harness desde la carpeta donde las rutas de esos comandos sean válidas.

```json
{
  "key": "pedido_id",
  "base": ["python", "importador_anterior.py"],
  "candidate": ["python", "importador_nuevo.py"]
}
```

```text
python harness.py compare pedidos.csv --config comparacion.json
```

Cada versión imprime un objeto con `registros` o un código de `error`, tal como se muestra en la sección de la suite. La clave de cada registro debe ser texto y aparecer una sola vez por respuesta. El reporte muestra los identificadores agregados y eliminados, los campos modificados y los cambios en el código de rechazo. Los códigos de salida `0`, `1` y `2` indican coincidencia, diferencias y error de ejecución, respectivamente.

La reducción conserva los bytes del encabezado y de los registros seleccionados en un CSV UTF-8 separado por comas. Busca subconjuntos que produzcan las mismas diferencias y usa hasta 120 intentos de forma predeterminada. Puedes ajustar el límite con `--max-trials`. Cuando la reducción figura como verificada, quitar cualquiera de los registros restantes cambia el resultado diferencial. Si se agota el presupuesto, el informe muestra el subconjunto confirmado hasta ese punto.

## Ver el resultado en un pull request

Abre **Checks → csv-comparison → Summary**. El trabajo compara `import_csv.py` de la rama base con el del merge propuesto usando los archivos de `cases/`. Si los resultados difieren, falla el check y publica el resumen con un enlace al artefacto **csv-comparison**. El artefacto contiene los reportes completos y los CSV reducidos disponibles. La sección de datos sintéticos muestra la regresión intencional de la demo por separado. [Documentación de los resúmenes de GitHub Actions](https://docs.github.com/en/actions/reference/workflows-and-actions/variables)

## Suite con resultados esperados

La suite también comprueba los resultados esperados de siete archivos. Abre una terminal en la carpeta del proyecto y ejecuta estos comandos por separado.

```text
python harness.py suite
python harness.py suite --demo --case campo-multilinea
```

El primer comando debe mostrar `7/7 OK`. El segundo falla a propósito. El archivo tiene tres registros, uno de ellos con `Lima` y `Centro` en dos líneas dentro del mismo campo. El importador por líneas devuelve cuatro registros y el reporte muestra ambas respuestas completas.

### Cómo funciona la suite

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

### Evaluar un importador con resultados esperados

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

### Reportes de la suite

```text
python harness.py suite --format json
```

El código de salida es `0` si todos los casos pasan, `1` si falla alguno y `2` si ocurre un error del harness, por ejemplo cuando el comando no se puede iniciar.

El flujo de GitHub Actions ejecuta la suite y las pruebas del comparador en Windows y Ubuntu en cada push y pull request. [Documentación de GitHub Actions para Python](https://docs.github.com/en/actions/tutorials/build-and-test-code/python)

El ejemplo original de conteo está disponible con `python harness.py`.
