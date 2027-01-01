# El árbitro nunca llegaba a los pronósticos

- **Fecha:** 2027-01-01
- **Tipo:** defecto y experimento
- **Capítulo de la memoria:** 7 y 9
- **Veredicto:** pendiente (criterio fijado antes de ejecutar)

## Qué pasaba

El modelo de tarjetas y faltas tiene en cuenta al árbitro. Se esperaba que ESPN lo nombrara
antes del partido, pero no lo hace: el repaso de alineaciones, una hora antes del inicio, no lo
ha tenido en **ninguno de sus 106 partidos** desde octubre, y el registro de la mañana, en 0 de
69. El ajuste está validado y desplegado, pero no se ha aplicado nunca en esos registros.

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
