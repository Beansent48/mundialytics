# Los eventos europeos no se evaluaban

- **Fecha:** 2026-12-28
- **Tipo:** defecto
- **Commits:** `91046d9`
- **Capítulo de la memoria:** 7 y 8
- **Veredicto:** corregido

## Qué pasaba

Se publican tiros, tiros a puerta, córners, faltas y tarjetas de los partidos
europeos, pero ninguno se evaluaba: los ficheros de la UEFA solo traen goles. Los
recuentos de ESPN ya estaban en disco. Además, 23 partidos de septiembre se registraron
dos veces, con dos grafías del mismo club, y contaban doble en el registro.

## Qué se ha cambiado

- `track_record.py` toma los recuentos de ESPN para los partidos europeos. Excluye los que
  tuvieron prórroga, porque el pronóstico es a 90 minutos.
- De un partido repetido cuenta solo el primer pronóstico.
- El informe de deriva juzga Europa aparte: la calcula otro modelo.

## Comprobación

- **ESPN cuenta como la fuente oficial.** En 608 partidos de liga con las dos fuentes
  coinciden exactamente: faltas 99,5 %, a puerta 99,2 %, córners 98,7 %, tiros 96,2 % y
  amarillas 94,6 %.
- Pasan a evaluarse 2.904 pronósticos de 242 partidos (hasta el 26 de noviembre).

## Lo que ha destapado

| Pronóstico europeo | Publicado | Ocurrido | z |
|---|---:|---:|---:|
| Más de 22,5 tiros | 64,8 % | 84,7 % | +6,5 |
| Más de 24,5 tiros | 51,5 % | 76,9 % | +7,9 |
| Más de 7,5 a puerta | 66,1 % | 78,5 % | +4,1 |
| Más de 8,5 a puerta | 54,1 % | 66,5 % | +3,9 |
| Más de 9,5 córners | 52,8 % | 44,2 % | −2,7 |

Faltas y tarjetas están dentro de lo esperable (|z| < 2). La evaluación del 1X2 en vivo no
cambia: los 23 repetidos son anteriores a la trazabilidad y no entraban.

## Qué quedó fuera

La exclusión de la prórroga depende de que haya algún gol o tarjeta en ella. Aún no ha habido
ninguna esta temporada.
