# Documentación al día y anexos C y D

- **Fecha:** 2027-01-02
- **Tipo:** documentación
- **Capítulo de la memoria:** 10 y anexos
- **Veredicto:** material listo

## Qué estaba mal

- **Los anexos C y D figuraban como listos y no existían.**
- **El README decía que el modelo da menos peso a los partidos antiguos.** El motor
  desplegado no lo hace: todos pesan igual. El dosier de O5 ya lo decía.
- El README describía el repaso de alineaciones como un proceso del PC, cuando corre en la nube
  desde diciembre.
- Al anexo G le faltaban los experimentos del 1 de enero.
- El catálogo de defectos no recogía cuatro de diciembre y enero. Pasa de 28 a 32.
- La guía daba por pendientes apartados que ya tienen material.

## Qué se ha cambiado

Lo anterior, más los anexos [C](../anexos/C-esquemas.md) y [D](../anexos/D-reproducibilidad.md).
Además, `scripts/evaluate_lineup_pass.py` calcula ahora la pendiente según las ausencias, que se
había calculado aparte. Da la misma cifra: −0,072, de −0,130 a −0,020, en 111 partidos.

## Hallazgo abierto: el registro se acerca al límite de GitHub

GitHub rechaza los ficheros de más de 100 MB. `predictions_log.csv` pesa 39,9 MB y en diciembre
creció 13 MB. A ese ritmo llegaría a 100 MB hacia finales de mayo de 2027, con la temporada
terminando. Desde entonces la nube no podría publicar los pronósticos, que son la prueba de la
evaluación en vivo.

No está corregido. Casi todo el peso son datos del partido repetidos en cada fila. La salida más
sencilla es separar los meses cerrados en otro fichero, pero más de diez programas leen el
actual y hay que cambiarlos a la vez.
