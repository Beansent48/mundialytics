# El árbitro nunca llegaba a los pronósticos

- **Fecha:** 2027-01-01
- **Tipo:** defecto y experimento
- **Commits:** `b893341` (criterio)
- **Capítulo de la memoria:** 7 y 9
- **Veredicto:** sin conectar: en la Premier, el árbitro empeora las tarjetas y no mejora las faltas

## Qué pasaba

El modelo de tarjetas y faltas tiene en cuenta al árbitro. Se esperaba que ESPN lo nombrara
antes del partido, pero no lo hace: el repaso de alineaciones, una hora antes del inicio, no lo
ha tenido en **ninguno de sus 106 partidos** desde octubre, y el registro diario, en 0 de
69. El ajuste está en el código, pero no se ha aplicado en esos pronósticos.

## Una fuente que sí lo da

El calendario de football-data (`fixtures.csv`), que ya es fuente del proyecto, trae el árbitro
de la Premier antes de jugarse. El 1 de enero venía en 10 de 10 partidos, todos con un nombre
que el modelo conoce. En las otras cuatro ligas la columna está vacía.

## Qué hay que comprobar antes

En la Premier, conocer al árbitro cambia de modelo dentro de la clase desplegada. Ese cambio se
validó en modelos sueltos, no en la clase que se sirve.

**Prueba:** la clase desplegada, reajustada cuatro veces por temporada solo con partidos
anteriores, con árbitro y sin él. Pérdida logarítmica media en las líneas publicadas del total.

**Criterio, por separado para tarjetas y faltas:**

1. De 2021/22 a 2025/26 mejora, con el intervalo del 95 % entero por debajo de cero.
2. Mejora en al menos cuatro de esas cinco temporadas.
3. En 2026/27 no empeora más de 0,002.

El árbitro solo se conectará a los mercados que cumplan las tres.

**Límite conocido:** la idea original se validó en parte con estas mismas temporadas.

## Resultado

Con árbitro menos sin él; negativo es mejor. Son 1.700 partidos de cinco temporadas y 111 de
2026/27 (hasta el 3 de diciembre):

| | 21/22 | 22/23 | 23/24 | 24/25 | 25/26 | Las cinco [IC 95 %] | 26/27 | Cumple |
|---|---:|---:|---:|---:|---:|---|---:|---|
| Tarjetas | +0,0009 | +0,0033 | +0,0050 | +0,0042 | +0,0009 | **+0,0028 [+0,0011, +0,0045]** | −0,0049 | no |
| Faltas | −0,0065 | −0,0108 | −0,0044 | +0,0046 | +0,0014 | −0,0032 [−0,0085, +0,0020] | +0,0249 | no |

## Qué se concluye

- **No se conecta la fuente.** En tarjetas, el cambio de modelo empeora las cinco temporadas
  pasadas. Que el árbitro no llegara no costó nada en la Premier.
- **No significa que el árbitro no importe.** Lo que falla es la forma de usarlo: con árbitro, la
  Premier pasa a un modelo ajustado solo con sus partidos. Corregir el modelo general con la
  tendencia del árbitro sería otra hipótesis.
- **Lección:** la mejora se midió en un modelo suelto y nunca en el que se sirve. Es lo mismo que
  ocurrió con las faltas dentro de las tarjetas ([anexo G](../anexos/G-experimentos.md)).

## Qué hay que corregir al redactar

- El árbitro figura como desplegado desde septiembre (v0.56, v0.60 y v0.75). Está en el código,
  pero **no ha actuado en ninguno de los pronósticos revisados**: los 106 repasos y tres registros
  diarios. No lo cuentes como mejora en vivo.
- Las cifras de tarjetas y faltas medidas con el árbitro conocido no describen lo publicado.

## Qué quedó fuera

- LaLiga, Serie A, Bundesliga y Ligue 1: la validación del árbitro fue otra y no se ha repetido
  aquí. No hay una fuente previa al partido entre las del proyecto.

## Cómo reproducirlo

`python scripts/referee/experiment.py run AÑO`, de 2021 a 2026, y después `summary`. Unos dos
minutos y medio con las seis temporadas en paralelo.

## Segunda parte: por qué perjudica y cómo usarlo bien

El autor no aceptó que un dato real perjudicara. Tenía razón en sospechar: el modelo recibe la
**media de toda la carrera** del árbitro. Cuando el nivel de la liga sube, esa media se queda
atrás. En 2023/24 hubo 4,20 amarillas por partido y las medias de los árbitros decían 3,43.

**Hipótesis:** lo informativo no es su media, sino cuánto se desvía de la temporada en la que
pitó. Forma propuesta, sin parámetros ajustados: el modelo general, sin cambiar de modelo, y su
total multiplicado por (1 + desviación), con la desviación reducida según los partidos que lleva
(n / (n + 20), como en el resto del proyecto).

**Criterio, fijado antes de ejecutar, para tarjetas y para faltas:**

1. De 2016/17 a 2025/26 mejora al modelo sin árbitro, con el intervalo del 95 % bajo cero.
2. Mejora en al menos 7 de las 10 temporadas.
3. En 2026/27 no empeora más de 0,002.

La primera parte ya miró 2021/22 a 2025/26; de 2016/17 a 2020/21 no se había mirado nada.
Aparte, y solo como diagnóstico, se mide cuánto cuesta el cambio de modelo por sí solo.
