# Dos correcciones para los tiros de jugador

- **Fecha:** 2026-12-27
- **Tipo:** experimento
- **Commits:** `@@`
- **Capítulo de la memoria:** 7 y 8
- **Veredicto:** en curso (criterio fijado, sin ejecutar)

## Qué se prueba

Parte del [diagnóstico](2026-12-27-diagnostico-tiros-jugador.md).

1. **Nivel:** los tiros de temporadas pasadas se llevan al nivel de la actual. La
   corrección pesa n/(n+100), con n = partidos ya jugados de la temporada.
2. **Factor:** las dos referencias del factor de ataque pasan a ser las medias del último
   año (goles esperados y xG por equipo), en vez de 1,40 y la media desde 2014.

Todo se calcula solo con lo conocido en cada corte. No se ajusta ningún parámetro: el
100 y el año están elegidos de antemano y no se cambiarán.

## Diseño

`scripts/player_shots/experiment.py`: seis temporadas (2021/22 a 2026/27), reajuste
cada 28 días desde el 15 de septiembre, once probable que llegó a jugar. *Log loss*
frente al modelo desplegado, remuestreando partidos (2.000 veces).

## Criterio, escrito antes de ejecutar

Se decide **solo** sobre las dos correcciones juntas, y tienen que cumplirse las cuatro:

1. En 2026/27, «más de 1,5 tiros» mejora con el IC del 95 % entero bajo cero, y «más
   de 2,5» no empeora.
2. En 2026/27, la razón ocurrido/publicado de «más de 1,5» queda entre 0,95 y 1,05.
3. En las cinco temporadas normales juntas, el límite superior del IC queda bajo
   +0,0005 en los cuatro mercados: tiros 1,5 y 2,5, goleador y asistencia.
4. En 2026/27, goleador y asistencia no empeoran más de 0,0005.

Las correcciones por separado se publican, pero no se puede adoptar una si fallan juntas.

## Limitación conocida de antemano

La idea salió de 2026/27 y de tramos de 2024/25 y 2025/26, así que 1 y 2 no son una
prueba limpia. Las temporadas 2021/22 a 2023/24 no se han mirado. Si se cumple todo, la corrección
queda como **candidata**, y se confirma con los partidos del 28 de diciembre de 2026 al
28 de febrero de 2027, con estas mismas reglas 1, 2 y 4.
