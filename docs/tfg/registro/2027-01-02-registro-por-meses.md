# El registro de pronósticos, también por meses

- **Fecha:** 2027-01-02
- **Tipo:** prevención de un fallo
- **Capítulo de la memoria:** 7 (operación)
- **Veredicto:** probado en local; falta verlo en GitHub

## Qué iba a pasar

GitHub rechaza los ficheros de más de 100 MB. `predictions_log.csv` pesa 39,9 MB y en diciembre
creció 13 MB. A ese ritmo llegaría al límite hacia finales de mayo de 2027, y desde entonces la
nube no podría publicar pronósticos: se cortaría la prueba de la evaluación en vivo.

## Qué se ha cambiado

- La ejecución diaria publica, además del fichero entero, uno por mes en
  `data/processed/logs/predictions/`. El mes más grande, diciembre, ocupa 13,1 MB.
- El fichero entero deja de publicarse al pasar de 90 MB, con un aviso. A este ritmo, a finales de
  abril.
- Al empezar, la nube recompone el entero a partir de los meses. El refresco del PC hace lo mismo
  cuando el entero se acerca al límite.
- Ningún programa que lee el registro cambia: en disco sigue estando entero.

## Comprobación

- Partir y unir el registro real devuelve los mismos bytes. El guion lo comprueba cada vez y, si no
  coincide, la nube publica el entero y avisa.
- Los dos pasos de la nube, sacados de `daily_refresh.yml`, se han ejecutado en un repositorio
  temporal: primer día, cambio de mes, límite superado y la mañana siguiente. El registro
  recompuesto es idéntico.
- Entre el entero y los meses gana siempre el que tiene más filas, para no perder ninguna.

## Qué quedó fuera

- **El bot privado de Telegram descarga el fichero entero.** Seguirá funcionando hasta que deje de
  publicarse. Antes de finales de abril tiene que leer los meses.
- Quien clone el repositorio después de esa fecha recompone el registro con
  `python scripts/prediction_log_parts.py join`.

## Trampas encontradas

- **El primer ensayo publicó solo el último mes.** El salto de línea de Windows se colaba en los
  nombres de los ficheros. Los tests pasaban; lo vio el ensayo del flujo completo.
