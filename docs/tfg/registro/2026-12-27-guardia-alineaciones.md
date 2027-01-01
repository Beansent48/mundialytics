# El repaso de alineaciones no llegaba a los partidos

- **Fecha:** 2026-12-27
- **Tipo:** defecto
- **Commits:** `4ee7989`
- **Capítulo de la memoria:** 7 (operación)
- **Veredicto:** corregido y visto en la nube (11 de 11 partidos del 29 de diciembre al 1 de enero)

## Qué pasaba

El repaso recalcula cada partido con los onces confirmados. Desde que se ejecuta en
la nube (4 a 27 de diciembre de 2026) llegó a **7 de 147 partidos (4,8 %)**.

Estaba programado 44 veces al día y cada vez miraba los 75 minutos siguientes. GitHub
no garantiza la hora ni que se ejecute: en la práctica lanzaba dos o tres al día, con horas de
retraso. Al no encontrar partidos cerca, terminaban en verde.

## Qué se ha cambiado

- Cada arranque se queda de guardia hasta cinco horas y media
  (`scripts/lineup_shift.py`): espera, repasa, publica antes del partido y pasa el relevo.
- La primera guardia la arranca la ejecución diaria, que sí empieza a su hora.
- La ejecución diaria avisa de los partidos jugados sin repaso.

## Comprobación

Simulación con las horas a las que GitHub arrancó de verdad cada tarea:

| Periodo | Partidos | Antes (real) | Con guardias |
|---|---:|---:|---:|
| 4 a 27 de diciembre | 147 | 7 (4,8 %) | 133 (90,5 %) |
| 16 a 27 de diciembre | 49 | 7 (14,3 %) | 48 (98,0 %) |

La simulación supone que las alineaciones salen a tiempo y que ningún repaso falla.
Cuesta unas 6 horas de guardia al día, casi todas en espera.

## En la nube (28 de diciembre a 1 de enero)

Todos los partidos de las cinco grandes ligas tuvieron su repaso: **11 de 11**, publicados 55
minutos antes del inicio. Son pocos y todos de tarde (19:30 a 20:15 UTC), porque solo jugó
la Premier. Falta verlo en un fin de semana con partidos desde el mediodía.

## Qué quedó fuera

- **Los partidos perdidos no se recuperan:** un repaso posterior no sería un pronóstico.
- Al evaluar el repaso de alineaciones en diciembre, di cuántos partidos cubre.

## Por qué no saltó ninguna alarma

«No hay partidos cerca» y «he llegado tarde» daban el mismo resultado: verde.
