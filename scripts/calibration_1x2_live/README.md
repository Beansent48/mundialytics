# Calibración temporal del primer 1X2

[Protocolo previo](PROTOCOL.md) · [Ficha de la memoria](../../docs/tfg/registro/2027-01-02-calibracion-1x2-en-vivo.md) · [Salida](results.json)

El programa solo lee ficheros locales. No entrena el motor de producción ni modifica los registros. Se ejecutó con Python 3.12.16 y NumPy 2.3.5. Requiere Python 3.11 o posterior y NumPy. Ejecutar desde la raíz de la rama de investigación.

1. Preparar una carpeta local con los cinco CSV de la temporada 2026/27 de Football-Data llamados 2627_E0.csv, 2627_SP1.csv, 2627_I1.csv, 2627_F1.csv y 2627_D1.csv. Usar la versión disponible el 1 de enero. El campo files de la salida identifica cada archivo por SHA-256. Una descarga posterior puede añadir partidos o corregir resultados. Comprobar las diferencias antes de interpretar una reproducción.
2. Usar el log de la base pública e81d7b4c8fb22dbf228679ad90a653fe4516899a. Su blob es c8eea6128391df7e7b06eeab507a665d9324430f. En la ejecución se leyeron los 146 439 renglones por bloques y se conservaron el encabezado y las filas 1X2. El programa también admite el log completo con el mismo filtro.
3. Ejecutar las pruebas y generar la salida en un archivo temporal.

```bash
python -m unittest discover -s scripts/calibration_1x2_live -v
git show e81d7b4:data/processed/logs/predictions_log.csv > /tmp/first-1x2.csv
python scripts/calibration_1x2_live/evaluate.py --log /tmp/first-1x2.csv --fd /ruta/football_data > /tmp/evaluacion-1x2.json
```

Los campos delta de RPS restan el motor original a cada comparador. El campo bias expresa probabilidad media menos frecuencia observada en escala de 0 a 1. discordant mantiene la clase del motor para todos los métodos. Los errores globales usan la clase máxima de cada método. Que las métricas de calibración y puntuación den órdenes distintos es posible.

## Confirmación posterior al trimestre

A partir del 1 de abril de 2027, tras completar resultados, ejecutar una vez con el log y CSV actualizados y la opción `--prospective`. Conservar la salida en un archivo diferente. Comprobar cobertura y revisiones de la fuente antes de interpretar la evidencia. La orden rechaza ejecuciones prematuras y comprueba el número de partidos de ajuste y el valor de T fijados. Si cambian las filas de octubre a diciembre, recuperar las originales para ese tramo. No usar la información de enero a marzo para elegir otra temperatura o umbral.

## Integración

La rama contiene exclusivamente este directorio y la ficha específica, además de un commit separado para el índice de fichas y el changelog. Si otras sesiones modifican ambos documentos, conservar sus entradas y añadir las de esta rama una sola vez. No hay migraciones, tareas programadas ni cambios de modelos.
