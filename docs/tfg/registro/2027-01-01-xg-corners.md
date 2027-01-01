# El xG en los córners, revisado

- **Fecha:** 2027-01-01
- **Tipo:** experimento
- **Capítulo de la memoria:** 9
- **Veredicto:** sin efecto medible; sigue desplegado

## Contexto

La v0.73.0 (`373757f`) añadió el xG reciente al modelo de córners porque mejoraba en 4 de 5
temporadas (ronda 5). La ronda 8 midió lo mismo y dio 3 de 5, con una media de +0,0001
([ficha](2027-01-01-experimentos-pendientes.md)). Las dos usaban una réplica del modelo.

## Criterio de éxito

Escrito en el guion antes de ejecutar la parte del modelo desplegado. Diferencia de pérdida
logarítmica en las líneas de total, emparejada por partido:

- **Respaldado:** mejora, con el intervalo por debajo de cero y al menos 4 de las 5 temporadas.
- **Perjudicial:** intervalo por encima de cero.
- **No medible:** cualquier otro caso.

## Datos y diseño

`scripts/experiment_corners_xg_review.py`. Primero repite las dos rondas y cruza sus diferencias.
Después ajusta `TeamPropsModel` antes de cada temporada, con y sin xG, con su mezcla de ataque y
defensa, su dispersión por liga y su calibración. La forma de los equipos se actualiza partido a
partido; los coeficientes quedan fijos desde el inicio de la temporada.

Las temporadas de 2021/22 a 2025/26 se usaron para elegir el rasgo. De 2018/19 a 2020/21 y 2026/27,
no: son la prueba independiente.

## Por qué no coincidían

Las cifras de ambas rondas se reproducen exactas. Con xG menos sin xG; negativo es mejor:

| Memoria del xG | Partidos sin xG | Cada brazo con los suyos | Mismos partidos en los dos |
|---|---|---:|---:|
| 5 (ronda 5) | fuera | −0,00008, 4/5 | −0,00008, 4/5 |
| 5 | dentro | +0,00006, 3/5 | −0,00006, 4/5 |
| 20 | fuera | −0,00005, 4/5 | −0,00005, 4/5 |
| 20 (ronda 8) | dentro | +0,00010, 3/5 | −0,00003, 3/5 |

- **La causa principal son 27 partidos.** En 2025/26 la ronda 8 evaluó 1.732 partidos sin xG y 1.705
  con xG. Al comparar los mismos, esa temporada pasa de +0,00067 a +0,00004.
- **La memoria pesa menos.** El modelo desplegado usa 5, como la ronda 5; la ronda 8 usó 20.

## Cuánto vale en el modelo desplegado

| Temporadas | Partidos | Totales [IC 95 %] | | Por equipo [IC 95 %] | |
|---|---:|---|---:|---|---:|
| Las que lo eligieron | 8.539 | −0,00005 [−0,00017, +0,00007] | 4/5 | −0,00005 [−0,00014, +0,00005] | 3/5 |
| **Independientes** | 5.843 | +0,00002 [−0,00012, +0,00016] | 2/4 | −0,00005 [−0,00021, +0,00011] | 2/4 |
| Todas | 14.382 | −0,00002 [−0,00011, +0,00007] | 6/9 | −0,00005 [−0,00013, +0,00004] | 5/9 |

## Veredicto

**No medible.** El 4 de 5 de la ronda 5 era correcto, pero cada temporada cambiaba entre 0,0001 y
0,0002, menos que el ruido. El intervalo conjunto descarta una mejora mayor de 0,0001. Tampoco
perjudica, así que no hay motivo de precisión para quitarlo ni para presentarlo como mejora.

## Qué quedó fuera

- Quitarlo para simplificar el modelo: es decisión del autor.
- 2026/27 no tiene goles esperados en el archivo del que salen los demás. Usa la diferencia de
  goles reciente, que es lo que hace el modelo cuando faltan.

## Trampas encontradas

- **Comparar medias de partidos distintos.** Un rasgo con huecos quita partidos de un solo brazo.
  Con efectos tan pequeños, 27 partidos de 1.732 cambian el signo.
- **Por qué no saltó ninguna alarma.** Contar temporadas ganadas no dice el tamaño del efecto ni su
  ruido: 4 de 5 se alcanza por azar el 19 % de las veces.
