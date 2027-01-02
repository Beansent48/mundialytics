# Las alineaciones, medidas en pronósticos reales

- **Fecha:** 2027-01-01
- **Tipo:** medición en vivo (exploratoria: los grupos no se fijaron antes)
- **Capítulo de la memoria:** 8 y 9
- **Veredicto:** los datos en vivo apoyan la mejora desplegada; aún son pocos partidos

## Qué se mide

Una hora antes del partido, el repaso vuelve a calcular el 1X2 con las alineaciones confirmadas.
Se compara con el primer pronóstico guardado, que no se cambia nunca. Son 113 partidos de las cinco
ligas jugados entre el 11 de octubre y el 30 de diciembre de 2026, todos con los dos pronósticos
guardados antes de empezar.

## Resultado

El RPS baja de 0,1923 a 0,1843: **−0,0080 ± 0,0069** (95 %).

Esa cifra **no es solo de las alineaciones**. El primer pronóstico tiene una mediana de 7 días, y el
repaso usa además datos más recientes. Para separarlo se mira cuántos titulares habituales faltan,
sumando los dos equipos y pesando a cada jugador por su valor en la plantilla:

| Titulares que faltan | Partidos | Diferencia de RPS |
|---|---:|---|
| Ninguno | 13 | +0,0005 ± 0,0110 |
| Hasta 0,15 | 37 | −0,0008 ± 0,0083 |
| Más de 0,15 | 61 | **−0,0144 ± 0,0112** |

En otros dos partidos no se conoce el dato. La mejora crece con las ausencias: la pendiente es
−0,072, con un intervalo del 95 % de −0,130 a −0,020. Es lo que se espera si la información útil
son las ausencias.

## Cautelas

- El ensayo con temporadas pasadas esperaba unas 0,0012 de mejora media. Lo visto en vivo es varias
  veces mayor, así que **probablemente baje** con más partidos. No lo cites como tamaño del efecto.
- Los grupos se eligieron al hacer el análisis, no antes.
- El repaso de la mañana, que estima las bajas sin alineación, no muestra mejora medible:
  −0,0013 ± 0,0118 en 51 partidos.

## Cómo reproducirlo

`python scripts/evaluate_lineup_pass.py`, y con `--morning` para el de la mañana. Necesita los
resultados al día (`espn_matches_current.csv`). La pendiente se calculó aparte.
