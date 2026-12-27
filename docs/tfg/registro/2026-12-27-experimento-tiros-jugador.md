# Dos correcciones para los tiros de jugador

- **Fecha:** 2026-12-27
- **Tipo:** experimento
- **Commits:** `6d05ed4` (criterio), `afe38d2` (resultado)
- **Capítulo de la memoria:** 7 y 8
- **Veredicto:** cumple las cuatro condiciones; **candidata, pendiente de confirmar, sin desplegar**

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

## Resultado

Las dos correcciones juntas frente al modelo desplegado. En *log loss*, negativo es mejor;
la razón es ocurrido/publicado (1 = calibrado).

| Mercado | 2026/27 (6.413 casos): dif. [IC 95 %] | Razón | Normales (129.663): dif. [IC 95 %] | Razón |
|---|---|---|---|---|
| Más de 1,5 tiros | **−0,00519** [−0,00734, −0,00305] | 1,176 → 1,019 | **−0,00024** [−0,00039, −0,00009] | 1,029 → 0,989 |
| Más de 2,5 tiros | **−0,00501** [−0,00710, −0,00303] | 1,293 → 1,052 | +0,00014 [0,00000, +0,00027] | 1,001 → 0,946 |
| Goleador | −0,00013 [−0,00055, +0,00027] | 1,051 → 0,999 | −0,00004 [−0,00009, +0,00002] | 1,026 → 0,995 |
| Asistencia | +0,00004 [−0,00044, +0,00048] | 1,031 → 0,960 | +0,00010 [+0,00005, +0,00015] | 0,973 → 0,942 |

| Condición | ¿Cumple? |
|---|---|
| 1. Mejora los tiros en 2026/27 | sí |
| 2. Razón entre 0,95 y 1,05 en 2026/27 | sí (1,019) |
| 3. No empeora las temporadas normales | sí (peor límite: +0,00027; máximo, 0,0005) |
| 4. Goleador y asistencia en 2026/27 | sí |

En «más de 1,5 tiros», por temporada: 2021/22 −0,00010, 2022/23 +0,00014,
2023/24 −0,00056, 2024/25 0,00000 y 2025/26 −0,00061.

Por separado, en 2026/27 y «más de 1,5»: solo el nivel −0,00311 (razón 1,103) y solo
el factor −0,00400 (razón 1,084). Ninguna basta para calibrar.

## Lo que cuesta

- **Las asistencias empeoran un poco, y no es azar:** el modelo ya publicaba de más en
  temporadas normales y ahora publica algo más (0,973 → 0,942). Cabe en el margen fijado.
- **«Más de 2,5 tiros»** pasa a publicarse un 5 % de más en temporadas normales.
- Aplicar el factor nuevo solo a tiros y goleador evitaría lo primero, pero es una idea nacida
  de mirar estos resultados: no se adopta sin otra prueba.

## Lo que falta

Las condiciones 1 y 2 no son una prueba limpia, como se avisó. Se confirma una vez, con
los partidos del 28 de diciembre de 2026 al 28 de febrero de 2027 y las reglas 1, 2 y 4.

`scripts/player_shots/confirm.py` lo hace, y quedó fijado el 27 de diciembre, antes del
primer partido de la ventana:

- **Cuándo:** desde el 1 de marzo de 2027, con los datos al día en el PC (incluido algún
  partido del 1 de marzo o posterior): `python scripts/player_shots/confirm.py confirm`.
- **Cortes:** 28 de diciembre, 25 de enero y 22 de febrero, con la misma receta.
- **Candados:** no se ejecuta antes de tiempo, ni con datos a medias, ni una segunda vez, ni si
  cambian el modelo de jugador o el experimento. En ese último caso hay que ejecutarlo
  desde el commit que lo añadió, con los datos de ese día.
- **Regla añadida ese mismo día, antes de ver nada:** con menos de 2.000 casos el resultado es «no
  concluyente», no «confirmada». El ensayo de cuatro semanas ya vistas tuvo 2.703.
- `rehearse` lo ensaya con partidos ya vistos: no decide ni guarda nada.
